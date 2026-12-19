# Fleet review pilot

**Decision requested** — Approve a two-week shadow comparison. Leave the live alert queue untouched. The primary outcome is analyst minutes per 100 removals. Review volume is only a proxy, so lower volume alone cannot justify rollout.

## What the replay tells us

One review per removal generates 5,077 review openings on days 15–29. A 20-minute wait for isolated cases with grouped bursts produces 1,601. Moving the timer to 30 minutes saves another 106 openings, at the cost of delaying the first flag on 584 of 595 prolonged absences beyond the 20-minute limit. The timing limit and six-hour definition are proposed thresholds.

A plain 20-minute timer meets the deadline too. It opens 1,894 reviews and flags zero prolonged absences within five minutes. Burst detection raises the number of individual records flagged from 1,894 to 2,330. Grouping 749 records into 20 reviews accounts for the lower queue count. Eleven prolonged cases receive earlier attention within five minutes. Every machine still needs a disposition.

Day 26 is a useful stress test. It contains 603 scored removals. The grouped policy would open 124 reviews, including nine shared reviews covering 331 removals. If one analyst must work through every record, this could cost more than the 193 separate reviews under the plain timer. Time this shift separately before any decision to switch.

## Proposed responsibilities and checkpoints

| Checkpoint | Owner | Evidence needed | Escalate when |
| --- | --- | --- | --- |
| Before day 1 | Service owner | Approved source, maintenance and site tags, owner roster, immediate fallback | Missing tags or unlabeled critical activity require the current route |
| Daily by shift end | Operations analyst | Reconcile source row counts, timestamps and per-machine outcomes to both queues | Pause comparison on missing rows or stale data |
| Within 20 minutes of removal | Site lead | Confirm unresolved exposure, shared scope and assigned responder | Break up mixed-site groups or missing owners immediately |
| Days 7 and 14 | Program lead | Matched shifts, review minutes per 100 removals, longest delay, overlap and manual overrides | Stop after one prolonged miss or one unattended handoff |
| Before expansion | Operations sponsor | At least 20% less review time, complete reconciliation, zero misses and approval from both sites | Extend only if evidence is insufficient and all safety checks pass |

These roles and dates describe a proposed operating plan. The trace has no staff, service severity, maintenance windows or site labels. In the pilot, preserve the immediate route for any known critical incident. A machine removal alone cannot justify ordering a spare.

## Weekly update template

**Decision and date** — Continue shadowing, stop, or expand to the next site. Specify the decision owner and next checkpoint.

**Customer and capacity risk** — Name affected services, current coverage, oldest unresolved event, capacity at risk if known, and what is still unverified.

**Evidence since last review** — Enter source rows, acknowledged records, groups broken up, unmatched records, reviews opened, active minutes per 100 removals and late escalations. Report matched comparison shifts and exceptions.

**Dependency and next action** — Name the blocking requirement, accountable function, requested action, due time and fallback.

**Recovery** — Disable the experimental queue, reconcile the open list with the immediate path and obtain a fresh site-lead sign-off before restarting. The agent has no paging, purchasing or incident-closing tools.
