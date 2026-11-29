# shortlist-job-agent

A local job-search agent for following up on real openings. Describe a role, refine your location or work preferences, and ask about a particular match. Each result links to the employer and quotes its posting. On this Mac, the language model, embeddings, database, logs and app code all live inside this folder.

## Open the app

Double-click **Shortlist.command** or run the command below from the project directory. Open [the search desk](http://127.0.0.1:8765/) once the launcher reports it is ready. Ctrl+C in the launcher terminal stops the app, model and database. Your index and session data persist under `.runtime/`.

```sh
./Shortlist.command
```

The Desktop copy already contains the installed runtime. To restore from a source-only copy on Apple Silicon macOS with Python 3.13 and curl, run `bash scripts/setup.sh` and then launch. The first setup downloads about 2 GB of model weights. It installs PostgreSQL 17, pgvector, and llama.cpp into the project directory. No cloud LLM key is required.

Watch the [recorded walkthrough](demo/shortlist.mp4) to see a live search, follow-up, cited job detail and saved session.

## Try the conversation

1. “Find Python backend internships in Bengaluru. I know FastAPI and PostgreSQL.”
2. “Remote is also fine, but I can only work from India. What’s new since yesterday?”
3. “Tell me more about the second one.”

The browser remembers the session after a reload. Select a job title for the full posting, open **History** to review the last ten turns, or use **Clear search** to reset. “New” refers to the time Shortlist first indexed the opening. On the first refresh all openings are new to this index.

## How it works

- **Indexing.** A background worker checks ten public Greenhouse boards. Each successful board refresh updates current postings and closes missing ones in one database transaction. Failed refreshes preserve the preceding snapshot. A per-board lock prevents overlapping updates. Embeddings are reused when their input text is unchanged. Successful boards refresh after six hours while the app is running. [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- **Tool use and memory.** A local Qwen2.5 3B Instruct model selects a search or a numbered job-detail lookup and proposes structured preference changes. Pydantic validates the plan. The backend checks changed filters against the user's words, applies the preference update when needed and executes the selected tool. A random HTTP-only cookie identifies the browser session. PostgreSQL stores its preferences, turns and last result IDs. [Model card](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct)
- **Retrieval.** PostgreSQL full-text search weights titles more strongly than descriptions. A MiniLM sentence encoder produces 384-dimensional vectors for pgvector cosine search. Reciprocal rank fusion combines the top 80 candidates from each method. The search returns up to five openings after location, work arrangement, internship and first-seen filters. [pgvector](https://github.com/pgvector/pgvector#hybrid-search) · [Sentence encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- **Evidence.** The response selects an excerpt from the employer's normalized description and retains the original URL. Location eligibility uses the posting's location field and explicit remote wording. Ambiguous remote listings are labeled unconfirmed. A matching location is only evidence about the advertised work location. The employer determines individual eligibility.

## Measured retrieval quality

The frozen benchmark uses 47 postings from 12 employers and 30 assistant-curated searches. It runs each method against the same PostgreSQL temporary table. The live index and its full descriptions are separate. Details and limitations are in [the dataset notes](evaluation/DATA.md).

| Retrieval method | Precision@5 | nDCG@5 |
| --- | ---: | ---: |
| Keyword | 0.2733 | 0.6789 |
| Vector | **0.3333** | **0.8233** |
| Hybrid | 0.3200 | 0.7921 |

Precision@5 measures the fraction of the first five results judged relevant. nDCG@5 rewards putting stronger matches higher. Vector search led on this small snapshot. For query `q15`, about estimating the causal effect of a feature, keyword search scored 0.00 nDCG@5, vector search 0.93, and hybrid search 0.84. These measurements cover the ranker. The integration tests exercise the conversational planner separately. Per-query rankings are in [results.json](evaluation/results.json).

## A ranking bug caught in the live demo

For a Python backend internship search in Bengaluru, the first version ranked a program-management internship above a software engineering role whose posting explicitly listed Python. The query still contained “internships” after the internship filter had already run. Removing that redundant term from the ranking query moved the Python role from third to first on the November 29 snapshot. The preference tests cover this correction.

## Development

Run these commands from the project folder with the local stack running.

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m evaluation.run
.venv/bin/python -m app.sync
```

The tests create uniquely named temporary databases on the configured PostgreSQL server and remove them afterward. They cover actual model calls, preference retention, country and freshness filtering, source excerpts, board refresh failures, session isolation and reset. Evaluation rewrites `evaluation/results.json`. Manual sync refreshes the live index.

| Path | Purpose |
| --- | --- |
| `app/` | FastAPI routes, tool planning, search, database and ingestion |
| `web/` | Browser interface served by FastAPI |
| `evaluation/` | Frozen corpus, judgments, runner and measured results |
| `tests/` | Unit and integration checks |
| `scripts/` | Installation, model checksums, service startup and shutdown |
| `.runtime/` | Local database, model assets, tool binaries and logs, excluded from Git |

[Interactive API documentation](http://127.0.0.1:8765/docs) is available while the app runs. The API provides `GET /api/status`, `GET /api/session`, `POST /api/chat`, `GET /api/jobs/{job_id}` and `DELETE /api/session`.

### External services

The bundled launcher targets this Apple Silicon Mac. To use your own services, install the Python requirements in a Python 3.13 environment and run `python scripts/download_models.py` to populate the local model directory. Set `DATABASE_URL` to a PostgreSQL database with pgvector 0.8+ available, and `PLANNER_URL` to a compatible chat completions base ending in `/v1`. `PLANNER_MODEL` selects the model alias. Run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8765`. The planner must support JSON-schema-constrained output. Set `AUTO_SYNC=0` to disable background ingestion.

The included configuration serves one local workstation. The launcher's services bind to loopback or a private Unix socket. No application or message is sent to employers.
