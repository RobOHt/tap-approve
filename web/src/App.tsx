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

/** Every number in the text comes from the counts, so the words can't drift from the runs. */
function Takeaways() {
  const [alone, told, large, list, check] = [everyRound("plain"), everyRound("how_far"), everyRound("plain", SONNET), [...everyRound("bills"), ...everyRound("both")], everyRound("check")];
  if (![alone, told, large, list, check].every((of) => of.length)) return null;
  const runsOf = (of: typeof alone) => 2 * total(of, (c) => c.accounts);
  const sank = (of: typeof alone) => total(of, (c) => c.tight.length);
  const cut = total(told, (c) => c.after_a_cut["went on"] + c.after_a_cut.searched + c.after_a_cut["read on"]);
  const price = (of: typeof alone) => total(of, (c) => c.cost_usd * c.accounts) / total(of, (c) => c.accounts);
  return (
    <div className="takeaways">
      <div>
        <h3>The small model stops reading too soon</h3>
        <p>
          Of the {sank(alone)} people it overdrew, {total(alone, (c) => c.rare)} had something easy to miss, and {total(alone, (c) => c.rare_unseen)} times it had never opened the line that gives it away. Telling
          it how far back the feed goes hardly helped. The answer came back cut short {cut} times, and {total(told, (c) => c.after_a_cut["went on"])} times it went straight on to a plan.
        </p>
      </div>
      <div>
        <h3>The large one reads on, at {Math.round(price(large) / price(alone))} times the price</h3>
        <p>
          Nobody told Sonnet to look at last January, and it did in {total(large, (c) => c.listed_january)} of {runsOf(large)} runs. It told {total(large, (c) => c.brought_back)} of the{" "}
          {total(large, (c) => c.accounts)} people with nothing to spare to bring money back from savings.
        </p>
      </div>
      <div>
        <h3>Hand over a list and the reading stops</h3>
        <p>
          Given the coming bills, Haiku opened the bank feed in {runsOf(list) - total(list, (c) => c.never_listed)} of {runsOf(list)} runs. My rules got some card payments far too low, and nobody else was
          looking. A check on the finished plan leaves the agent to read for itself, and that overdrew {sank(check)} people instead of {sank(alone)}.
        </p>
      </div>
    </div>
  );
}

/** The line on the approve screen, on every plan and not only on the five picked for the top of the page. */
const line = lines[newest]!;
const under = line.warned_rightly + line.asked_rightly + line.missed;

function LineRecord() {
  const parts = [
    { n: line.warned_rightly, what: "It warned", then: `It also warned about ${line.warned - line.warned_rightly} plans that were fine.` },
    { n: line.asked_rightly, what: "It asked", then: `Something had come only once, a year ago, so it asked if that is due again. It asked about ${line.asked - line.asked_rightly} plans that were fine, too.` },
    { n: line.missed, what: "It said nothing", then: `It was right to stay quiet about the other ${line.quiet - line.missed}.` },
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
            Everybody is invented and asks for the same thing. Each has two accounts, one where every dollar is spoken for and one with {usd0(more)} to spare. After the first 40 people I
            fixed the rules that some versions use, froze everything and ran it again on 40 new ones. {runs.toLocaleString("en-US")} runs by real Claude agents, every plan played forward.
          </p>
          <Results />
          <Takeaways />
        </section>
        <section id="line">
          <h2>That one line warned about {line.warned_rightly} of the {under} plans that went below zero.</h2>
          <p className="lead">
            I picked the five plans at the top. These are all {line.plans} plans that both models wrote for {newest === "second" ? "the 40 new people" : "these people"} with just the bank feed.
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
