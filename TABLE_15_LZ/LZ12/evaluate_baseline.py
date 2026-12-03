import csv
from pathlib import Path
data=list(csv.DictReader(Path(__file__).with_name("eval_30.csv").open(encoding="utf-8-sig")))
n=len(data)
correct=sum(r["expected"]==r["baseline_prediction"] for r in data)
print(f"Baseline accuracy: {correct}/{n} = {correct/n:.1%}")
print("This measures the rule-based baseline only, not an LLM.")
