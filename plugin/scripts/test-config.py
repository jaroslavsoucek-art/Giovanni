#!/usr/bin/env python3
"""Test for the settings: environment, then docs/governance.config.yaml, then the default.

Run by scripts/run-lint-fixtures.sh (pre-push + CI). It holds what the config template promises
and no fixture can see:

  - every key of the template can be overridden with GIOVANNI_<KEY>, also one the lint has no
    default for. Such a key used to crash the reader, and with it the hooks that ask it: the
    gate on the confirm paths and the own-changes guard exited 0 and let everything through

Works in a temporary project. Synthetic test domain only (docs/test-domain.md).

Exit 0 = all assertions hold · 1 = a failure (listed on stdout).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
TEMPLATE = PLUGIN / "templates" / "governance.config.template.yaml"
sys.path.insert(0, str(PLUGIN / "scripts"))
from lint import DEFAULT_CONFIG, load_config  # noqa: E402

FAILS: list[str] = []
CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIOVANNI_") and k != "CLAUDE_PROJECT_DIR"}


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def find_bash():
    """The bash that runs the hooks, or None. Why not a bare "bash": test-external-write-gate.py."""
    path = shutil.which("bash")
    return None if path and os.name == "nt" and "system32" in path.lower() else path


def project(path: Path, config: str) -> Path:
    (path / "docs").mkdir(parents=True)
    (path / "docs" / "governance.config.yaml").write_text(config, encoding="utf-8")
    return path


def hook(repo: Path, name: str, event: dict, **extra_env: str):
    """The way Claude Code runs it."""
    env = dict(CLEAN_ENV, CLAUDE_PLUGIN_ROOT=PLUGIN.as_posix(), CLAUDE_PROJECT_DIR=str(repo),
               GIOVANNI_PYTHON=Path(sys.executable).as_posix(), **extra_env)
    return subprocess.run([find_bash(), (PLUGIN / "hooks" / name).as_posix()], input=json.dumps(event), cwd=str(repo),
                          env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)


def template_settings() -> dict:
    """Every top-level key the template offers, also a commented-out one, with the value it shows."""
    text = TEMPLATE.read_text(encoding="utf-8")
    shown = dict(re.findall(r"(?m)^# ([a-z][a-z0-9_]*):(.*)$", text))
    return {**{k: yaml.safe_load(v) for k, v in shown.items()}, **yaml.safe_load(text)}


def test_every_key_from_the_environment(tmp: Path) -> None:
    offered = template_settings()
    for key in ("memory_dir", "readonly_channels", "main_branch", "branch_warn_threshold"):
        check(key in offered, f"the template no longer offers {key}")
    repo = project(tmp / "template", TEMPLATE.read_text(encoding="utf-8"))
    path = repo / "docs" / "governance.config.yaml"
    for key, value in offered.items():
        kind = DEFAULT_CONFIG.get(key, value)
        if isinstance(kind, dict) or key == "schedule":
            continue                                    # structured blocks are file-only
        raw, want = (("false", False) if isinstance(kind, bool) else ("7", 7) if isinstance(kind, int)
                     else ("0.5", 0.5) if isinstance(kind, float) else ("a, b", ["a", "b"]) if isinstance(kind, list)
                     else ("other", "other"))
        path.write_text(yaml.safe_dump({key: value}), encoding="utf-8")
        name = f"GIOVANNI_{key.upper()}"
        os.environ[name] = raw
        try:
            got = load_config(repo)[key]
        except Exception as e:  # noqa: BLE001 — the crash is what this test is about
            got = repr(e)
        finally:
            del os.environ[name]
        check(got == want, f"{name}={raw} over {key} in the config: expected {want!r}, got {got!r}")


def test_gates_with_an_override(tmp: Path) -> None:
    repo = project(tmp / "gates", TEMPLATE.read_text(encoding="utf-8") + '\nautonomy:\n  confirm_paths: ["knowledge/*"]\n')
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=CLEAN_ENV)
    demoted = {"GIOVANNI_READONLY_CHANNELS": "slack"}
    p = hook(repo, "pre-edit-confirm.sh", {"tool_name": "Edit", "tool_input": {"file_path": str(repo / "knowledge" / "k.md")}}, **demoted)
    check('"ask"' in p.stdout, f"a demoted channel in the environment switched the confirm gate off: {p.stderr.strip()[-200:]}")
    p = hook(repo, "git-own-changes-guard.sh", {"tool_name": "Bash", "tool_input": {"command": "git add -A"}, "cwd": str(repo)}, **demoted)
    check(p.returncode == 2, f"a demoted channel in the environment switched the own-changes guard off: {p.stderr.strip()[-200:]}")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="giovanni-config."))
    for name in [k for k in os.environ if k.startswith("GIOVANNI_")]:
        del os.environ[name]
    try:
        test_every_key_from_the_environment(tmp)
        if find_bash():
            test_gates_with_an_override(tmp)
        else:
            print("  note: no usable bash on PATH — the hooks were not run")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if FAILS:
        print(f"config: {len(FAILS)} failure(s)")
        print("\n".join(f"  {f}" for f in FAILS))
        return 1
    print("config: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
