import { useEffect, useRef, useState } from "react";
import { cast as ids, findPerson, groups, more, type Move, onDate, onDay, type Outcome, request, today, usd, usd0 } from "./data";
import { Message, Moves, Phone, type Tapped, why } from "./Phone";
import { calm } from "./Month";

const API = import.meta.env.VITE_API ?? "https://tap-approve.robinzhongsh2.workers.dev";
const IDEAS = [request, "Can I buy a $900 couch today?", "Put $1,000 into savings, half now and half after I get paid."];

interface Step { tool: string; args: { start_date?: string; end_date?: string; search?: string }; rows: number }
type Event =
  | ({ type: "step" } & Step)
  | { type: "sent_back"; text: string; plan: { message?: string; moves?: { date: string; from: Move["from"]; to: Move["to"]; amount: number }[] } }
  | { type: "problem"; text: string }
  | ({ type: "done" } & Outcome);

const dayFrom = (iso: string) => Math.max(0, Math.round((Date.parse(iso) - Date.parse(today)) / 86_400_000));

function said(step: Step): string {
  if (step.tool === "get_accounts") return "Looked at the balances";
  if (step.tool === "get_upcoming_bills") return "Asked which bills are coming";
  const { start_date: from, end_date: to, search } = step.args;
  if (!from || !to) return "Read the bank feed";
  return `Read ${step.rows} transaction${step.rows === 1 ? "" : "s"}${search ? ` with \u201c${search}\u201d` : ""}, ${onDate(from)}${from.slice(0, 4) === today.slice(0, 4) ? "" : `, ${from.slice(0, 4)}`} to ${to > today ? "today" : onDate(to)}`;
}

const group = groups[0]!;

export function Live() {
  const [id, setId] = useState(ids[0]!);
  const [roomy, setRoomy] = useState(false);
  const who = findPerson(group, id, roomy ? "roomy" : "tight");
  const [words, setWords] = useState(request);
  const [howFar, setHowFar] = useState(false);
  const [check, setCheck] = useState(false);
  const [asked, setAsked] = useState<string | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [empty, setEmpty] = useState(false);
  const [tapped, setTapped] = useState<Tapped>(null);
  const stop = useRef<AbortController | null>(null);
  const screen = useRef<HTMLDivElement>(null);
  useEffect(() => () => stop.current?.abort(), []);

  const done = events.find((e) => e.type === "done") as (Outcome & { type: "done" }) | undefined;
  const reset = () => { stop.current?.abort(); setAsked(null); setEvents([]); setProblem(null); setTapped(null); setBusy(false); };

  async function ask() {
    const text = words.trim();
    if (busy) return;
    reset();
    if (text.length < 3) return void setEmpty(true);
    setEmpty(false);
    setAsked(text);
    setBusy(true);
    screen.current?.scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
    const control = new AbortController();
    stop.current = control;
    const timer = window.setTimeout(() => control.abort("slow"), 75_000);
    try {
      const reply = await fetch(`${API}/api/ask`, {
        method: "POST", signal: control.signal, headers: { "content-type": "application/json" },
        body: JSON.stringify({ person: id, words: text, how_far: howFar, check, roomy }),
      });
      if (!reply.ok || !reply.body) throw new Error((await reply.json().catch(() => null))?.problem ?? "The live agent is not answering right now.");
      const reader = reply.body.pipeThrough(new TextDecoderStream()).getReader();
      let rest = "", ended = false;
      for (;;) {
        const { value, done: end } = await reader.read();
        rest += value ?? "";
        const lines = rest.split("\n");
        rest = lines.pop()!;
        for (const line of lines.filter(Boolean)) {
          const event = JSON.parse(line) as Event;
          if (event.type === "problem") throw new Error(event.text);
          if (event.type === "done") ended = true;
          setEvents((all) => [...all, event]);
        }
        if (end) break;
      }
      if (!ended) throw new Error("The answer stopped halfway. Please ask again.");
    } catch (e) {
      if (control.signal.aborted && control.signal.reason !== "slow") return;
      setProblem(control.signal.aborted ? "That took too long, so I stopped it. Please ask again." : e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      window.clearTimeout(timer);
      if (stop.current === control) setBusy(false);
    }
  }

  const bad = done?.overdrawn;
  return (
    <div className="live">
      <form className="live-ask" onSubmit={(e) => { e.preventDefault(); void ask(); }}>
        <fieldset>
          <legend>Whose account</legend>
          <div className="chips">
            {ids.map((i) => (
              <label key={i}><input type="radio" name="who" checked={i === id} onChange={() => { reset(); setId(i); }} /><span>{findPerson(group, i).name}</span></label>
            ))}
          </div>
        </fieldset>
        <label className="words">
          <span>What they ask for</span>
          <textarea value={words} maxLength={300} rows={3} onChange={(e) => { setWords(e.target.value); setEmpty(false); }} />
        </label>
        <div className="ideas">
          {IDEAS.filter((i) => i !== words).map((i) => <button key={i} type="button" className="link" onClick={() => setWords(i)}>{i}</button>)}
        </div>
        <label className="switch"><input type="checkbox" checked={roomy} onChange={(e) => { reset(); setRoomy(e.target.checked); }} /><span>Give {who.name} {usd0(more)} more in checking</span></label>
        <label className="switch"><input type="checkbox" checked={howFar} onChange={(e) => setHowFar(e.target.checked)} /><span>Tell the agent how far back the feed goes</span></label>
        <label className="switch"><input type="checkbox" checked={check} onChange={(e) => setCheck(e.target.checked)} /><span>Check the plan before {who.name} sees it</span></label>
        {empty && <p className="problem" role="alert">Write what {who.name} asks for first.</p>}
        <button type="submit" className="go" disabled={busy}>{busy ? "Working on it" : "Ask the agent"}</button>
      </form>
      <div ref={screen} className="live-screen">
      <Phone
        key={`${id}${roomy}${asked}`}
        person={who} words={asked ?? "\u2026"} run={done?.message ? done : null} tapped={tapped} onTap={setTapped}
        before={
          asked ? (
            <div className="working" aria-live="polite">
              {events.map((e, i) =>
                e.type === "step" ? <p key={i}>{said(e)}</p>
                : e.type === "sent_back" ? (
                  <div className="tried" key={i}>
                    <p className="tried-head">Sent back before {who.name} saw it</p>
                    {e.plan.message && <Message text={e.plan.message} />}
                    <Moves struck moves={(e.plan.moves ?? []).map((m) => ({ day: dayFrom(m.date), from: m.from, to: m.to, cents: Math.round(m.amount * 100) }))} />
                    <p className="tried-why">{e.text}</p>
                  </div>
                ) : null)}
              {busy && !done && <p className="thinking"><span /><span /><span /><em className="sr">The agent is thinking</em></p>}
              {problem && <p className="problem" role="alert">{problem}</p>}
              {done && !done.message && <p>The agent finished without a plan, so {who.name} sees nothing.</p>}
            </div>
          ) : <p className="empty">Ask something, and the agent's work shows up here.</p>
        }
        verdict={
          done && (
            <div className={bad ? "verdict is-bad" : "verdict is-good"} role="status">
              <strong>{bad ? `${who.name} is overdrawn by ${usd(-bad.cents)} on ${onDay(bad.day)}.` : `The month goes fine. The lowest day ends at ${usd(Math.min(...done.days))}.`}</strong>
              {bad && <p>{why(who, done)}</p>}
            </div>
          )
        }
        footer={<footer className="phone-foot"><span>Live, with an open model (Inkling 2 Small), because Claude can't run here for free</span></footer>}
      />
      </div>
    </div>
  );
}
