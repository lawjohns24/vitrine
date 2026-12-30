"""Updating Vitrine from the git remote of the folder it runs from. The remote is fetched, and its branch is fast-forwarded into this
checkout: local work is never overwritten, and nothing here touches a VM."""

import os
import re
import shutil
import subprocess
import sys

from . import config
from ._version import __version__

FETCH_TIMEOUT = 60
PIP_TIMEOUT = 600


def _git(*args, timeout=30):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # a private remote must work through ssh keys or a credential helper, never wait for a prompt
    return subprocess.run(["git", "-C", config.REPO_DIR, *args], capture_output=True, text=True, timeout=timeout, env=env)


def is_checkout():
    return bool(shutil.which("git")) and os.path.isdir(os.path.join(config.REPO_DIR, ".git"))


def version():
    """'abc1234 (2026-12-30)' for a git checkout, otherwise the package version."""
    if is_checkout():
        r = _git("log", "-1", "--format=%h (%cs)")
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return __version__


def source():
    """The origin URL without any user:password part, or None."""
    if not is_checkout():
        return None
    r = _git("remote", "get-url", "origin")
    return re.sub(r"://[^/@]*@", "://", r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None


def check():
    """Fetch the remote and compare. {'state': 'current' | 'available' | 'blocked' | 'unsupported' | 'error', 'text': ..., and for 'available':
    'ref', 'behind', 'changes' (the newest commit subjects)}"""
    if not shutil.which("git"):
        return {"state": "unsupported", "text": "git is not installed, so Vitrine cannot update itself."}
    if not is_checkout():
        return {
            "state": "unsupported",
            "text": "This copy of Vitrine is not a git checkout, so it cannot update itself. If it came from a package, update it with that package manager (apt, dnf, pacman, pip or pipx); otherwise install it again with setup.sh.",
        }
    try:
        if not _git("remote").stdout.split():
            return {"state": "unsupported", "text": "This checkout has no git remote to update from. Add one with: git remote add origin <url>"}
        up = _git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
        branch = _git("branch", "--show-current").stdout.strip()
        if up.returncode == 0:
            ref = up.stdout.strip()
        elif branch:
            ref = f"origin/{branch}"
        else:
            return {"state": "unsupported", "text": "This checkout is not on a branch, so it cannot update itself."}
        fetch = _git("fetch", "--quiet", ref.split("/")[0], timeout=FETCH_TIMEOUT)
        if fetch.returncode:
            return {"state": "error", "text": "Could not reach the update source: " + (fetch.stderr.strip().splitlines() or ["fetch failed"])[-1]}
        if _git("rev-parse", "--verify", "--quiet", ref).returncode:
            return {"state": "error", "text": f"The remote has no branch {ref}."}
        ahead, behind = (int(x) for x in _git("rev-list", "--left-right", "--count", f"HEAD...{ref}").stdout.split())
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return {"state": "error", "text": f"Could not check for updates: {e}"}
    if behind == 0:
        return {"state": "current", "text": "Vitrine is up to date."}
    if ahead:
        return {"state": "blocked", "text": "This checkout has changes of its own that are not on the remote, so it cannot be updated automatically."}
    changes = _git("log", "--format=%s", "-n", "10", f"HEAD..{ref}").stdout.splitlines()
    return {
        "state": "available",
        "ref": ref,
        "behind": behind,
        "changes": changes,
        "text": f"{behind} new change{'s' if behind != 1 else ''} available.",
    }


def apply(info):
    """Fast-forward to info['ref'] (from check()), and install the Python packages again if requirements.txt changed. {'ok': bool, 'text': str}"""
    try:
        old = _git("rev-parse", "HEAD").stdout.strip()
        r = _git("merge", "--ff-only", info["ref"], timeout=FETCH_TIMEOUT)
        if r.returncode:
            return {"ok": False, "text": "Could not update: " + ((r.stderr or r.stdout).strip()[-300:] or "git merge failed")}
        if "requirements.txt" in _git("diff", "--name-only", old, "HEAD").stdout.split():
            pip = [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-q",
                "-r",
                os.path.join(config.REPO_DIR, "requirements.txt"),
            ]
            p = subprocess.run(pip, capture_output=True, text=True, timeout=PIP_TIMEOUT)
            if p.returncode:
                return {
                    "ok": False,
                    "text": "Vitrine's files were updated, but its Python packages did not install. Run setup.sh again. " + p.stderr.strip()[-200:],
                }
    except (OSError, KeyError, subprocess.SubprocessError) as e:
        return {"ok": False, "text": f"Could not update: {e}"}
    return {"ok": True, "text": f"Updated to {version()}. Restart Vitrine to use the new version."}
