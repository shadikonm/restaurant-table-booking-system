"""Generate the TABLE PM report from GitHub, with optional local Ollama."""
import argparse
import json
import os
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REPO = "shadikonm/restaurant-table-booking-system"
ASTANA = timezone(timedelta(hours=5), "Asia/Almaty")


def api_list(path, **query):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "TABLE-PM"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    items = []
    for page in range(1, 101):
        params = urlencode(dict(query, per_page=100, page=page))
        url = f"https://api.github.com/repos/{REPO}/{path}?{params}"
        with urlopen(Request(url, headers=headers), timeout=30) as response:
            batch = json.load(response)
        items.extend(batch)
        if len(batch) < 100:
            return items
    raise RuntimeError(f"Incomplete GitHub export for {path}")


def local_date(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(ASTANA).date()


def utc_midnight(day):
    return datetime.combine(day, time.min, ASTANA).astimezone(timezone.utc).isoformat()


def snapshot(start, end):
    issues = [
        {key: item[key] for key in ("number", "closed_at", "html_url")}
        for item in api_list("issues", state="closed")
        if "pull_request" not in item
        and item["closed_at"]
        and start <= local_date(item["closed_at"]) <= end
    ]
    commits = [
        {
            "sha": item["sha"],
            "committed_at": item["commit"]["committer"]["date"],
            "subject": item["commit"]["message"].splitlines()[0],
            "html_url": item["html_url"],
        }
        for item in api_list(
            "commits", sha="main", since=utc_midnight(start),
            until=utc_midnight(end + timedelta(days=1)),
        )
        if start <= local_date(item["commit"]["committer"]["date"]) <= end
    ]
    return {
        "repository": REPO,
        "timezone": "Asia/Almaty",
        "collected_at": datetime.now(ASTANA).isoformat(timespec="seconds"),
        "start": str(start),
        "end": str(end),
        "issues": sorted(issues, key=lambda item: item["number"]),
        "commits": sorted(commits, key=lambda item: (item["committed_at"], item["sha"])),
    }


def summarize(source):
    return {
        "start": source["start"],
        "end": source["end"],
        "timezone": source["timezone"],
        "closed_issues": len(source["issues"]),
        "commits": len(source["commits"]),
    }


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def facts_report(facts, source):
    lines = [
        f"# TABLE — статус за {facts['start']} — {facts['end']}",
        "",
        f"Закрыто GitHub Issues: {facts['closed_issues']}.",
        f"Коммитов в истории main по дате коммитера: {facts['commits']}.",
        "",
        "## Закрытые задачи",
        "",
    ]
    lines.extend(f"- [#{item['number']}]({item['html_url']}) — {local_date(item['closed_at'])}"
                 for item in source["issues"])
    lines.extend(["", "## История main", ""])
    lines.extend(f"- [{item['sha'][:7]}]({item['html_url']}) — {item['subject']}"
                 for item in source["commits"])
    lines.extend([
        "", "Даты указаны по Астане. Период определяется датами событий.",
        "Выгрузка отражает текущее поле closed_at и не восстанавливает историю повторных закрытий.",
        "Цели спринта и исторический состав доски в сводке отсутствуют.", "",
    ])
    return "\n".join(lines)


def generate(model, facts):
    template = (ROOT / "PROMPT.md").read_text(encoding="utf-8")
    prompt = template.replace("{{FACTS_JSON}}", json.dumps(facts, ensure_ascii=False))
    body = json.dumps({
        "model": model, "prompt": prompt, "stream": False,
        "options": {"temperature": 0, "num_predict": 320, "num_ctx": 2048},
    }).encode()
    request = Request("http://127.0.0.1:11434/api/generate", data=body,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=300) as response:
        result = json.load(response)
    if not result.get("response", "").strip():
        raise RuntimeError("Ollama returned an empty PM report")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--period", nargs=2, type=date.fromisoformat, metavar=("START", "END"))
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ollama", help="Local Ollama model tag")
    args = parser.parse_args()
    if args.snapshot and args.period:
        parser.error("Choose either --snapshot or --period")
    if args.snapshot:
        source = json.loads(args.snapshot.read_text(encoding="utf-8"))
    else:
        today = datetime.now(ASTANA).date()
        monday = today - timedelta(days=today.weekday())
        start, end = args.period or (monday - timedelta(days=7), monday - timedelta(days=1))
        if start > end:
            parser.error("START must precede or equal END")
        source = snapshot(start, end)
    facts = summarize(source)
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(args.out / "snapshot.json", source)
    write_json(args.out / "facts.json", facts)
    (args.out / "report.md").write_text(facts_report(facts, source), encoding="utf-8")
    if args.ollama:
        result = generate(args.ollama, facts)
        write_json(args.out / "model_response.json", result)
        (args.out / "model_report.md").write_text(result["response"].strip() + "\n", encoding="utf-8")
    print(json.dumps(facts, ensure_ascii=False))


if __name__ == "__main__":
    main()
