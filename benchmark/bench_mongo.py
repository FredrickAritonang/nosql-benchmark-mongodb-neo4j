import argparse, time
import numpy as np
from pymongo import MongoClient
from common import *

p = argparse.ArgumentParser()
p.add_argument("--uri", default="mongodb://localhost:27018")
p.add_argument("--n", type=int, default=100_000)
p.add_argument("--rep", type=int, default=1)
p.add_argument("--batch", type=int, default=5000)
a = p.parse_args()

client = MongoClient(a.uri)

# Safety check: make sure we are talking to the benchmark container and not another MongoDB on this machine.
import subprocess
_cont = subprocess.run(["docker", "exec", "bench-mongo", "hostname"], capture_output=True, text=True).stdout.strip()
_srv = client.admin.command("serverStatus")["host"].split(":")[0]
if _cont and _cont != _srv:
    raise SystemExit(f"STOP: connected MongoDB host '{_srv}' is not the bench-mongo container '{_cont}'. Check ports/local MongoDB.")
client.drop_database("bench")
col = client.bench.papers
rng = np.random.default_rng(SEED + 1)
res = {"db": "mongodb", "rep": a.rep, "n_records": a.n,
       "version": client.server_info()["version"], "ops": {}}

nodes, cites = generate(a.n)
docs = [dict(n, _id=n["id"], cites=cites[n["id"]]) for n in nodes]
for d in docs:
    del d["id"]

# indexes created BEFORE the load for both engines (same policy)
col.create_index([("category", 1), ("year", 1)])
t0 = time.perf_counter()
for i in range(0, len(docs), a.batch):
    col.insert_many(docs[i:i + a.batch], ordered=False)
load = time.perf_counter() - t0
res["bulk_load"] = {"seconds": load, "records_per_s": a.n / load}
res["mem_after_load_mb"] = container_mem_mb("bench-mongo")

ids = lambda k: rng.integers(0, a.n, size=k).tolist()
[col.find_one({"_id": i}) for i in ids(N_WARMUP)]  # warm-up

res["ops"]["read_by_key"] = timed(lambda i: col.find_one({"_id": i}), ids(N_READ))
cats = [CATEGORIES[j] for j in rng.integers(0, len(CATEGORIES), size=N_FILTER)]
res["ops"]["filter"] = timed(
    lambda c: list(col.find({"category": c, "year": {"$gte": 2020}}).limit(100)), cats, warm=20)
res["ops"]["aggregate"] = timed(
    lambda _: list(col.aggregate([{"$group": {"_id": "$category", "n": {"$sum": 1},
                                                "avg_year": {"$avg": "$year"}}}])), range(N_AGG), warm=3)
upd = ids(N_UPDATE)
res["ops"]["update"] = timed(
    lambda i: col.update_one({"_id": i}, {"$set": {"reviewed": True, "score": 0.5}}), upd, warm=100)


def hops(depth, i):
    r = list(col.aggregate([
        {"$match": {"_id": i}},
        {"$graphLookup": {"from": "papers", "startWith": "$cites", "connectFromField": "cites",
                          "connectToField": "_id", "as": "r", "maxDepth": depth - 1}},
        {"$project": {"n": {"$size": "$r"}}}]))
    return r[0]["n"]


starts = ids(N_TRAV)
for depth in (2, 3):
    counts = []
    for i in starts[:20]:          # untimed warm-up
        hops(depth, i)
    res["ops"][f"traverse_{depth}hop"] = timed(lambda i: counts.append(hops(depth, i)), starts)
    res[f"checksum_{depth}hop"] = int(sum(counts))   # must equal Neo4j's value
res["mem_after_workload_mb"] = container_mem_mb("bench-mongo")
client.admin.command("fsync")     # force a checkpoint so WiredTiger size statistics are current
stats = client.bench.command("dbstats")
res["storage_mb"] = (stats["storageSize"] + stats["indexSize"]) / 2**20
save(res, "mongodb", a.rep)
print("MongoDB done:", res["bulk_load"])
