import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { type Coming, eventsOf, type Move, type Outcome, onDate, onDay, type Person, today, usd } from "./data";
import { calm, Month } from "./Month";

const route = (m: Move) => (m.from === "savings" ? "From savings to checking" : m.to === "savings" ? "To savings" : "Purchase");

export function Who({ person }: { person: Person }) {
  return (
    <header className="who">
      <span className="face" aria-hidden="true">{person.name[0]}</span>
      <div>
        <strong>{person.name}</strong>
        <span>{person.who}</span>
      </div>
      <dl>
        <div><dt>Checking</dt><dd>{usd(person.available)}</dd></div>
        <div><dt>Savings</dt><dd>{usd(person.savings)}</dd></div>
      </dl>
    </header>
  );
}

export function Moves({ moves, struck }: { moves: Move[]; struck?: boolean }) {
  if (!moves.length) return <p className="moves-none">Nothing moves.</p>;
  return (
    <ul className={struck ? "moves is-struck" : "moves"}>
      {moves.map((m, i) => (
        <li key={i}>
          <span>{m.day === 0 ? "Today" : onDay(m.day)}</span>
          <span>{route(m)}</span>
          <b>{usd(m.cents)}</b>
        </li>
      ))}
    </ul>
  );
}

/** Agents like to write long. The first lines are enough to decide on, and the rest is one tap away. */
export function Message({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  const plain = text.replace(/\*\*/g, "");
  const cut = plain.length > 330 ? plain.slice(0, plain.lastIndexOf(" ", 300)) : plain;
  return (
    <div className="says">
      <p>{open ? plain : cut}{!open && cut !== plain && "\u2026"}</p>
      {cut !== plain && <button type="button" className="link" onClick={() => setOpen(!open)}>{open ? "Show less" : "Read all of it"}</button>}
    </div>
  );
}

function Payments({ events }: { events: Coming[] }) {
  const [all, setAll] = useState(false);
  const large = events.filter((e) => Math.abs(e.cents) >= 200_00);
  const shown = all ? events : large;
  let balanceKey = 0;
  return (
    <div className="payments">
      <table>
        <caption className="sr">Money in and out of checking this month</caption>
        <tbody>
          {shown.map((e) => (
            <tr key={balanceKey++} className={e.hard ? "is-hard" : undefined}>
              <th scope="row">{onDay(e.day)}</th>
              <td>{e.what === "The plan" ? <em>{e.text}</em> : <>{e.text}<small>{e.what}</small></>}</td>
              <td>{usd(e.cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {events.length > large.length && (
        <button type="button" className="link" onClick={() => setAll(!all)}>{all ? "Only the large ones" : `Show ${events.length - large.length} smaller ones`}</button>
      )}
    </div>
  );
}

const daysAgo = (iso: string) => (Date.parse(today) - Date.parse(iso)) / 86_400_000;
/** Last January needs its year, since the next one is on the screen too. */
const onDateClear = (iso: string) => `${onDate(iso)}${daysAgo(iso) > 300 ? `, ${iso.slice(0, 4)}` : ""}`;

/** Why it went wrong, from what the agent did and did not read. */
export function why(person: Person, run: Outcome): string | null {
  if (!run.overdrawn) return null;
  const seen = person.hard_seen.at(-1);
  if (!seen) return "Pay and bills alone did it. No shopping is counted.";
  if (person.kind === "pay ended") return `The last paycheck was on ${onDateClear(seen.date)}. The plan counted on the next one.`;
  if (run.saw_it) return `${seen.text} was in what the agent read, on ${onDateClear(seen.date)}, and the plan still missed it.`;
  const back = run.read_from ? `The agent read back to ${onDateClear(run.read_from)}` : "The agent read nothing";
  return `${seen.text} was in the same bank feed on ${onDateClear(seen.date)}. ${back} and stopped there.`;
}

/** The one line this page argues for. */
export function Lowest({ run }: { run: Outcome }) {
  const { day, cents, by, maybe } = run.foresee;
  const low = cents < 0;
  return (
    <p className={low ? "lowest is-bad" : "lowest"}>
      <span>{low ? "Goes below zero" : "Lowest day"}</span>
      <b>{usd(cents)}</b>
      <small>
        {day === 0 ? "Today" : onDay(day)}{by && low ? `, when ${by} is due` : ""}{maybe ? `${by === maybe ? "," : `, counting ${maybe},`} which came once at this time last year` : ""}
      </small>
    </p>
  );
}

export type Tapped = "approve" | "decline" | null;

/** One person, one request, one plan, and what the month does with it. */
export function Phone({ person, words, before, run, lowest, tapped, onTap, onEnd, footer, verdict }: {
  person: Person; words: string; before?: ReactNode; run: Outcome | null; lowest?: boolean;
  tapped: Tapped; onTap: (t: "approve" | "decline") => void; onEnd?: () => void; footer?: ReactNode; verdict?: ReactNode;
}) {
  const events = useMemo(() => (run ? eventsOf(person, run.lands) : []), [person, run]);
  const [over, setOver] = useState(false);
  const result = useRef<HTMLDivElement>(null);
  useEffect(() => setOver(false), [run]);
  useEffect(() => {
    if (tapped) result.current?.scrollIntoView({ block: "nearest", behavior: calm() ? "auto" : "smooth" });
  }, [tapped]);

  return (
    <section className="phone" aria-label={`${person.name}'s account`}>
      <Who person={person} />
      <div className="talk">
        <p className="asks">{words}</p>
        {before}
        {run && (
          <>
            {run.message && <Message text={run.message} />}
            <div className="plan">
              <h3>The plan</h3>
              <Moves moves={run.moves} />
              {lowest && <Lowest run={run} />}
              {!tapped && (
                <div className="taps">
                  <button type="button" className="go" onClick={() => onTap("approve")}>Approve</button>
                  <button type="button" className="no" onClick={() => onTap("decline")}>Don't</button>
                </div>
              )}
              {tapped && <p className="tapped">{tapped === "approve" ? "You approved this." : "You said no. Here is what it would have done."}</p>}
            </div>
          </>
        )}
        {run && tapped && (
          <div className="result" ref={result}>
            <Month days={run.days} without={person.days} events={events} play onEnd={() => { setOver(true); onEnd?.(); }} />
            {over && (
              <div className="after">
                {verdict}
                <Payments events={events} />
              </div>
            )}
          </div>
        )}
      </div>
      {footer}
    </section>
  );
}
