"""Three supplemental datasets. The holdout did not drive prompt selection."""

import json

from engine import Library
from evaluate import ROOT
from models import Models


def main():
    lib = Library(Models())
    rows = []
    metrics = {}
    for dataset in ["challenge", "details", "holdout"]:
        for query, gold, *expected in json.loads(
            (ROOT / (dataset + ".json")).read_text()
        ):
            result = lib.answer(query)
            top = result["hits"][0]
            prediction = top["title"] if result["summary"] else None
            correct = prediction == gold
            fact = expected[0] if expected else None
            covered = correct and (
                not fact or fact.lower() in result["summary"].lower()
            )
            rows.append(
                {
                    "dataset": dataset,
                    "query": query,
                    "gold": gold,
                    "required": fact,
                    "predicted": prediction,
                    "cosine": round(top["score"], 4),
                    "summary": result["summary"],
                    "correct_section": correct,
                    "success": covered,
                }
            )
        for answerable in [True, False]:
            group = [
                r
                for r in rows
                if r["dataset"] == dataset and bool(r["gold"]) == answerable
            ]
            key = dataset if answerable else dataset + "_absent"
            metrics[key] = {
                "correct": sum(r["success"] for r in group),
                "section": sum(r["correct_section"] for r in group),
                "total": len(group),
            }
    print(metrics)
    (ROOT / "stress.json").write_text(
        json.dumps({"metrics": metrics, "rows": rows}, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
