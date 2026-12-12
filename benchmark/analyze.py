"""Aggregate results/*.json -> results/summary.csv + figures (mean +/- std over repetitions)."""
import glob, json
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rows, meta = [], []
for f in sorted(glob.glob("results/*_rep*.json")):
    r = json.load(open(f))
    meta.append({"db": r["db"], "rep": r["rep"], "version": r["version"],
                 "bulk_s": r["bulk_load"]["seconds"], "storage_mb": r["storage_mb"],
                 "mem_after_load_mb": r["mem_after_load_mb"],
                 "mem_after_workload_mb": r["mem_after_workload_mb"],
                 "chk2": r["checksum_2hop"], "chk3": r["checksum_3hop"]})
    for op, m in r["ops"].items():
        rows.append({"db": r["db"], "rep": r["rep"], "op": op, **m})
ops, meta = pd.DataFrame(rows), pd.DataFrame(meta)
if ops.empty:
    raise SystemExit("No result files found in results/. Run the benchmarks first.")

for k in ("chk2", "chk3"):   # correctness check: both engines must return the same traversal results
    per_db = meta.groupby("db")[k].first()
    print(f"traversal {k} identical across DBs:", per_db.nunique() == 1, dict(per_db))

summ = ops.groupby(["op", "db"])[["throughput_ops_s", "mean_ms", "p95_ms", "p99_ms"]].agg(["mean", "std"])
summ.to_csv("results/summary_ops.csv")
msumm = meta.groupby("db")[["bulk_s", "storage_mb", "mem_after_load_mb", "mem_after_workload_mb"]].agg(["mean", "std"])
msumm.to_csv("results/summary_load_storage_memory.csv")
print(summ.round(3).to_string()); print(msumm.round(2).to_string())

order = [o for o in ["read_by_key", "filter", "aggregate", "update", "traverse_2hop", "traverse_3hop"]
         if o in set(ops.op)]
for metric, title, fn in [("mean_ms", "Mean latency (ms, log scale)", "fig_latency_mean.png"),
                          ("p99_ms", "p99 latency (ms, log scale)", "fig_latency_p99.png"),
                          ("throughput_ops_s", "Throughput (ops/s, log scale)", "fig_throughput.png")]:
    g = ops.groupby(["op", "db"])[metric].agg(["mean", "std"]).reset_index()
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    w = 0.38
    for j, db in enumerate(sorted(g.db.unique())):
        d = g[g.db == db].set_index("op").reindex(order)
        ax.bar([x + (j - 0.5) * w for x in range(len(order))], d["mean"], w,
               yerr=d["std"].fillna(0), capsize=2, label=db)
    ax.set_xticks(range(len(order))); ax.set_xticklabels(order, rotation=20, ha="right", fontsize=8)
    ax.set_yscale("log"); ax.set_ylabel(title, fontsize=8); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(f"results/{fn}", dpi=300); plt.close(fig)
print("figures written to results/")
