#!/bin/zsh
set -e
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
unset TRAILDESK_HOME
py=".local/venv/bin/python"

if [[ ! -x $py ]]; then
  if command -v uv >/dev/null; then
    uv venv --allow-existing --python 3.12 .local/venv
  elif command -v python3.12 >/dev/null; then
    python3.12 -m venv .local/venv
  else
    print -u2 "Install uv or Python 3.12, then reopen Start.command. See README.md."
    exit 1
  fi
fi

# Reattempt incomplete installs and keep pinned packages in sync on updates.
if ! "$py" - <<'PY'
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
try:
    for spec in Path("requirements.txt").read_text().splitlines():
        if spec.strip() and not spec.startswith('#'):
            name, expected = spec.strip().split("==")
            if version(name) != expected:
                raise SystemExit(1)
    import flask, pypdf, docx, faiss, numpy, onnxruntime, tokenizers, sacrebleu, rouge_score
except (ImportError, PackageNotFoundError):
    raise SystemExit(1)
PY
then
  if command -v uv >/dev/null; then
    uv pip install --python "$py" -r requirements.txt
  else
    "$py" -m ensurepip
    "$py" -m pip install -r requirements.txt
  fi
fi

"$py" models.py
if [[ "${TRAILDESK_CHECK_ONLY:-}" == "1" ]]; then
  exit 0
fi
url="http://127.0.0.1:8765"
ready() {
  curl -fsS --max-time 2 "$url/api/library" 2>/dev/null | grep -Fq 'Gear rentals.txt'
}
if ready; then
  open "$url"
  exit 0
fi
( for i in {1..60}; do
    if ready; then open "$url"; break; fi
    sleep 1
  done ) &
exec "$py" app.py
