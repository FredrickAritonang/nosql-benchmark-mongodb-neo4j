# Benchmark Analysis & Validation Notes

*Author:* Jody Alfonso Siahaan (iss24039@students.del.ac.id)  
*Repository:* nosql-benchmark-mongodb-neo4j

## 1. Summary of Empirical Findings (100,000 Records, 3 Repetitions)
- *Point & Document Operations (MongoDB Advantage):* MongoDB outperformed Neo4j by ~2.5x on read_by_key (2.40 ms vs 6.08 ms), ~6.5x on filter (3.26 ms vs 21.10 ms), and ~3.7x on update (2.26 ms vs 8.36 ms) due to direct B-tree index lookups and single-document locality.
- *Aggregation Workload (Neo4j Advantage):* Neo4j achieved ~30% lower mean latency on aggregate (139 ms vs 198 ms).
- *Graph Traversal Break-Even Point:* MongoDB was ~2x faster at traverse_2hop (3.16 ms vs 6.39 ms), whereas at traverse_3hop Neo4j reached parity/slight edge (5.02 ms vs 5.57 ms) as index-free adjacency offset per-query Bolt protocol overhead.
- *Bulk Load & Memory Footprint:* Neo4j required 64.6 s (vs 2.7 s in MongoDB) because it constructed ~500,000 explicit CITES relationships alongside 100,000 nodes. Higher Neo4j RAM usage reflects upfront JVM heap allocation.

## 2. Data Integrity & Reproducibility Verification
- Verified that traverse_2hop (14,959 paths) and traverse_3hop (75,711 paths) returned identical counts across both engines before timing metrics were analyzed.
- Confirmed isolation of Docker containers (mongo:7.0.50 on host port 27018 and neo4j:5.26.35-community) with equalized 1 GB cache limits (mem_limit: 2g).
n---
*Verified by Jody Alfonso Siahaan (JodySiahaan).*
