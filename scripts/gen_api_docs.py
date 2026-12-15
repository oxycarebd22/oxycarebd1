#!/usr/bin/env python
"""Generate docs/API.md from the live OpenAPI schema."""
import os
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DATABASE_URL", "sqlite:///" + tempfile.mkdtemp() + "/t.db")
os.environ.setdefault("PUBLISH_DIR", tempfile.mkdtemp() + "/pub")
os.environ.setdefault("JWT_SECRET", "api-docs-only-secret-value")

from app.main import app  # noqa: E402

spec = app.openapi()
groups = defaultdict(list)
for path, ops in sorted(spec["paths"].items()):
    parts = path.strip("/").split("/")
    group = parts[1] if len(parts) > 1 and parts[0] == "api" else (parts[0] or "root")
    for method in sorted(ops):
        op = ops[method]
        groups[group].append((method.upper(), path, op.get("summary", "")))

lines = [
    "# API reference",
    "",
    "Generated from the live OpenAPI schema by `scripts/gen_api_docs.py`.",
    "Conventions (error envelope, pagination, money, time): see `docs/API_CHANGELOG.md` and the Upgrade V2 prompt §6.",
    "Authentication: `Authorization: Bearer <access token>`; refresh via the HttpOnly `oxy_rt` cookie.",
    "",
]
for group in sorted(groups):
    lines.append(f"## {group}")
    lines.append("")
    lines.append("| Method | Path | Summary |")
    lines.append("|---|---|---|")
    for method, path, summary in groups[group]:
        lines.append(f"| {method} | `{path}` | {summary} |")
    lines.append("")
(ROOT / "docs/API.md").write_text("\n".join(lines), encoding="utf-8")
print(f"wrote docs/API.md ({sum(len(v) for v in groups.values())} operations)")
