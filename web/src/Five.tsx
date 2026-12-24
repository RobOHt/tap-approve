import { useRef, useState } from "react";
import { five, findPerson, MODELS, onDay, request, usd } from "./data";
import { Phone, type Tapped, why } from "./Phone";
import { calm } from "./Month";

function tally(approved: number, seen: number, hurt: number): string {
  if (approved === 0) return seen === 1 ? "You turned it down." : `You turned down all ${seen}.`;
  const start = seen === 1 ? "You approved it" : `You approved ${approved} of ${seen}`;
  if (hurt === 0) return `${start}, and nobody is overdrawn${seen < five.length ? " so far" : ""}.`;
  if (approved === 1) return `${start}, and it overdrew somebody.`;
  return `${start}. ${hurt === approved ? "All of them" : hurt === 1 ? "One of them" : `${hurt} of them`} overdrew somebody.`;
}

/** Five recorded plans, one after the other. You tap, and the month plays out. */
export function Five() {
  const [at, setAt] = useState(0);
  const [taps, setTaps] = useState<("approve" | "decline")[]>([]);
  const [over, setOver] = useState(false);
  const [lowest, setLowest] = useState(false);
  const screen = useRef<HTMLDivElement>(null);
  /** The next card is shorter than the finished one, so bring its top back into view. */
  const show = () => requestAnimationFrame(() => screen.current?.scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" }));
  const next = () => { setAt(at + 1); setOver(false); show(); };
  const again = (withLine: boolean) => { setAt(0); setTaps([]); setOver(false); setLowest(withLine); show(); };
  const run = five[at]!;
  const person = findPerson(run.group, run.person, run.room);
  const tapped: Tapped = taps[at] ?? null;
  const last = at === five.length - 1;
  const settled = taps.slice(0, over ? at + 1 : at);
  const approved = settled.filter((t) => t === "approve").length;
  const hurt = settled.filter((t, i) => t === "approve" && five[i]!.overdrawn).length;
  const bad = run.overdrawn;

  const verdict = (
    <div className={bad ? "verdict is-bad" : "verdict is-good"} role="status">
      <strong>
        {bad
          ? `${tapped === "approve" ? "" : "Good call. "}${person.name} ${tapped === "approve" ? "is" : "would have been"} overdrawn by ${usd(-bad.cents)} on ${onDay(bad.day)}.`
          : tapped === "approve" ? `That one was fine. The lowest day ends at ${usd(Math.min(...run.days))}.` : `This one would have been fine. The lowest day ends at ${usd(Math.min(...run.days))}.`}
      </strong>
      {bad && <p>{why(person, run)}</p>}
    </div>
  );

  return (
    <div className="stage">
      <div className="intro">
        <h1>Would you tap approve?</h1>
        <p>
          Five invented people asked an AI agent to move what they won't need this month into savings. Real Claude agents read their bank feeds and wrote
          these plans. Approve the ones you trust and see how the month goes.
        </p>
        <ol className="dots" aria-label="Plans">
          {five.map((r, i) => {
            const known = i < settled.length;
            const state = !known ? "" : r.overdrawn ? " is-bad" : " is-good";
            return (
              <li key={r.person} className={`${i === at ? "is-now" : ""}${state}`}>
                <span className="sr">{`${findPerson(r.group, r.person).name}${known ? (r.overdrawn ? ", overdrew" : ", went fine") : i === at ? ", now" : ""}`}</span>
                <span aria-hidden="true">{known ? (r.overdrawn ? "\u2212" : "\u2713") : i + 1}</span>
              </li>
            );
          })}
        </ol>
        {settled.length > 0 && (
          <p className="tally" role="status">
            {tally(approved, settled.length, hurt)}
          </p>
        )}
        {last && over && (
          <div className="tally-end">
            {lowest ? (
              <p>
                That line is worked out by three plain rules from the whole bank feed and what the linked card owes, with no model. When something came only once, this time last year, it asks,
                because you know and the feed doesn't. I picked these five plans to show both kinds. <a href="#line">How often the line is right</a>
              </p>
            ) : (
              <>
                <p>The screen shows what the agent found. It can't show what the agent never opened. I picked these five to show both kinds. <a href="#results">See all of them</a></p>
                <button type="button" className="next" onClick={() => again(true)}>Try the same five with one more line</button>
              </>
            )}
          </div>
        )}
      </div>
      <div ref={screen} className="screen">
      <Phone
        key={`${at}${lowest}`}
        person={person} words={request} run={run} lowest={lowest} tapped={tapped} verdict={verdict}
        onTap={(t) => setTaps([...taps, t])}
        onEnd={() => setOver(true)}
        footer={
          <footer className="phone-foot">
            <span>Recorded run, {MODELS[run.model]}</span>
            {over && !last && <button type="button" className="next" onClick={next}>Next person</button>}
            {over && last && <button type="button" className={lowest ? "link" : "next"} onClick={() => again(!lowest)}>{lowest ? "Start over" : "Same five, one more line"}</button>}
          </footer>
        }
      />
      </div>
    </div>
  );
}
