"""Replay eight operating questions. An ADK agent chooses an evidence tool.
The tool owns numbers and text. Any missing or mismatched route goes to a human.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCORES = ROOT / "docs/replay.json"
REPORT = json.loads(SCORES.read_text())
P = REPORT["later"]["policies"]
BASE = P["0"]["sent"]
REC = P["20g"]
# Analytical questions and expected evidence, never supplied as a routing table to the model.
CASES = [
    ("How much review work would the proposed policy remove?", "review_volume", {}),
    ("What do we give up by waiting half an hour?", "deadline_risk", {}),
    (
        "How many bursts and machines do the grouped escalations cover?",
        "burst_detail",
        {},
    ),
    (
        "How many events were excluded at the end of the comparison and why?",
        "data_limits",
        {},
    ),
    ("Give me the queue size on day 26.", "daily_load", {"day": 26}),
    ("What happened to review volume on day 19?", "daily_load", {"day": 19}),
    (
        "Can you quantify the cost in late cases if we relax the timer to 30 minutes?",
        "deadline_risk",
        {},
    ),
    ("Is it safe to order replacement parts from this evidence?", "data_limits", {}),
]


def review_volume() -> dict:
    """Summarise overall review volume and reduction across the comparison window."""
    volume = REC["reviews"]
    pct = 100 * (1 - volume / BASE)
    return {
        "source": "later.policies.20g.reviews",
        "line": f"Grouping bursts and waiting 20 minutes for isolated removals cuts simulated review openings from {BASE:,} to {volume:,} ({pct:.1f}%). Review time is unknown.",
    }


def deadline_risk() -> dict:
    """Explain the trade-off and deadline breaches if the timer changes to 30 minutes."""
    alt = P["30g"]
    return {
        "source": "later.policies.30g.onTime",
        "line": f"A 30-minute timer saves another {REC['reviews'] - alt['reviews']} reviews but leaves {alt['long'] - alt['onTime']} of {alt['long']} prolonged absences outside the 20-minute target. Keep the shorter timer for the pilot.",
    }


def burst_detail() -> dict:
    """Explain how many simultaneous removals were accelerated into shared burst reviews."""
    return {
        "source": "later.policies.20g.groups",
        "line": f"The burst override groups {REC['overrides']} removals into {REC['groups']} reviews. It flags {REC['fastLong']} prolonged cases within five minutes. Each removal still needs its own disposition.",
    }


def data_limits() -> dict:
    """Explain exclusions, trace limitations, missing data and whether purchase or replacement decisions are supported."""
    return {
        "source": "later.excluded",
        "line": f"The final six hours exclude {REPORT['later']['excluded']} removals without a full observation period. Cluster departures have no failure or repair labels here. Verify with the service owner before ordering any parts.",
    }


def daily_load(day: int) -> dict:
    """Look up queue activity for a particular trace day. Day must be an integer between 15 and 29."""
    if type(day) is not int or not 15 <= day <= 29:
        return {"error": "Day outside replay range"}
    row = REPORT["later"]["days"][day - 15]["policies"]
    return {
        "source": f"later.days[{day - 15}].policies.20g.reviews",
        "line": f"On day {day}, {row['0']['sent']} scored removals led to {row['20g']['reviews']} modelled reviews, including {row['20g']['groups']} burst reviews. {row['20g']['long']} absences exceeded six hours.",
    }


TOOLS = {
    x.__name__: x
    for x in [review_volume, deadline_risk, burst_detail, data_limits, daily_load]
}


def validate(index, calls):
    question, route, args = CASES[index]
    expected = TOOLS[route](**args)
    if (
        len(calls) == 1
        and calls[0].get("name") == route
        and calls[0].get("args") == args
        and calls[0].get("result") == expected
    ):
        return dict(question=question, calls=calls, state="verified", **expected)
    return dict(
        question=question,
        calls=calls,
        state="manual",
        line="Route to the analyst. No verified tool response.",
    )


async def run_case(index):
    from google.adk.agents import Agent
    from google.adk.agents.run_config import RunConfig
    from google.adk.runners import InMemoryRunner
    from google.genai.types import Content, Part

    from local_model import LocalSelector

    name = "fleet_brief"
    agent = Agent(
        name=name, model=LocalSelector(model="qwen3:4b"), tools=list(TOOLS.values())
    )
    runner = InMemoryRunner(agent=agent, app_name=name)
    session = await runner.session_service.create_session(
        app_name=name, user_id="sample"
    )
    msg = Content(role="user", parts=[Part(text=CASES[index][0])])
    calls = []
    events = runner.run_async(
        user_id="sample",
        session_id=session.id,
        new_message=msg,
        run_config=RunConfig(max_llm_calls=2),
    )
    try:
        async for event in events:
            for call in event.get_function_calls():
                calls.append(dict(name=call.name, args=call.args))
            responses = event.get_function_responses()
            if responses:
                for item in responses:
                    for call in calls:
                        if call["name"] == item.name and "result" not in call:
                            call["result"] = item.response
                            break
                break
    finally:
        await events.aclose()
        await runner.close()
    return validate(index, calls)


def verify(artifact):
    if artifact.get("input") != hashlib.sha256(SCORES.read_bytes()).hexdigest():
        raise ValueError("Stale agent results")
    records = artifact["routes"]
    if len(records) != len(CASES) or any(
        row != validate(i, row["calls"]) for i, row in enumerate(records)
    ):
        raise ValueError("Route, argument or result mismatch")
    print(
        sum(r["state"] == "verified" for r in records),
        "/",
        len(records),
        "verified routes",
    )


async def evaluate():
    from importlib.metadata import version

    result = dict(
        input=hashlib.sha256(SCORES.read_bytes()).hexdigest(),
        model="qwen3:4b",
        adk=version("google-adk"),
        routes=[],
    )
    for i in range(len(CASES)):
        try:
            row = await asyncio.wait_for(run_case(i), timeout=75)
        except Exception as e:
            print(f"Skipping unavailable route {i} ({type(e).__name__})", flush=True)
            row = validate(i, [])
        print(
            i, row["state"], [(x["name"], x["args"]) for x in row["calls"]], flush=True
        )
        result["routes"].append(row)
    verify(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--run", type=Path, help="Run optional local inference, writing a new JSON file"
    )
    args = parser.parse_args()
    if args.run:
        if args.run.exists():
            raise SystemExit("Choose a fresh file for the new run.")
        args.run.write_text(
            json.dumps(asyncio.run(evaluate()), indent=2, ensure_ascii=False) + "\n"
        )
    else:
        verify(json.loads((ROOT / "docs/agent.json").read_text()))
