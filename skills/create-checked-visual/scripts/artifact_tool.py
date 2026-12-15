"""Local CLI for checked travel and flight-ticket artifacts.

Renders `artifact.json`, `artifact.svg` and `run-report.json` from a travel or
flight-ticket spec, with no backend, telemetry or external API.

The checking and rendering themselves live in `travel_svg.py` and
`flight_svg.py`, vendored beside this script and byte-identical to
`straightedge_artifacts.travel_svg` and `flight_svg.py`, which the hosted
service imports directly. This directory stays copyable on its own: the package
is used when installed, the neighbour when it is not. Standard library only,
either way.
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
    from straightedge_artifacts.flight_svg import inspect_spec as inspect_flight
    from straightedge_artifacts.flight_svg import render_svg as render_flight
    from straightedge_artifacts.travel_svg import inspect_spec as inspect_travel
    from straightedge_artifacts.travel_svg import render_svg as render_travel
except ImportError:  # standalone skill: the copies vendored beside this script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from flight_svg import inspect_spec as inspect_flight
    from flight_svg import render_svg as render_flight
    from travel_svg import inspect_spec as inspect_travel
    from travel_svg import render_svg as render_travel


ARTIFACT_FAMILIES: dict[str, dict[str, Any]] = {
    "travel-itinerary": {
        "id_prefix": "trip-",
        "view": "travel.timeline-calendar",
        "inspect": inspect_travel,
        "render": render_travel,
    },
    "flight-ticket": {
        "id_prefix": "flight-",
        "view": "flight.ticket",
        "inspect": inspect_flight,
        "render": render_flight,
    },
}


def _load(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Top-level JSON value must be an object.")
    return payload


def detect_artifact_type(spec: dict[str, Any]) -> str:
    """A raw spec does not carry its family; the shape is unambiguous here."""
    if (
        isinstance(spec, dict)
        and all(key in spec for key in ("departure", "arrival", "flight"))
        and "start_date" not in spec
    ):
        return "flight-ticket"
    return "travel-itinerary"


def _family(artifact_type: str) -> dict[str, Any]:
    try:
        return ARTIFACT_FAMILIES[artifact_type]
    except KeyError as exc:
        raise ValueError(f"Unsupported artifact type {artifact_type!r}.") from exc


def inspect_spec(spec: dict[str, Any], artifact_type: str | None = None) -> list[dict[str, str]]:
    """Inspect a raw spec, dispatching on its shape unless the type is explicit."""
    return _family(artifact_type or detect_artifact_type(spec))["inspect"](spec)


def render_svg(spec: dict[str, Any], findings: list[dict[str, str]] | None = None,
               artifact_type: str | None = None) -> str:
    """Render a raw spec. Kept for callers that used the travel-only helper."""
    family = _family(artifact_type or detect_artifact_type(spec))
    return family["render"](spec, findings)


def _source(payload: dict[str, Any]) -> tuple[dict[str, Any], str | None, int, str | None]:
    artifact_type = payload.get("artifact_type")
    if artifact_type in ARTIFACT_FAMILIES and isinstance(payload.get("data"), dict):
        return (
            copy.deepcopy(payload["data"]),
            payload.get("artifact_id"),
            int(payload.get("revision", 0)),
            artifact_type,
        )
    return copy.deepcopy(payload), None, 0, None


def _canonical_id(spec: dict[str, Any], prefix: str = "trip-") -> str:
    raw = json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return prefix + hashlib.sha256(raw).hexdigest()[:12]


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


def emit(
    spec: dict[str, Any],
    output_dir: Path,
    parent_id: str | None = None,
    revision: int = 0,
    artifact_type: str | None = None,
) -> tuple[dict[str, Any], int]:
    started = time.monotonic()
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_type = artifact_type or detect_artifact_type(spec)
    family = _family(artifact_type)
    findings = family["inspect"](spec)
    errors = [item for item in findings if item["severity"] == "error"]
    artifact_id = _canonical_id(spec, family["id_prefix"])
    report = {
        "tool_version": "0.2.0",
        "operation": "render",
        "result": "failed" if errors else "success",
        "artifact_type": artifact_type,
        "artifact_id": artifact_id,
        "finding_codes": [item["code"] for item in findings],
        "duration_ms": 0,
    }
    artifact = {
        "artifact_type": artifact_type,
        "artifact_version": 1,
        "artifact_id": artifact_id,
        "parent_artifact_id": parent_id,
        "revision": revision,
        "data": spec,
        "view": {"template": family["view"], "format": "svg"},
        "validation": {"status": "failed" if errors else "passed", "findings": findings},
        "outputs": {},
    }
    exit_code = 2 if errors else 0
    if not errors:
        svg_path = output_dir / "artifact.svg"
        svg_path.write_text(family["render"](spec, findings), encoding="utf-8")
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
    spec, parent_id, revision, artifact_type = _source(payload)
    artifact, code = emit(
        spec, args.output_dir,
        parent_id=parent_id, revision=revision, artifact_type=artifact_type,
    )
    print(json.dumps({
        "ok": code == 0,
        "artifact_id": artifact["artifact_id"],
        "artifact_type": artifact["artifact_type"],
        "output_dir": str(args.output_dir.resolve()),
        "findings": artifact["validation"]["findings"],
    }, ensure_ascii=False))
    return code


def command_revise(args: argparse.Namespace) -> int:
    artifact_payload = _load(args.artifact)
    spec, parent_id, revision, artifact_type = _source(artifact_payload)
    patch = _load(args.patch)
    revised = merge_patch(spec, patch)
    artifact, code = emit(
        revised, args.output_dir,
        parent_id=parent_id, revision=revision + 1, artifact_type=artifact_type,
    )
    print(json.dumps({
        "ok": code == 0,
        "artifact_id": artifact["artifact_id"],
        "artifact_type": artifact["artifact_type"],
        "parent_artifact_id": parent_id,
        "output_dir": str(args.output_dir.resolve()),
        "findings": artifact["validation"]["findings"],
    }, ensure_ascii=False))
    return code


def command_inspect(args: argparse.Namespace) -> int:
    payload = _load(args.input)
    spec, _, _, artifact_type = _source(payload)
    findings = inspect_spec(spec, artifact_type)
    has_errors = any(item["severity"] == "error" for item in findings)
    print(json.dumps({
        "ok": not has_errors,
        "artifact_type": artifact_type or detect_artifact_type(spec),
        "findings": findings,
    }, ensure_ascii=False, indent=2))
    return 2 if has_errors else 0


def command_doctor(_: argparse.Namespace) -> int:
    print(json.dumps({
        "ok": True,
        "tool_version": "0.2.0",
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "dependencies": "python-standard-library-only",
    }, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    render = commands.add_parser("render", help="Validate and render a JSON itinerary or flight ticket.")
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
