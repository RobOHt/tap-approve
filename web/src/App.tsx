import { Five } from "./Five";
import { Live } from "./Live";
import { Results } from "./Results";
import { type Arm, counts, more, people, usd0 } from "./data";
import cast from "./cast.json";

const CODE = "https://github.com/RobOHt/tap-approve";
const HAIKU = "claude-haiku-5-5", SONNET = "claude-sonnet-5-6";
const at = (arm: Arm, model = HAIKU, group = "test") => counts.find((c) => c.arm === arm && c.model === model && c.group === group);
const runs = counts.reduce((n, c) => n + 2 * c.accounts, 0);

/** Every number in the text comes from the counts, so the words can't drift from the runs. */
function Takeaways() {
  const [alone, told, year, large, check, both] = [at("plain"), at("how_far"), at("sentence"), at("plain", SONNET), at("check"), at("both", HAIKU, "after")];
  if (!alone || !told || !year || !large || !check || !both) return null;
  const n = alone.accounts;
  return (
    <div className="takeaways">
      <div>
        <h3>The large model looks at last January by itself</h3>
        <p>
          In {large.saw_january} of {2 * n} runs Sonnet opened the same weeks of last year, and nobody had told it to. It asked {large.brought_back} of the {n} people with nothing to spare to bring
          money back from savings. It also costs {Math.round(large.cost_usd / alone.cost_usd)} times as much as Haiku, {usd0(large.cost_usd * 100_000)} against {usd0(alone.cost_usd * 100_000)} for a thousand plans.
        </p>
      </div>
      <div>
        <h3>The small one doesn't turn the page</h3>
        <p>
          On its own Haiku never opened last January. Told how far back the feed goes, it asked for the whole year in {told.asked_january} of {2 * n} runs. The tool returns 300 rows at a
          time and says when there are more, and Haiku went back for them {told.saw_january} times. Two things did help. Told outright to read 12 months it overdrew {year.tight.length} people instead
          of {alone.tight.length}, at {(year.cost_usd / alone.cost_usd).toFixed(1)} times the price. With the month played before anyone sees the plan it was {check.tight.length} as well, at {(check.cost_usd / alone.cost_usd).toFixed(1)} times.
        </p>
      </div>
      <div>
        <h3>With rules around it, the small one does as well</h3>
        <p>
          The {n} people were written by an agent that never saw my rules, and they found four gaps in them. My rule for card payments looked for the word CARD, and statements say things like
          AMEX EPAYMENT. With the gaps closed, Haiku with the list and the check overdrew {both.tight.length + both.roomy.length || "nobody"} and moved {usd0(both.moved)} of the {usd0(more)}. Sonnet on its own
          moved {usd0(large.moved)}, at {Math.round(large.cost_usd / both.cost_usd)} times the cost. I fixed the rules after seeing these people, so count that as a second try and not as proof.
        </p>
      </div>
    </div>
  );
}

export function App() {
  return (
    <>
      <main>
        <Five />
        <section id="results">
          <h2>With nothing to spare, the small model overdrew {at("plain")?.tight.length} of {people.length} people and the large one {at("plain", SONNET)?.tight.length || "nobody"}.</h2>
          <p className="lead">
            The same {people.length} invented people, the same request, two accounts each. In one, every dollar is spoken for. In the other there is {usd0(more)} to spare. {runs} runs by
            real Claude agents, every plan played forward.
          </p>
          <Results />
          <Takeaways />
        </section>
        <section id="live">
          <h2>Ask it yourself</h2>
          <p className="lead">This one runs now. Use your own words, then approve the plan and see.</p>
          <Live ids={cast} />
        </section>
      </main>
      <footer className="foot">
        <p>Everybody here is invented. Made by <a href="https://github.com/RobOHt">Robin Zhong</a>. <a href={CODE}>Code, runs and limits</a></p>
      </footer>
    </>
  );
}
