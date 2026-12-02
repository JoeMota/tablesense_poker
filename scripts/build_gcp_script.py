"""Build scripts/gcp_cloudshell_run.sh: a single file to paste/run in Google Cloud Shell. It embeds
this folder as a base64 tarball, creates one e2-standard-8 VM, runs scripts/gcp_remote_run.sh on it,
copies results back, and deletes the VM (also on error or Ctrl-C)."""
import base64, io, os, tarfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP = {".venv", "__pycache__", ".pytest_cache", "runs", "screens"}
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as tar:
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for f in files:
            if f.endswith((".sqlite", ".pyc")) or f == "gcp_cloudshell_run.sh":
                continue
            p = os.path.join(d, f)
            tar.add(p, arcname=os.path.relpath(p, ROOT))
b64 = base64.b64encode(buf.getvalue()).decode()
remote = open(os.path.join(ROOT, "scripts", "gcp_remote_run.sh")).read()
script = f'''#!/usr/bin/env bash
# TableSense Poker on Google Cloud. Run in Cloud Shell:  bash gcp_cloudshell_run.sh
# Creates ONE e2-standard-8 VM (8 vCPU, 32 GB, about $0.27/hour), runs the tests, the SLM benchmarks and
# the full agent with real local SLMs (Ollama), copies results to ./tablesense-poker-results/, then
# DELETES the VM (also on error or Ctrl-C). Typical runtime 60-90 minutes.
set -euo pipefail
ZONE=${{ZONE:-us-central1-a}}; VM=${{VM:-tablesense-poker}}; TYPE=${{TYPE:-e2-standard-8}}
PROJECT=$(gcloud config get-value project 2>/dev/null)
[ -n "$PROJECT" ] || {{ echo "No project set. Run: gcloud config set project YOUR_PROJECT_ID"; exit 1; }}
echo "Project $PROJECT, zone $ZONE, VM $VM ($TYPE)"
gcloud services enable compute.googleapis.com --project "$PROJECT"
WORK=$(mktemp -d)
echo "{b64}" | base64 -d > "$WORK/agent.tgz"
cat > "$WORK/remote_run.sh" <<'REMOTE'
{remote}
REMOTE
cleanup() {{ echo "Deleting VM $VM ..."; gcloud compute instances delete "$VM" --zone "$ZONE" --quiet || true; }}
trap cleanup EXIT
# --max-run-duration: Google deletes the VM by itself after 3 hours even if this shell disconnects.
gcloud compute instances create "$VM" --zone "$ZONE" --machine-type "$TYPE" \\
  --image-family debian-12 --image-project debian-cloud --boot-disk-size 40GB --labels purpose=tablesense-poker \\
  --max-run-duration=3h --instance-termination-action=DELETE
for i in $(seq 1 30); do gcloud compute ssh "$VM" --zone "$ZONE" --quiet --command true 2>/dev/null && break; sleep 10; done
gcloud compute ssh "$VM" --zone "$ZONE" --quiet --command "mkdir -p ~/agent"
gcloud compute scp "$WORK/agent.tgz" "$WORK/remote_run.sh" "$VM":~/ --zone "$ZONE" --quiet
# run detached on the VM so a dropped ssh/Cloud Shell connection does not stop it; poll for ~/DONE
gcloud compute ssh "$VM" --zone "$ZONE" --quiet --command "tar -xzf ~/agent.tgz -C ~/agent && (nohup bash ~/remote_run.sh > ~/run.out 2>&1 &)"
until gcloud compute ssh "$VM" --zone "$ZONE" --quiet --command "test -f ~/DONE" 2>/dev/null; do
  gcloud compute ssh "$VM" --zone "$ZONE" --quiet --command "grep '^== ' ~/agent/results/gcp_run.log | tail -1" 2>/dev/null || true
  sleep 60
done
gcloud compute ssh "$VM" --zone "$ZONE" --quiet --command "tar -czf ~/results.tgz -C ~/agent results"
mkdir -p tablesense-poker-results
gcloud compute scp "$VM":~/results.tgz ./tablesense-poker-results/results.tgz --zone "$ZONE" --quiet
tar -xzf tablesense-poker-results/results.tgz -C tablesense-poker-results
echo; echo "Results in ./tablesense-poker-results/results (gcp_run.log has everything)."
echo "Download with: cloudshell download tablesense-poker-results/results.tgz"
'''
out = os.path.join(ROOT, "scripts", "gcp_cloudshell_run.sh")
open(out, "w").write(script)
print(out, len(script) // 1024, "KB")
