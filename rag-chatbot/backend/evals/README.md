# Testing answer quality with Ragas

Two steps, two virtual environments (Ragas installs many packages, so it lives apart from the app).
Run every command from the **backend** folder. Needs `GOOGLE_API_KEY`, `PINECONE_API_KEY`, `PINECONE_INDEX` in `backend/.env`.

## Step 1: collect answers (app environment)
```powershell
.venv\Scripts\activate
python -m evals.collect --quick     # 6 questions: cheap trial
python -m evals.collect             # all 30 questions
deactivate
```
Uploads the test PDF to a throwaway Pinecone namespace, asks each question through your real pipeline,
saves `evals/output/answers.jsonl`, then deletes the test vectors.

## Step 1b: FREE check, no AI judge (app environment, 1 second)
```powershell
python -m evals.check
```
Checks that each answer contains the key facts, that the retrieved chunks contained them, and that
not-in-document questions were refused. No API calls, so no rate limits. Start here.

## Step 2 (optional): score with Ragas (eval environment)
```powershell
python -m venv .venv-eval
.venv-eval\Scripts\activate
pip install -r evals\requirements.txt
python -m evals.score
```
Writes `evals/output/results.csv` and prints a summary.

## Reading the scores (0 to 1, higher is better)
| Metric | Question it answers | If low, look at |
|---|---|---|
| faithfulness | Is the answer backed by the retrieved text? | prompt / model (hallucination) |
| answer_relevancy | Does it answer what was asked? | prompt; compare runs, it rarely reaches 1.0 |
| context_precision | Are useful chunks ranked first? | `top_k`, `MIN_SCORE` |
| context_recall | Did retrieval find everything needed? | chunk size, `top_k` |

Not-in-document questions (23 to 30) are checked separately: the bot must say it couldn't find the answer.

## Judge options for Ragas (when Gemini's free tier rate-limits you)
- Use another Gemini model: each model has its own quota. Set `JUDGE_MODEL` in `backend/.env`.
- Free local judge with Ollama: install from ollama.com, run `ollama pull qwen2.5:7b` and `ollama pull nomic-embed-text`, then set
  `JUDGE_BASE_URL=http://localhost:11434/v1`, `JUDGE_API_KEY=ollama`, `JUDGE_MODEL=qwen2.5:7b`, `JUDGE_EMBED_MODEL=nomic-embed-text`.
  Small local judges are slower and less reliable than Gemini: use them for trends, not exact numbers.
- Score fewer metrics: `python -m evals.score --only faithfulness,recall`

## If Gemini says 429 (free quota used up): switch the judge
The judge can be any OpenAI-compatible service. Add lines to `backend/.env`, then run `python -m evals.score` again.
Your answers in `answers.jsonl` are already saved, so you do NOT need to redo step 1.

**Groq (free, no card).** Create a key at console.groq.com, then:
```
JUDGE_BASE_URL=https://api.groq.com/openai/v1
JUDGE_API_KEY=gsk_your_key
JUDGE_MODEL=openai/gpt-oss-120b
```
Embeddings (only used by answer_relevancy) still use Gemini. If those also fail, skip that metric:
`python -m evals.score --only faithfulness,precision,recall`

**Ollama (local, no limits, weaker judge).** Install Ollama, then `ollama pull qwen2.5:7b` and `ollama pull nomic-embed-text`:
```
JUDGE_BASE_URL=http://localhost:11434/v1
JUDGE_API_KEY=ollama
JUDGE_MODEL=qwen2.5:7b
EMBED_BASE_URL=http://localhost:11434/v1
EMBED_API_KEY=ollama
EMBED_MODEL=nomic-embed-text
```
Small local models sometimes return malformed output, which shows up as missing scores.

Check each provider's current free limits on its own site; they change.

## Tips
- Change ONE thing at a time (chunk size, top_k, prompt), re-run both steps, compare `results.csv`.
- Scores from an LLM judge are noisy on small sets. Trust averages and trends, not a single row.
- Rate-limit errors: `python -m evals.score --concurrency 1`, or set `JUDGE_MODEL` in `.env` to a lighter model.
- Full run is roughly 250 judge calls. Free-tier keys may hit daily limits: use `--quick` first.
