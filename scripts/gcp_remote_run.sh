#!/usr/bin/env bash
# Runs ON the VM: install Ollama + deps, run tests, SLM benchmarks and the full agent with a real local SLM.
set -uo pipefail
cd ~/agent || exit 1
export PYTHONUNBUFFERED=1
LOG=~/agent/results/gcp_run.log; mkdir -p results/runs; exec > >(tee -a "$LOG") 2>&1
echo "== $(date -u) start on $(hostname), $(nproc) vCPU"
sudo apt-get update -qq && sudo apt-get install -y -qq python3-venv python3-pip curl zstd >/dev/null
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl start ollama || (ollama serve >/tmp/ollama.log 2>&1 &)
sleep 5
ollama pull qwen2.5:3b
ollama pull llama3.2:3b
python3 -m venv .venv && source .venv/bin/activate
pip install -q -r requirements.txt
python -m playwright install --with-deps chromium >/dev/null
echo "== tests";                 python -m pytest -q tests
for m in qwen2.5:3b llama3.2:3b; do
  for p in v2 v1; do
    echo "== SLM benchmark $m $p"; time python scripts/benchmark_slm.py --llm ollama --model $m --n 25 --prompt $p
  done
done
echo "== agent, sim table, qwen";      time python scripts/run_agent.py --env sim --llm ollama --model qwen2.5:3b --hands 150 --seed 11 --fresh-memory
echo "== agent, web table in Chromium, qwen"; time python scripts/run_agent.py --env browser --headless --llm ollama --model qwen2.5:3b --hands 60 --seed 21 --fresh-memory
echo "== agent, sim table, llama";    time python scripts/run_agent.py --env sim --llm ollama --model llama3.2:3b --hands 150 --seed 11 --fresh-memory
echo "== agent, sim table, code only (same seed)"; time python scripts/run_agent.py --env sim --llm none --hands 150 --seed 11 --fresh-memory
echo "== public site 247freepoker.com, code only"; time timeout 1200 python scripts/run_agent.py --env 247 --headless --llm none --hands 40 --fresh-memory
echo "== public site 247freepoker.com, qwen"; time timeout 1500 python scripts/run_agent.py --env 247 --headless --llm ollama --model qwen2.5:3b --hands 40 --fresh-memory
echo "== analysis"; python scripts/analyze_runs.py results/runs --out results/analysis
ollama list > results/ollama_models.txt 2>&1; lscpu > results/vm_cpu.txt 2>&1; free -h >> results/vm_cpu.txt
echo "== $(date -u) done"
touch ~/DONE
