"""Local CLI for checked travel artifacts.

Renders `artifact.json`, `artifact.svg` and `run-report.json` from a travel
spec, with no backend, telemetry or external API.

The checking and rendering themselves live in `travel_svg.py`, vendored beside
this script and byte-identical to `straightedge_artifacts.travel_svg`, which the
hosted service imports directly. They used to live here, and the service loaded
this file by filesystem path at request time — so a CLI script was a production
dependency. This directory stays copyable on its own: the package is used when
installed, the neighbour when it is not. Standard library only, either way.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import platform
import sys
import time
from pathlib import Path
from typing import Any

try:
    from straightedge_artifacts.travel_svg import inspect_spec, render_svg
except ImportError:  # standalone skill: the copy vendored beside this script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from travel_svg import inspect_spec, render_svg


def _load(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Top-level JSON value must be an object.")
    return payload


def _source(payload: dict[str, Any]) -> tuple[dict[str, Any], str | None, int]:
    if payload.get("artifact_type") == "travel-itinerary" and isinstance(payload.get("data"), dict):
        return copy.deepcopy(payload["data"]), payload.get("artifact_id"), int(payload.get("revision", 0))
    return copy.deepcopy(payload), None, 0


def _canonical_id(spec: dict[str, Any]) -> str:
    raw = json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "trip-" + hashlib.sha256(raw).hexdigest()[:12]


def merge_patch(target: Any, patch: Any) -> Any:
    """Apply RFC 7396 JSON Merge Patch semantics."""
    if not isinstance(patch, dict):
        return copy.deepcopy(patch)
    if not isinstance(target, dict):
        target = {}
    result = copy.deepcopy(target)
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = merge_patch(result.get(key), value)
    return result


def emit(spec: dict[str, Any], output_dir: Path, parent_id: str | None = None, revision: int = 0) -> tuple[dict[str, Any], int]:
    started = time.monotonic()
    output_dir.mkdir(parents=True, exist_ok=True)
    findings = inspect_spec(spec)
    errors = [item for item in findings if item["severity"] == "error"]
    artifact_id = _canonical_id(spec)
    report = {
        "tool_version": "0.1.0",
        "operation": "render",
        "result": "failed" if errors else "success",
        "artifact_type": "travel-itinerary",
        "artifact_id": artifact_id,
        "finding_codes": [item["code"] for item in findings],
        "duration_ms": 0,
    }
    artifact = {
        "artifact_type": "travel-itinerary",
        "artifact_version": 1,
        "artifact_id": artifact_id,
        "parent_artifact_id": parent_id,
        "revision": revision,
        "data": spec,
        "view": {"template": "travel.timeline-calendar", "format": "svg"},
        "validation": {"status": "failed" if errors else "passed", "findings": findings},
        "outputs": {},
    }
    exit_code = 2 if errors else 0
    if not errors:
        svg_path = output_dir / "artifact.svg"
        svg_path.write_text(render_svg(spec, findings), encoding="utf-8")
        artifact["outputs"]["svg"] = str(svg_path.resolve())
    artifact_path = output_dir / "artifact.json"
    report_path = output_dir / "run-report.json"
    artifact["outputs"]["artifact"] = str(artifact_path.resolve())
    report["duration_ms"] = round((time.monotonic() - started) * 1000)
    artifact_path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return artifact, exit_code


def command_render(args: argparse.Namespace) -> int:
    payload = _load(args.input)
    spec, parent_id, revision = _source(payload)
    artifact, code = emit(spec, args.output_dir, parent_id=parent_id, revision=revision)
    print(json.dumps({"ok": code == 0, "artifact_id": artifact["artifact_id"], "output_dir": str(args.output_dir.resolve()), "findings": artifact["validation"]["findings"]}, ensure_ascii=False))
    return code


def command_revise(args: argparse.Namespace) -> int:
    artifact_payload = _load(args.artifact)
    spec, parent_id, revision = _source(artifact_payload)
    patch = _load(args.patch)
    revised = merge_patch(spec, patch)
    artifact, code = emit(revised, args.output_dir, parent_id=parent_id, revision=revision + 1)
    print(json.dumps({"ok": code == 0, "artifact_id": artifact["artifact_id"], "parent_artifact_id": parent_id, "output_dir": str(args.output_dir.resolve()), "findings": artifact["validation"]["findings"]}, ensure_ascii=False))
    return code


def command_inspect(args: argparse.Namespace) -> int:
    payload = _load(args.input)
    spec, _, _ = _source(payload)
    findings = inspect_spec(spec)
    has_errors = any(item["severity"] == "error" for item in findings)
    print(json.dumps({"ok": not has_errors, "findings": findings}, ensure_ascii=False, indent=2))
    return 2 if has_errors else 0


def command_doctor(_: argparse.Namespace) -> int:
    print(json.dumps({
        "ok": True,
        "tool_version": "0.1.0",
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "dependencies": "python-standard-library-only",
    }, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    render = commands.add_parser("render", help="Validate and render a JSON itinerary.")
    render.add_argument("input", type=Path)
    render.add_argument("--output-dir", type=Path, required=True)
    render.set_defaults(handler=command_render)

    revise = commands.add_parser("revise", help="Apply a merge patch and rerender.")
    revise.add_argument("artifact", type=Path)
    revise.add_argument("patch", type=Path)
    revise.add_argument("--output-dir", type=Path, required=True)
    revise.set_defaults(handler=command_revise)

    inspect = commands.add_parser("inspect", help="Validate without rendering.")
    inspect.add_argument("input", type=Path)
    inspect.set_defaults(handler=command_inspect)

    doctor = commands.add_parser("doctor", help="Print privacy-safe environment diagnostics.")
    doctor.set_defaults(handler=command_doctor)
    return parser


def main() -> int:
    try:
        args = build_parser().parse_args()
        return int(args.handler(args))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": {"code": "BAD_INPUT", "message": str(exc)}}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
