"""ЛЗ 12. Замер качества классификации намерений гостя.

Подходы:
  rules     — базовое решение без ИИ (assistant_service.classify_intent)
  zeroshot  — LLM через Ollama, промпт без примеров
  fewshot   — LLM через Ollama, промпт с 8 примерами
Пример:
  python evals/run_eval.py --approach rules
  OLLAMA_MODEL=qwen2.5:3b python evals/run_eval.py --approach fewshot
Сырые ответы сохраняются в evals/runs/, итоговые метрики — в evals/results.md (дописываются).
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from assistant_service import classify_intent  # noqa: E402

LABELS = ["booking", "availability", "menu", "recommend", "payment", "cancel", "hours", "contacts",
          "tables", "my_booking", "thanks", "greeting", "other"]
PROMPT = """Ты классифицируешь сообщения гостей ресторана. Ответь ОДНИМ словом из списка:
{labels}
Если не уверен — ответь unsure.
{examples}Сообщение: {text}
Метка:"""
FEW_SHOT = [("Хочу столик на субботу", "booking"), ("Есть свободные места в 20:00?", "availability"),
            ("Сколько стоит тирамису?", "menu"), ("Нужен ли депозит?", "payment"),
            ("Как отменить бронь?", "cancel"), ("До скольки работаете?", "hours"),
            ("Можно место у окна?", "tables"), ("Расскажи анекдот", "other")]


def ask_ollama(text, few_shot):
    import requests
    examples = "".join(f"Сообщение: {t}\nМетка: {lab}\n\n" for t, lab in FEW_SHOT) if few_shot else ""
    r = requests.post(os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/generate", json={
        "model": os.environ.get("OLLAMA_MODEL", "qwen2.5:3b"),
        "prompt": PROMPT.format(labels=", ".join(LABELS), examples=examples, text=text),
        "stream": False, "options": {"temperature": 0, "seed": 42}}, timeout=120)
    raw = r.json()["response"].strip()
    word = raw.split()[0].strip(".,:;\"'").lower() if raw else "unsure"
    return (word if word in LABELS else "unsure"), raw


def macro_f1(true, pred, labels):
    per = {}
    for lab in labels:
        tp = sum(1 for t, p in zip(true, pred) if t == lab and p == lab)
        fp = sum(1 for t, p in zip(true, pred) if t != lab and p == lab)
        fn = sum(1 for t, p in zip(true, pred) if t == lab and p != lab)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        per[lab] = (2 * prec * rec / (prec + rec)) if prec + rec else 0.0
    present = [lab for lab in labels if lab in true]
    return sum(per[lab] for lab in present) / len(present), per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--approach", choices=["rules", "zeroshot", "fewshot"], default="rules")
    ap.add_argument("--dataset", default=str(ROOT / "evals" / "dataset.jsonl"))
    ap.add_argument("--label", default="", help="версия подхода для журнала, например rules-v1.4")
    args = ap.parse_args()
    data = [json.loads(s) for s in open(args.dataset, encoding="utf-8") if s.strip()]
    preds, raws, started = [], [], time.perf_counter()
    for row in data:
        if args.approach == "rules":
            p, raw = classify_intent(row["text"]), None
        else:
            p, raw = ask_ollama(row["text"], args.approach == "fewshot")
        preds.append(p)
        raws.append(raw)
    elapsed = time.perf_counter() - started
    true = [r["label"] for r in data]
    answered = [(t, p) for t, p in zip(true, preds) if p != "unsure"]
    acc = sum(t == p for t, p in zip(true, preds)) / len(true)
    f1, per = macro_f1(true, preds, LABELS)
    hard = [(r["label"], p) for r, p in zip(data, preds) if r["hard"]]
    hard_acc = sum(t == p for t, p in hard) / len(hard) if hard else 0
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    model = (args.label or "rules") + " (assistant_service.classify_intent)" if args.approach == "rules" else os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
    out_dir = ROOT / "evals" / "runs"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{args.label or args.approach}_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    with open(out, "w", encoding="utf-8") as fh:
        for r, p, raw in zip(data, preds, raws):
            fh.write(json.dumps({**r, "pred": p, "raw": raw, "ok": r["label"] == p}, ensure_ascii=False) + "\n")
    errors = [f"| {r['id']} | {r['text']} | {r['label']} | {p} |" for r, p in zip(data, preds) if r["label"] != p]
    lines = [
        f"\n## {args.approach} — {stamp}",
        f"Модель/версия: {model}; temperature=0, seed=42 (для LLM); примеров: {len(data)} (сложных: {len(hard)}); время прогона: {elapsed:.2f} с",
        f"- accuracy: **{acc:.3f}**  · macro F1: **{f1:.3f}**  · accuracy на сложных: **{hard_acc:.3f}**",
        f"- доля отказов (unsure): {sum(p == 'unsure' for p in preds) / len(preds):.3f}; точность на отвеченных: "
        f"{(sum(t == p for t, p in answered) / len(answered)) if answered else 0:.3f}",
        "- F1 по классам: " + ", ".join(f"{lab} {per[lab]:.2f}" for lab in LABELS if lab in true),
        f"- распределение предсказаний: {dict(Counter(preds))}",
        f"- сырые ответы: `{out.relative_to(ROOT)}`",
        "", "| id | сообщение | эталон | ответ |", "|---|---|---|---|", *errors,
    ]
    with open(ROOT / "evals" / "results.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
