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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=SCENARIOS, default="delivery-unconfirmed")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args()
    result = report(args.case)
    if args.json:
        print(json.dumps(result, indent=2))
        return
    print(f"Samery Doctor · Synthetic demo · {result['scenario']}")
    for finding in result["findings"]:
        print(f"{finding['stage']}: {finding['status']}")
    print(result["next_step"])


if __name__ == "__main__":
    main()
