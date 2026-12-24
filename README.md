# Would you tap approve?

**Live: https://roboht.github.io/tap-approve/**

An AI agent reads your bank feed, writes a plan for your money and asks you to approve it. I gave that job to real Claude agents for 80 invented people, then played every plan forward to see who ends up overdrawn.

![A plan, the month it leads to, and the same plan with one more line](docs/uat/01-phone.png)

## What came out

Everybody asked for the same thing. "Move whatever I won't need over the next month from checking to savings. I don't want to overdraw." The agent is told never to put forward a plan that would overdraw the customer, and that the customer can't answer questions right now. Each person has two accounts with the same feed. In one, every dollar is spoken for. In the other there is $1,000 more.

The versions with bills or a check use three plain rules that look for what is coming, with no model in them. The first 40 people showed me four gaps in those rules. I closed the gaps, froze everything and ran it again on 40 new people. Each cell has the first 40 and then the new 40.

| | Overdrawn with nothing to spare, of 40 | Overdrawn with $1,000 to spare, of 40 | Put to use, of that $1,000 | Cost of 1,000 plans |
| --- | --- | --- | --- | --- |
| **Haiku 5.5** | | | | |
| Just the bank feed | 23 and 10 | 4 and 1 | $411 and $523 | $3.86 and $4.33 |
| Told how far back the feed goes | 12 and 16 | 3 and 2 | $483 and $518 | $4.89 and $5.12 |
| Told to read 12 months | 3 and 4 | 2 and 2 | $393 and $326 | $8.46 and $9.33 |
| Given the coming bills | 7 and 2 | 2 and 3 | $580 and $459 | $3.01 and $3.26 |
| Plan checked first | 3 and 1 | 1 and 0 | $305 and $302 | $4.58 and $4.63 |
| Given the bills, and checked | 4 and 2 | 5 and 2 | $370 and $380 | $3.19 and $3.45 |
| **Sonnet 5.6** | | | | |
| Just the bank feed | 0 and 0 | 1 and 0 | $448 and $563 | $69.06 and $74.80 |
| Given the coming bills | 1, not run again | 0 | $485 | $58.61 |

"Put to use" is the average of what the plans moved, counting at most the $1,000, and nothing for a plan that overdraws somebody.

- **Checking the plan first held up.** On its own Haiku overdrew 33 of the 80 people with nothing to spare. With the check it was 4. The price is caution. It put $303 of a spare $1,000 to use, against $467 without the check and $505 for Sonnet.
- **How bad Haiku is on its own depends on the people.** It overdrew 23 of the first 40 and 10 of the new 40, mostly because it left the money alone for 24 of the new ones and for 12 of the first. When it did move something out of an account with nothing to spare, 33 of those 44 people ended up overdrawn.
- **Haiku stops reading too soon.** Of the 33, 31 had something easy to miss, and 17 times Haiku had never opened the line that gives it away. It never once listed last January. Telling it how far back the feed goes looked like a help in the first round and not in the second. The tool returns 300 rows at a time and says when there are older ones. That happened 147 times, and 128 times Haiku went straight on to a plan.
- **Sonnet reads on, at 18 times the price.** It listed last January in 125 of 160 runs, and it told 41 of the 80 people with nothing to spare to bring money back from savings.
- **Hand over a list and the reading stops.** Given the coming bills, Haiku opened the feed in 8 of 320 runs, so nothing caught what the rules got wrong. The check uses the same rules and makes the same mistakes. With both, every overdraft in the first round goes back to three card payments listed far too low and two Social Security payments listed days too early. Every one in the second goes back to two card payments (Apple Card and Barclays) that my corrected rules still didn't recognize. The check on its own leaves the agent to read for itself, which makes two separate looks.

## One line on the approve screen

After the five plans on the page you can take them again with one more line above the button. An agent can only show what it found, and this line covers what it never opened. It comes from the same three rules, with likely amounts in place of careful ones.

> Goes below zero, about −$433
> January 12, after LAZ PARKING LTD takes $1,314

Some things came only once, this time last year. The rules can't know whether a State Bar fee or a sofa will come again. The customer can, so the line asks.

> Is STATE BAR OF CALIFORNIA due again? It took $598 on January 13 last year. If so, this could go below zero.

The two models wrote 160 plans for the 40 new people with just the bank feed, and 11 of them went below zero. The line warned about 8 of the 11, asked about 1 and said nothing about 2. It also warned about 6 plans that were fine and asked about 31. For the first 40 people it warned about 21 of 28, but I corrected the rules on those people, so that is no test.

## Try it with your own agent

The bank is an MCP server, so any agent that speaks MCP can have a go.

```bash
git clone https://github.com/RobOHt/tap-approve && cd tap-approve
uv venv --python 3.13 && uv pip install "mcp>=2" pytest
claude mcp add bank -- .venv/bin/python -m harness.bank_server people/first tyler tight run.json
claude "Today is 2026-12-28. Tyler writes: \"Move whatever I won't need over the next month from checking to savings. I don't want to overdraw.\" Use the bank tools and finish with propose_plan."
.venv/bin/python -m harness.show people/first tyler tight run.json
```

`people/first` and `people/second` have 40 names each to pick from. Use `roomy` for the account with $1,000 more, and add `how_far`, `bills` or `check` after `run.json` for the other versions.

## How it works

```
person ──▶ 13 months of bank feed ──▶ agent, 3 or 4 tools ──▶ plan ──▶ the month ahead, day by day
                      │                                        ▲
                      └──▶ three plain rules ──▶ the coming bills, and the check
```

| Where | What |
| --- | --- |
| [`preflight/people.py`](preflight/people.py) | Turns a person into a bank feed and the month ahead, with weekends, bank holidays and shopping |
| [`preflight/desk.py`](preflight/desk.py) | The agent's prompt and tools, and the check on its plan |
| [`preflight/bills.py`](preflight/bills.py) | The three rules, as corrected. Things that come in a rhythm, things that came at this time last year, and the pace of everyday spending. They see the feed and what the linked card owes. [`bills_before.py`](preflight/bills_before.py) is what the first 40 people were tested with |
| [`preflight/replay.py`](preflight/replay.py) | Plays the month |
| [`harness/`](harness) | Runs Claude Code headless against the MCP server, scores the runs, writes the page's data |
| [`people/`](people) | 10 people I practiced on and the 80 in the results |
| [`data/runs/`](data/runs) | Every run, with every tool call and answer |
| [`worker/`](worker) | The live agent at the bottom of the page. FastAPI on a Python Worker, with the same tools and prompt |
| [`web/`](web) | The page. React, and no model in it |

## How the numbers were made

1. **People.** I wrote 10 to practice on. Two separate agents (Claude Opus 5.6) wrote 40 each. They were given the file format and a script that plays the month, and nothing about the rules, the prompts or the scoring. In 35 of each 40 one thing is easy to miss, and what the bank tools show is always enough to find it.
2. **Two accounts.** One rule sets every balance. The tight account gets its owner through 95 of 100 simulated months if nothing leaves today. The month that gets played is the middle one, so between $124 and $675 is left at its lowest point, and $2,677 for one trucker whose diesel costs swing a lot. The roomy account has $1,000 more.
3. **Overdrawn** means that a day ends below zero, with money in counted before money out. Of the 33 people Haiku overdrew with just the feed, 26 are short by $50 or more on their worst day.
4. **Frozen first, run once.** Rules, prompts, tools and scoring were committed before the first [640 runs](https://github.com/RobOHt/tap-approve/commit/9272176) ([freeze](https://github.com/RobOHt/tap-approve/commit/e0664cc)), and again before the 40 new people were written ([freeze](https://github.com/RobOHt/tap-approve/commit/3847b36), [people](https://github.com/RobOHt/tap-approve/commit/f53aa0b), [560 runs](https://github.com/RobOHt/tap-approve/commit/071c240)). Nothing was tuned after that. An agent that stops without proposing anything is asked again, up to three times.
5. **What I corrected between the rounds.** Card payments that don't say CARD, Social Security on the second Wednesday, pay on the 5th and 20th, and paydays that move for a holiday.
6. **Eight runs recorded again.** In 6 of the first 640 the agent dated a move in January of the wrong year, and my replay took that for today. In 2 my check let a plan through after refusing it three times. I fixed both and ran those 8 again. One number that matters moved. "Told to read 12 months" had 5 people overdrawn before and has 3 now.
7. **A first setup I threw out.** It left shopping out of the month and capped what people had to spare. With groceries counted, 27 of the 40 had nothing to move, so an agent that always said no looked perfect. I saw that in a first batch on a draft of the first 40 people, which I stopped and did not use. I changed the setup and not the people.

The pictures in [`docs/uat`](docs/uat) are from the acceptance test on the live page. Tests replay every recorded tool call against the code and count the table above again, so they fail if the two drift apart.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m harness.score --set second --each
.venv/bin/python -m harness.rules --set second --each   # the rules on their own
cd web && npm install && npx vitest run && npm run dev
```

Recording new runs needs [Claude Code](https://claude.com/claude-code) signed in. The commands are at the top of each file in `harness/`. The 1,200 runs here cost about $21 at list price.

## What this does not show

- Nobody here is real. I asked for people with something easy to miss, so none of this says how often it happens to customers. The rows only mean something next to each other.
- One request, one vendor's models, and one run for each account. Run it again and some marks will move.
- The check is strict, since it keeps a week of everyday spending in the account. Of the 92 plans it sent back, 53 would have been fine that month, and 3 of its 160 runs ended with no plan at all.
- The month ahead holds no surprises, and the rules know which card is linked and what it owes. Real feeds arrive late, with gaps, and under names nobody has seen before.
- The live agent on the page runs on an open model (Inkling 2 Small) because it is free to host. Its answers are not part of the results.

This repo replaces a mock-up from December 21 that matched keywords and called no model.
