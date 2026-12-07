"""STEP 2 of 2: score the saved answers with Ragas.

Run from the backend folder, inside the SEPARATE eval virtual environment (.venv-eval):

    python -m evals.score

Reads evals/output/answers.jsonl (made by evals.collect) and writes evals/output/results.csv.
By default the "judge" is Gemini (your GOOGLE_API_KEY). If its free quota runs out, switch the judge to Groq or a local
Ollama model with a few lines in backend/.env (see evals/README.md). JUDGE_REASONING_EFFORT: empty = off.
"""
import argparse
import asyncio
import inspect
import json
import math
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from evals.common import abstained

HERE = Path(__file__).parent
load_dotenv(HERE.parent / ".env")

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
INPUT, OUTPUT = HERE / "output" / "answers.jsonl", HERE / "output" / "results.csv"

def build_judge():
    """The judge can be ANY OpenAI-compatible service. Set these in backend/.env:

    JUDGE_BASE_URL / JUDGE_API_KEY / JUDGE_MODEL   -> who grades (default: Gemini with your GOOGLE_API_KEY)
    EMBED_BASE_URL / EMBED_API_KEY / EMBED_MODEL   -> embeddings for answer_relevancy only (default: Gemini)
    """
    from openai import AsyncOpenAI
    from ragas.embeddings.base import embedding_factory
    from ragas.llms import llm_factory

    google_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    base = os.environ.get("JUDGE_BASE_URL") or GEMINI_BASE_URL
    is_gemini = base == GEMINI_BASE_URL
    key = os.environ.get("JUDGE_API_KEY") or (google_key if is_gemini else None)
    model = os.environ.get("JUDGE_MODEL") or (os.environ.get("GEMINI_MODEL") if is_gemini else None)
    if not key:
        raise SystemExit("JUDGE_API_KEY is missing in backend/.env (for a local Ollama judge, any text works, e.g. ollama).")
    if not model:
        raise SystemExit("JUDGE_MODEL is missing in backend/.env.")

    llm_client = AsyncOpenAI(api_key=key, base_url=base, max_retries=6)
    settings = {"max_tokens": 4096}
    effort = os.environ.get("JUDGE_REASONING_EFFORT", "low" if is_gemini else "")
    if effort:
        settings["reasoning_effort"] = effort
    llm = llm_factory(model, client=llm_client, **settings)

    embed_client = AsyncOpenAI(
        api_key=os.environ.get("EMBED_API_KEY") or google_key or "none",
        base_url=os.environ.get("EMBED_BASE_URL") or GEMINI_BASE_URL, max_retries=6)
    embed_model = os.environ.get("EMBED_MODEL") or "gemini-embedding-001"
    embeddings = embedding_factory("openai", model=embed_model, client=embed_client)
    print(f"Judge: {model} at {base}\nEmbeddings: {embed_model}")
    return llm, embeddings


def build_metrics(llm, embeddings) -> list:
    from ragas.metrics.collections import (
        AnswerRelevancy, ContextPrecisionWithReference, ContextRecall, Faithfulness,
    )
    metrics = [
        Faithfulness(llm=llm),                                    # is the answer backed by the retrieved text?
        ContextPrecisionWithReference(llm=llm),                   # are the useful chunks ranked first?
        ContextRecall(llm=llm),                                   # did retrieval find everything needed?
    ]
    if embeddings is not None:
        metrics.insert(1, AnswerRelevancy(llm=llm, embeddings=embeddings))  # does it answer the question asked?
    else:
        print("No JUDGE_EMBED_MODEL set: skipping answer_relevancy.")
    return metrics


def _is_rate_limit(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}"
    return "429" in text or "RateLimit" in text or "RESOURCE_EXHAUSTED" in text


async def call_with_retry(metric, kwargs: dict, qid: int, retries: int = 6) -> float:
    """Call one Ragas metric. On a rate-limit (429) wait and try again instead of giving up."""
    wait = 20
    for attempt in range(1, retries + 1):
        try:
            return (await metric.ascore(**kwargs)).value
        except Exception as exc:
            if not _is_rate_limit(exc) or attempt == retries:
                raise
            print(f"  ... rate limited on Q{qid} ({metric.name}). Waiting {wait}s (try {attempt}/{retries - 1})")
            await asyncio.sleep(wait)
            wait = min(wait * 2, 90)


async def score_rows(rows: list[dict], metrics: list, concurrency: int, pause: float) -> list[dict]:
    gate = asyncio.Semaphore(concurrency)
    streak = {"failed": 0}  # consecutive metrics that failed even after retries

    async def one(row: dict) -> dict:
        out = {"id": row["id"], "question": row["question"]}
        fields = {"user_input": row["question"], "response": row["answer"],
                  "retrieved_contexts": row["contexts"], "reference": row["reference"]}
        for metric in metrics:
            wanted = inspect.signature(metric.ascore).parameters
            kwargs = {k: fields[k] for k in wanted if k in fields}
            async with gate:  # the gate stays closed while we wait, so other calls don't hammer the API
                if streak["failed"] >= 3:  # quota is probably used up: stop wasting time
                    out[metric.name] = math.nan
                    continue
                try:
                    out[metric.name] = await call_with_retry(metric, kwargs, row["id"])
                    streak["failed"] = 0
                except Exception as exc:
                    print(f"  ! {metric.name} failed on Q{row['id']}: {str(exc)[:100]}")
                    out[metric.name] = math.nan
                    streak["failed"] += 1
                    if streak["failed"] == 3:
                        print("  !! 3 failures in a row even after waiting. Your API quota is probably used up.")
                        print("  !! Stopping early. Wait for the quota to reset, change JUDGE_MODEL, or enable billing.")
                await asyncio.sleep(pause)
        print(f"  scored Q{row['id']}")
        return out

    return await asyncio.gather(*(one(r) for r in rows))


def diagnose(means: pd.Series) -> list[str]:
    tips = []
    if means.get("context_recall", 1) < 0.8:
        tips.append("Low context_recall: retrieval is missing needed chunks. Try larger chunks or a higher top_k.")
    if means.get("context_precision_with_reference", 1) < 0.6:
        tips.append("Low context_precision: too many irrelevant chunks. Try a lower top_k or a higher MIN_SCORE.")
    if means.get("faithfulness", 1) < 0.8:
        tips.append("Low faithfulness: answers contain claims not in the retrieved text. Tighten the prompt.")
    if means.get("answer_relevancy", 1) < 0.5:
        tips.append("Low answer_relevancy: answers drift off the question. (Scores rarely reach 1.0; compare runs, not the absolute value.)")
    return tips or ["No obvious weak spot. Re-run after each change and compare."]


def main(concurrency: int, pause: float, only: str) -> None:
    if not INPUT.exists():
        raise SystemExit(f"{INPUT} not found. Run  python -m evals.collect  first (in the app environment).")
    rows = [json.loads(line) for line in INPUT.read_text(encoding="utf-8").splitlines() if line.strip()]
    failed = [r for r in rows if r.get("error")]
    answerable = [r for r in rows if r["answerable"] and not r.get("error")]
    unanswerable = [r for r in rows if not r["answerable"] and not r.get("error")]
    print(f"{len(rows)} rows: {len(answerable)} answerable, {len(unanswerable)} not-in-document, {len(failed)} failed to answer")

    frames = []
    if answerable:
        llm, embeddings = build_judge()
        print(f"Scoring {len(answerable)} answerable questions with Ragas (this takes a few minutes)...")
        metrics = build_metrics(llm, embeddings)
        if only:
            wanted = [s.strip() for s in only.split(",") if s.strip()]
            metrics = [m for m in metrics if any(w in m.name for w in wanted)]
            print("Only scoring:", ", ".join(m.name for m in metrics))
        scored = pd.DataFrame(asyncio.run(score_rows(answerable, metrics, concurrency, pause)))
        scored.insert(2, "kind", "answerable")
        frames.append(scored)

    if unanswerable:
        frames.append(pd.DataFrame([{"id": r["id"], "question": r["question"], "kind": "not in document",
                                     "refused_correctly": abstained(r["answer"]), "answer": r["answer"][:150]}
                                    for r in unanswerable]))
    results = pd.concat(frames, ignore_index=True).sort_values("id")
    results.to_csv(OUTPUT, index=False)

    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 48)
    print("\n=== Per-question results ===")
    shown = results.drop(columns=["answer"], errors="ignore").copy()
    shown["question"] = shown["question"].str.slice(0, 44)
    print(shown.round(2).to_string(index=False))

    print("\n=== Summary ===")
    if answerable:
        cols = scored.drop(columns=["id", "question", "kind"])
        means, counts = cols.mean(skipna=True), cols.notna().sum()
        print("Average Ragas scores (0 to 1, higher is better):")
        for name in means.index:
            print(f"  {name:34s} {means[name]:.3f}   ({counts[name]} of {len(cols)} questions scored)")
        missing = int(cols.isna().sum().sum())
        if missing:
            print(f"\n!! {missing} scores are MISSING because the judge API failed (usually rate limits).")
            print("   Missing is not the same as low. Re-run with --concurrency 1 --pause 6, or a different JUDGE_MODEL.")
        else:
            print("\nWhat to look at next:")
            for tip in diagnose(means):
                print(" -", tip)
    if unanswerable:
        ok = sum(abstained(r["answer"]) for r in unanswerable)
        print(f"\nNot-in-document questions answered with a proper 'I couldn't find it': {ok}/{len(unanswerable)}")
        for r in unanswerable:
            if not abstained(r["answer"]):
                print(f"  CHECK Q{r['id']}: {r['question']}\n     bot said: {r['answer'][:150]!r}")
    if failed:
        print(f"\n{len(failed)} questions errored while answering (see the 'error' field in answers.jsonl): ids {[r['id'] for r in failed]}")
    print(f"\nFull table saved to {OUTPUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--concurrency", type=int, default=1, help="questions scored in parallel (1 is safest for free keys)")
    ap.add_argument("--pause", type=float, default=3.0, help="seconds to wait after each metric call")
    ap.add_argument("--only", default="", help="comma list to score fewer metrics, e.g. faithfulness,recall")
    a = ap.parse_args()
    main(a.concurrency, a.pause, a.only)
