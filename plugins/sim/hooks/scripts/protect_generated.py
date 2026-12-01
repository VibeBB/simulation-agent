#!/usr/bin/env python3
"""Deny direct writes to simulation outputs and sister responses."""

from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path
from typing import Any, cast

WRITE_COMMANDS = {"tee", "rm", "mv", "cp", "install", "truncate"}
SISTER_DOMAINS = frozenset(
    {
        "ux",
        "circuit",
        "mech",
        "wire",
        "fpga",
        "firmware",
        "dashboard",
        "prodeng",
        "doc",
        "bard",
    }
)
SISTER_ARTIFACT_NAMES = frozenset(
    {
        "ux-report.json",
        "ux-report.md",
        "prodeng-report.json",
        "prodeng-report.md",
        "dash-manifest.json",
        "design-report.json",
        "design-report.md",
    }
)
SISTER_ARTIFACT_SUFFIXES = (
    ".cmf.md",
    ".puml",
    ".mmd",
    ".scxml",
    ".xstate.json",
    ".odi.csv",
    ".stories.json",
    ".dash-report.json",
    ".dash-report.md",
    ".dash-protocol.h",
    ".dash-protocol.json",
    ".drawio",
    ".drawio.svg",
    ".drawio_lint.json",
)


def _is_sister_out_path(path: Path) -> bool:
    parts = [part.lower() for part in path.parts]
    name = path.name.lower()
    if name in SISTER_ARTIFACT_NAMES or name.endswith(SISTER_ARTIFACT_SUFFIXES):
        return True
    return len(parts) >= 2 and parts[0] == "out" and parts[1] in SISTER_DOMAINS


def _is_protected(value: str, root: Path) -> bool:
    candidate = Path(value.strip("'\""))
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        lexical = candidate.absolute().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    if lexical.parts and lexical.parts[0] == "out" and not _is_sister_out_path(lexical):
        return True
    if lexical.name.endswith(".sim-response.json"):
        return True
    if (
        lexical.name.endswith(".ux-response.json")
        and len(lexical.parts) == 2
        and lexical.parts[0] == "liaison"
    ):
        return True
    if _is_vision_artifact(lexical):
        return True
    try:
        relative = candidate.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return (
        bool(relative.parts and relative.parts[0] == "out" and not _is_sister_out_path(relative))
        or relative.name.endswith(".sim-response.json")
        or (
            relative.name.endswith(".ux-response.json")
            and len(relative.parts) == 2
            and relative.parts[0] == "liaison"
        )
        or _is_vision_artifact(relative)
    )


def _is_vision_artifact(path: Path) -> bool:
    if (
        len(path.parts) == 2
        and path.parts[0] == "liaison"
        and path.name.endswith(".bard-song.json")
    ):
        return True
    if path.parts == ("intake", "attachments", "manifest.jsonl"):
        return True
    if len(path.parts) >= 3 and path.parts[:2] == ("observations", "sim"):
        if path.suffix == ".jsonl" or path.name == "records-status.json":
            return True
        return path.parts[2] == ".sessions"
    return False


PATCH_PATH_PREFIXES = (
    "*** Update File:",
    "*** Add File:",
    "*** Delete File:",
    "*** Move to:",
    "+++ b/",
    "--- a/",
)


def _file_editor_target(payload: dict[str, Any], root: Path) -> bool:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return False
    tool_input = cast(dict[str, Any], tool_input)
    if payload.get("tool_name") in {"file_editor", "apply_patch"}:
        for key in ("path", "file_path", "filename", "target"):
            value = tool_input.get(key)
            if isinstance(value, str) and _is_protected(value, root):
                return True
        patch = tool_input.get("patch")
        if isinstance(patch, str):
            for line in patch.splitlines():
                line = line.strip()
                for prefix in PATCH_PATH_PREFIXES:
                    if line.startswith(prefix):
                        path = line.removeprefix(prefix).split("\t", 1)[0].strip()
                        if _is_protected(path, root):
                            return True
                        break
        return False
    if payload.get("tool_name") != "terminal":
        return False
    command = tool_input.get("command")
    if not isinstance(command, str):
        return False
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    if any(
        token in {">", ">>", "1>", "2>", "tee", "sed", "rm", "mv", "cp", "install"}
        for token in tokens
    ):
        return any(_is_protected(token, root) for token in tokens)
    return False


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"invalid hook input: {exc}", file=sys.stderr)
        return 2
    if not isinstance(payload, dict):
        return 2
    payload = cast(dict[str, Any], payload)
    event_root = (
        payload.get("working_dir") or os.environ.get("OPENHANDS_PROJECT_DIR") or os.getcwd()
    )
    root = Path(str(event_root)).resolve()
    if _file_editor_target(payload, root):
        print(
            "generated simulation outputs and *.sim-response.json files cannot be edited directly",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
