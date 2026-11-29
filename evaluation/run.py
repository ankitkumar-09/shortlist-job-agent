"""Compare all three retrieval modes against the same frozen jobs and labels."""
import json
import math
from pathlib import Path
from app.db import connect, initialize
from app.embedding import encode
from app.models import Preferences
from app.search import lookup
from app.sync import store_board

HERE = Path(__file__).resolve().parent


def metrics(ids, grades):
    gains = [grades.get(i, 0) for i in ids[:5]]
    def dcg(values):
        return sum((2**grade - 1) / math.log2(rank + 2) for rank, grade in enumerate(values))
    ideal = dcg(sorted(grades.values(), reverse=True)[:5])
    return {"precision_at_5": sum(g > 0 for g in gains)/5, "ndcg_at_5": dcg(gains)/ideal if ideal else 0}


def main():
    corpus = json.loads((HERE / "corpus.json").read_text())
    queries = json.loads((HERE / "queries.json").read_text())
    ids = {job["id"] for job in corpus}
    assert all(set(q["relevance"]) <= ids for q in queries)
    initialize()
    vectors = encode([q["query"] for q in queries])
    with connect() as conn:
        # A session-local table shadows the live index and vanishes at disconnect.
        conn.execute("CREATE TEMP TABLE jobs (LIKE public.jobs INCLUDING ALL) ON COMMIT DROP")
        for board in sorted({r["board"] for r in corpus}):
            jobs = [dict(r, source_updated=r["retrieved_at"]) for r in corpus if r["board"] == board]
            store_board(conn, board, jobs)
            for job in jobs:
                conn.execute("UPDATE jobs SET company=%s WHERE id=%s", (job["company"], job["id"]))
        detail = []
        for query, vector in zip(queries, vectors, strict=True):
            modes = {}
            for mode in ("keyword","vector","hybrid"):
                candidates = lookup(conn, Preferences(query=query["query"]), mode, vector)
                ranked = [c["id"] for c in candidates]
                modes[mode] = {**metrics(ranked, query["relevance"]), "ids": ranked}
            detail.append({"id": query["id"], "modes": modes})
    summary = {mode: {metric: round(sum(d["modes"][mode][metric] for d in detail)/len(detail), 4)
                      for metric in ("precision_at_5","ndcg_at_5")} for mode in ("keyword","vector","hybrid")}
    result = {"postings": len(corpus), "queries": len(queries), "summary": summary, "per_query": detail}
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
