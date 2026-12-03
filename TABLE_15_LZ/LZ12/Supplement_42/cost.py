"""ЛЗ 12. Стоимость LLM для помощника: запросы × токены × тариф.
Токены считаются токенизатором tiktoken (pip install tiktoken). Если его нет — грубая оценка (символы / 2,5 для кириллицы),
и скрипт явно пишет, что это оценка.
  python evals/cost.py --requests 3000 --llm-share 0.15
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from assistant_service import SYSTEM_PROMPTS, facts_block  # noqa: E402

PRICE_IN, PRICE_OUT = 0.15, 0.60      # $ за 1 млн токенов, gpt-4o-mini, developers.openai.com/api/docs/pricing (25.11.2026)
USD_KZT = 456.83                      # НБРК на 23.11.2026


def count(text):
    try:
        import tiktoken
        return len(tiktoken.get_encoding("o200k_base").encode(text)), "tiktoken o200k_base"
    except ImportError:
        return round(len(text) / 2.5), "ОЦЕНКА без токенизатора (символы/2,5)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", type=int, default=3000, help="сообщений помощнику в месяц")
    ap.add_argument("--llm-share", type=float, default=0.15, help="доля сообщений, которые уходят в LLM (не распознаны правилами)")
    ap.add_argument("--answer-tokens", type=int, default=120)
    args = ap.parse_args()
    menu = [{"name": "Тартар из говядины", "category": "Закуски", "price": 4200}] * 23
    system = SYSTEM_PROMPTS["ru"] + "\n\nФАКТЫ / FACTS:\n" + facts_block(menu, "ru")
    sys_tokens, method = count(system)
    q_tokens, _ = count("Можно прийти с собакой и есть ли у вас живая музыка по пятницам?")
    per_call_in = sys_tokens + q_tokens
    rows = []
    for label, k in (("базовый", 1), ("рост ×10", 10)):
        calls = args.requests * args.llm_share * k
        usd = calls * (per_call_in * PRICE_IN + args.answer_tokens * PRICE_OUT) / 1e6
        rows.append({"scenario": label, "llm_calls_per_month": round(calls), "usd_per_month": round(usd, 3), "kzt_per_month": round(usd * USD_KZT)})
    out = {"tokens_method": method, "system_plus_facts_tokens": sys_tokens, "question_tokens": q_tokens,
           "input_tokens_per_call": per_call_in, "output_tokens_per_call": args.answer_tokens, "scenarios": rows}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
