#!/usr/bin/env python3
"""Show how Samery Doctor reports download stages using synthetic requests."""

import argparse
import json


STAGES = ("Telegram connection", "Source lookup", "Media download", "Telegram delivery")
SCENARIOS = {
    "connection-failed": ("Telegram connection", "unreachable"),
    "lookup-timeout": ("Source lookup", "timed out"),
    "download-failed": ("Media download", "failed"),
    "delivery-unconfirmed": ("Telegram delivery", "receipt missing"),
    "delivered": ("Telegram delivery", "receipt recorded"),
}
NEXT_STEPS = {
    "connection-failed": "Check the bot's connection to Telegram before retrying.",
    "lookup-timeout": "Retry the lookup or open the source link to check that it responds.",
    "download-failed": "Check the source error. The request stopped before Telegram delivery.",
    "delivery-unconfirmed": "Check the Telegram chat or /uploads before retrying.",
    "delivered": "Open the file from the Telegram chat.",
}


def report(scenario):
    stop_stage, stop_status = SCENARIOS[scenario]
    stop_index = STAGES.index(stop_stage)
    findings = []
    for index, stage in enumerate(STAGES):
        if index < stop_index:
            status = "completed"
        elif index == stop_index:
            status = stop_status
        else:
            status = "not reached"
        findings.append({"stage": stage, "status": status})
    return {
        "scenario": scenario,
        "synthetic": True,
        "findings": findings,
        "next_step": NEXT_STEPS[scenario],
    }


def render(result):
    lines = [f"Samery Doctor · Synthetic demo · {result['scenario']}"]
    lines.extend(f"{finding['stage']}: {finding['status']}" for finding in result["findings"])
    lines.append(result["next_step"])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", action="append", choices=SCENARIOS,
                           help="run a selected case; repeat to run more than one")
    selection.add_argument("--all", action="store_true", help="run all five cases in stage order")
    selection.add_argument("--list-cases", action="store_true", help="list available case names")
    parser.add_argument("--json", action="store_true", help="print JSON; several cases are returned as an array")
    args = parser.parse_args()
    if args.list_cases:
        print(json.dumps(list(SCENARIOS)) if args.json else "\n".join(SCENARIOS))
        return
    scenarios = SCENARIOS if args.all else args.case or ["delivery-unconfirmed"]
    results = [report(scenario) for scenario in scenarios]
    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], indent=2))
    else:
        print("\n\n".join(render(result) for result in results))


if __name__ == "__main__":
    main()
