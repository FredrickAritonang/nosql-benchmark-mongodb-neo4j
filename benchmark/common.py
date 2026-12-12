"""Shared dataset generator, statistics and docker helpers (identical for both databases)."""
import json, re, subprocess, time
import numpy as np

CATEGORIES = ["cs.AI", "cs.DB", "cs.LG", "cs.CL", "cs.CV", "cs.IR", "cs.SE", "cs.DC"]

# Workload sizes (same for both engines)
N_WARMUP, N_READ, N_FILTER, N_AGG, N_UPDATE, N_TRAV = 500, 10_000, 500, 20, 10_000, 500
SEED = 42


def generate(n, out_degree=5, seed=SEED):
    """Synthetic citation corpus: n papers + a directed 'cites' graph (edges point to older papers).
    Deterministic for a given seed, so MongoDB and Neo4j load exactly the same data."""
    rng = np.random.default_rng(seed)
    vocab = np.array([f"term{i}" for i in range(800)])
    nodes, cites = [], []
    years = rng.integers(2000, 2026, size=n)
    cats = rng.integers(0, len(CATEGORIES), size=n)
    for i in range(n):
        words = rng.choice(vocab, size=40)
        nodes.append({
            "id": i,
            "title": " ".join(words[:8]),
            "abstract": " ".join(words),
            "year": int(years[i]),
            "category": CATEGORIES[cats[i]],
            "score": float(rng.random()),
            "reviewed": False,
        })
        if i == 0:
            t = []
        elif i <= 10:
            t = rng.choice(i, size=min(out_degree, i), replace=False).tolist()
        else:
            t = np.unique(rng.integers(0, i, size=out_degree * 2))
            rng.shuffle(t)
            t = t[:out_degree].tolist()
        cites.append(t)
    return nodes, cites


def summarize(latencies_s, wall_s):
    a = np.array(latencies_s) * 1000.0
    return {
        "n": int(a.size),
        "throughput_ops_s": float(a.size / wall_s),
        "mean_ms": float(a.mean()),
        "p95_ms": float(np.percentile(a, 95)),
        "p99_ms": float(np.percentile(a, 99)),
    }


def timed(fn, items, warm=0):
    """Run fn(item) for every item, return per-call latencies and total wall time.
    The first `warm` items are executed once, untimed, to warm caches and query plans."""
    items = list(items)
    for it in items[:warm]:
        fn(it)
    lat = []
    t0 = time.perf_counter()
    for it in items:
        s = time.perf_counter()
        fn(it)
        lat.append(time.perf_counter() - s)
    return summarize(lat, time.perf_counter() - t0)


def _sh(args):
    """Run a command given as a list (no shell), so quoting behaves the same on Windows, macOS and Linux."""
    return subprocess.run(args, capture_output=True, text=True).stdout.strip()


def container_mem_mb(name):
    """Memory sample from `docker stats` (MiB)."""
    out = _sh(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", name])
    m = re.match(r"([\d.]+)\s*([KMG]i?B)", out)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2)
    return v * {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "KB": 1 / 1024, "MB": 1, "GB": 1024}[u]


def container_disk_mb(name, path):
    out = _sh(["docker", "exec", name, "du", "-sk", path])
    return int(out.split()[0]) / 1024 if out else None


def save(result, db, rep):
    import os
    os.makedirs("results", exist_ok=True)
    with open(f"results/{db}_rep{rep}.json", "w") as f:
        json.dump(result, f, indent=2)
