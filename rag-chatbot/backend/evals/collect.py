"""STEP 1 of 2: ask the test questions through your REAL RAG pipeline and save what it did.

Run from the backend folder, inside the normal app virtual environment:

    python -m evals.collect --quick                 # 6 questions, a cheap trial run
    python -m evals.collect --delay 15              # all 30, slow enough for free-tier limits
    python -m evals.collect --resume --delay 15     # only redo questions that failed last time

It uploads the test PDF into a throwaway Pinecone namespace (not your real user data),
runs each question through the same search + LangGraph answer code the chatbot uses, and
writes evals/output/answers.jsonl. Nothing here needs Ragas.
"""
import argparse
import asyncio
import csv
import json
import shutil
import time
from pathlib import Path

from app.agent.graph import graph
from app.core.config import settings
from app.core.errors import classify
from app.services import vector_store
from app.services.extract import chunk_text, extract_text
from app.services.llm import embed
from app.services.retrieval import search

HERE = Path(__file__).parent
PDF = HERE / "data" / "brightwave-handbook-test-document.pdf"
QUESTIONS = HERE / "data" / "questions.csv"
OUT = HERE / "output" / "answers.jsonl"
BACKUP = HERE / "output" / "answers.previous.jsonl"
NAMESPACE, DOC_ID = "eval-run", "eval-doc"
QUICK_IDS = {3, 9, 14, 21, 23, 25}  # 4 answerable (incl. a table + a calculation) and 2 not-in-document


def load_questions(quick: bool) -> list[dict]:
    with open(QUESTIONS, encoding="utf-8") as f:
        rows = [{"id": int(r["id"]), "question": r["question"], "reference": r["expected_answer"],
                 "answerable": r["answerable"] == "yes"} for r in csv.DictReader(f)]
    return [r for r in rows if r["id"] in QUICK_IDS] if quick else rows


def load_good_answers() -> dict[int, dict]:
    """Rows from an earlier run that succeeded (used by --resume)."""
    if not OUT.exists():
        return {}
    rows = [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["id"]: r for r in rows if not r.get("error")}


async def index_document() -> int:
    await asyncio.to_thread(vector_store.ensure_index)
    text = extract_text(PDF.name, PDF.read_bytes())
    chunks = chunk_text(text)
    vectors = await embed(chunks, "RETRIEVAL_DOCUMENT")
    await vector_store.upsert_chunks(NAMESPACE, DOC_ID, PDF.name, chunks, vectors)
    return len(chunks)


async def ask(question: str) -> tuple[list[str], str]:
    contexts = await search(NAMESPACE, question)  # cached, so the graph below sees the same chunks
    state = {"user_id": NAMESPACE, "question": question, "history": []}
    parts = [ev["delta"] async for ev in graph.astream(state, stream_mode="custom")]
    return contexts, "".join(parts)


async def ask_with_retries(question: str, retries: int, wait: float):
    """Free-tier limits reset per minute, so when the model is busy we wait a while and try again."""
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            async with asyncio.timeout(settings.RUN_TIMEOUT_SECONDS):
                contexts, answer = await ask(question)
            return contexts, answer, None
        except Exception as exc:
            code, _ = classify(exc)
            reason = {"busy": "model busy or rate limited", "timeout": "timed out"}.get(code, type(exc).__name__)
            last_error = f"{reason}: {type(exc).__name__}: {str(exc)[:120]}"
            if code not in ("busy", "timeout") or attempt == retries:
                break
            print(f"      {reason}. Waiting {wait:.0f}s, then retrying ({attempt}/{retries - 1})")
            await asyncio.sleep(wait)
    return [], "", last_error


async def main(args) -> None:
    all_rows = load_questions(args.quick)
    done = load_good_answers() if args.resume else {}
    todo = [r for r in all_rows if r["id"] not in done]
    if args.resume:
        print(f"Resuming: {len(done)} questions already answered, {len(todo)} left to do.")
    if not todo:
        print("Nothing to do. Run the scoring step.")
        return

    n = 0
    if not args.skip_index:
        n = await index_document()
        print(f"Indexed {n} chunks from {PDF.name}. Waiting 10s for Pinecone to make them searchable...")
        await asyncio.sleep(10)

    new, streak = {}, 0
    for i, row in enumerate(todo, 1):
        if streak >= args.max_failures:  # quota is probably used up: stop burning time
            new[row["id"]] = {**row, "contexts": [], "answer": "", "error": "skipped: run stopped early"}
            continue
        started = time.perf_counter()
        contexts, answer, error = await ask_with_retries(row["question"], args.retries, args.wait)
        new[row["id"]] = {**row, "contexts": contexts, "answer": answer, "error": error}
        status = f"FAILED ({error[:70]})" if error else f"{len(contexts)} chunks, {len(answer)} chars"
        print(f"[{i}/{len(todo)}] Q{row['id']}: {status} ({time.perf_counter() - started:.1f}s)")
        streak = streak + 1 if error else 0
        if streak >= args.max_failures:
            print(f"\n!! {streak} questions failed in a row. Your Gemini quota is probably used up for now.")
            print("!! Stopping early. Wait a while (or until the daily reset), then run:  python -m evals.collect --resume\n")
        await asyncio.sleep(args.delay)

    OUT.parent.mkdir(exist_ok=True)
    if OUT.exists() and not args.resume:
        shutil.copyfile(OUT, BACKUP)  # never silently destroy an earlier run
        print(f"(Previous answers kept as {BACKUP.name})")
    merged = [done.get(r["id"]) or new[r["id"]] for r in all_rows]
    OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in merged) + "\n", encoding="utf-8")
    failed = [r["id"] for r in merged if r.get("error")]
    print(f"\nSaved {len(merged)} rows to {OUT}: {len(merged) - len(failed)} answered, {len(failed)} failed.")
    if failed:
        print("To retry only the failed ones later:  python -m evals.collect --resume --delay 15")

    if n and not args.keep:
        await vector_store.delete_document(NAMESPACE, DOC_ID, n)
        print("Removed the test vectors from Pinecone.")
    if not failed:
        print("Next: switch to the eval environment and run:  python -m evals.score")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="only 6 questions (cheap trial)")
    ap.add_argument("--resume", action="store_true", help="keep answers that already succeeded, redo only the failed ones")
    ap.add_argument("--delay", type=float, default=8.0, help="seconds between questions (use 15 on free tiers)")
    ap.add_argument("--retries", type=int, default=3, help="attempts per question when the model is busy")
    ap.add_argument("--wait", type=float, default=30.0, help="seconds to wait before retrying a busy model")
    ap.add_argument("--max-failures", type=int, default=3, help="stop after this many failures in a row")
    ap.add_argument("--skip-index", action="store_true", help="reuse vectors from an earlier run (needs --keep before)")
    ap.add_argument("--keep", action="store_true", help="do not delete the test vectors afterwards")
    asyncio.run(main(ap.parse_args()))