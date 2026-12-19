# Fleet Escalation Replay

[Compare the rules](https://guhanp09.github.io/fleet-escalation-replay/) · [One-page executive brief](docs/decision.pdf) · [Pilot plan](OPERATIONS.md) · [Recorded agent calls](docs/agent.json) · [Source data](https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md)

**Which machine removals warrant an immediate review?** A 20-minute timer with an early warning for bursts would open 1,601 reviews across 5,077 scored removals. A 30-minute timer saves only 106 additional reviews while delaying 584 prolonged absences past the proposed deadline. The decision is to test the 20-minute policy in shadow mode and measure analyst time before changing any live alerts.

This independent, AI-assisted work sample uses a public historical trace. All review policies and business decisions are simulations. Google has no involvement in this project.

## Results on days 15–29

| Policy | Review openings | Removals flagged | Absences over 6 h flagged by minute 20 | Flagged within 5 min among prolonged cases |
| --- | ---: | ---: | ---: | ---: |
| Immediate | 5,077 | 5,077 | 595 | 595 |
| Wait 20 minutes | 1,894 | 1,894 | 595 | 0 |
| Wait 20 minutes with burst override | **1,601** | 2,330 | 595 | 11 |
| Wait 30 minutes with burst override | 1,495 | 2,224 | 11 | 11 |

Of 2,330 flagged records, 749 enter 20 burst reviews. The other 1,581 receive individual reviews. The 68.5% reduction is relative to one review per removal. A group can take longer to investigate. Nothing in these records measures staff hours, equipment damage or service impact.

## Reproduce the result

The deterministic replay uses Python 3.12 and its standard library. Run these commands from the repository root.

~~~bash
python3.12 replay.py --fetch --verify
python3.12 briefing.py
python3.12 -m unittest discover -s tests -v
python3.12 -m http.server 8030 --bind 127.0.0.1 --directory docs
~~~

Open http://127.0.0.1:8030/. The fetch step calls the public Google Cloud Storage JSON API for metadata and a 347,211-byte gzip object. It pins the generation and validates a SHA-256 checksum before parsing. Re-run without --fetch to use that local copy. The browser uses only the committed aggregates. The raw trace stays outside Git.

The optional printable brief reads the same scorecard. To regenerate it, install ReportLab 4.4.9 and run `python3.12 executive.py`.

## Decisions and assumptions

- **Scope.** 37,780 events, 12,583 distinct machine IDs and 8,957 removals across 29 days. Pair each REMOVE with the next ADD for the same ID. Preserve UPDATE events without treating them as new machines. Reject broken order or membership transitions. Ninety-seven removals have no observed return by trace end.
- **Time.** Day one begins at trace second 600. Score the first 14 days and the remaining 15 days separately. Exclude removals in the last six hours of each window (65 and 57 respectively) so each record has six hours of follow-up. Both windows informed exploration. Their contrast measures sensitivity across time.
- **Queue.** Start with one immediate review per removal. A waiting policy cancels a review if the machine returns at or before expiry. A burst begins with ten still-absent machines sharing a platform in the trailing five minutes. The trigger uses only events observed so far. Flag those machines immediately. Attach new qualifying members until the group has been idle for five minutes or open for fifteen. Count a group once on the first scored member’s removal day. Keep per-machine membership.
- **Timing.** A prolonged absence exceeds six hours. A timer of at most 20 minutes flags prolonged cases on time by construction. This checks the rule and its implementation. It provides no evidence of predictive accuracy or human acknowledgement.
- **Risk.** A shared platform can span unrelated sites. A removal may reflect planned work. The next decision needs site tags, maintenance data, operator judgement and measured effort. [Pilot safeguards and reporting template](OPERATIONS.md)

## Agent and validation

A Google Agent Development Kit agent uses local Qwen3 4B to choose between read-only Python tools for queue volume, timing, bursts, scope and daily detail. The model has no authority over timer rules, arithmetic or operational actions. The day argument comes from the prompt. An initial unconstrained run invented a day for an aggregate request. The adapter now withholds daily lookup unless a day is explicit.

The recorded run selected the expected tool and returned the checked result on **8 of 8 authored questions**. This is a small regression suite. A failed call, unknown route or result mismatch sends the question to manual review. The demonstration replays recorded calls. A new open-ended request would require a separate validation design and human acceptance.

To rerun local inference, start Ollama with the qwen3:4b model and run the following in an isolated Python 3.12 environment. A fresh model run can differ. The saved output goes to a new file.

~~~bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-agent.txt
ollama pull qwen3:4b
.venv/bin/python briefing.py --run /tmp/fleet-fresh-run.json
~~~

[Policy engine](replay.py) · [Agent evaluation](briefing.py) · [Local model adapter](local_model.py) · [Tests](tests) · [Program status](OPERATIONS.md)

Data and trace documentation by John Wilkes and Charles Reiss, [Google ClusterData2011 v2.1](https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md), used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Calculations, aggregation and visualisation are adaptations. The MIT licence applies to the project code.
