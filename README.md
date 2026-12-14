# MongoDB vs Neo4j benchmark (Group 18 – 12S3102 Basis Data Lanjut, Institut Teknologi Del)

Reproducible single-node benchmark that accompanies the JICSA-format paper and the task report
*"Document versus Property-Graph Databases for AI Workloads"*.

Authors: Fredrick Laurensius Aritonang, Jody Alfonso Siahaan.

All results in `results/` were produced by running the scripts in this repository on the authors' laptop.
Nothing is pre-filled or simulated.

## Environment used for the reported results

| Item | Value |
|---|---|
| CPU / RAM / storage | 13th Gen Intel Core i5-1335U (10 cores, 12 threads) · 8 GB DDR4-3200 · NVMe SSD |
| OS / container runtime | Windows 11 (build 10.0.26300) · Docker Engine 29.10.1, Compose 5.8.1 · WSL 2 backend |
| MongoDB | image `mongo:7.0` → server **7.0.50** |
| Neo4j | image `neo4j:5-community` → server **5.26.35** (Community Edition) |
| Client | Python 3.14.4 · PyMongo 4.20.3 · neo4j driver 6.4.1 |

## Requirements
Docker Desktop (Compose v2), Python 3.10+, about 8 GB RAM (close browsers and other heavy applications first).
Each database container is limited to **2 GB**.

## Run

Windows (PowerShell), from this folder:
```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 100000 3
```
Linux / macOS / Git Bash:
```bash
./run_all.sh 100000 3
```
Arguments: number of papers (≥ 100,000 required by the assignment) and number of repetitions (3).
Each repetition starts from freshly created containers and volumes.
A quick smoke test: `run_all.ps1 10000 1`.

Outputs in `results/`:
- `mongodb_rep*.json`, `neo4j_rep*.json` – raw measurements per repetition (including server versions)
- `summary_ops.csv`, `summary_load_storage_memory.csv` – mean and standard deviation over repetitions
- `fig_latency_mean.png`, `fig_latency_p99.png`, `fig_throughput.png` – figures

## Dataset (identical for both engines, seed 42)
Synthetic citation corpus: 100,000 papers (`id, title, abstract (40 tokens), year, category, score, reviewed`) and
about 500,000 directed `cites` relationships (5 per paper, pointing to older papers).
MongoDB stores the edges embedded as `cites: [ids]`; Neo4j stores `(:Paper)-[:CITES]->(:Paper)`.
Replace `generate()` in `benchmark/common.py` to use a real corpus (keep both engines on the same data).

## Workloads (single client thread; throughput, mean, p95, p99; mean ± SD over repetitions)
| Workload | n per run | MongoDB | Neo4j (Cypher) |
|---|---|---|---|
| Bulk load | 1 | `insert_many`, batches of 5,000 | `UNWIND` batches of 5,000 (nodes, then relationships) |
| Read by key | 10,000 | `find_one({_id})` | `MATCH (p:Paper {id:$id}) RETURN p` |
| Filter on (category, year) | 500 | `find(...).limit(100)` | `MATCH ... WHERE ... RETURN p LIMIT 100` |
| Aggregation | 20 | `$group` by category | `RETURN p.category, count(*), avg(p.year)` |
| Update | 10,000 | `update_one` with `$set` | `SET p.reviewed=true, p.score=0.5` |
| 2- and 3-hop traversal | 500 each | `$graphLookup` | `-[:CITES*1..d]->` with `count(DISTINCT q)` |

Storage (MB) and container memory (`docker stats`, after load and after the workload) are also recorded.
`analyze.py` checks that both engines return **identical traversal results** before any timing is interpreted.

## Fairness decisions
- Same host and same Docker memory limit (2 GB per container).
- Cache budgets set equal: WiredTiger cache 1 GB ≈ Neo4j heap 512 MB + page cache 512 MB.
- Same secondary index (category, year) created before loading in both engines.
- Same client-side batching (5,000), 500 warm-up reads, and per-workload warm-up before timing.
- Fresh containers and volumes for every repetition; Community editions only.

## Known limitations
- Single node and single client thread; no clustering, sharding or concurrency tests.
- Synthetic data; MongoDB embeds edges while Neo4j stores relationships, so load time and storage are not like for like.
- Storage is measured differently (`dbStats` for MongoDB, store-file size for Neo4j after a graceful restart).
- Vector search is **not** included (Neo4j vector index vs MongoDB Atlas Vector Search needs a separate experiment).

## Note on ports
MongoDB is published on host port **27018** (not 27017) so that a MongoDB installed on the same machine is never
used by accident. `bench_mongo.py` also verifies that it is connected to the `bench-mongo` container and stops otherwise.
An earlier run that had accidentally connected to a locally installed MongoDB was discarded; all reported results
come from the container-based runs after this fix.

---
*Verified by Fredrick Laurensius Aritonang & Jody Alfonso Siahaan.*
