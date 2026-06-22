# cli-agent-bench curl-pipe install — Design

**Date:** 2026-06-22
**Status:** Approved (pending spec review)
**Author:** brainstorm session
**Related:** v0.1.0 design spec at `2026-06-19-cli-agent-benchmark-design.md`

## 1. Problem

`cli-agent-bench` v0.1.0 ships as a pip-installable Python package. That's fine for developers, but the user wants a `curl -fsSL alfredoflores.dev/bench | sh` one-liner so the tool can be installed on any macOS or Linux box with one command, no Python knowledge required.

The target infrastructure:
- **rpi4** at `192.168.1.65` (Arch Linux ARM64, runs Caddy, exposed via Cloudflare Tunnel)
- **Caddy** serves `alfredoflores.dev` as a static site from `/var/www/alfredoflores.dev`
- The install script lives at `https://alfredoflores.dev/bench`

## 2. Goals & Non-Goals

**Goals**
- `curl -fsSL alfredoflores.dev/bench | sh` works on macOS and Linux without any preconditions besides `curl` and a writable `$HOME`.
- Installs `bench` as a real command on the user's PATH, in an isolated environment.
- Updates are one command (`bench update`).
- Uninstalls are one command (`bench uninstall`).
- The install script is small, auditable, and idempotent.

**Non-Goals (this phase)**
- Publishing to PyPI. Skipped. Install is from a pinned git tag.
- Static binary distribution. `uv tool install` handles Python isolation; that's good enough.
- Auto-update on every run. User explicitly runs `bench update`.
- Modifying the user's shell rc files. We tell them how; we don't do it.
- Telemetry, analytics, or any phone-home.
- Supporting Windows. macOS and Linux only (matches the existing v0.1.0 scope).

## 3. Architecture

### End-to-end flow

```
User runs:
  curl -fsSL alfredoflores.dev/bench | sh
         │
         ▼
Caddy (rpi4) serves /var/www/alfredoflores.dev/bench
         │
         ▼
install/bench script executes:
  1. Detect curl (fail fast if missing)
  2. Check for uv; bootstrap via astral.sh/uv/install.sh if missing
  3. Source uv's env file
  4. Run: uv tool install --quiet "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.1.0"
  5. Verify bench is on PATH; print next steps
         │
         ▼
uv tool install:
  - Resolves the package from the git tag
  - Creates venv at ~/.local/share/uv/tools/cli-agent-bench/
  - Symlinks bin/bench into ~/.local/bin/
         │
         ▼
User runs:
  bench
         │
         ▼
~/.local/bin/bench → uv venv → cli_agent_bench.cli:main
```

### Repository changes

```
cli-agent-benchmark/                      (existing repo, modified)
├── src/cli_agent_bench/
│   ├── cli.py                            (modified: add `update` and `uninstall` subcommands)
│   └── ...                               (other modules unchanged)
├── install/
│   └── bench                             (NEW: the install.sh)
├── tests/
│   └── test_cli.py                       (modified: cover new subcommands)
├── .github/workflows/
│   ├── ci.yml                            (existing, unchanged)
│   └── release.yml                       (NOT NEEDED — we skip PyPI)
└── pyproject.toml                        (modified: bump version, add author/keywords/classifiers)

/var/www/alfredoflores.dev/bench          (rpi4, NOT in repo — copied from install/bench)
```

### What changes vs v0.1.0

- New file: `install/bench` (the install script, ~30 lines).
- Modified: `src/cli_agent_bench/cli.py` (two new subcommands, ~20 lines added).
- Modified: `tests/test_cli.py` (two new tests for the subcommands).
- Modified: `pyproject.toml` (version bump + metadata for the install flow).
- New: `/var/www/alfredoflores.dev/bench` on the rpi4 (deployed via manual `scp`).
- Modified: Caddy config on the rpi4 (one new `handle /bench` block).

That's it. No new CI workflow, no PyPI, no binary build.

## 4. The Install Script (`install/bench`)

POSIX-portable shell script, ~30 lines, designed to be auditable. Full content:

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
VERSION="v0.1.0"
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

### Design properties

- **POSIX `sh`** (not bash) — works on every macOS/Linux without bash 4+ quirks.
- **~30 lines, auditable** — small enough that anyone can `curl ... | less` first.
- **`set -eu`** — fail fast on any error.
- **Quiet by default** — only the "installing" / "done" messages.
- **Idempotent** — re-running just reinstalls. uv handles existing-install cases.
- **PATH-soft** — if PATH isn't set up, we tell the user clearly, but we don't fail. (Hard fail only if `curl` or `uv` can't be installed at all.)
- **No checksum verification** — we trust HTTPS + GitHub's tag immutability. Same as rustup and nvm.
- **No sudo, no system-level writes** — all writes are under `$HOME`.

### What it does NOT do

- No `sudo` or system-level writes.
- No modifications to `/etc`, `/usr`, or `/usr/local`.
- No `pip install` directly (always routes through `uv tool install`).
- No auto-add to shell rc (we tell the user how).
- No telemetry, no phone-home.
- No checksum or signature verification (HTTPS-only trust).

## 5. Update / Uninstall Subcommands

Two new subcommands on `cli.py`:

```python
def _cmd_update(_args) -> int:
    """Re-run uv tool install to upgrade to the latest version."""
    import shutil, subprocess
    if shutil.which("uv") is None:
        print("error: uv not found on PATH. Re-run the installer:", file=sys.stderr)
        print("  curl -fsSL alfredoflores.dev/bench | sh", file=sys.stderr)
        return 1
    print("upgrading cli-agent-bench...")
    subprocess.run(["uv", "tool", "install", "--upgrade", "--quiet",
                    "git+https://github.com/codedrifter-mx/cli-agent-benchmark@v0.1.0"],
                   check=True)
    print("ok.")
    return 0


def _cmd_uninstall(_args) -> int:
    """Remove the tool's venv and the bench symlink."""
    import shutil, subprocess
    if shutil.which("uv") is None:
        print("error: uv not found on PATH.", file=sys.stderr)
        return 1
    subprocess.run(["uv", "tool", "uninstall", "cli-agent-bench"], check=True)
    print("ok.")
    return 0
```

The arg parser adds a subparser block:
```python
sub = p.add_subparsers(dest="command", required=False)
sub.add_parser("update").set_defaults(func=_cmd_update)
sub.add_parser("uninstall").set_defaults(func=_cmd_uninstall)
```

### Behavior

- `bench` (no subcommand) — runs the benchmark suite as before.
- `bench update` — runs `uv tool install --upgrade ...`, which uv handles idempotently.
- `bench uninstall` — runs `uv tool uninstall cli-agent-bench`, which removes the venv and symlink.
- Both subcommands shell out to `uv`. If `uv` is missing, they print a clear error pointing the user at the installer.

The hardcoded version string in `_cmd_update` (`v0.1.0`) is duplicated from `install/bench`. Future improvement: read it from `__version__` or a single source. For v1, duplication is acceptable; it's a 2-line fix when it matters.

## 6. Caddy Configuration

The existing Caddy config for `alfredoflores.dev` at `/etc/caddy/Caddyfile`:

```caddy
http://alfredoflores.dev {
    root * /var/www/alfredoflores.dev
    encode zstd gzip
    file_server
    try_files {path} /index.html

    header { ... }
}
```

We add a `handle /bench` block **before** the existing `file_server` directive:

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

This ensures:
- `GET /bench` serves the static file at `/var/www/alfredoflores.dev/bench`.
- Content-Type is `text/plain` (correct for a shell script, instead of the default `application/octet-stream`).
- No caching — when the user updates the file on the rpi4, the next curl picks it up.
- Other paths (`/`, `/projects`, etc.) still work as before.

Apply with `sudo caddy reload` or restart the systemd service.

## 7. Deployment

Manual `scp` from the dev box to the rpi4:

```bash
# After bumping the VERSION in install/bench:
scp install/bench codedrifter@192.168.1.65:/var/www/alfredoflores.dev/bench
ssh codedrifter@192.168.1.65 "chmod 644 /var/www/alfredoflores.dev/bench"
# Reload Caddy to pick up any Caddyfile change
ssh codedrifter@192.168.1.65 "sudo systemctl reload caddy"
```

The `chmod 644` is needed because `scp` may not preserve the executable bit (or it may, depending on umask). The static file doesn't need to be executable on the rpi4 because Caddy serves it as a file, not as a script.

After deploying, verify:
```bash
curl -fsSL alfredoflores.dev/bench | head -10
# Should print the script content with no caching
```

## 8. Release Flow

1. Bump `version` in `pyproject.toml` (e.g., `0.1.0` → `0.1.1`).
2. Bump `VERSION` in `install/bench` to match (e.g., `v0.1.0` → `v0.1.1`).
3. `git commit -am "release: v0.1.1"`.
4. `git tag v0.1.1 && git push --tags`.
5. `scp install/bench rpi4:/var/www/alfredoflores.dev/bench` (only if the script content changed, e.g., version bump).
6. `sudo systemctl reload caddy` on the rpi4 (only if `Caddyfile` changed).
7. Users on the old version run `bench update` to upgrade. New users run `curl ... | sh` and get the new version.

## 9. Dependencies

### Required on the user machine
- `curl` (universal)
- Internet access to `astral.sh` and `github.com`

### Optional (for the user)
- `~/.local/bin` on `$PATH` (else `bench` isn't callable; we tell them how to fix it)

### No new dependencies on the maintainer side
- No new services to run
- No new CI jobs
- No new accounts
- Only the existing Caddy on the rpi4

## 10. Testing

- **Unit tests** for the new subcommands:
  - `test_bench_update_calls_uv` — verifies `_cmd_update` shells out to `uv tool install --upgrade ...` with the right URL.
  - `test_bench_uninstall_calls_uv` — verifies `_cmd_uninstall` shells out to `uv tool uninstall cli-agent-bench`.
  - `test_bench_update_when_uv_missing_errors` — verifies the error message and exit code 1 when `uv` is not on PATH.
  - `test_bench_uninstall_when_uv_missing_errors` — same.
- **Manual end-to-end test on the rpi4**:
  ```bash
  curl -fsSL alfredoflores.dev/bench | sh
  bench --version
  bench update
  bench uninstall
  ```
- **Manual smoke test from a different machine** (e.g., the dev Mac):
  ```bash
  curl -fsSL alfredoflores.dev/bench | sh
  bench --check
  bench --only view --runs 1
  ```

## 11. Error Handling

- **No curl** → script exits 1 with "missing required command: curl".
- **uv install fails** → the user sees uv's error directly. We don't wrap or suppress it.
- **uv tool install fails** (e.g., the git tag doesn't exist) → user sees uv's error. We don't wrap.
- **`bench` not on PATH after install** → we print clear instructions. Soft fail.
- **User runs `bench update` without uv** → we print "uv not found" and point at the installer. Exit 1.
- **User runs `bench uninstall` without uv** → same.
- **Network failures** → user's terminal shows the curl/uv error. We don't add our own wrapping.

## 12. Out of Scope (v2 candidates)

- Auto-update check on every `bench` run.
- PyPI distribution (if/when you want broader discoverability).
- Static binary builds (PyInstaller/Nuitka) for Python-less machines.
- A web page at `alfredoflores.dev/bench` that shows install instructions (instead of just serving the script).
- Telemetry / anonymous install counts.
- A Windows install path.
