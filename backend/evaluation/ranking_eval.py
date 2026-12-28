"""Measure ranking quality on a small hand-labelled set.

Run from ``backend``:  python -m evaluation.ranking_eval

It ranks the 10 sample jobs for each synthetic candidate and compares the
weighted engine with a plain TF-IDF baseline.  The set is small and synthetic:
use it to catch regressions and compare changes, not as proof of real accuracy.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from app.agents.agents import JobRecommendationAgent
from app.ai.matcher import similarity_batch
from app.ai.taxonomy import extract_skill_names
from app.database.seed import SAMPLE_JOBS

CASES_PATH = Path(__file__).resolve().parents[2] / "ml" / "data" / "ranking_eval_cases.json"


def load_cases() -> list[dict]:
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]


def rank_with_engine(case: dict) -> list[str]:
    candidate = {
        "degree": case["degree"],
        "technical_skills": extract_skill_names(case["resume_text"]),
        "projects": case["projects"],
        "years_of_experience": case["years_of_experience"],
    }
    ranked = JobRecommendationAgent().rank(case["resume_text"], candidate, SAMPLE_JOBS)
    return [r["job_title"] for r in ranked]


def rank_with_tfidf(case: dict) -> list[str]:
    scores = similarity_batch(
        case["resume_text"], [f"{j['title']} {j['description']}" for j in SAMPLE_JOBS]
    )
    order = sorted(range(len(SAMPLE_JOBS)), key=lambda i: scores[i], reverse=True)
    return [SAMPLE_JOBS[i]["title"] for i in order]


def evaluate(ranker: Callable[[dict], list[str]]) -> dict:
    """hit@1: top job is relevant.  recall@3: relevant jobs found in the top 3.
    MRR: 1 / position of the first relevant job.  All averaged over cases."""
    cases = load_cases()
    hits, recall, reciprocal, misses = 0, 0.0, 0.0, []
    for case in cases:
        ranking, relevant = ranker(case), set(case["relevant_jobs"])
        first = next(i for i, title in enumerate(ranking, start=1) if title in relevant)
        hits += first == 1
        reciprocal += 1 / first
        recall += len(relevant & set(ranking[:3])) / len(relevant)
        if first > 1:
            misses.append({"case": case["id"], "got": ranking[0], "expected": sorted(relevant)})
    n = len(cases)
    return {"cases": n, "hit_at_1": hits / n, "recall_at_3": recall / n,
            "mrr": reciprocal / n, "misses": misses}


if __name__ == "__main__":
    for label, ranker in (("Weighted engine", rank_with_engine), ("TF-IDF baseline", rank_with_tfidf)):
        r = evaluate(ranker)
        print(f"{label}: hit@1 {r['hit_at_1']:.2f}  recall@3 {r['recall_at_3']:.2f}  "
              f"MRR {r['mrr']:.2f}  ({r['cases']} cases)")
        for miss in r["misses"]:
            print(f"  miss {miss['case']}: got {miss['got']}, expected {' / '.join(miss['expected'])}")
