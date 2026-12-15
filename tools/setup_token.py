#!/usr/bin/env python3
"""Generate or rotate FREEFIELD_TOKEN in .env for the local studio + gateway.

    uv run python tools/setup_token.py
"""
from __future__ import annotations

import argparse
import re
import secrets
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--env-only", action="store_true", help="kept for compatibility; always writes .env locally")
    ap.parse_args(argv)

    env = ROOT / ".env"
    if not env.exists():
        shutil.copy(ROOT / ".env.example", env)
        print("created .env from .env.example")

    token = secrets.token_urlsafe(32)
    text = env.read_text(encoding="utf-8")
    line = f"FREEFIELD_TOKEN={token}"
    if re.search(r"^FREEFIELD_TOKEN=.*$", text, flags=re.M):
        text = re.sub(r"^FREEFIELD_TOKEN=.*$", line, text, count=1, flags=re.M)
    else:
        text = text.rstrip("\n") + "\n" + line + "\n"
    with open(env, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote FREEFIELD_TOKEN to .env")
    if not re.search(r"^COMFY_BASE_URL=\S+", text, flags=re.M):
        print("next: set COMFY_BASE_URL=http://127.0.0.1:8000 in .env and start with `bun run serve`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
