#!/usr/bin/env python3
"""One-shot git setup for RW2523/volta; writes log to _git_setup_log.txt"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "_git_setup_log.txt"
REMOTE = "https://github.com/RW2523/volta.git"


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


def main() -> int:
    lines: list[str] = []
    if not (ROOT / ".git").is_dir():
        r = run(["git", "init"])
        lines.append("git init:\n" + (r.stdout or "") + (r.stderr or ""))
        if r.returncode != 0:
            LOG.write_text("\n".join(lines))
            return r.returncode
    else:
        lines.append("git already initialized")

    r = run(["git", "status", "-sb"])
    lines.append("status:\n" + (r.stdout or r.stderr or ""))

    r = run(["git", "remote", "get-url", "origin"])
    if r.returncode == 0:
        lines.append("existing origin: " + (r.stdout or "").strip())
        r = run(["git", "remote", "set-url", "origin", REMOTE])
    else:
        r = run(["git", "remote", "add", "origin", REMOTE])
    lines.append("remote set:\n" + (r.stdout or "") + (r.stderr or ""))

    r = run(["git", "add", "-A"])
    lines.append("git add -A:\n" + (r.stderr or ""))

    r = run(["git", "diff", "--cached", "--stat"])
    lines.append("staged stat:\n" + (r.stdout or r.stderr or ""))

    r = run(["git", "commit", "-m", "Initial commit: Volta project and workspace files"])
    lines.append("commit:\n" + (r.stdout or "") + (r.stderr or ""))

    r = run(["git", "branch", "-M", "main"])
    lines.append("branch:\n" + (r.stderr or ""))

    r = run(["git", "push", "-u", "origin", "main"])
    lines.append("push rc=" + str(r.returncode) + "\n" + (r.stdout or "") + (r.stderr or ""))

    LOG.write_text("\n".join(lines), encoding="utf-8")
    return 0 if "Everything up-to-date" in (r.stdout or "") or r.returncode == 0 else r.returncode


if __name__ == "__main__":
    sys.exit(main())
