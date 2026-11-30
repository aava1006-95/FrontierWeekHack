
#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "Initializing DeepDive..."

if [ ! -d ".venv" ]; then
    python -m venv .venv
fi

source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r deepdive/requirements.txt

echo "Checking Azure authentication..."
az account show --query state -o tsv

if [ ! -f deepdive/.env ]; then
    read -rp "Foundry project endpoint: " ENDPOINT
    read -rp "Model deployment [gpt-5-mini]: " MODEL

    umask 077
    cat > deepdive/.env <<EOF
PROJECT_CONNECTION_STRING=$ENDPOINT
MODEL_DEPLOYMENT_NAME=${MODEL:-gpt-5-mini}
EOF
fi

echo "DeepDive setup complete."
echo "Run: source .venv/bin/activate"
