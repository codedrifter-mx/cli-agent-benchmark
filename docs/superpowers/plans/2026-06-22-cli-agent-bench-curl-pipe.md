# cli-agent-bench curl-pipe install — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `cli-agent-bench` installable via `curl -fsSL alfredoflores.dev/bench | sh`, with `bench update` and `bench uninstall` subcommands, by adding a static install script and a small Caddy route on the user's rpi4.

**Architecture:** Single static POSIX `install/bench` shell script at `https://alfredoflores.dev/bench`. The script bootstraps `uv` (https://github.com/astral-sh/uv) if missing, then runs `uv tool install` from a pinned git tag. The `bench` CLI gains two subcommands (`update`, `uninstall`) that shell out to `uv`. The Caddy config on the rpi4 gains a `handle /bench` block to serve the static file with `text/plain` content type and no caching. Deployment is manual `scp`.

**Tech Stack:** POSIX `sh`, `uv` (the install bootstrap), `argparse` (subcommands), Caddy (web server on the rpi4), Python 3.8+ (the tool itself).

---

## File Map

| Path | Change | Responsibility |
|---|---|---|
| `install/bench` | Create | The 30-line POSIX install script. |
| `src/cli_agent_bench/cli.py` | Modify | Add `update` and `uninstall` subcommands, wire up subparsers. |
| `tests/test_cli.py` | Modify | Add 4 new tests for the new subcommands. |
| `pyproject.toml` | Modify | Bump version, add author/keywords/classifiers. |
| `/var/www/alfredoflores.dev/bench` (rpi4) | Deploy | Copy of `install/bench` (not in repo). |
| `/etc/caddy/Caddyfile` (rpi4) | Modify | Add `handle /bench` block. |

**Dependency order (drives task order):** install script → cli subcommands + tests → pyproject metadata → deploy + Caddy → end-to-end verification.

---

## Task 1: Create the install script

**Files:**
- Create: `install/bench`

This task creates the install script that will be served at `https://alfredoflores.dev/bench`. There's no Python unit test for it (it's a shell script); the verification is `sh -n` syntax-check + visual review.

- [ ] **Step 1: Create the `install/` directory and write `install/bench`**

```bash
mkdir -p /Users/codedrifter/projects/cli-agent-benchmark/install
```

Write to `/Users/codedrifter/projects/cli-agent-benchmark/install/bench`:

```sh
#!/bin/sh
# install script for cli-agent-bench
# (https://github.com/codedrifter-mx/cli-agent-benchmark)
#
# Usage: curl -fsSL alfredoflores.dev/bench | sh
#
# This script:
#   1. Ensures curl is available
#   2. Bootstraps uv (https://github.com/astral-sh/uv) if missing
#   3. Runs `uv tool install` from a pinned git tag
#   4. Verifies the bench command is callable

set -eu

# Bump this when you cut a new release. Must match pyproject.toml.
VERSION="v0.2.0"
URL="git+https://github.com/codedrifter-mx/cli-agent-benchmark@${VERSION}"

say()  { printf '%s\n' "$*" >&2; }
fail() { printf 'error: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "missing required command: $1"; }

# 1. Ensure curl is available.
need curl

# 2. Ensure uv is available.
if ! command -v uv >/dev/null 2>&1; then
    say "==> installing uv (one-time bootstrap)..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # uv's installer drops an env file at ~/.local/bin/env; source it for this run.
    # shellcheck disable=SC1091
    . "${HOME}/.local/bin/env" 2>/dev/null || \
        export PATH="${HOME}/.local/bin:${PATH}"
    need uv
fi

# 3. Install the tool.
say "==> installing cli-agent-bench (${VERSION})..."
uv tool install --quiet "${URL}"

# 4. Verify and report.
if command -v bench >/dev/null 2>&1; then
    say "==> done. Run 'bench' to start, or 'bench --help' for options."
else
    say ""
    say "==> installed, but ~/.local/bin is not on your PATH."
    say "    Add this to your shell rc and start a new shell:"
    say "      export PATH=\"\$HOME/.local/bin:\$PATH\""
    say "    Or run: uv tool update-shell"
fi
```

- [ ] **Step 2: Make the script syntactically valid (POSIX sh)**

Run:
```bash
sh -n /Users/codedrifter/projects/cli-agent-benchmark/install/bench && echo "OK"
```

Expected: `OK`

- [ ] **Step 3: Verify the script doesn't break on the `set -eu` flag by sourcing it in a subshell with uv already on PATH**

Run:
```bash
cd /tmp && env -i PATH="/usr/bin:/bin:/usr/sbin:/sbin" HOME="$HOME" sh -c '
  set -eu
  # Stub out curl and uv so we do not actually install anything.
  curl() { echo "curl stub: would download $1 $2"; }
  uv() { echo "uv stub: would run $@"; }
  sh /Users/codedrifter/projects/cli-agent-benchmark/install/bench
'
```

Expected: The script reaches the `say "==> done."` line (or the PATH warning) without crashing on `set -e`. If `set -eu` aborts early, the stub will be visible in the output and you'll see the failure.

- [ ] **Step 4: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add install/bench && git commit -m "feat(install): add curl-pipe install script for alfredoflores.dev/bench"
```

---

## Task 2: Add `update` and `uninstall` subcommands

**Files:**
- Modify: `src/cli_agent_bench/cli.py` (add subcommand handlers + subparsers)
- Modify: `tests/test_cli.py` (add 4 new tests)

- [ ] **Step 1: Write the failing tests**

Add the following 4 tests to the end of `/Users/codedrifter/projects/cli-agent-benchmark/tests/test_cli.py` (do NOT change the existing 3 tests):

```python
import unittest.mock as mock


def test_bench_update_calls_uv_tool_install_upgrade():
    """`bench update` should shell out to `uv tool install --upgrade` with the pinned URL."""
    from cli_agent_bench.cli import _cmd_update
    with mock.patch("shutil.which", return_value="/usr/local/bin/uv"), \
         mock.patch("subprocess.run") as mock_run:
        rc = _cmd_update(None)
    assert rc == 0
    mock_run.assert_called_once()
    args = mock_run.call_args[0][0]
    assert args[0] == "uv"
    assert args[1] == "tool"
    assert args[2] == "install"
    assert "--upgrade" in args
    assert "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.2.0" in args[-1]


def test_bench_uninstall_calls_uv_tool_uninstall():
    """`bench uninstall` should shell out to `uv tool uninstall cli-agent-bench`."""
    from cli_agent_bench.cli import _cmd_uninstall
    with mock.patch("shutil.which", return_value="/usr/local/bin/uv"), \
         mock.patch("subprocess.run") as mock_run:
        rc = _cmd_uninstall(None)
    assert rc == 0
    mock_run.assert_called_once()
    args = mock_run.call_args[0][0]
    assert args[0:4] == ["uv", "tool", "uninstall", "cli-agent-bench"]


def test_bench_update_when_uv_missing_errors(capsys):
    """`bench update` should print a clear error and exit 1 when uv is not on PATH."""
    from cli_agent_bench.cli import _cmd_update
    with mock.patch("shutil.which", return_value=None):
        rc = _cmd_update(None)
    assert rc == 1
    captured = capsys.readouterr()
    assert "uv not found" in captured.err
    assert "alfredoflores.dev/bench" in captured.err


def test_bench_uninstall_when_uv_missing_errors(capsys):
    """`bench uninstall` should print a clear error and exit 1 when uv is not on PATH."""
    from cli_agent_bench.cli import _cmd_uninstall
    with mock.patch("shutil.which", return_value=None):
        rc = _cmd_uninstall(None)
    assert rc == 1
    captured = capsys.readouterr()
    assert "uv not found" in captured.err
```

- [ ] **Step 2: Run the new tests to verify they fail**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && PYTHONPATH=src python3 -m pytest tests/test_cli.py -v -o addopts="" -k "update or uninstall"
```

Expected: 4 errors with `ImportError: cannot import name '_cmd_update'` (or similar).

- [ ] **Step 3: Add the subcommand handlers and subparser wiring to `cli.py`**

Modify `/Users/codedrifter/projects/cli-agent-benchmark/src/cli_agent_bench/cli.py`. Make the following changes:

**3a. Add the import for `shutil` near the other stdlib imports at the top of the file** (after the existing `import json` line, or wherever there's a logical place — `shutil` is needed for `shutil.which` in the new handlers).

If the file currently has:
```python
import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import List, Optional
```

Change it to:
```python
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional
```

(If `subprocess` is already imported, leave it. If only some of these are present, add the missing ones.)

**3b. Add two new top-level constants near the top of the file** (right after the imports, before `_build_parser`):

```python
# Pinned git URL for uv tool install. Must match install/bench.
_INSTALL_URL = (
    "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.2.0"
)
```

**3c. Add the two new handler functions and a subparser, by modifying `_build_parser` and adding the handlers just before `def main(...)`**.

Find `_build_parser` in the file. After the last `p.add_argument(...)` line, add:

```python
    sub = p.add_subparsers(dest="command", required=False)
    sub.add_parser("update").set_defaults(func=_cmd_update)
    sub.add_parser("uninstall").set_defaults(func=_cmd_uninstall)
    return p
```

Now add the two handler functions just BEFORE `def main(argv: Optional[List[str]] = None) -> int:` (and after `_build_parser`):

```python
def _cmd_update(_args) -> int:
    """Re-run `uv tool install --upgrade` to pick up the latest pinned version."""
    if shutil.which("uv") is None:
        print("error: uv not found on PATH. Re-run the installer:", file=sys.stderr)
        print("  curl -fsSL alfredoflores.dev/bench | sh", file=sys.stderr)
        return 1
    print("upgrading cli-agent-bench...")
    subprocess.run(
        ["uv", "tool", "install", "--upgrade", "--quiet", _INSTALL_URL],
        check=True,
    )
    print("ok.")
    return 0


def _cmd_uninstall(_args) -> int:
    """Remove the tool's venv and the bench symlink."""
    if shutil.which("uv") is None:
        print("error: uv not found on PATH.", file=sys.stderr)
        return 1
    subprocess.run(["uv", "tool", "uninstall", "cli-agent-bench"], check=True)
    print("ok.")
    return 0
```

**3d. Wire up the subcommand dispatch inside `main()`.** Find this block in `main()`:

```python
    if args.version:
        print(f"bench {__version__}")
        return 0
```

Add the subcommand dispatch IMMEDIATELY AFTER the line `args = parser.parse_args(argv)` (before the `if args.version:` check):

```python
    if getattr(args, "command", None) is not None:
        return args.func(args)
```

- [ ] **Step 4: Run the new tests to verify they pass**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && PYTHONPATH=src python3 -m pytest tests/test_cli.py -v -o addopts=""
```

Expected: 7 passed (3 original + 4 new).

- [ ] **Step 5: Commit**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add src/cli_agent_bench/cli.py tests/test_cli.py && git commit -m "feat(cli): add update and uninstall subcommands"
```

---

## Task 3: Update `pyproject.toml` metadata and create the v0.2.0 tag

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Bump version and add author/keywords/classifiers**

Modify `/Users/codedrifter/projects/cli-agent-benchmark/pyproject.toml`. The current `[project]` section starts like:

```toml
[project]
name = "cli-agent-bench"
version = "0.1.0"
description = "Benchmark classic POSIX utilities against their modern replacements."
readme = "README.md"
license = { text = "MIT" }
requires-python = ">=3.8"
authors = [{ name = "cli-agent-bench contributors" }]
dependencies = []
```

Change it to:

```toml
[project]
name = "cli-agent-bench"
version = "0.2.0"
description = "Benchmark classic POSIX utilities against their modern replacements."
readme = "README.md"
license = { text = "MIT" }
requires-python = ">=3.8"
authors = [
  { name = "Alfredo Flores Garcia", email = "[email protected]" },
]
keywords = ["benchmark", "cli", "posix", "ripgrep", "bat", "eza", "fd"]
classifiers = [
  "Development Status :: 4 - Beta",
  "Environment :: Console",
  "Intended Audience :: Developers",
  "License :: OSI Approved :: MIT License",
  "Operating System :: MacOS",
  "Operating System :: POSIX :: Linux",
  "Programming Language :: Python :: 3",
  "Programming Language :: Python :: 3 :: Only",
  "Topic :: System :: Benchmark",
  "Topic :: Utilities",
]
dependencies = []
```

- [ ] **Step 2: Verify the file is still valid TOML**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -c "import tomllib; tomllib.load(open('pyproject.toml','rb')); print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Verify the package can still be installed**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && python3 -m venv .venv-meta-check && .venv-meta-check/bin/pip install -e . 2>&1 | tail -3 && rm -rf .venv-meta-check
```

Expected: `Successfully installed cli-agent-bench-0.2.0`.

- [ ] **Step 4: Commit the pyproject change**

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add pyproject.toml && git commit -m "chore: bump to 0.2.0, add author/keywords/classifiers"
```

(The commit must happen BEFORE the tag, because `git tag` always points to the current HEAD. Tagging before committing would tag the parent commit, which still has `version = "0.1.0"`. `uv tool install git+...@v0.2.0` would then install `cli-agent-bench-0.1.0` — a silent breakage that's only caught at end-to-end test time.)

- [ ] **Step 5: Create and push the v0.2.0 git tag**

The install script (`install/bench`) is pinned to `git+...@v0.2.0`. For end users to be able to `curl -fsSL alfredoflores.dev/bench | sh` and have `uv tool install` succeed, the `v0.2.0` tag must exist on the remote. pyproject is now at 0.2.0 (from Step 1, committed in Step 4), so the install script and pyproject are consistent. Create the annotated tag and push it:

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark
git tag -a v0.2.0 -m "v0.2.0: curl-pipe install phase"
git push origin v0.2.0
```

Expected: tag pushed; verify with `git ls-remote --tags origin | grep v0.2.0`. You should see `refs/tags/v0.2.0` and `refs/tags/v0.2.0^{}` (the dereferenced commit).

**Why annotated (`-a`) over lightweight:** annotated tags are stored as full objects in Git with a tagger name, email, date, and message. Force-pushes are visible in the reflog. Lightweight tags are just pointers; force-pushes are silent. The cost of `-a` is zero for our use case.

**Release-process gotcha (learned the hard way in v0.2.0):** any fix commits made AFTER the tag is pushed will not be in the tagged source. If you discover a bug after tagging, you must either (a) re-tag the latest commit (`git tag -d v0.2.0 && git push origin :refs/tags/v0.2.0 && git tag v0.2.0 && git push origin v0.2.0`), or (b) cut a v0.2.1. For v0.2.0, we re-tagged at HEAD after the `__version__` fix landed.

**Verification:** After Step 5, the v0.2.0 tag should point to a commit that contains: the install script, the C1 fix, the subcommands, the test reordering, the pyproject bump, AND any post-bump fixes. Verify with `git show v0.2.0 --stat` and confirm the latest commit is in the tag's ancestry.

---

## Task 4: Deploy to rpi4 and update Caddy

**Files:**
- Deploy: `/var/www/alfredoflores.dev/bench` on rpi4 (copy of `install/bench`)
- Modify: `/etc/caddy/Caddyfile` on rpi4 (add `handle /bench` block)

This task touches the rpi4. The work is mechanical and manual; there are no automated tests. Verify by curling the deployed URL.

- [ ] **Step 1: Copy the install script to the rpi4**

Run:
```bash
scp /Users/codedrifter/projects/cli-agent-benchmark/install/bench codedrifter@192.168.1.65:/var/www/alfredoflores.dev/bench
```

Expected: the file transfers. If `scp` warns about host key verification, accept the host key the first time (or pre-add it to `~/.ssh/known_hosts`).

- [ ] **Step 2: Set correct file permissions on the rpi4**

Run:
```bash
ssh codedrifter@192.168.1.65 "chmod 644 /var/www/alfredoflores.dev/bench && ls -la /var/www/alfredoflores.dev/bench"
```

Expected: `-rw-r--r-- ... /var/www/alfredoflores.dev/bench`.

- [ ] **Step 3: Add the `handle /bench` block to the Caddyfile**

The current Caddyfile at `/etc/caddy/Caddyfile` (on the rpi4) has a block that starts:

```caddy
http://alfredoflores.dev {
    root * /var/www/alfredoflores.dev
    encode zstd gzip
    file_server
    try_files {path} /index.html

    header { ... }
}
```

Edit the Caddyfile on the rpi4 so the block becomes:

```caddy
http://alfredoflores.dev {
    root * /var/www/alfredoflores.dev
    encode zstd gzip
    file_server

    handle /bench {
        header Cache-Control "no-cache, must-revalidate"
        header Content-Type "text/plain; charset=utf-8"
        file_server
    }

    try_files {path} /index.html

    header { ... }
}
```

(The `header { ... }` block is unchanged — keep its full content. Only the new `handle /bench` block and the move of `file_server` to before the handle block.)

You can do this with `ssh` + a heredoc, or by editing in place with `nano`/`vim` over SSH. Example using `sed` from the dev box:

```bash
ssh codedrifter@192.168.1.65 "sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-\$(date +%Y%m%d-%H%M%S)"
ssh codedrifter@192.168.1.65 "sudo python3 -c '
import re
p = \"/etc/caddy/Caddyfile\"
text = open(p).read()
old = \"    file_server\n    try_files {path} /index.html\"
new = \"    file_server\n\n    handle /bench {\n        header Cache-Control \\\"no-cache, must-revalidate\\\"\n        header Content-Type \\\"text/plain; charset=utf-8\\\"\n        file_server\n    }\n\n    try_files {path} /index.html\"
assert old in text, \"old block not found\"
text = text.replace(old, new, 1)
open(p, \"w\").write(text)
print(\"OK\")
'"
```

(The exact sed/python approach is up to the implementer; the goal is to add the `handle /bench` block.)

- [ ] **Step 4: Validate the Caddyfile**

Run:
```bash
ssh codedrifter@192.168.1.65 "sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile"
```

Expected: output ending in `valid configuration` (or similar success message). If it errors, fix the Caddyfile and re-validate.

- [ ] **Step 5: Reload Caddy**

Run:
```bash
ssh codedrifter@192.168.1.65 "sudo systemctl reload caddy"
```

Expected: no output, exit 0. If the service fails to reload, check `journalctl -u caddy` for errors.

- [ ] **Step 6: Verify the URL serves the script with the right content type**

Run:
```bash
curl -fsSL -I https://alfredoflores.dev/bench
```

Expected output includes:
```
HTTP/2 200
content-type: text/plain; charset=utf-8
cache-control: no-cache, must-revalidate
```

And:
```bash
curl -fsSL https://alfredoflores.dev/bench | head -5
```

Expected: the first 5 lines of the install script (shebang + comments + the `set -eu` line).

- [ ] **Step 7: Commit any Caddyfile-related changes**

If you mirror the Caddyfile in the repo (recommended for reproducibility), commit it:

```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && git add Caddyfile && git commit -m "ops(caddy): add /bench route for install script"
```

If you don't mirror the Caddyfile (the existing Caddyfile lives only on the rpi4), no commit is needed — but note this in the README so it's clear the Caddy config is rpi4-only.

---

## Task 5: End-to-end verification

**Files:** none (verification only)

- [ ] **Step 1: Run the full Python test suite**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && PYTHONPATH=src python3 -m pytest -o addopts=""
```

Expected: 49 passed, 2 skipped (the 2 tiktoken tests skip without the `[full]` extras; with the extras, 51 passed).

- [ ] **Step 2: Smoke-test the new subcommands on the dev box**

Run:
```bash
cd /Users/codedrifter/projects/cli-agent-benchmark && .venv/bin/bench --help 2>&1 | tail -10
.venv/bin/bench update 2>&1 | head -5 || true
.venv/bin/bench uninstall 2>&1 | head -5 || true
```

Expected:
- `bench --help` shows the new `update` and `uninstall` subcommands in the help text.
- `bench update` either upgrades the install (if uv is on PATH) or prints "uv not found" and exits 1.
- `bench uninstall` either removes the tool (if uv is on PATH) or prints "uv not found" and exits 1.

(With `.venv/bin/bench` from Task 11 of v0.1.0, `uv` is NOT on PATH because the venv was set up before we added this task. So you should see the "uv not found" message — that's the expected behavior, not a bug.)

- [ ] **Step 3: End-to-end install on a clean machine (the dev Mac)**

This is the real test of the curl-pipe. On the dev Mac (NOT in the venv), in a clean shell:

```bash
curl -fsSL https://alfredoflores.dev/bench | sh
```

Expected: prints the "installing uv" message (if uv isn't installed), then "installing cli-agent-bench (v0.2.0)...", then "done. Run 'bench' to start...".

After that, in a new shell (or after `source ~/.local/bin/env`):

```bash
bench --version
bench --check
bench --only view --runs 1
bench update
bench uninstall
```

Expected:
- `bench --version` prints `bench 0.2.0`.
- `bench --check` lists all 24 tools (with the 3 we installed earlier: duf, procs, xh).
- `bench --only view --runs 1` runs the cat/bat pair.
- `bench update` re-runs uv tool install (idempotent).
- `bench uninstall` removes the venv and symlink.

- [ ] **Step 4: Verify the install script is cached properly (or not)**

Run:
```bash
curl -fsSL -I https://alfredoflores.dev/bench
```

Expected: `cache-control: no-cache, must-revalidate` (per the Caddy config). If you see `max-age=...`, the Caddy config didn't apply.

- [ ] **Step 5: Commit any final touches**

If anything came up during verification that needs a code change (e.g., a typo in the install script, a missing Caddy directive), commit it with a clear message. Otherwise, no commit.

---

## Self-Review Notes

**Spec coverage check:**
- §1 Problem — addressed by the curl-pipe + install/bench + Caddy route.
- §2 Goals & Non-Goals — `curl ... | sh` is the core of Task 1; update/uninstall are Task 2; small static script is Task 1; rpi4 deploy is Task 4; PATH soft-warning is in the script.
- §3 Architecture — file map matches the spec exactly.
- §4 Install script — Task 1 reproduces the spec's full script.
- §5 Subcommands — Task 2 has both `_cmd_update` and `_cmd_uninstall` + tests.
- §6 Caddy — Task 4 adds the `handle /bench` block.
- §7 Deployment — Task 4 Step 1 covers scp.
- §8 Release flow — Task 3 bumps the version; the tag-push flow is documented but not automated (intentional).
- §9 Dependencies — only `curl` and internet access; no new maintainer-side deps.
- §10 Testing — Task 2 has 4 unit tests; Task 5 has e2e verification.
- §11 Error handling — script's `set -eu` + soft PATH warning; subcommand handlers' "uv not found" branches.
- §12 Out of Scope — none of those features are in the plan.

**Placeholder scan:** No TBDs. No "implement later" steps. Every step has actual content.

**Type consistency:** 
- `_cmd_update(args)` and `_cmd_uninstall(args)` both take a single `args` param (used as `None` in tests, real args from the parser in production). Consistent.
- The `subparsers` wiring uses `dest="command"` and `set_defaults(func=...)`, and main() looks up `args.command` and calls `args.func(args)`. Consistent.
- The `_INSTALL_URL` constant is referenced by both `_cmd_update` and matches the URL in `install/bench`. Consistent at `v0.2.0`.

**Ambiguity check:** 
- The `set -eu` script is fully specified (no behavior to infer).
- The Caddy block is shown verbatim.
- The scp command is shown.
- The 4 new test functions are shown verbatim.
- The pyproject.toml change is shown verbatim.

Plan is unambiguous. Ready to execute.

**Known issues fixed during execution (post-execution review):**

- **Task 3 step ordering bug (FIXED in this revision):** the original plan had Step 4 (create/push the `v0.2.0` tag) BEFORE Step 5 (commit the pyproject change). This is wrong: `git tag` always points to the current HEAD, so tagging before committing tags the parent commit (still on `version = "0.1.0"`), and `uv tool install git+...@v0.2.0` would silently install `cli-agent-bench-0.1.0`. The current implementer caught this and did the steps in the correct order (commit → tag → push), but the plan itself was wrong. Task 3 has been reordered to: bump version → verify TOML → verify install → commit → tag → push. The release-process gotcha (fix commits after tagging are not in the tagged source) is now captured inline in Task 3 Step 5.
