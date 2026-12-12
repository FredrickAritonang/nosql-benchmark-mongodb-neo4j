# MongoDB vs Neo4j benchmark (Group 18 – 12S3102 Basis Data Lanjut)

Reproducible benchmark for the JICSA paper / task report. **All numbers in the paper must come from
your own runs of this kit** – nothing here is pre-filled.

## Requirements
Docker (+ compose v2), Python 3.10+, ≥ 8 GB RAM free. Each engine is limited to 4 GB (`docker-compose.yml`).

## Run
```bash
./run_all.sh 100000 3      # 100k papers (+ ~500k citation edges), 3 repetitions, fresh containers each time
```
Outputs: `results/*_rep*.json` (raw), `results/summary_*.csv`, `results/fig_*.png` (300 dpi, ready for the paper).
Record your hardware (CPU, RAM, SSD, OS), Docker version and the exact image tags printed in the JSON `version` field.

## Dataset (identical for both engines, seed 42)
Synthetic citation corpus: `id, title, abstract(40 tokens), year, category, score, reviewed` + directed `cites` edges
(5 per paper, pointing to older papers). MongoDB stores edges embedded as `cites: [ids]`; Neo4j stores
`(:Paper)-[:CITES]->(:Paper)`. Swap `generate()` in `benchmark/common.py` for a real corpus
(e.g. arXiv/OpenAlex metadata + embeddings) if you want a more AI-realistic dataset – keep both engines on the same data.

## Operations (each reported as throughput, mean, p95, p99; mean ± std over reps)
bulk load · read by key (10k) · filter on (category, year) (500) · aggregation group-by (20) ·
update (10k) · 2-hop and 3-hop traversal (500 each; `$graphLookup` vs Cypher variable-length path).
Storage (MB) and memory (`docker stats`, after load / after workload) are also recorded.
`analyze.py` checks that both engines return identical traversal results (correctness before speed).

## Fairness decisions (state them in the paper)
Same host and Docker memory limit · caches sized equally (WiredTiger 2 GB ≈ Neo4j heap 1 GB + page cache 1 GB) ·
secondary index created before load in both · single client thread, same driver-side batching (5000) ·
warm-up of 500 reads · fresh volumes per repetition · Community editions only.

## Optional extensions
Vector search (Neo4j 5.11+ vector index vs MongoDB Atlas Vector Search) is **not** included: it needs an Atlas
deployment or a version-specific feature check. Add it as a separate experiment and report recall@k if you do.
