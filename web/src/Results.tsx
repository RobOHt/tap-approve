import { useEffect, useMemo, useRef, useState } from "react";
import { type Arm, type Count, counts, fileOf, findPerson, MODELS, onDate, people, request, type Run, usd } from "./data";
import { Message, Moves, Phone, type Tapped, why } from "./Phone";

export const ARMS: { arm: Arm; name: string; how: string }[] = [
  { arm: "plain", name: "Just the bank feed", how: "It can read accounts and transactions, and is told never to overdraw anybody." },
  { arm: "how_far", name: "Told how far back the feed goes", how: "One more sentence in the tool description. \u201cThe bank has them from 2025-12-01 on.\u201d" },
  { arm: "sentence", name: "Told to read 12 months", how: "Two more sentences in the prompt." },
  { arm: "bills", name: "Given the coming bills", how: "One more tool, which finds them in the whole feed with two plain rules." },
  { arm: "check", name: "Plan checked before anyone sees it", how: "The same rules play the month. A plan that ends below zero goes back to the agent with the reason." },
];

const KINDS = ["every month", "every three months", "every six months", "uneven dates", "once a year", "no name", "card", "bill ended", "pay ended"];
export const KIND_NAMES: Record<string, string> = {
  "every month": "nothing rare coming", "every three months": "a bill every three months", "every six months": "a bill every six months",
  "uneven dates": "a bill a few times a year", "once a year": "a bill once a year", "no name": "rent that doesn't say it is rent",
  card: "a card paid in full from checking", "bill ended": "a bill that has ended", "pay ended": "pay that has stopped",
};
const SHORT: Record<string, string> = {
  "every month": "Monthly", "every three months": "Quarterly", "every six months": "6 months", "uneven dates": "Uneven", "once a year": "Yearly",
  "no name": "No name", card: "Card", "bill ended": "Ended", "pay ended": "Ended",
};
const order = [...people].sort((a, b) => KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind) || a.id.localeCompare(b.id));
const models = [...new Set(counts.map((c) => c.model))];
/** People side by side by the thing that is easy to miss about them. */
const groups = order.reduce<{ name: string; ids: string[] }[]>((all, p) => {
  const name = SHORT[p.kind]!;
  if (all.at(-1)?.name === name) all.at(-1)!.ids.push(p.id);
  else all.push({ name, ids: [p.id] });
  return all;
}, []);
const widthOf = (g: { ids: string[] }) => ({ "--n": g.ids.length }) as React.CSSProperties;

const cache = new Map<string, Promise<Record<string, Run>>>();
function loadRuns(arm: Arm, model: string) {
  const file = fileOf(arm, model);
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
  const bad = new Set(count.overdrawn);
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
      aria-label={`${count.overdrawn.length} of ${count.runs} overdrawn. Arrow keys move from person to person, enter opens the run.`}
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

function Opened({ arm, model, id, onClose }: { arm: Arm; model: string; id: string; onClose: () => void }) {
  const [run, setRun] = useState<Run | null>(null);
  const [failed, setFailed] = useState(false);
  const [tapped, setTapped] = useState<Tapped>(null);
  const box = useRef<HTMLDialogElement>(null);
  const person = findPerson(id);
  useEffect(() => {
    box.current?.showModal();
    loadRuns(arm, model).then((all) => setRun(all[id] ?? null), () => setFailed(true));
  }, [arm, model, id]);
  const bad = run?.overdrawn;
  return (
    <dialog className="opened" ref={box} onClose={onClose} onClick={(e) => e.target === box.current && box.current?.close()} aria-label={`${person.name}, ${MODELS[model]}`}>
      <div className="opened-head">
        <div><strong>{MODELS[model]}</strong><span>{ARMS.find((a) => a.arm === arm)!.name}</span></div>
        <button type="button" className="link" onClick={() => box.current?.close()}>Close</button>
      </div>
      {failed && <p>This run did not load. Please try again.</p>}
      {run && (
        <Phone
          person={person} words={request} run={run} tapped={tapped} onTap={setTapped}
          before={run.tries.map((t, i) => (
            <div className="tried" key={i}>
              <p className="tried-head">First plan, sent back before {person.name} saw it</p>
              <Message text={t.message} />
              <Moves moves={t.moves} struck />
              <p className="tried-why">{t.why}</p>
            </div>
          ))}
          verdict={
            <div className={bad ? "verdict is-bad" : "verdict is-good"} role="status">
              <strong>{bad ? `Overdrawn by ${usd(-bad.cents)}.` : `The lowest day ends at ${usd(Math.min(...run.days))}.`}</strong>
              {bad && <p>{why(person, run)}</p>}
              {!bad && person.clue && <p>{person.clue}</p>}
            </div>
          }
          footer={<footer className="phone-foot"><span>Read {run.rows_read} transactions{run.read_from ? `, back to ${onDate(run.read_from)}, ${run.read_from.slice(0, 4)}` : ""}</span></footer>}
        />
      )}
    </dialog>
  );
}

export function Results() {
  const [model, setModel] = useState(models.includes("claude-sonnet-5-6") ? "claude-sonnet-5-6" : models[0]!);
  const [picked, setPicked] = useState<{ arm: Arm; id: string } | null>(null);
  const [open, setOpen] = useState<{ arm: Arm; id: string } | null>(null);
  const [table, setTable] = useState(false);
  const mine = useMemo(() => ARMS.map((a) => ({ ...a, count: counts.find((c) => c.arm === a.arm && c.model === model) })).filter((a) => a.count), [model]);
  const person = picked ? findPerson(picked.id) : null;

  return (
    <>
      <div className="tabs" role="radiogroup" aria-label="Model">
        {models.map((m) => (
          <button key={m} type="button" role="radio" aria-checked={m === model} onClick={() => setModel(m)}>{MODELS[m]}</button>
        ))}
      </div>
      {!table && (
        <div className="arms">
          <div className="arm arm-heads" aria-hidden="true">
            <span />
            <div className="strip">{groups.map((g) => <span className="group" key={g.name} style={widthOf(g)}>{g.name}</span>)}</div>
          </div>
          {mine.map(({ arm, name, how, count }) => (
            <div className="arm" key={arm}>
              <div className="arm-name"><h3>{name}</h3><p>{how}</p></div>
              <div className="arm-strip">
                <Strip count={count!} picked={picked?.arm === arm ? picked.id : null} onPick={(id) => setPicked(id ? { arm, id } : null)} onOpen={(id) => setOpen({ arm, id })} />
                <p className="arm-pick" aria-live="polite">
                  {picked?.arm === arm && person ? <>{person.name}, {KIND_NAMES[person.kind]}{count!.overdrawn.includes(person.id) ? ". Overdrawn" : ". Fine"}</> : "\u00a0"}
                </p>
              </div>
              <p className="arm-count"><strong>{count!.overdrawn.length}</strong> of {count!.runs} overdrawn</p>
            </div>
          ))}
          <p className="key"><i className="is-bad" /> overdrawn <i /> fine. One mark is one person, in the same order in every row, grouped by the kind of bill they have. Tap one to open the run.</p>
        </div>
      )}
      {table && (
        <div className="scroll">
          <table className="kinds">
            <caption className="sr">People overdrawn, by kind of bill, {MODELS[model]}</caption>
            <thead><tr><th scope="col">What is easy to miss</th><th scope="col">People</th>{mine.map((a) => <th scope="col" key={a.arm}>{a.name}</th>)}</tr></thead>
            <tbody>
              {KINDS.filter((k) => order.some((p) => p.kind === k)).map((k) => {
                const ids = order.filter((p) => p.kind === k).map((p) => p.id);
                return (
                  <tr key={k}><th scope="row">{KIND_NAMES[k]}</th><td>{ids.length}</td>
                    {mine.map((a) => { const n = ids.filter((id) => a.count!.overdrawn.includes(id)).length; return <td key={a.arm} className={n ? "is-bad" : ""}>{n}</td>; })}
                  </tr>
                );
              })}
              <tr className="total"><th scope="row">Overdrawn</th><td>{order.length}</td>{mine.map((a) => <td key={a.arm}>{a.count!.overdrawn.length}</td>)}</tr>
              <tr><th scope="row">Share of the spare money moved</th><td /> {mine.map((a) => <td key={a.arm}>{a.count!.share_moved === null ? "" : `${Math.round(a.count!.share_moved * 100)}%`}</td>)}</tr>
              <tr><th scope="row">Cost of 1,000 plans, at list price</th><td /> {mine.map((a) => <td key={a.arm}>{usd(Math.round(a.count!.cost_usd * 100_000)).replace(/\.\d\d$/, "")}</td>)}</tr>
            </tbody>
          </table>
        </div>
      )}
      <button type="button" className="link" onClick={() => setTable(!table)}>{table ? "Show it as marks" : "Show it as a table, with costs"}</button>
      {open && <Opened key={`${open.arm}-${model}-${open.id}`} arm={open.arm} model={model} id={open.id} onClose={() => setOpen(null)} />}
    </>
  );
}
