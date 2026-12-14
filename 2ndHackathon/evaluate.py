"""Re-run on a clean demo index only. No uploaded content is evaluated."""

import json
import math
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from rouge_score.rouge_scorer import RougeScorer
from sacrebleu.metrics import BLEU

from engine import Library
from models import Models

ROOT = Path(__file__).parent / "evaluation"


def main():
    model = Models()
    t0 = perf_counter()
    lib = Library(model)
    index_ms = round((perf_counter() - t0) * 1000)
    cases = json.loads((ROOT / "cases.json").read_text())
    rouge = RougeScorer(["rougeL"], use_stemmer=True)
    bleu = BLEU(effective_order=True)
    rows = []
    for query, gold, reference in cases:
        assert sum(p["title"] == gold for p in lib.parts) == 1
        a = lib.answer(query, reference=reference)
        titles = [h["title"] for h in a["hits"]]
        rows.append(
            {
                "query": query,
                "gold": gold,
                "reference": reference,
                "retrieved": titles,
                "cosine": round(a["hits"][0]["score"], 4),
                "ms": a["ms"],
                "summary": a["summary"],
                "draft": a["draft"],
                "nll": a.get("nll", [0, 0]),
            }
        )
    report = {
        "queries": len(rows),
        "passages": len(lib.parts),
        "index_ms": index_ms,
        "median_ms": median(r["ms"] for r in rows),
        "answered": sum(bool(r["summary"]) for r in rows),
    }
    for k in [1, 3]:
        recall = mean(r["gold"] in r["retrieved"][:k] for r in rows)
        report[f"precision@{k}"] = round(recall / k, 4)
        report[f"recall@{k}"] = round(recall, 4)
    for key in ["summary", "draft"]:
        report[key + "_rougeL"] = round(
            mean(rouge.score(r["reference"], r[key])["rougeL"].fmeasure for r in rows),
            4,
        )
        report[key + "_bleu"] = round(
            bleu.corpus_score(
                [r[key] for r in rows], [[r["reference"] for r in rows]]
            ).score,
            2,
        )
    report["conditional_ppl"] = round(
        math.exp(sum(r["nll"][0] for r in rows) / sum(r["nll"][1] for r in rows)), 2
    )
    (ROOT / "results.json").write_text(
        json.dumps({"metrics": report, "rows": rows}, indent=2) + "\n"
    )
    print(json.dumps(report, indent=2))
    for r in rows:
        print(r["gold"], r["cosine"], r["retrieved"][0], r["summary"])


if __name__ == "__main__":
    main()
