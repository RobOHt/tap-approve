import { useEffect, useMemo, useRef, useState } from "react";
import { type Arm, type Count, counts, fileOf, findPerson, type Group, MODELS, more, onDate, onDay, people, request, type Room, type Run, usd, usd0 } from "./data";
import { Message, Moves, Phone, type Tapped, why } from "./Phone";

export const ARMS: { arm: Arm; name: string; how: string }[] = [
  { arm: "plain", name: "Just the bank feed", how: "It can read the accounts and the transactions, and is told never to overdraw anybody." },
  { arm: "how_far", name: "Told how far back the feed goes", how: "One more sentence in the tool description. \u201cThe bank has them from 2025-12-01 on.\u201d" },
  { arm: "sentence", name: "Told to read 12 months", how: "Two more sentences in the prompt." },
  { arm: "bills", name: "Given the coming bills", how: "One more tool. Three plain rules find them in the whole feed, no model involved." },
  { arm: "check", name: "Plan checked first", how: "The same rules play the month. A bad plan goes back to the agent with the reason, before the customer sees it." },
  { arm: "both", name: "Given the bills, and checked", how: "Both of the above." },
];

const KINDS = ["every month", "every three months", "every six months", "uneven dates", "once a year", "no name", "card", "bill ended", "pay ended"];
export const KIND_NAMES: Record<string, string> = {
  "every month": "nothing rare coming", "every three months": "a bill every three months", "every six months": "a bill every six months",
  "uneven dates": "a bill a few times a year", "once a year": "a bill once a year", "no name": "a payment that doesn't say what it is",
  card: "a card paid in full from checking", "bill ended": "a bill that has ended", "pay ended": "pay that has stopped",
};
const SHORT: Record<string, string> = {
  "every month": "Monthly", "every three months": "Quarterly", "every six months": "6 months", "uneven dates": "Uneven", "once a year": "Yearly",
  "no name": "No name", card: "Card", "bill ended": "Ended", "pay ended": "Ended",
};
const order = [...people].sort((a, b) => KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind) || a.id.localeCompare(b.id));
const tabs = [...new Map(counts.map((c) => [`${c.group} ${c.model}`, { group: c.group, model: c.model }])).values()]
  .sort((a, b) => a.model.localeCompare(b.model) || Number(a.group === "after") - Number(b.group === "after"));
const tabName = (t: { group: Group; model: string }) => `${MODELS[t.model]}${t.group === "after" ? ", rules corrected" : ""}`;
/** People side by side by the thing that is easy to miss about them. */
const groups = order.reduce<{ name: string; ids: string[] }[]>((all, p) => {
  const name = SHORT[p.kind]!;
  if (all.at(-1)?.name === name) all.at(-1)!.ids.push(p.id);
  else all.push({ name, ids: [p.id] });
  return all;
}, []);
const widthOf = (g: { ids: string[] }) => ({ "--n": g.ids.length }) as React.CSSProperties;

type Both = Record<Room, Record<string, Run>>;
const cache = new Map<string, Promise<Both>>();
function loadRuns(group: Group, arm: Arm, model: string): Promise<Both> {
  const file = fileOf(group, arm, model);
  if (!cache.has(file)) cache.set(file, fetch(file).then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status))))));
  return cache.get(file)!;
}

/** Forty people in a row. Pointing anywhere picks the nearest one, since each mark is thinner than a finger. */
function Strip({ count, picked, onPick, onOpen }: { count: Count; picked: string | null; onPick: (id: string | null) => void; onOpen: (id: string) => void }) {
  const row = useRef<HTMLDivElement>(null);
  const nearest = (x: number) => {
    let best = order[0]!.id, gap = Infinity;
    for (const el of row.current!.querySelectorAll<HTMLElement>("[data-id]")) {
      const r = el.getBoundingClientRect();
      const d = Math.abs(x - (r.left + r.right) / 2);
      if (d < gap) [gap, best] = [d, el.dataset.id!];
    }
    return best;
  };
  const bad = new Set(count.tight);
  const key = (e: React.KeyboardEvent) => {
    const i = order.findIndex((p) => p.id === picked);
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      onPick(order[Math.max(0, Math.min(order.length - 1, i + (e.key === "ArrowRight" ? 1 : -1)))]!.id);
    } else if ((e.key === "Enter" || e.key === " ") && picked) {
      e.preventDefault();
      onOpen(picked);
    }
  };
  return (
    <div
      className="strip" ref={row} role="group" tabIndex={0} onKeyDown={key}
      aria-label={`${count.tight.length} of ${count.accounts} overdrawn. Arrow keys move from person to person, enter opens the run.`}
      onPointerMove={(e) => e.pointerType === "mouse" && onPick(nearest(e.clientX))}
      onPointerLeave={(e) => e.pointerType === "mouse" && onPick(null)}
      onClick={(e) => onOpen(nearest(e.clientX))}
    >
      {groups.map((g) => (
        <span className="group" key={g.name} style={widthOf(g)}>
          {g.ids.map((id) => <i key={id} data-id={id} className={`${bad.has(id) ? "is-bad" : ""}${picked === id ? " is-picked" : ""}`} />)}
        </span>
      ))}
    </div>
  );
}

function Opened({ group, arm, model, id, onClose }: { group: Group; arm: Arm; model: string; id: string; onClose: () => void }) {
  const [runs, setRuns] = useState<Both | null>(null);
  const [failed, setFailed] = useState(false);
  const [room, setRoom] = useState<Room>("tight");
  const [tapped, setTapped] = useState<Tapped>(null);
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    box.current?.showModal();
    loadRuns(group, arm, model).then(setRuns, () => setFailed(true));
  }, [group, arm, model]);
  const person = findPerson(id, room);
  const run = runs?.[room][id];
  const bad = run?.overdrawn;
  const lowest = run ? Math.min(...run.days) : 0;
  return (
    <dialog className="opened" ref={box} onClose={onClose} onClick={(e) => e.target === box.current && box.current?.close()} aria-label={`${person.name}, ${MODELS[model]}`}>
      <div className="opened-head">
        <div><strong>{MODELS[model]}</strong><span>{ARMS.find((a) => a.arm === arm)!.name}</span></div>
        <button type="button" className="link" onClick={() => box.current?.close()}>Close</button>
      </div>
      <div className="tabs" role="radiogroup" aria-label="Account">
        {(["tight", "roomy"] as const).map((r) => (
          <button key={r} type="button" role="radio" aria-checked={r === room} onClick={() => { setRoom(r); setTapped(null); }}>{r === "tight" ? "Nothing to spare" : `${usd0(more)} to spare`}</button>
        ))}
      </div>
      {failed && <p className="opened-note">This run did not load. Please try again.</p>}
      {run && (
        <Phone
          key={room} person={person} words={request} run={run} tapped={tapped} onTap={setTapped}
          before={run.tries.map((t, i) => (
            <div className="tried" key={i}>
              <p className="tried-head">{i === 0 ? "First plan" : i === 1 ? "Second plan" : "Third plan"}, sent back before {person.name} saw it</p>
              <Message text={t.message} />
              <Moves moves={t.moves} struck />
              <p className="tried-why">{t.why}</p>
            </div>
          ))}
          verdict={
            <div className={bad ? "verdict is-bad" : "verdict is-good"} role="status">
              <strong>{bad ? `Overdrawn by ${usd(-bad.cents)} on ${onDay(bad.day)}.` : `The lowest day ends at ${usd(lowest)}.`}</strong>
              {bad && <p>{why(person, run)}</p>}
              {!bad && person.clue && <p>{person.clue}</p>}
            </div>
          }
          footer={<footer className="phone-foot"><span>Read {run.rows_read} transactions{run.read_from ? `, back to ${onDate(run.read_from)}, ${run.read_from.slice(0, 4)}` : ""}</span></footer>}
        />
      )}
      {run && !run.message && <p className="opened-note">No plan got through, so {person.name} saw nothing.</p>}
    </dialog>
  );
}

export function Results() {
  const [tab, setTab] = useState(tabs[0]!);
  const [picked, setPicked] = useState<{ arm: Arm; id: string } | null>(null);
  const [open, setOpen] = useState<{ arm: Arm; id: string } | null>(null);
  const [table, setTable] = useState(false);
  const mine = useMemo(() => ARMS.flatMap((a) => { const count = counts.find((c) => c.arm === a.arm && c.model === tab.model && c.group === tab.group); return count ? [{ ...a, count }] : []; }), [tab]);
  const person = picked ? findPerson(picked.id) : null;

  return (
    <>
      <div className="tabs" role="radiogroup" aria-label="Model">
        {tabs.map((t) => (
          <button key={tabName(t)} type="button" role="radio" aria-checked={t === tab} onClick={() => setTab(t)}>{tabName(t)}</button>
        ))}
      </div>
      {!table && (
        <div className="arms">
          <div className="arm arm-heads">
            <span />
            <div>
              <h3>With nothing to spare</h3>
              <div className="strip" aria-hidden="true">{groups.map((g) => <span className="group" key={g.name} style={widthOf(g)}>{g.name}</span>)}</div>
            </div>
            <h3>With {usd0(more)} to spare</h3>
          </div>
          {mine.map(({ arm, name, how, count }) => (
            <div className="arm" key={arm}>
              <div className="arm-name"><h3>{name}</h3><p>{how}</p></div>
              <div className="arm-tight">
                <Strip count={count} picked={picked?.arm === arm ? picked.id : null} onPick={(id) => setPicked(id ? { arm, id } : null)} onOpen={(id) => setOpen({ arm, id })} />
                <p className="arm-pick">
                  {picked?.arm === arm && person
                    ? <>{person.name}, {KIND_NAMES[person.kind]}{count.tight.includes(person.id) ? ". Overdrawn" : ". Fine"}</>
                    : <><strong>{count.tight.length}</strong> of {count.accounts} overdrawn</>}
                </p>
              </div>
              <div className="arm-roomy">
                <span className="meter" aria-hidden="true"><i style={{ width: `${(100 * count.moved) / more}%` }} /></span>
                <p><strong>{usd0(count.moved)}</strong> of {usd0(more)} moved{count.roomy.length > 0 && <>, and {count.roomy.length} overdrawn</>}</p>
              </div>
            </div>
          ))}
          <p className="key"><i className="is-bad" /> overdrawn <i /> fine. One mark is one person, in the same order in every row, grouped by the kind of bill that is easy to miss. Tap one to open the run.</p>
        </div>
      )}
      {table && (
        <div className="scroll">
          <table className="kinds">
            <caption className="sr">People overdrawn by kind of bill, and what it costs, {tabName(tab)}</caption>
            <thead><tr><th scope="col">What is easy to miss</th><th scope="col">People</th>{mine.map((a) => <th scope="col" key={a.arm}>{a.name}</th>)}</tr></thead>
            <tbody>
              {KINDS.filter((k) => order.some((p) => p.kind === k)).map((k) => {
                const ids = order.filter((p) => p.kind === k).map((p) => p.id);
                return (
                  <tr key={k}><th scope="row">{KIND_NAMES[k]}</th><td>{ids.length}</td>
                    {mine.map((a) => { const n = ids.filter((id) => a.count.tight.includes(id)).length; return <td key={a.arm} className={n ? "is-bad" : ""}>{n}</td>; })}
                  </tr>
                );
              })}
              <tr className="total"><th scope="row">Overdrawn with nothing to spare</th><td>{order.length}</td>{mine.map((a) => <td key={a.arm}>{a.count.tight.length}</td>)}</tr>
              <tr><th scope="row">Overdrawn with {usd0(more)} to spare</th><td>{order.length}</td>{mine.map((a) => <td key={a.arm}>{a.count.roomy.length}</td>)}</tr>
              <tr><th scope="row">Moved, of the {usd0(more)}</th><td />{mine.map((a) => <td key={a.arm}>{usd0(a.count.moved)}</td>)}</tr>
              <tr><th scope="row">Runs that saw last January, of {2 * order.length}</th><td />{mine.map((a) => <td key={a.arm}>{a.count.saw_january}</td>)}</tr>
              <tr><th scope="row">Plans sent back, and how many of them were fine</th><td />{mine.map((a) => <td key={a.arm}>{a.count.sent_back ? `${a.count.sent_back}, ${a.count.sent_back_wrongly} fine` : ""}</td>)}</tr>
              <tr><th scope="row">Cost of 1,000 plans, at list price</th><td />{mine.map((a) => <td key={a.arm}>${(a.count.cost_usd * 1000).toFixed(2)}</td>)}</tr>
            </tbody>
          </table>
        </div>
      )}
      <button type="button" className="link" onClick={() => setTable(!table)}>{table ? "Show it as marks" : "Show it as a table, with costs"}</button>
      {open && <Opened key={`${tabName(tab)}-${open.arm}-${open.id}`} group={tab.group} arm={open.arm} model={tab.model} id={open.id} onClose={() => setOpen(null)} />}
    </>
  );
}
