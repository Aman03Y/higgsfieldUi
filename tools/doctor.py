#!/usr/bin/env python3
"""Pre-flight check for the local studio (Bun + uv): what is missing and how to fix it.

    uv run python tools/doctor.py                      # check Bun, uv, Hugging Face access, and .env
    uv run python tools/doctor.py --pack video-ltx25   # only the models of these packs (comma-separated)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OK, BAD, WARN = "✓", "✗", "!"
results: list[tuple[str, str, str]] = []


def report(mark: str, what: str, fix: str = "") -> None:
    results.append((mark, what, fix))
    print(f"{mark} {what}" + (f"\n    → {fix}" if fix else ""))


def run(cmd: list[str], timeout: float = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def check_bun() -> None:
    code, out = run(["bun", "--version"])
    if code != 0:
        report(BAD, "Bun not found", "install Bun from https://bun.sh")
    else:
        report(OK, f"Bun {out.strip()}")
    if (ROOT / "node_modules" / "@comfyorg" / "sdk").exists():
        report(OK, "JS packages installed (node_modules)")
    else:
        report(BAD, "JS packages missing", "bun install")


def check_uv() -> None:
    code, out = run(["uv", "--version"])
    if code != 0:
        report(BAD, "uv not found", "install uv from https://docs.astral.sh/uv/")
    else:
        report(OK, out.strip())
    if (ROOT / ".venv").exists():
        report(OK, "Python virtualenv present (.venv)")
    else:
        report(WARN, ".venv missing", "uv sync")


def hf_token() -> str | None:
    if os.environ.get("HF_TOKEN"):
        return os.environ["HF_TOKEN"]
    home = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface"))
    f = home / "token"
    return f.read_text(encoding="utf-8").strip() if f.exists() else None


def head(url: str, token: str | None) -> int:
    req = urllib.request.Request(url, method="HEAD", headers={"authorization": f"Bearer {token}"} if token else {})

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return 0


def check_hf(packs: list[str]) -> None:
    token = hf_token()
    if token:
        report(OK, "Hugging Face token found (HF_TOKEN or huggingface login)")
    else:
        report(WARN, "No Hugging Face token here; gated models cannot be checked",
               "set HF_TOKEN in .env or run: hf auth login")
    repos: dict[str, tuple[str, bool | None, str]] = {}
    for pack in packs:
        for m in json.loads((ROOT / "packs" / f"{pack}.json").read_text(encoding="utf-8")).get("models", []):
            repos.setdefault(m["repo"], (m["file"], bool(m.get("gated")), pack))
    for repo, (file, gated, where) in sorted(repos.items(), key=lambda kv: (kv[1][2], kv[0])):
        if gated is False:
            continue
        if not token:
            if gated:
                report(WARN, f"{where}: {repo} is gated", f"accept its license at https://huggingface.co/{repo}")
            continue
        status = head(f"https://huggingface.co/{repo}/resolve/main/{file}", token)
        if status in (200, 302, 307):
            report(OK, f"{where}: access to {repo}")
        elif status in (401, 403):
            report(BAD, f"{where}: no access to {repo}", f"accept the license at https://huggingface.co/{repo}")
        elif status == 404:
            report(BAD, f"{where}: {repo}/{file} not found", "the file was renamed upstream; update the app.json")
        else:
            report(WARN, f"{where}: could not check {repo} (HTTP {status})")


def check_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        report(BAD, ".env missing (the web app reads COMFY_BASE_URL and FREEFIELD_TOKEN from it)",
               "uv run python tools/setup_token.py")
        return
    values = dict(re.findall(r"^\s*([A-Z_]+)\s*=\s*(.*?)\s*$", env.read_text(encoding="utf-8"), flags=re.M))
    base, token = values.get("COMFY_BASE_URL", ""), values.get("FREEFIELD_TOKEN", "")
    if not base:
        report(WARN, "COMFY_BASE_URL not set in .env (UI runs, backend runs require COMFY_BASE_URL=http://127.0.0.1:8000)",
               "set COMFY_BASE_URL=http://127.0.0.1:8000 in .env")
        return
    if not token:
        report(WARN, "FREEFIELD_TOKEN empty in .env", "uv run python tools/setup_token.py")
    try:
        with urllib.request.urlopen(f"{base.rstrip('/')}/health", timeout=5) as r:
            report(OK, f"backend answers at {base} (HTTP {r.status})")
    except Exception as e:
        report(WARN, f"backend at {base} did not answer /health ({type(e).__name__})",
               "start local backend with: uv run python tools/local_backend.py serve <comfy-dir>")
        return
    if token:
        req = urllib.request.Request(f"{base.rstrip('/')}/freefield/status", headers={"authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                report(OK, f"gateway accepts the token (HTTP {r.status})")
        except urllib.error.HTTPError as e:
            report(BAD, f"gateway refused the token (HTTP {e.code})",
                   "uv run python tools/setup_token.py, then restart the backend")
        except Exception as e:
            report(WARN, f"could not reach /freefield/status ({type(e).__name__})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", default="", help="comma-separated packs to check (default: all)")
    ap.add_argument("--skip", default="", help="comma-separated sections to skip: bun, uv, hf, env")
    a = ap.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(errors="replace")
    all_packs = sorted(p.stem for p in (ROOT / "packs").glob("*.json") if p.name not in ("index.json", "variants.json"))
    packs = [p for p in a.pack.split(",") if p] or all_packs
    unknown = set(packs) - set(all_packs)
    if unknown:
        print(f"unknown pack(s): {', '.join(sorted(unknown))}; known: {', '.join(all_packs)}", file=sys.stderr)
        return 2
    skip = set(a.skip.split(","))
    for name, fn in [("bun", check_bun), ("uv", check_uv), ("hf", lambda: check_hf(packs)), ("env", check_env)]:
        if name not in skip:
            print(f"\n[{name}]")
            fn()
    bad = sum(1 for m, _, _ in results if m == BAD)
    warn = sum(1 for m, _, _ in results if m == WARN)
    if bad:
        print(f"\n{bad} problem(s)" + (f", {warn} more to check" if warn else ""))
    elif warn:
        print(f"\nnothing blocking found; {warn} thing(s) above could not be checked")
    else:
        print("\nready")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
