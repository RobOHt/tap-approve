import { Five } from "./Five";
import { Live } from "./Live";
import { Results } from "./Results";
import { counts, people } from "./data";
import cast from "./cast.json";

const CODE = "https://github.com/RobOHt/tap-approve";
const runs = counts.reduce((n, c) => n + c.runs, 0);

export function App() {
  return (
    <>
      <main>
        <Five />
        <section id="results">
          <h2>The bill was in the feed. The agent never opened that month.</h2>
          <p className="lead">
            I gave the same request and {people.length} invented bank accounts to real Claude agents, {runs} runs in all, and played every plan forward.
          </p>
          <Results />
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
