#!/usr/bin/env bash
# Second pass, run directly in Google Cloud Shell (4 vCPU, 16 GB): Ollama + Qwen 2.5 3B / Llama 3.2 3B on CPU.
# Assumes /tmp/venv (pip install -r requirements.txt; playwright install --with-deps chromium) and
# `OLLAMA_MODELS=/tmp/ollama ollama serve` are already up. Results go to $OUT.
set -uo pipefail
cd ~/agent && . /tmp/venv/bin/activate
export OLLAMA_MODELS=/tmp/ollama PYTHONUNBUFFERED=1
OUT=${OUT:-~/tablesense-poker-results/results/pass2}; mkdir -p "$OUT/runs"
LOG=$OUT/run.log; exec > >(tee -a "$LOG") 2>&1
echo "== $(date -u) pass 2 on $(hostname), $(nproc) vCPU"
ollama list
echo "== 247freepoker.com live, code only, 40 hands"
time timeout 1800 python scripts/run_agent.py --env 247 --headless --llm none --hands 40 --fresh-memory \
  --memory /tmp/m1.sqlite --outdir "$OUT/runs" &
P1=$!
echo "== SLM benchmark qwen2.5:3b v2 (with option-key normalisation)"
time python scripts/benchmark_slm.py --llm ollama --model qwen2.5:3b --n 25 --prompt v2 --out "$OUT/slm_benchmark_qwen2.5_3b_v2.json"
wait $P1
echo "== 247freepoker.com live, qwen2.5:3b, 40 hands"
time timeout 3000 python scripts/run_agent.py --env 247 --headless --llm ollama --model qwen2.5:3b --hands 40 \
  --fresh-memory --memory /tmp/m2.sqlite --outdir "$OUT/runs"
echo "== sim, qwen2.5:3b, seed 11, 150 hands"
time python scripts/run_agent.py --env sim --llm ollama --model qwen2.5:3b --hands 150 --seed 11 --fresh-memory \
  --memory /tmp/m3.sqlite --outdir "$OUT/runs"
ollama pull llama3.2:3b
echo "== sim, llama3.2:3b, seed 11, 150 hands"
time python scripts/run_agent.py --env sim --llm ollama --model llama3.2:3b --hands 150 --seed 11 --fresh-memory \
  --memory /tmp/m4.sqlite --outdir "$OUT/runs"
echo "== analysis"; python scripts/analyze_runs.py "$OUT/runs" --out "$OUT/analysis"
echo "== $(date -u) done"; touch "$OUT/DONE"
