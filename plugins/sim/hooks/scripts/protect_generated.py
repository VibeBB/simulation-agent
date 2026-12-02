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
COMMAND_SEPARATORS = {"|", "||", "&", "&&", ";", "(", ")"}
SIM_ARTIFACT_NAMES = {"sim-report.json", "sim-report.md"}
SIM_ARTIFACT_SUFFIXES = (".sim-response.json", ".sim-provenance.json")


def _owns_liaison_response(value: str, root: Path) -> bool:
    path = Path(value.replace("\\", "/"))
    if path.parent.name != "liaison" or not path.name.endswith(".ux-response.json"):
        return False
    stem = path.name.removesuffix(".ux-response.json")
    for candidate, field in (
        (path.with_name(f"{stem}.ux-request.json"), "target_agent"),
        (path, "responder"),
    ):
        try:
            candidate = (root / candidate).resolve()
            candidate.relative_to(root.resolve())
            envelope: object = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError, RuntimeError):
            continue
        if isinstance(envelope, dict):
            owner = cast(dict[str, object], envelope).get(field)
            if isinstance(owner, str):
                return owner == "sim"
    return False


def _is_sim_name(path: Path) -> bool:
    return path.name in SIM_ARTIFACT_NAMES or path.name.endswith(SIM_ARTIFACT_SUFFIXES)


def _has_sim_report(directory: Path) -> bool:
    report = directory / "sim-report.json"
    return not report.is_symlink() and report.is_file()


def _is_sim_artifact(path: Path, root: Path) -> bool:
    if _is_sim_name(path) or _has_sim_report(path):
        return True
    if path.name == "imports.json" and path.is_file():
        try:
            entries: object = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if isinstance(entries, list) and entries:
            return all(
                isinstance(entry, dict)
                and {"system", "path", "sha256", "extracted"} <= entry.keys()
                for entry in cast(list[object], entries)
            )
    return any(
        _has_sim_report(parent)
        for parent in path.parents
        if parent == root or root in parent.parents
    )


def _is_protected(value: str, root: Path) -> bool:
    candidate = Path(value.strip("'\""))
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        lexical = candidate.absolute().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    if _is_sim_name(lexical) or _is_vision_artifact(lexical):
        return True
    if _owns_liaison_response(str(lexical), root):
        return True
    try:
        relative = candidate.resolve().relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError):
        return False
    return (
        _is_sim_artifact(root / relative, root)
        or _owns_liaison_response(str(relative), root)
        or _is_vision_artifact(relative)
    )


def _is_vision_artifact(path: Path) -> bool:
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
    tool_name = payload.get("tool_name")
    action = tool_input.get("command") or tool_input.get("action")
    if tool_name == "file_editor" and action in ("view", "read", "undo_edit"):
        return False
    if tool_name in {"file_editor", "apply_patch"}:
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
        lexer = shlex.shlex(command, posix=True, punctuation_chars="|&;()<>")
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        return False
    if any(
        token in {">", ">>", "1>", "2>"} and _is_protected(tokens[index + 1], root)
        for index, token in enumerate(tokens[:-1])
    ):
        return True
    start = 0
    for index, token in enumerate(tokens):
        if token in COMMAND_SEPARATORS:
            if _terminal_writes(tokens[start:index], root):
                return True
            start = index + 1
    return _terminal_writes(tokens[start:], root)


def _terminal_writes(tokens: list[str], root: Path) -> bool:
    if not tokens:
        return False
    command_name = Path(tokens[0]).name
    if command_name in {"cp", "install"} and len(tokens) > 1:
        return _is_protected(tokens[-1], root)
    if command_name in WRITE_COMMANDS or (
        command_name == "sed" and any(token.startswith("-i") for token in tokens[1:])
    ):
        return any(_is_protected(token, root) for token in tokens[1:])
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
