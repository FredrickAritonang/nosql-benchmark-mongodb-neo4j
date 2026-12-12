import argparse, time
import numpy as np
from neo4j import GraphDatabase
from common import *

p = argparse.ArgumentParser()
p.add_argument("--uri", default="bolt://localhost:7687")
p.add_argument("--auth", default="neo4j:benchmark123")
p.add_argument("--n", type=int, default=100_000)
p.add_argument("--rep", type=int, default=1)
p.add_argument("--batch", type=int, default=5000)
a = p.parse_args()

user, pw = a.auth.split(":")
driver = GraphDatabase.driver(a.uri, auth=(user, pw))
s = driver.session()
rng = np.random.default_rng(SEED + 1)   # same seed => same random ids as the MongoDB run
res = {"db": "neo4j", "rep": a.rep, "n_records": a.n, "ops": {}}
res["version"] = s.run("CALL dbms.components() YIELD versions RETURN versions[0] AS v").single()["v"]

s.run("MATCH (n) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 10000 ROWS").consume()
s.run("CREATE CONSTRAINT paper_id IF NOT EXISTS FOR (p:Paper) REQUIRE p.id IS UNIQUE").consume()
s.run("CREATE INDEX paper_cat_year IF NOT EXISTS FOR (p:Paper) ON (p.category, p.year)").consume()
s.run("CALL db.awaitIndexes()").consume()

nodes, cites = generate(a.n)
edges = [{"s": i, "t": t} for i, ts in enumerate(cites) for t in ts]


def batches(xs):
    for i in range(0, len(xs), a.batch):
        yield xs[i:i + a.batch]


t0 = time.perf_counter()
for b in batches(nodes):
    s.execute_write(lambda tx, b=b: tx.run("UNWIND $rows AS r CREATE (p:Paper) SET p = r", rows=b).consume())
for b in batches(edges):
    s.execute_write(lambda tx, b=b: tx.run(
        "UNWIND $rows AS r MATCH (a:Paper {id:r.s}) MATCH (b:Paper {id:r.t}) CREATE (a)-[:CITES]->(b)",
        rows=b).consume())
load = time.perf_counter() - t0
res["bulk_load"] = {"seconds": load, "records_per_s": a.n / load, "relationships": len(edges)}
res["mem_after_load_mb"] = container_mem_mb("bench-neo4j")

ids = lambda k: rng.integers(0, a.n, size=k).tolist()
for i in ids(N_WARMUP):
    s.run("MATCH (p:Paper {id:$id}) RETURN p", id=i).single()

res["ops"]["read_by_key"] = timed(
    lambda i: s.run("MATCH (p:Paper {id:$id}) RETURN p", id=i).single(), ids(N_READ))
cats = [CATEGORIES[j] for j in rng.integers(0, len(CATEGORIES), size=N_FILTER)]
res["ops"]["filter"] = timed(lambda c: list(s.run(
    "MATCH (p:Paper) WHERE p.category=$c AND p.year>=2020 RETURN p LIMIT 100", c=c)), cats, warm=20)
res["ops"]["aggregate"] = timed(lambda _: list(s.run(
    "MATCH (p:Paper) RETURN p.category AS c, count(*) AS n, avg(p.year) AS avg_year")), range(N_AGG), warm=3)
upd = ids(N_UPDATE)
res["ops"]["update"] = timed(lambda i: s.run(
    "MATCH (p:Paper {id:$id}) SET p.reviewed=true, p.score=0.5", id=i).consume(), upd, warm=100)

starts = ids(N_TRAV)
for depth in (2, 3):
    counts = []
    q = f"MATCH (p:Paper {{id:$id}})-[:CITES*1..{depth}]->(q) RETURN count(DISTINCT q) AS n"
    for i in starts[:20]:          # untimed warm-up (query plan cache, page cache)
        s.run(q, id=i).single()
    res["ops"][f"traverse_{depth}hop"] = timed(
        lambda i: counts.append(s.run(q, id=i).single()["n"]), starts)
    res[f"checksum_{depth}hop"] = int(sum(counts))
res["mem_after_workload_mb"] = container_mem_mb("bench-neo4j")

# Storage: Community Edition has no manual checkpoint, so restart gracefully (which flushes
# the page cache to the store files) and measure the on-disk store afterwards.
import subprocess
subprocess.run(["docker", "restart", "-t", "120", "bench-neo4j"], capture_output=True)
time.sleep(5)
for _ in range(60):
    st = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", "bench-neo4j"],
                        capture_output=True, text=True).stdout.strip()
    if st == "healthy":
        break
    time.sleep(3)
res["storage_mb"] = container_disk_mb("bench-neo4j", "/data/databases/neo4j")
save(res, "neo4j", a.rep)
print("Neo4j done:", res["bulk_load"])
