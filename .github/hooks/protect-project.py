#!/usr/bin/env python3
"""Pre-tool hook guarding ground truth, data/, hooks, git push, and committed tests."""

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WRITE_TOOL_HINTS = ("edit", "write", "create", "replace", "patch", "delete", "remove", "apply")
SHELL_TOOL_HINTS = ("shell", "bash", "execute", "terminal", "powershell", "command")
DESTRUCTIVE_CMD_RE = re.compile(
    r"((?:^|[^\d&])>>?(?!&)|\btee\b|\brm\b|\bmv\b|\bcp\b|\btouch\b|\btruncate\b|\bchmod\b|\bchown\b|\bsed\s+-i\b|\bperl\s+-i\b)",
    re.IGNORECASE,
)
PATCH_PATH_RE = re.compile(
    r"^\*{3}\s+(?:Add|Update|Delete)\s+File:\s*(.+?)\s*$|^\*{3}\s+Move\s+to:\s*(.+?)\s*$",
    re.MULTILINE | re.IGNORECASE,
)


def deny(reason: str) -> None:
    print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": reason}))
    sys.exit(0)


def normalize_rel(raw_path: str) -> str:
    p = Path(raw_path).expanduser()
    resolved = (p if p.is_absolute() else (REPO_ROOT / p)).resolve()
    try:
        return str(resolved.relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return str(resolved).replace("\\", "/")


def is_tracked(rel_path: str) -> bool:
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "--error-unmatch", "--", rel_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0


def extract_paths(args: dict) -> list[str]:
    paths: list[str] = []
    for key in ("path", "file", "filePath", "file_path", "target", "destination"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            paths.append(val.strip())
    return paths


def extract_patch_paths(text: str) -> list[str]:
    paths: list[str] = []
    for match in PATCH_PATH_RE.finditer(text):
        raw_path = (match.group(1) or match.group(2) or "").strip()
        if raw_path:
            paths.append(raw_path)
    return paths


def main() -> None:
    raw = sys.stdin.read().strip()
    if not raw:
        return

    payload = json.loads(raw)
    tool_name = str(payload.get("toolName") or "").lower()
    raw_tool_args = payload.get("toolArgs")

    patch_text = ""
    if isinstance(raw_tool_args, str):
        try:
            tool_args = json.loads(raw_tool_args)
        except json.JSONDecodeError:
            patch_text = raw_tool_args
            tool_args = {"command": raw_tool_args}
    elif isinstance(raw_tool_args, dict):
        tool_args = raw_tool_args
        for key in ("patch", "input", "diff"):
            val = tool_args.get(key)
            if isinstance(val, str):
                patch_text += "\n" + val
    else:
        return

    if not isinstance(tool_args, dict):
        return

    # 1. File-based & patch-based tools
    patch_paths = extract_patch_paths(patch_text) if patch_text else []
    paths = [normalize_rel(p) for p in extract_paths(tool_args) + patch_paths]
    is_write_tool = any(h in tool_name for h in WRITE_TOOL_HINTS) or bool(patch_paths)

    for rel in paths:
        if (
            rel == "benchmark/ground_truth"
            or rel.startswith("benchmark/ground_truth/")
            or "/benchmark/ground_truth/" in rel
        ):
            deny(f"Blocked by repository hook: '{rel}' is hidden ground truth and must not be accessed.")

        if is_write_tool:
            if rel == "data" or rel.startswith("data/") or "/data/" in rel:
                deny(f"Blocked by repository hook: '{rel}' is read-only raw experimental data.")
            if rel == ".github/hooks" or rel.startswith(".github/hooks/"):
                deny(f"Blocked by repository hook: '{rel}' defines the repository lock; edit it manually if needed.")
            if rel.startswith("tests/") and is_tracked(rel):
                deny(
                    f"Blocked by repository hook: '{rel}' is a committed test and is read-only for agents. "
                    "Put new tests in a new file in tests/ or fix the implementation instead."
                )

    # 2. Shell commands
    if any(h in tool_name for h in SHELL_TOOL_HINTS):
        cmd = str(tool_args.get("command") or tool_args.get("cmd") or "")
        if "benchmark/ground_truth" in cmd or "ground_truth/" in cmd:
            deny("Blocked by repository hook: shell commands must not access benchmark/ground_truth/.")
        if re.search(r"\bgit\s+push\b", cmd):
            deny("Blocked by repository hook: agents must never run git push. The user pushes manually.")
        if DESTRUCTIVE_CMD_RE.search(cmd):
            if re.search(r"(^|[\s'\"/])data/", cmd):
                deny("Blocked by repository hook: shell write/delete command targeting read-only data/.")
            if re.search(r"\.github/hooks/", cmd):
                deny("Blocked by repository hook: shell write/delete command targeting .github/hooks/.")
            for match in re.finditer(r"tests/[\w./-]+\.py", cmd):
                candidate = match.group(0)
                if is_tracked(candidate):
                    deny(
                        f"Blocked by repository hook: shell command appears to modify committed test '{candidate}'."
                    )


if __name__ == "__main__":
    main()
