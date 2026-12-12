# Windows PowerShell version of run_all.sh
# Usage:  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 10000 1
param([int]$N = 100000, [int]$Reps = 3)

function Wait-Healthy($name) {
    while ($true) {
        $s = docker inspect -f '{{.State.Health.Status}}' $name 2>$null
        if ($s -eq "healthy") { break }
        Start-Sleep -Seconds 3
    }
}
function Check($what) {
    if ($LASTEXITCODE -ne 0) { throw "FAILED: $what (exit code $LASTEXITCODE)" }
}

python -m pip install -q -r benchmark/requirements.txt
Check "pip install"

for ($r = 1; $r -le $Reps; $r++) {
    Write-Host "=== repetition $r/$Reps ==="
    docker compose down -v 2>$null | Out-Null
    docker compose up -d
    Check "docker compose up"
    Wait-Healthy "bench-mongo"
    Wait-Healthy "bench-neo4j"
    python benchmark/bench_mongo.py --n $N --rep $r
    Check "bench_mongo.py"
    python benchmark/bench_neo4j.py --n $N --rep $r
    Check "bench_neo4j.py"
}
docker compose down
python benchmark/analyze.py
Check "analyze.py"
