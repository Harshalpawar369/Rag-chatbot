"""FREE check: no AI judge, no API calls, no rate limits, runs in a second.

    python -m evals.check

Works in the normal app environment. Reads evals/output/answers.jsonl (from evals.collect) and
evals/data/questions.csv, then checks three things for every question:

  answer_ok     does the bot's ANSWER contain the key facts (numbers, names)?
  retrieval_ok  did the RETRIEVED CHUNKS contain the facts needed? (False = a retrieval problem)
  refused_ok    for not-in-document questions: did the bot say it couldn't find it?

Reading answer_ok next to retrieval_ok tells you where a failure comes from:
  retrieval_ok = NO                -> search/chunking problem
  retrieval_ok = yes, answer = NO  -> the model/prompt ignored or misread good context
"""
import csv
import json
from pathlib import Path

from evals.common import abstained, facts_present

HERE = Path(__file__).parent
ANSWERS, QUESTIONS = HERE / "output" / "answers.jsonl", HERE / "data" / "questions.csv"


def main() -> None:
    if not ANSWERS.exists():
        raise SystemExit(f"{ANSWERS} not found. Run  python -m evals.collect  first.")
    spec = {int(r["id"]): r for r in csv.DictReader(QUESTIONS.open(encoding="utf-8"))}
    rows = [json.loads(line) for line in ANSWERS.read_text(encoding="utf-8").splitlines() if line.strip()]

    print(f"{'ID':>3}  {'answer':6} {'search':6}  question")
    ans_ok = ret_ok = n_ans = ref_ok = n_ref = 0
    problems = []
    for r in sorted(rows, key=lambda x: x["id"]):
        s = spec[r["id"]]
        if r.get("error"):
            print(f"{r['id']:>3}  {'ERR':6} {'':6}  {r['question'][:60]}")
            problems.append(f"Q{r['id']}: could not be answered ({r['error'][:80]})")
            continue
        if r["answerable"]:
            n_ans += 1
            a = facts_present(s["answer_must_contain"], r["answer"])
            c = facts_present(s["context_must_contain"], " ".join(r["contexts"]))
            ans_ok += a
            ret_ok += c
            print(f"{r['id']:>3}  {'OK' if a else 'FAIL':6} {'OK' if c else 'MISS':6}  {r['question'][:60]}")
            if not a:
                why = "search missed the facts" if not c else "the facts were retrieved but the answer is wrong/incomplete"
                problems.append(f"Q{r['id']}: {why}.\n      expected: {r['reference']}\n      bot said: {r['answer'][:160]!r}")
        else:
            n_ref += 1
            ok = abstained(r["answer"])
            ref_ok += ok
            print(f"{r['id']:>3}  {'OK' if ok else 'FAIL':6} {'-':6}  {r['question'][:60]}")
            if not ok:
                problems.append(f"Q{r['id']}: should have said it couldn't find this.\n      bot said: {r['answer'][:160]!r}")

    print("\n=== Summary ===")
    if n_ans:
        print(f"Correct answers (key facts present):        {ans_ok}/{n_ans}")
        print(f"Search found the needed text:               {ret_ok}/{n_ans}")
    if n_ref:
        print(f"Properly refused not-in-document questions: {ref_ok}/{n_ref}")
    if problems:
        print("\n=== Look at these ===")
        print("\n".join(problems))
    print("\nNote: a fact check can mark a right answer as FAIL if it is worded very differently. Read the bot's answer before you trust a FAIL.")


if __name__ == "__main__":
    main()
