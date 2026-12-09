# RAG Evaluation Report / RAG検索精度評価レポート

- **Execution Mode**: Mock Embeddings (`MOCK_LLM=true`)
- **Dataset**: `backend/eval/dataset.json` (20 queries: 12 JA factual, 4 EN cross-lingual, 2 RBAC isolation, 2 out-of-scope)
- **Fusion Formula**: Reciprocal Rank Fusion (`score = 1/(60 + rank_vec) + 1/(60 + rank_kw)`)

## Benchmark Comparison Table

| Configuration | Chunks | Hit Rate@5 | MRR@5 | RBAC Leakage | Avg Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Config A: Vector-only (500/80) | 13 | 62.5% | 0.315 | 0.0% | 5.57 ms |
| Config B: Hybrid RRF (300/50) | 20 | 87.5% | 0.641 | 0.0% | 9.19 ms |
| Config C: Hybrid RRF (500/80) | 13 | 75.0% | 0.544 | 0.0% | 7.18 ms |

## Key Observations

1. **RBAC Isolation**: All configurations achieved **0.0% RBAC Leakage** across cross-department queries (`tanaka@demo.jp` [IT] querying `hr_salary_grade.md` [HR]), confirming enforcement at the retrieval query layer prior to ranking.
2. **Hybrid RRF vs Vector-only**: Combining `pg_trgm` trigram/keyword matching with vector similarity improves Hit Rate@5 and MRR@5 on Japanese policy terms, Kanji compounds, and numeric thresholds.
3. **Chunk Size Trade-off**: `chunk_size=500, overlap=80` (Config C) preserves full Japanese policy clauses without fragmenting multi-condition rules, while keeping chunk count and retrieval latency compact.
