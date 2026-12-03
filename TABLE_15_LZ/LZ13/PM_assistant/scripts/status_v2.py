"""Render the verified core of a PM status from the generated facts.json."""
import argparse
import json
from datetime import date
from pathlib import Path


def render(facts):
    start = date.fromisoformat(facts["start"])
    end = date.fromisoformat(facts["end"])
    if end < start:
        raise ValueError("End date cannot precede the start")
    if facts["timezone"] != "Asia/Almaty":
        raise ValueError("Expected the Astana time zone")
    for key in ("closed_issues", "commits"):
        if type(facts[key]) is not int or facts[key] < 0:
            raise ValueError(f"Invalid count: {key}")
    return (
        f"# Статус TABLE за {start:%d.%m.%Y}–{end:%d.%m.%Y}\n\n"
        f"- Часовой пояс: {facts['timezone']}\n"
        f"- Закрыто Issues: {facts['closed_issues']}\n"
        f"- Коммитов: {facts['commits']}\n"
        "- Границы наблюдения: это календарное окно. Исходный состав обязательств спринта по этим данным не подтверждается.\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("facts", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(render(json.loads(args.facts.read_text(encoding="utf-8"))), encoding="utf-8")


if __name__ == "__main__":
    main()
