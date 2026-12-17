"""Lightweight local model registry (JSON files under ml/artifacts/registry)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

REGISTRY_DIR = Path(__file__).resolve().parents[1] / "artifacts" / "registry"


def _path(module: str) -> Path:
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    return REGISTRY_DIR / f"{module}.json"


def register(module: str, entry: dict) -> dict:
    """Append a versioned entry; never overwrites — versions are auto-incremented."""
    p = _path(module)
    entries = json.loads(p.read_text()) if p.exists() else []
    version = len(entries) + 1
    rec = {
        "model_name": entry["model_name"],
        "version": f"v{version}",
        "registered_at": datetime.now(timezone.utc).isoformat(),
        **{k: v for k, v in entry.items() if k != "model_name"},
    }
    entries.append(rec)
    p.write_text(json.dumps(entries, indent=2, default=str))
    return rec


def list_models(module: str) -> list[dict]:
    p = _path(module)
    return json.loads(p.read_text()) if p.exists() else []
