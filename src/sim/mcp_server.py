"""Low-level stdio MCP server exposing deterministic simulation entry points."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from jsonschema import Draft202012Validator
from mcp import types
from mcp.server import Server, ServerRequestContext
from mcp.server.lowlevel import NotificationOptions
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server

from . import __version__, _vrp
from .brief import load_brief, schema
from .doctor import run_doctor
from .imports import write_import_record
from .liaison import StaleInputError, ux_respond
from .liaison import inbox as liaison_inbox
from .records import (
    RECORDERS,
    DecisionInput,
    InsightStatusInput,
    ReadInput,
    ReconcileInput,
    SongReceiptInput,
    StageImpressionInput,
    VisionReviewInput,
    records_digest,
    records_search,
    records_summary,
)
from .requests import load_request
from .responses import write_response
from .run import run_simulation
from .workspace import workspace_path, workspace_root

ANALYSES = ("spice", "pdn", "thermal", "wca", "emc", "dft", "fem", "rf", "ruggedness", "lifetime")
WRITING_TOOLS = {
    "sim_run",
    "sim_gates",
    "sim_import",
    "sim_respond",
    "sim_record_decision",
    "sim_record_impression",
    "sim_record_vision_review",
    "sim_record_reconcile",
    "sim_record_insight",
    "sim_record_song_receipt",
    "sim_record_read",
    "sim_ux_respond",
    *(f"sim_{analysis}" for analysis in ANALYSES),
}
RECORDERS_MCP = {
    "sim_record_decision": RECORDERS["decision"],
    "sim_record_impression": RECORDERS["impression"],
    "sim_record_vision_review": RECORDERS["vision-review"],
    "sim_record_reconcile": RECORDERS["reconcile"],
    "sim_record_insight": RECORDERS["insight"],
    "sim_record_song_receipt": RECORDERS["song-receipt"],
    "sim_record_read": RECORDERS["read"],
}
DESCRIPTIONS = {
    "sim_doctor": (
        "Probe the simulation tool environment (solvers, interpreters) and report "
        "what is available. Read-only; writes nothing."
    ),
    "sim_validate_brief": (
        "Validate a *.sim.json brief against the strict schema. Writes nothing."
    ),
    "sim_run": (
        "Run the brief's declared analyses and write the report bundle under "
        "out/<name>/ (sim-report.json/md, manifest, provenance, solver artifacts). "
        "Verdicts are deterministic; unknown is blocking."
    ),
    "sim_gates": (
        "Run every declared analysis and return the aggregate gate verdict, "
        "writing the same out/<name>/ report bundle. Deterministic; unknown is blocking."
    ),
    "sim_import": (
        "Validate a sibling-agent import file and record it under out/<name>/ "
        "for use by the brief. Writes an import record."
    ),
    "sim_respond": (
        "Answer a sibling *.sim-request.json: runs the requested analysis and "
        "writes <name>.sim-response.json with a deterministic status."
    ),
    "sim_schema": ("Return the JSON schema of the simulation brief. Writes nothing."),
    "sim_record_decision": (
        "Append a VibeBB decision record to observations/sim/decisions.jsonl "
        "(principles, options, evidence, risks). Advisory; never changes a verdict."
    ),
    "sim_record_impression": (
        "Append a stage impression bound to artifact hashes in "
        "observations/sim/impressions.jsonl. Advisory; never changes a verdict."
    ),
    "sim_record_vision_review": (
        "Append a vision review for an image or vision tool event to "
        "observations/sim/vision-reviews.jsonl. Advisory; never changes a verdict."
    ),
    "sim_records_status": (
        "Report record counts per log and the last Stop-hook verdict. Writes nothing."
    ),
    "sim_record_reconcile": (
        "Reconcile the primary and blind (and round-2 tiebreak) vision reviews of one "
        "dual-review plot in observations/sim/reconciles.jsonl. A split after the "
        "tiebreak stays unknown. Advisory; never changes a verdict."
    ),
    "sim_record_insight": (
        "Record the lifecycle (adopted, rejected, deferred, disputed, resolved) of an "
        "idea or concern in observations/sim/insights.jsonl. Advisory."
    ),
    "sim_record_song_receipt": (
        "Record the one-time, sha256-pinned receipt of a liaison/<id>.bard-song.json "
        "addressed to sim. A receipt never requests another song. Advisory."
    ),
    "sim_record_read": (
        "Record a read receipt for a sister impression found through "
        "sim_records_search or sim_records_digest. Advisory."
    ),
    "sim_records_digest": (
        "Summarise family records: recent impressions, open concerns and unread "
        "sister impressions. Writes nothing."
    ),
    "sim_records_search": (
        "Search family VRP records by text, plugin, kind or stage. Writes nothing."
    ),
    "sim_plots": (
        "Return inline PNG plots from an existing out/<name>/sim-report.json, "
        "verifying each sha256. Read-only; writes nothing."
    ),
    "sim_ux_inbox": (
        "List liaison/*.ux-request.json states (new/blocked/answered/stale) plus "
        "malformed files. Read-only; writes nothing."
    ),
    "sim_ux_respond": (
        "Write liaison/<id>.ux-response.json for a sim-targeted ux-request with a "
        "deterministic status. 'done' is forbidden without passing gates, "
        "artifacts, and valid record refs."
    ),
}
for _analysis in ANALYSES:
    DESCRIPTIONS[f"sim_{_analysis}"] = (
        f"Run only the {_analysis} analysis of the brief and write its results "
        "under out/<name>/. Verdicts are deterministic; unknown is blocking."
    )


_UNSCOPED_TOOLS = {"sim_doctor", "sim_schema"}


def _workspace(arguments: dict[str, object]) -> Path:
    value = arguments.get("workspace")
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ValueError("workspace must be the absolute path of the conversation workspace")
    root = workspace_path(value)
    if not root.is_dir():
        raise ValueError("workspace must be an existing directory")
    return root


def tool_specs() -> list[types.Tool]:
    schemas: dict[str, dict[str, object]] = {
        "sim_doctor": {"type": "object", "properties": {}, "additionalProperties": False},
        "sim_validate_brief": {
            "type": "object",
            "properties": {"brief": {"type": "string"}},
            "required": ["brief"],
            "additionalProperties": False,
        },
        "sim_run": {
            "type": "object",
            "properties": {
                "brief": {"type": "string"},
                "only": {"type": "array", "items": {"type": "string", "enum": list(ANALYSES)}},
                "out": {"type": "string"},
            },
            "required": ["brief"],
            "additionalProperties": False,
        },
        "sim_gates": {
            "type": "object",
            "properties": {"brief": {"type": "string"}, "out": {"type": "string"}},
            "required": ["brief"],
            "additionalProperties": False,
        },
        "sim_import": {
            "type": "object",
            "properties": {"file": {"type": "string"}, "brief": {"type": "string"}},
            "required": ["file", "brief"],
            "additionalProperties": False,
        },
        "sim_respond": {
            "type": "object",
            "properties": {
                "request": {"type": "string"},
                "decision_refs": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["request"],
            "additionalProperties": False,
        },
        "sim_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        "sim_plots": {
            "type": "object",
            "properties": {"out_dir": {"type": "string"}},
            "required": ["out_dir"],
            "additionalProperties": False,
        },
        "sim_ux_inbox": {"type": "object", "properties": {}, "additionalProperties": False},
        "sim_ux_respond": {
            "type": "object",
            "properties": {
                "request": {"type": "string"},
                "status": {
                    "type": "string",
                    "enum": [
                        "accepted",
                        "in_progress",
                        "done",
                        "needs_info",
                        "rejected",
                        "deferred",
                    ],
                },
                "reason": {"type": "string"},
                "questions_for_user": {"type": "array", "items": {"type": "string"}},
                "reports": {"type": "array", "items": {"type": "string"}},
                "gate_verdicts": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "gate": {"type": "string"},
                            "verdict": {
                                "type": "string",
                                "enum": ["pass", "fail", "unknown"],
                            },
                        },
                        "required": ["gate", "verdict"],
                        "additionalProperties": False,
                    },
                },
                "artifacts": {"type": "array", "items": {"type": "string"}},
                "decision_refs": {"type": "array", "items": {"type": "string"}},
                "impression_refs": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["request", "status"],
            "additionalProperties": False,
        },
        "sim_record_decision": DecisionInput.model_json_schema(),
        "sim_record_impression": StageImpressionInput.model_json_schema(),
        "sim_record_vision_review": VisionReviewInput.model_json_schema(),
        "sim_record_reconcile": ReconcileInput.model_json_schema(),
        "sim_record_insight": InsightStatusInput.model_json_schema(),
        "sim_record_song_receipt": SongReceiptInput.model_json_schema(),
        "sim_record_read": ReadInput.model_json_schema(),
        "sim_records_status": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "sim_records_digest": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "sim_records_search": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "system": {"type": "string"},
                "kind": {"type": "string", "enum": ["stage_impression", "vision_review"]},
                "stage": {"type": "string"},
                "artifact": {"type": "string"},
                "severity": {"type": "string", "enum": ["info", "warning", "error"]},
                "open_only": {"type": "boolean"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200},
            },
            "additionalProperties": False,
        },
    }
    for analysis in ANALYSES:
        schemas[f"sim_{analysis}"] = {
            "type": "object",
            "properties": {"brief": {"type": "string"}, "out": {"type": "string"}},
            "required": ["brief"],
            "additionalProperties": False,
        }
    for name, value in schemas.items():
        if name not in _UNSCOPED_TOOLS:
            properties = cast(dict[str, object], value["properties"])
            properties["workspace"] = {
                "type": "string",
                "description": "Absolute path of the selected conversation workspace.",
            }
            value["required"] = [*cast(list[str], value.get("required", [])), "workspace"]
    return [
        types.Tool(
            name=name,
            description=DESCRIPTIONS.get(name, name),
            input_schema=value,
            annotations=types.ToolAnnotations(
                title=name,
                read_only_hint=name not in WRITING_TOOLS,
                destructive_hint=False,
                idempotent_hint=name not in WRITING_TOOLS,
                open_world_hint=False,
            ),
        )
        for name, value in schemas.items()
    ]


async def list_tools(
    ctx: ServerRequestContext | None, params: types.PaginatedRequestParams | None
) -> types.ListToolsResult:
    return types.ListToolsResult(tools=tool_specs())


def _string_argument(arguments: dict[str, object], name: str) -> str:
    value = arguments.get(name)
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    return value


def _optional_string_argument(arguments: dict[str, object], name: str) -> str | None:
    value = arguments.get(name)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    return value


def _analysis_selection(arguments: dict[str, object]) -> set[str] | None:
    value = arguments.get("only")
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValueError("only must be an array of strings")
    selection: set[str] = set()
    for item in cast(list[object], value):
        if not isinstance(item, str):
            raise ValueError("only must be an array of strings")
        selection.add(item)
    return selection or None


def dispatch_tool(
    name: str, arguments: dict[str, object], root: Path | None = None
) -> dict[str, object]:
    root = root or workspace_root()
    if name == "sim_doctor":
        return {**run_doctor()[0]}
    if name == "sim_schema":
        return schema()
    if name == "sim_validate_brief":
        brief = load_brief(workspace_path(_string_argument(arguments, "brief"), root))
        return {"verdict": "pass", "name": brief.name, "schema_version": brief.schema_version}
    if name in {"sim_run", "sim_gates", *(f"sim_{x}" for x in ANALYSES)}:
        brief_path = workspace_path(_string_argument(arguments, "brief"), root)
        brief = load_brief(brief_path)
        only = (
            {name.removeprefix("sim_")}
            if name.startswith("sim_") and name not in {"sim_run", "sim_gates"}
            else _analysis_selection(arguments)
        )
        out = _optional_string_argument(arguments, "out")
        out_dir = (
            workspace_path(
                workspace_path(out, root) / brief.name,
                root,
            )
            if out
            else workspace_path(root / "out" / brief.name, root)
        )
        return {**run_simulation(brief, brief_path, root, out_dir, only)}
    if name == "sim_import":
        brief = load_brief(workspace_path(_string_argument(arguments, "brief"), root))
        return {
            "verdict": "pass",
            "import": write_import_record(
                _string_argument(arguments, "file"),
                root,
                workspace_path(root / "out" / brief.name, root),
            ),
        }
    if name in RECORDERS_MCP:
        return RECORDERS_MCP[name](arguments, root)
    if name == "sim_records_status":
        return records_summary(root)
    if name == "sim_records_digest":
        return records_digest(root)
    if name == "sim_records_search":
        return records_search(arguments, root)
    if name == "sim_ux_inbox":
        return liaison_inbox(root)
    if name == "sim_ux_respond":
        return ux_respond(dict(arguments), root)
    if name == "sim_plots":
        out_dir = workspace_path(_string_argument(arguments, "out_dir"), root)
        report_path = out_dir / "sim-report.json"
        if not report_path.is_file():
            raise ValueError(f"no sim-report.json under {out_dir}")
        report = cast(dict[str, object], json.loads(report_path.read_text(encoding="utf-8")))
        return {"plots": report.get("plots", []), "plot_errors": report.get("plot_errors", [])}
    if name == "sim_respond":
        request_path = workspace_path(_string_argument(arguments, "request"), root)
        request = load_request(request_path)
        try:
            brief_path = workspace_path(request.brief_path, root)
        except ValueError as exc:
            path = write_response(
                request_path,
                request.request_id,
                "needs_info",
                reasons=[f"brief path is invalid: {exc}"],
                root=root,
            )
            return {
                "status": "needs_info",
                "response": str(path),
                "reasons": [f"brief path is invalid: {exc}"],
            }
        if not brief_path.is_file():
            path = write_response(
                request_path,
                request.request_id,
                "needs_info",
                reasons=["brief file is missing"],
                root=root,
            )
            return {"status": "needs_info", "response": str(path)}
        try:
            brief = load_brief(brief_path)
        except ValueError as exc:
            path = write_response(
                request_path,
                request.request_id,
                "needs_info",
                reasons=[f"brief is invalid: {exc}"],
                root=root,
            )
            return {
                "status": "needs_info",
                "response": str(path),
                "reasons": [f"brief is invalid: {exc}"],
            }
        if request.kind != "any" and getattr(brief, request.kind) is None:
            path = write_response(
                request_path,
                request.request_id,
                "needs_info",
                reasons=[f"brief does not declare {request.kind}"],
                root=root,
            )
            return {"status": "needs_info", "response": str(path)}
        out_dir = workspace_path(root / "out" / brief.name, root)
        report = run_simulation(
            brief,
            brief_path,
            root,
            out_dir,
            {request.kind} if request.kind != "any" else None,
        )
        verdict = report["verdict"]
        status = (
            "accepted" if verdict == "pass" else "rejected" if verdict == "fail" else "needs_info"
        )
        path = write_response(
            request_path,
            request.request_id,
            status,
            verdict,
            out_dir / "sim-report.json",
            brief_path,
            cast(list[str] | None, arguments.get("decision_refs")),
            [] if status != "needs_info" else ["analysis verdict is unknown"],
            root=root,
        )
        return {"status": status, "verdict": verdict, "response": str(path)}
    raise ValueError(f"unknown tool {name!r}")


IMAGE_TOOLS = {
    "sim_run",
    "sim_gates",
    "sim_respond",
    "sim_plots",
    *(f"sim_{analysis}" for analysis in ANALYSES),
}
MAX_PLOT_IMAGES = 8


def _payload_images(
    payload: dict[str, object], root: Path
) -> tuple[list[types.ImageContent], list[str], int]:
    """Load up to MAX_PLOT_IMAGES verified PNGs referenced by payload['plots']."""
    plots = payload.get("plots")
    images: list[types.ImageContent] = []
    mismatches: list[str] = []
    loaded = 0
    if not isinstance(plots, list):
        return images, mismatches, 0
    for item in cast(list[object], plots):
        if not isinstance(item, dict):
            continue
        entry = cast(dict[str, object], item)
        rel = entry.get("path")
        expected = entry.get("sha256")
        if not isinstance(rel, str) or not isinstance(expected, str):
            continue
        try:
            path = workspace_path(rel, root)
        except ValueError:
            mismatches.append(rel)
            continue
        if not path.is_file() or path.suffix != ".png":
            mismatches.append(rel)
            continue
        blob = path.read_bytes()
        if hashlib.sha256(blob).hexdigest() != expected:
            mismatches.append(rel)
            continue
        loaded += 1
        if len(images) < MAX_PLOT_IMAGES:
            images.append(
                types.ImageContent(
                    type="image",
                    data=base64.b64encode(blob).decode("ascii"),
                    mime_type="image/png",
                    _meta=_vrp.rendered_image_metadata(path, blob, "sim"),
                )
            )
    return images, mismatches, max(0, loaded - MAX_PLOT_IMAGES)


async def call_tool(
    ctx: ServerRequestContext | None, params: types.CallToolRequestParams
) -> types.CallToolResult:
    name, arguments = params.name, params.arguments or {}
    spec = next((tool for tool in tool_specs() if tool.name == name), None)
    if spec is not None:
        errors = sorted(
            Draft202012Validator(spec.input_schema).iter_errors(  # pyright: ignore[reportUnknownMemberType]
                arguments
            ),
            key=lambda error: list(error.absolute_path),
        )
        if errors:
            first = errors[0]
            key = ".".join(str(part) for part in first.absolute_path)
            message = first.message if not key else f"'{key}': {first.message}"
            return types.CallToolResult(
                content=_with_image_metadata(
                    [types.TextContent(type="text", text=f"Input validation error: {message}")]
                ),
                is_error=True,
            )
    is_error = False
    payload: dict[str, object]
    root = workspace_root()
    try:
        if spec is not None and name not in _UNSCOPED_TOOLS:
            root = _workspace(arguments)
            scoped = {key: value for key, value in arguments.items() if key != "workspace"}
            payload = dispatch_tool(name, scoped, root)
        else:
            payload = dispatch_tool(name, arguments)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        payload = {"verdict": "fail", "detail": str(exc)}
        if isinstance(exc, StaleInputError):
            payload["error_type"] = "stale_input"
        is_error = True
    images: list[types.ImageContent] = []
    if not is_error and name in IMAGE_TOOLS:
        images, mismatches, omitted = _payload_images(payload, root)
        if mismatches:
            payload["plot_hash_mismatches"] = mismatches
        if omitted:
            payload["plots_omitted"] = omitted
    return types.CallToolResult(
        content=_with_image_metadata(
            [
                types.TextContent(
                    type="text",
                    text=json.dumps(payload, indent=2, sort_keys=True),
                ),
                *images,
            ]
        ),
        is_error=is_error,
    )


async def _serve() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name=f"sim/{__version__}",
                server_version=__version__,
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


def main() -> None:
    asyncio.run(_serve())


server = Server(f"sim-mcp/{__version__}", on_list_tools=list_tools, on_call_tool=call_tool)


def _with_image_metadata(content: Sequence[types.ContentBlock]) -> list[types.ContentBlock]:
    """Keep producer identity in text because SDK image conversion can omit metadata."""
    inline_images: list[dict[str, object]] = []
    for block in content:
        if not isinstance(block, types.ImageContent):
            continue
        identity: object = (block.meta or {}).get("vibebb_image_identity")
        if not isinstance(identity, dict):
            continue
        claim = cast(dict[str, object], identity)
        inline_images.append(
            {
                "path": claim.get("path"),
                "sha256": claim.get("sha256"),
                "attached": True,
                "identity_status": "bound",
                "image_identity": claim,
            }
        )
    if not inline_images:
        return list(content)
    return [
        *content,
        types.TextContent(type="text", text=json.dumps({"inline_images": inline_images})),
    ]


if __name__ == "__main__":
    main()
