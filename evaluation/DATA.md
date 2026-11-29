# Frozen retrieval benchmark

The snapshot contains 47 English-language job postings from 12 employers, retrieved on November 29, 2026. It covers software engineering, infrastructure, AI research, analytics, product, design, finance and technical support. The corpus includes student and experienced roles. Each entry retains its board token, posting ID, advertised location, title and employer posting URL. The description is an assistant-written factual summary of that particular posting. The location field preserves the employer's wording, including cases where a board provides only a work arrangement. A posting may have closed since collection. [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html#retrieve-a-job)

## Where the labels come from

The assistant browsed employer boards, selected roles with related responsibilities, read their individual job descriptions, wrote 30 candidate-style queries, and assigned relevance grades before running any retrieval method. The queries and judgments are assistant-curated. They have no candidate click, application, recruiter or hiring-outcome data behind them.

Each row in `queries.json` has a query ID, a text query and a mapping from document ID to grade. Identifiers such as `mongodb:8258279` distinguish postings across boards. Grades cover the entire frozen pool by the following convention.

- **2, strong.** The role directly addresses the requested work and any explicit requirement for a location or internship.
- **1, partial.** The role covers a related responsibility or only part of the requested specialty. A role that conflicts with a stated required location or internship type receives zero.
- **0, irrelevant.** Every corpus ID absent from the query’s relevance mapping receives this grade.

For example, the vector-search query grades Elastic's vector-engineering role 2. The consulting role that tunes customers' search installations receives 1. The graphics internship using vector shapes receives 0.

## Interpreting a score

There are 42 strong and 31 partial judgments across the 30 queries. Counting either grade as relevant, even an ideal ranker tops out at a mean Precision@5 of 0.487 because many queries have fewer than five relevant postings. Graded nDCG@5 instead compares the ordering to the best possible ordering for each query.

The fixed inputs allow repeated comparisons without employer postings changing underneath the experiment. This small, deliberately selected pool emphasizes known matches and nearby alternatives. Its short paraphrases remove much of the repetition and boilerplate that the live index must handle. Treat results as regression measurements within this pool. Before claiming candidate-facing relevance, collect independent judgments on fresh queries and the full descriptions. Use separate conversational and ingestion tests for follow-up memory, location eligibility and listing freshness.
