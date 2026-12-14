#!/usr/bin/env python
"""Regenerate docs/ROUTES.md from the live OpenAPI schema."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DATABASE_URL", "sqlite:///" + tempfile.mkdtemp() + "/t.db")
os.environ.setdefault("PUBLISH_DIR", tempfile.mkdtemp() + "/pub")
os.environ.setdefault("JWT_SECRET", "routes-export-only-secret-value")

from app.main import app  # noqa: E402

spec = app.openapi()
lines = ["# Routes", "", "Generated from OpenAPI by `scripts/export_routes.py`.", ""]
for path, ops in sorted(spec["paths"].items()):
    for method in sorted(ops):
        summary = ops[method].get("summary", "")
        lines.append(f"- `{method.upper()} {path}` — {summary}")
(ROOT / "docs" / "ROUTES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"wrote docs/ROUTES.md ({len(lines) - 4} routes)")
