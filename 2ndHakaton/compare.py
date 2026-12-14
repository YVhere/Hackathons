"""Score the live implementation against frozen responses from Git commit 59ec71d."""

import json
import re
from collections import Counter

from engine import Library
from evaluate import ROOT
from models import Models


def read(name):
    return json.loads((ROOT / f"{name}.json").read_text())


def check_sets(library):
    indexed = {p["title"]: p["text"].lower() for p in library.parts}
    seen = set()
    for name in ("cases", "challenge", "details", "holdout", "blind", "absent"):
        for row in read(name):
            q, title, phrase = (
                (row, None, None) if name == "absent" else (*row, None)[:3]
            )
            key = " ".join(re.findall(r"\w+", q.casefold()))
            if key in seen:
                raise ValueError(f"Repeated question in {name}: {q}")
            seen.add(key)
            if (
                title
                and name in ("details", "holdout", "blind")
                and phrase.lower() not in indexed[title]
            ):
                raise ValueError(f"Unknown evidence for {q}")
    if Counter(t for _, t, _ in read("blind")) != Counter({t: 2 for t in indexed}):
        raise ValueError("Blind coverage changed.")
    return len(seen)


def score(answer, title, phrase):
    available = bool(answer["summary"])
    same = available and answer["predicted"] == title
    return {
        "section": same,
        "hit": same and phrase.casefold() in answer["summary"].casefold(),
        "excerpt": answer["summary"],
        "picked": answer["predicted"],
        "review": answer["review"],
    }


def prediction(answer):
    first = answer["hits"][0]
    assert answer["summary"] in first["text"] and len(answer["selected"]) <= 2
    return {
        "predicted": first["title"] if answer["summary"] else None,
        "summary": answer["summary"],
        "review": answer["review"],
    }


def counts(rows):
    return {
        "total": len(rows),
        "sections": sum(r["section"] for r in rows),
        "facts": sum(r["hit"] for r in rows),
        "no_match": sum(not r["excerpt"] for r in rows),
        "review": sum(r["review"] for r in rows),
        "normal": sum(bool(r["excerpt"]) and not r["review"] for r in rows),
    }


def main():
    lib = Library(Models())
    total = check_sets(lib)
    previous = {r["query"]: r for r in read("baseline")}
    metrics, rows = {}, []
    for dataset in ("details", "holdout", "blind", "absent"):
        group = []
        for item in read(dataset):
            q, title, fact = (item, None, None) if dataset == "absent" else item
            if not title and dataset != "absent":
                continue
            old = score(previous[q], title, fact)
            answer = lib.answer(q)
            new = score(prediction(answer), title, fact)
            group.append(
                {
                    "set": dataset,
                    "query": q,
                    "title": title,
                    "fact": fact,
                    "before": old,
                    "after": new,
                }
            )
        metrics[dataset] = {
            "before": counts([r["before"] for r in group]),
            "after": counts([r["after"] for r in group]),
        }
        if dataset != "absent":
            metrics[dataset].update(
                gained=sum(r["after"]["hit"] and not r["before"]["hit"] for r in group),
                lost=sum(r["before"]["hit"] and not r["after"]["hit"] for r in group),
            )
        rows.extend(group)
    # Ordered pairs for the batch experiment. Primary comparisons use one query at a time.
    batch = {}
    questions = [r for r in rows if r["set"] == "blind"]
    for size, k in [(2, None), (4, None), (2, 3)]:
        results = []
        for i in range(0, len(questions), size):
            block = questions[i : i + size]
            answers = lib.answer_batch([q["query"] for q in block], top_k=k)
            for case, a in zip(block, answers, strict=True):
                result = score(prediction(a), case["title"], case["fact"])
                results.append(result)
        batch[f"batch_{size}_k_{k or 'auto'}"] = dict(
            counts(results),
            changed=sum(
                r["excerpt"] != q["after"]["excerpt"]
                for r, q in zip(results, questions, strict=True)
            ),
        )
    report = {
        "baseline": "59ec71d",
        "unique_questions": total,
        "metrics": metrics,
        "batch": batch,
        "rows": rows,
    }
    (ROOT / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    print(metrics, batch)


if __name__ == "__main__":
    main()
