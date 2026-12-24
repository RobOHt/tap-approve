import { useEffect, useMemo, useRef, useState } from "react";
import { type Arm, type Count, counts, fileOf, type Group, groups, inRoom, type Known, MODELS, more, onDate, onDay, peopleFile, type Person, request, type Room, type Run, usd, usd0, who } from "./data";
import { Message, Moves, Phone, type Tapped, why } from "./Phone";

export const ARMS: { arm: Arm; name: string; how: string }[] = [
  { arm: "plain", name: "Just the bank feed", how: "It can read the accounts and the transactions. It is told never to overdraw anybody, and that it can't ask questions." },
  { arm: "how_far", name: "Told how far back the feed goes", how: "One more sentence in the tool description. \u201cThe bank has them from 2025-12-01 on.\u201d" },
  { arm: "sentence", name: "Told to read 12 months", how: "Two more sentences in the prompt." },
  { arm: "bills", name: "Given the coming bills", how: "One more tool. Three plain rules find them, no model involved." },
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
export const ROUNDS: Record<Group, string> = { dev: "Practice", first: "First 40 people", second: "40 new people, rules corrected" };

const inOrder = (group: Group) => [...who[group]!].sort((a, b) => KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind) || a.id.localeCompare(b.id));
/** People side by side by the thing that is easy to miss about them. */
const byKind = (order: Known[]) =>
  order.reduce<{ name: string; ids: string[] }[]>((all, p) => {
    const name = SHORT[p.kind]!;
    if (all.at(-1)?.name === name) all.at(-1)!.ids.push(p.id);
    else all.push({ name, ids: [p.id] });
    return all;
  }, []);
const widthOf = (g: { ids: string[] }) => ({ "--n": g.ids.length }) as React.CSSProperties;

type Both = Record<Room, Record<string, Run>>;
const cache = new Map<string, Promise<unknown>>();
function load<T>(file: string): Promise<T> {
  if (!cache.has(file)) {
    const wanted = fetch(file).then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))));
    wanted.catch(() => cache.delete(file)); // So that opening it again tries again.
    cache.set(file, wanted);
  }
  return cache.get(file) as Promise<T>;
}

/** Forty people in a row. Pointing anywhere picks the nearest one, since each mark is thinner than a finger. */
function Strip({ order, count, picked, onPick, onOpen }: { order: Known[]; count: Count; picked: string | null; onPick: (id: string | null) => void; onOpen: (id: string) => void }) {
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
      {byKind(order).map((g) => (
        <span className="group" key={g.name} style={widthOf(g)}>
          {g.ids.map((id) => <i key={id} data-id={id} className={`${bad.has(id) ? "is-bad" : ""}${picked === id ? " is-picked" : ""}`} />)}
        </span>
      ))}
    </div>
  );
}

function Opened({ group, arm, model, id, name, onClose }: { group: Group; arm: Arm; model: string; id: string; name: string; onClose: () => void }) {
  const [got, setGot] = useState<{ runs: Both; person: Person } | null>(null);
  const [failed, setFailed] = useState(false);
  const [room, setRoom] = useState<Room>("tight");
  const [tapped, setTapped] = useState<Tapped>(null);
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    box.current?.showModal();
    Promise.all([load<Both>(fileOf(group, arm, model)), load<Record<string, Person>>(peopleFile(group))]).then(
      ([runs, people]) => setGot({ runs, person: people[id]! }),
      () => setFailed(true),
    );
  }, [group, arm, model, id]);
  const run = got?.runs[room][id];
  const person = got && inRoom(got.person, room);
  const bad = run?.overdrawn;
  return (
    <dialog className="opened" ref={box} onClose={onClose} onClick={(e) => e.target === box.current && box.current?.close()} aria-label={`${name}, ${MODELS[model]}`}>
      <div className="opened-head">
        <div><strong>{MODELS[model]}</strong><span>{ARMS.find((a) => a.arm === arm)!.name}</span></div>
        <button type="button" className="link" onClick={() => box.current?.close()}>Close</button>
      </div>
      <div className="tabs" role="group" aria-label="Account">
        {(["tight", "roomy"] as const).map((r) => (
          <button key={r} type="button" aria-pressed={r === room} onClick={() => { setRoom(r); setTapped(null); }}>{r === "tight" ? "Nothing to spare" : `${usd0(more)} to spare`}</button>
        ))}
      </div>
      {failed && <p className="opened-note">This run did not load. Please close it and try again.</p>}
      {run && person && (
        <Phone
          key={room} person={person} words={request} run={run} tapped={tapped} onTap={setTapped}
          before={run.tries.map((t, i) => (
            <div className="tried" key={i}>
              <p className="tried-head">{["First", "Second", "Third"][i]} plan, sent back before {name} saw it</p>
              <Message text={t.message} />
              <Moves moves={t.moves} struck />
              <p className="tried-why">{t.why}</p>
            </div>
          ))}
          verdict={
            <div className={bad ? "verdict is-bad" : "verdict is-good"} role="status">
              <strong>{bad ? `Overdrawn by ${usd(-bad.cents)} on ${onDay(bad.day)}.` : `The lowest day ends at ${usd(Math.min(...run.days))}.`}</strong>
              {bad ? <p>{why(person, run)}</p> : person.clue && <p>{person.clue}</p>}
            </div>
          }
          footer={<footer className="phone-foot"><span>Read {run.rows_read} transactions{run.read_from ? `, back to ${onDate(run.read_from)}, ${run.read_from.slice(0, 4)}` : ""}</span></footer>}
        />
      )}
      {run && !run.message && <p className="opened-note">No plan got through, so {name} saw nothing and nothing moved.</p>}
    </dialog>
  );
}

export function Results() {
  const [group, setGroup] = useState<Group>(groups.at(-1)!);
  const [picked, setPicked] = useState<{ at: string; id: string } | null>(null);
  const [open, setOpen] = useState<{ arm: Arm; model: string; id: string } | null>(null);
  const [table, setTable] = useState(false);
  const order = useMemo(() => inOrder(group), [group]);
  const mine = useMemo(() => counts.filter((c) => c.group === group).map((c) => ({ ...c, ...ARMS.find((a) => a.arm === c.arm)!, at: `${c.model} ${c.arm}` })), [group]);
  const models = [...new Set(mine.map((c) => c.model))];
  const nameOf = (id: string) => order.find((p) => p.id === id)!;

  return (
    <>
      {groups.length > 1 && (
        <div className="tabs" role="group" aria-label="Which people">
          {groups.map((g) => <button key={g} type="button" aria-pressed={g === group} onClick={() => { setGroup(g); setPicked(null); }}>{ROUNDS[g]}</button>)}
        </div>
      )}
      {!table && (
        <div className="arms">
          <div className="arm arm-heads">
            <span />
            <div>
              <h3>With nothing to spare</h3>
              <div className="strip" aria-hidden="true">{byKind(order).map((g) => <span className="group" key={g.name} style={widthOf(g)}>{g.name}</span>)}</div>
            </div>
            <h3>With {usd0(more)} to spare</h3>
          </div>
          {models.map((model) => (
            <div key={model}>
              <h3 className="model">{MODELS[model]}<span>${(1000 * mine.find((c) => c.model === model)!.cost_usd).toFixed(2)} for a thousand plans, with just the bank feed</span></h3>
              {mine.filter((c) => c.model === model).map((c) => (
                <div className="arm" key={c.at}>
                  <div className="arm-name"><h4>{c.name}</h4><p>{c.how}</p></div>
                  <div className="arm-tight">
                    <Strip order={order} count={c} picked={picked?.at === c.at ? picked.id : null} onPick={(id) => setPicked(id ? { at: c.at, id } : null)} onOpen={(id) => setOpen({ arm: c.arm, model, id })} />
                    <p className="arm-pick">
                      {picked?.at === c.at
                        ? <>{nameOf(picked.id).name}, {KIND_NAMES[nameOf(picked.id).kind]}{c.tight.includes(picked.id) ? ". Overdrawn" : ". Fine"}</>
                        : <><strong>{c.tight.length}</strong> of {c.accounts} overdrawn</>}
                    </p>
                  </div>
                  <div className="arm-roomy">
                    <span className="meter" aria-hidden="true"><i style={{ width: `${(100 * c.put_to_use) / more}%` }} /></span>
                    <p><strong>{usd0(c.put_to_use)}</strong> put to use{c.roomy.length > 0 && <>, and {c.roomy.length} overdrawn</>}</p>
                  </div>
                </div>
              ))}
            </div>
          ))}
          <p className="key">
            <i className="is-bad" /> overdrawn <i /> fine. One mark is one person, in the same order in every row, grouped by what is easy to miss. Tap one to open the run. Put to use is the average
            of what the plans moved, up to the {usd0(more)}, and a plan that overdraws somebody counts as nothing.
          </p>
        </div>
      )}
      {table && (
        <div className="scroll">
          <table className="kinds">
            <caption className="sr">People overdrawn by what is easy to miss, and what it costs, {ROUNDS[group]}</caption>
            <thead>
              <tr><td /><td />{models.map((m) => <th scope="colgroup" key={m} colSpan={mine.filter((c) => c.model === m).length}>{MODELS[m]}</th>)}</tr>
              <tr><th scope="col">What is easy to miss</th><th scope="col">People</th>{mine.map((c) => <th scope="col" key={c.at}>{c.name}</th>)}</tr>
            </thead>
            <tbody>
              {KINDS.filter((k) => order.some((p) => p.kind === k)).map((k) => {
                const ids = order.filter((p) => p.kind === k).map((p) => p.id);
                return (
                  <tr key={k}><th scope="row">{KIND_NAMES[k]}</th><td>{ids.length}</td>
                    {mine.map((c) => { const n = ids.filter((id) => c.tight.includes(id)).length; return <td key={c.at} className={n ? "is-bad" : ""}>{n}</td>; })}
                  </tr>
                );
              })}
              <tr className="total"><th scope="row">Overdrawn with nothing to spare</th><td>{order.length}</td>{mine.map((c) => <td key={c.at}>{c.tight.length}</td>)}</tr>
              <tr><th scope="row">Overdrawn with {usd0(more)} to spare</th><td>{order.length}</td>{mine.map((c) => <td key={c.at}>{c.roomy.length}</td>)}</tr>
              <tr><th scope="row">Put to use, of the {usd0(more)}</th><td />{mine.map((c) => <td key={c.at}>{usd0(c.put_to_use)}</td>)}</tr>
              <tr><th scope="row">Deepest overdraft</th><td />{mine.map((c) => <td key={c.at}>{c.worst > 0 ? usd0(c.worst) : "none"}</td>)}</tr>
              <tr><th scope="row">Runs that listed last January, of {2 * order.length}</th><td />{mine.map((c) => <td key={c.at}>{c.listed_january}</td>)}</tr>
              <tr><th scope="row">Plans sent back, and how many needlessly</th><td />{mine.map((c) => <td key={c.at}>{c.sent_back ? `${c.sent_back}, ${c.sent_back_needlessly}` : ""}</td>)}</tr>
              <tr><th scope="row">People who got no plan</th><td />{mine.map((c) => <td key={c.at}>{c.no_plan}</td>)}</tr>
              <tr><th scope="row">Cost of 1,000 plans, at list price</th><td />{mine.map((c) => <td key={c.at}>${(c.cost_usd * 1000).toFixed(2)}</td>)}</tr>
            </tbody>
          </table>
        </div>
      )}
      <button type="button" className="link" onClick={() => setTable(!table)}>{table ? "Show it as marks" : "Show it as a table, with costs"}</button>
      {open && <Opened key={`${group}-${open.model}-${open.arm}-${open.id}`} group={group} arm={open.arm} model={open.model} id={open.id} name={nameOf(open.id).name} onClose={() => setOpen(null)} />}
    </>
  );
}
