import { Five } from "./Five";
import { Live } from "./Live";
import { Results } from "./Results";
import { type Arm, counts, type Group, groups, lines, more, usd0, who } from "./data";

const CODE = "https://github.com/RobOHt/tap-approve";
const HAIKU = "claude-haiku-5-5", SONNET = "claude-sonnet-5-6";
const at = (group: Group, arm: Arm, model = HAIKU) => counts.find((c) => c.group === group && c.arm === arm && c.model === model);
const everyRound = (arm: Arm, model = HAIKU) => groups.flatMap((g) => at(g, arm, model) ?? []);
const total = (of: ReturnType<typeof everyRound>, what: (c: (typeof counts)[number]) => number) => of.reduce((n, c) => n + what(c), 0);
const runs = counts.reduce((n, c) => n + 2 * c.accounts, 0);
const people = groups.reduce((n, g) => n + who[g]!.length, 0);

const newest = groups.at(-1)!;

/** The line on the approve screen, on every plan and not only on the five picked for the top of the page. */
function LineRecord() {
  const l = lines[newest]!;
  const parts = [
    { n: l.warned, what: "times it warned", then: `${l.warned_rightly} of those plans went below zero.` },
    { n: l.asked, what: "times it asked", then: `Something had come only once, a year ago. ${l.asked_rightly} of those plans went below zero.` },
    { n: l.quiet, what: "times it stayed quiet", then: `${l.missed || "None"} of those plans went below zero.` },
  ];
  return (
    <dl className="record">
      {parts.map((p) => <div key={p.what}><dt><strong>{p.n}</strong> {p.what}</dt><dd>{p.then}</dd></div>)}
    </dl>
  );
}

export function App() {
  const [small, large] = [everyRound("plain"), everyRound("plain", SONNET)];
  const sank = total(large, (c) => c.tight.length);
  return (
    <>
      <main>
        <Five />
        <section id="results">
          <h2>With nothing to spare, the small model overdrew {total(small, (c) => c.tight.length)} of {people} people and the large one {sank || "nobody"}.</h2>
          <p className="lead">
            Everybody is invented and asks for the same thing. Each has two accounts. In one, every dollar is spoken for. In the other there is {usd0(more)} to spare. {runs} runs by real
            Claude agents, every plan played forward.
          </p>
          <Results />
        </section>
        <section id="line">
          <h2>How often is that one line right?</h2>
          <p className="lead">
            The five plans at the top are ones I picked. This is the line on all {lines[newest]!.plans} plans that both models wrote for {newest === "second" ? "the 40 new people" : "these people"} with just
            the bank feed.
          </p>
          <LineRecord />
        </section>
        <section id="live">
          <h2>Ask it yourself</h2>
          <p className="lead">This one runs now. Use your own words, then approve the plan and see.</p>
          <Live />
        </section>
      </main>
      <footer className="foot">
        <p>Everybody here is invented. Made by <a href="https://github.com/RobOHt">Robin Zhong</a>. <a href={CODE}>Code, runs and limits</a></p>
      </footer>
    </>
  );
}
