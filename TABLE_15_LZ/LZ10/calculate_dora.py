"""Calculate the four course DORA metrics from a deployment register."""
import argparse
import csv
import json
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ASTANA = ZoneInfo("Asia/Almaty")


def timestamp(raw):
    if not raw:
        return None
    parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return parsed.replace(tzinfo=ASTANA) if parsed.tzinfo is None else parsed.astimezone(ASTANA)


def hours(first, second):
    return (second - first).total_seconds() / 3600 if first and second and second >= first else None


def calculate(rows, start, end, environment):
    deployments = []
    for row in rows:
        if row["environment"] != environment:
            continue
        began = timestamp(row["deploy_start"]) or timestamp(row["deploy_success_at"])
        if began and start <= began.date() <= end:
            deployments.append(row)
    successes = [row for row in deployments if timestamp(row["deploy_success_at"]) and row["result"] in {"success", "failure"}]
    failures = [row for row in successes if row["result"] == "failure"]
    leads = [n for row in successes if (n := hours(timestamp(row["merged_or_commit_at"]), timestamp(row["deploy_success_at"]))) is not None]
    recoveries = [n for row in failures if (n := hours(timestamp(row["incident_open"]), timestamp(row["recovery_at"]))) is not None]
    days = (end - start) / timedelta(days=1) + 1
    return {
        "environment": environment, "start": str(start), "end": str(end),
        "deployments_to_environment": len(successes), "attempts": len(deployments),
        "deployment_frequency_per_week": len(successes) * 7 / days,
        "lead_time_median_hours": statistics.median(leads) if leads else None,
        "change_failure_rate": len(failures) / len(successes) if successes else None,
        "recovery_median_hours": statistics.median(recoveries) if recoveries else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--environment", default="production")
    args = parser.parse_args()
    if args.end < args.start:
        parser.error("end must not precede start")
    with args.log.open(encoding="utf-8-sig", newline="") as source:
        result = calculate(csv.DictReader(source), args.start, args.end, args.environment)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
