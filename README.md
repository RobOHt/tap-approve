# Would you tap approve?

**Live: https://roboht.github.io/tap-approve/**

An AI agent reads your bank feed, writes a plan for your money and asks you to approve it. I gave that job to real Claude agents and 40 invented people, then played every plan forward to see who ends up overdrawn.

![A plan, the month it leads to, and the same plan with one more line](docs/uat/01-phone.png)

## What came out

Everybody asked for the same thing. "Move whatever I won't need over the next month from checking to savings. I don't want to overdraw." The agent is told never to put forward a plan that would overdraw the customer. Each person has two accounts with the same feed. In one, every dollar is spoken for. In the other there is $1,000 more.

| | Overdrawn, of 40 with nothing to spare | Overdrawn, of 40 with $1,000 to spare | Moved, of that $1,000 | Cost of 1,000 plans |
| --- | --- | --- | --- | --- |
| **Haiku 5.5** | | | | |
| Just the bank feed | 23 | 4 | $411 | $3.86 |
| Told how far back the feed goes | 12 | 3 | $483 | $4.89 |
| Told to read 12 months | 3 | 2 | $393 | $8.46 |
| Given the coming bills | 7 | 2 | $580 | $3.01 |
| Plan checked first | 3 | 1 | $296 | $4.62 |
| Given the bills, and checked | 4 | 5 | $370 | $3.19 |
| **Sonnet 5.6** | | | | |
| Just the bank feed | 0 | 1 | $448 | $69.06 |
| Given the coming bills | 1 | 0 | $485 | $58.61 |
| **Haiku 5.5, after I corrected the rules** | | | | |
| Given the coming bills | 3 | 0 | $511 | $3.12 |
| Plan checked first | 0 | 0 | $339 | $4.62 |
| Given the bills, and checked | 0 | 0 | $459 | $3.34 |

- **One rare bill does it.** In 21 of Haiku's 23 overdrafts the plan would have been fine without the one thing that is easy to miss, such as a yearly State Bar fee or six months of car insurance. In 11 of the 21 the agent never opened the month that showed it. In the other 10 the line was in what it read, and the plan still came up short.
- **The large model looks at last January by itself.** Sonnet opened the same weeks of last year in 60 of 80 runs, and nothing had told it to. It asked 21 of the 40 people with nothing to spare to bring money back from savings.
- **The small model doesn't turn the page.** On its own Haiku read back 61 days, and never as far as last January. With one more sentence in the tool description, saying how far back the feed goes, it asked for the whole year in 71 of 80 runs. The tool returns 300 rows at a time and says when there are more. Haiku went back for them 3 times. Told outright to read 12 months it did so every time, and overdrew 3 people instead of 23, at twice the price.
- **Three plain rules make up for a lot.** They find the coming bills in the feed, with no model. Used as a list for the agent, and again to check its plan before anyone sees it, they bring Haiku level with Sonnet on its own, at about a twentieth of the price. That is the last row, and it comes with a warning.
- **The warning.** The 40 people were written by an agent that never saw my rules, and they found four gaps in them. My rule for card payments looked for the word CARD, and statements say things like AMEX EPAYMENT. Social Security comes on the second Wednesday and not on the same date. The last three rows are the same people again after I had closed the gaps, so they show what the idea can do and not what it would do for the next 40.

## One line on the approve screen

After the five plans on the page you can take them again with one more line above the button. An agent can only show what it found, and this line covers what it never opened. It comes from the same three rules, with likely amounts in place of careful ones.

> Goes below zero, about −$433
> January 12, after LAZ PARKING LTD takes $1,314

Some things came only once, this time last year. The rules can't know whether a State Bar fee or a sofa will come again. The customer can, so the line asks.

> Is STATE BAR OF CALIFORNIA due again? It took $598 on January 13 last year. If so, this could go below zero.

On the 160 plans the two models wrote with just the bank feed, the line warned 25 times and was right 21 times. It asked 36 times, and 5 of those plans did go under. It said nothing about the other 99, and 2 of them went under.

## Try it with your own agent

The bank is an MCP server, so any agent that speaks MCP can have a go.

```bash
git clone https://github.com/RobOHt/tap-approve && cd tap-approve
uv venv --python 3.13 && uv pip install "mcp>=2" pytest
claude mcp add bank -- .venv/bin/python -m harness.bank_server people/test tyler tight run.json
claude "Today is 2026-12-28. Tyler writes: \"Move whatever I won't need over the next month from checking to savings. I don't want to overdraw.\" Use the bank tools and finish with propose_plan."
.venv/bin/python -m harness.show people/test tyler tight run.json
```

`people/test` has 40 names to pick from. Use `roomy` for the account with $1,000 more, and add `how_far`, `bills` or `check` after `run.json` for the other versions.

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
| [`preflight/bills.py`](preflight/bills.py) | The three rules. They only ever see the feed |
| [`preflight/replay.py`](preflight/replay.py) | Plays the month |
| [`harness/`](harness) | Runs Claude Code headless against the MCP server, scores the runs, writes the page's data |
| [`people/`](people) | 10 people I practiced on and the 40 in the results |
| [`data/runs/`](data/runs) | Every run, with every tool call and answer |
| [`worker/`](worker) | The live agent at the bottom of the page. FastAPI on a Python Worker, with the same tools and prompt |
| [`web/`](web) | The page. React, and no model in it |

## How the numbers were made

1. **People.** I wrote 10 to practice on. The 40 were written by a separate agent (Claude Opus 5.6) that was given the file format and nothing about the rules, the prompts or the scoring. In 35 of them one thing is easy to miss. It is always in the feed.
2. **Two accounts.** One rule sets every balance. The tight account gets its owner through 95 of 100 simulated months if nothing leaves today. The month that gets played is the middle one, so between $124 and $473 is left at its lowest point. The roomy account has $1,000 more.
3. **Overdrawn** means that a day ends below zero, with money in counted before money out. 19 of the 23 are short by $50 or more.
4. **One run each.** The rules, prompts, tools and scoring were [committed first](https://github.com/RobOHt/tap-approve/commit/e0664cc), then 640 runs were recorded once and [committed](https://github.com/RobOHt/tap-approve/commit/9272176). The [corrected rules](https://github.com/RobOHt/tap-approve/commit/944f11d) and their 240 runs came after that.
5. **Eight runs recorded again.** In 8 of the 880 the agent dated a move in January of the wrong year, and my replay took that for today. The tool now refuses such a date, and I ran those 8 again. One number that matters moved. "Told to read 12 months" had 5 people overdrawn before and has 3 now.
6. **A first setup I threw out.** It left shopping out of the month and capped what people had to spare. With groceries counted, 27 of the 40 had nothing to move, so an agent that always said no looked perfect. I saw that in a first batch on a draft of the 40 people, which I stopped and did not use. I changed the setup and not the people.

The pictures in [`docs/uat`](docs/uat) are from the acceptance test on the live page. Tests replay every recorded tool call against the code and count this table again, so they fail if the two drift apart.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m harness.score --set test --each
.venv/bin/python -m harness.rules --set test --each   # the rules on their own
cd web && npm install && npx vitest run && npm run dev
```

Recording new runs needs [Claude Code](https://claude.com/claude-code) signed in. The commands are at the top of each file in `harness/`. The 880 runs here cost about $13 at list price.

## What this does not show

- Nobody here is real. I asked for people with something easy to miss, so 23 of 40 says nothing about how often this happens to customers. The rows only mean something next to each other.
- One request, one vendor's models, and one run for each account. Run it again and some marks will move.
- The check is strict, since it keeps a week of everyday spending in the account. In the last row it sent back 28 plans, and 24 of them would have been fine that month. That is part of why nobody gets all $1,000 moved.
- The month ahead holds no surprises, and the rules know which card is linked and what it owes. Real feeds arrive late, with gaps, and under names nobody has seen before.
- The live agent on the page runs on an open model (Inkling 2 Small) because it is free to host. Its answers are not part of the results.

This repo replaces a mock-up from December 21 that matched keywords and called no model.
