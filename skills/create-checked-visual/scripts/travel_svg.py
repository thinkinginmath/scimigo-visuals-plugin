"""Travel-itinerary checking and rendering.

A day-grid schedule: one column per day, named rows for city, accommodation,
each part of day, and transport. Distinct from the roadmap renderer, which is a
proportional calendar timeline.

This is the single source of truth. It used to live only in
`skills/create-checked-visual/scripts/artifact_tool.py` and was loaded into the
service by filesystem path at request time, which made a 400-line CLI script a
production dependency: one `excludeFiles` glob away from taking the whole travel
family down with "Travel renderer assets are missing from the deployment".

A byte-identical copy sits beside that CLI so the skill directory stays the
self-contained, copyable unit it is documented to be: the CLI imports this
module when the package is installed and falls back to its neighbour when it is
not. `tests/test_skill_is_self_contained.py` fails if the two drift.

Pure standard library, so the skill keeps working offline with no install.
"""
from __future__ import annotations

import html
from collections import defaultdict
from datetime import date, timedelta
from typing import Any


PERIODS = ("am", "pm", "evening")
VALID_STATUSES = {"booked", "planned", "tentative"}
STATUS_COLORS = {
    "booked": ("#dff4ea", "#177a52"),
    "planned": ("#e7efff", "#315fbd"),
    "tentative": ("#fff1d6", "#a26200"),
}


def finding(code: str, severity: str, message: str, path: str = "$") -> dict[str, str]:
    return {"code": code, "severity": severity, "message": message, "path": path}


def parse_date(value: Any, path: str, findings: list[dict[str, str]]) -> date | None:
    if not isinstance(value, str):
        findings.append(finding("INVALID_DATE", "error", "Expected an ISO date string.", path))
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        findings.append(finding("INVALID_DATE", "error", f"Invalid ISO date: {value!r}.", path))
        return None


def inspect_spec(spec: dict[str, Any]) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    for key in ("title", "start_date", "end_date"):
        if not spec.get(key):
            findings.append(finding("MISSING_FIELD", "error", f"Missing required field {key!r}.", f"$.{key}"))

    start = parse_date(spec.get("start_date"), "$.start_date", findings)
    end = parse_date(spec.get("end_date"), "$.end_date", findings)
    if start is None or end is None:
        return findings
    if end < start:
        findings.append(finding("INVALID_RANGE", "error", "end_date precedes start_date.", "$.end_date"))
        return findings
    if (end - start).days + 1 > 21:
        findings.append(finding("TRIP_TOO_LONG", "error", "The fixed calendar supports at most 21 days.", "$"))

    collections = ("stays", "events", "travel", "free_periods")
    for name in collections:
        if name in spec and not isinstance(spec[name], list):
            findings.append(finding("INVALID_COLLECTION", "error", f"{name} must be an array.", f"$.{name}"))
    if any(item["severity"] == "error" for item in findings):
        return findings

    stays_by_night: dict[date, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    for index, stay in enumerate(spec.get("stays", [])):
        path = f"$.stays[{index}]"
        if not isinstance(stay, dict):
            findings.append(finding("INVALID_ITEM", "error", "Stay must be an object.", path))
            continue
        check_in = parse_date(stay.get("check_in"), f"{path}.check_in", findings)
        check_out = parse_date(stay.get("check_out"), f"{path}.check_out", findings)
        if not stay.get("label") or not stay.get("location"):
            findings.append(finding("MISSING_FIELD", "error", "Stay needs label and location.", path))
        _check_status(stay, path, findings)
        if check_in is None or check_out is None:
            continue
        if check_out <= check_in:
            findings.append(finding("INVALID_STAY", "error", "check_out must follow check_in.", path))
            continue
        if check_in < start or check_in > end or check_out > end + timedelta(days=1):
            findings.append(finding("DATE_OUT_OF_RANGE", "error", "Stay falls outside the trip dates.", path))
        cursor = check_in
        while cursor < check_out:
            stays_by_night[cursor].append((index, stay))
            cursor += timedelta(days=1)

    for night in _date_range(start, end - timedelta(days=1)):
        covering = stays_by_night.get(night, [])
        if not covering:
            findings.append(finding(
                "UNCOVERED_NIGHT",
                "warning",
                f"No stay covers the night of {night.isoformat()}.",
                "$.stays",
            ))
        elif len(covering) > 1:
            labels = ", ".join(item.get("label", "unnamed") for _, item in covering)
            findings.append(finding(
                "STAY_OVERLAP",
                "warning",
                f"Multiple stays cover {night.isoformat()}: {labels}.",
                "$.stays",
            ))

    occupied: dict[tuple[str, str], list[str]] = defaultdict(list)
    for collection in ("events", "free_periods"):
        for index, item in enumerate(spec.get(collection, [])):
            path = f"$.{collection}[{index}]"
            if not isinstance(item, dict):
                findings.append(finding("INVALID_ITEM", "error", "Entry must be an object.", path))
                continue
            item_date = parse_date(item.get("date"), f"{path}.date", findings)
            period = item.get("period")
            if item_date and not start <= item_date <= end:
                findings.append(finding("DATE_OUT_OF_RANGE", "error", "Entry falls outside the trip dates.", path))
            if period not in PERIODS:
                findings.append(finding("INVALID_PERIOD", "error", "period must be am, pm, or evening.", f"{path}.period"))
            if collection == "events":
                _check_status(item, path, findings)
            if item_date and period in PERIODS:
                label = str(item.get("title") or item.get("label") or collection)
                occupied[(item_date.isoformat(), period)].append(label)

    for (day, period), labels in occupied.items():
        if len(labels) > 1:
            findings.append(finding(
                "SLOT_CONFLICT",
                "warning",
                f"{day} {period} contains: {', '.join(labels)}.",
                "$.events",
            ))

    for index, leg in enumerate(spec.get("travel", [])):
        path = f"$.travel[{index}]"
        if not isinstance(leg, dict):
            findings.append(finding("INVALID_ITEM", "error", "Travel leg must be an object.", path))
            continue
        leg_date = parse_date(leg.get("date"), f"{path}.date", findings)
        if leg_date and not start <= leg_date <= end:
            findings.append(finding("DATE_OUT_OF_RANGE", "error", "Travel falls outside the trip dates.", path))
        if not leg.get("label") or not leg.get("to"):
            findings.append(finding("MISSING_FIELD", "error", "Travel needs label and destination.", path))
        _check_status(leg, path, findings)

    return findings


def _check_status(item: dict[str, Any], path: str, findings: list[dict[str, str]]) -> None:
    status = item.get("status", "planned")
    if status not in VALID_STATUSES:
        findings.append(finding("INVALID_STATUS", "error", "status must be booked, planned, or tentative.", f"{path}.status"))


def _date_range(start: date, end: date) -> list[date]:
    if end < start:
        return []
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def _short(value: Any, limit: int = 19) -> str:
    text = str(value or "")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def render_svg(spec: dict[str, Any], findings: list[dict[str, str]]) -> str:
    start = date.fromisoformat(spec["start_date"])
    end = date.fromisoformat(spec["end_date"])
    days = _date_range(start, end)
    left = 165
    day_width = 145
    width = left + day_width * len(days) + 30
    height = 565
    row_y = {"city": 145, "hotel": 200, "am": 265, "pm": 325, "evening": 385, "travel": 445}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#fbfaf7"/>',
        '<style>text{font-family:Inter,ui-sans-serif,system-ui,sans-serif;fill:#17202a}.muted{fill:#68717a}.small{font-size:12px}.label{font-size:13px;font-weight:650}.title{font-size:25px;font-weight:750}</style>',
        f'<text x="28" y="43" class="title">{_esc(spec.get("title"))}</text>',
        f'<text x="28" y="67" class="small muted">{_esc(spec.get("timezone", "Timezone not specified"))} · checked visual artifact</text>',
    ]

    labels = (("CITY", "city"), ("HOTEL", "hotel"), ("AM", "am"), ("PM", "pm"), ("EVE", "evening"), ("TRAVEL", "travel"))
    for label, key in labels:
        y = row_y[key]
        parts.append(f'<text x="28" y="{y + 25}" class="label muted">{label}</text>')
        parts.append(f'<line x1="{left}" y1="{y + 49}" x2="{width - 30}" y2="{y + 49}" stroke="#d9dde2"/>')

    for index, day in enumerate(days):
        x = left + index * day_width
        parts.extend([
            f'<rect x="{x}" y="88" width="{day_width}" height="48" fill="#f0eee9" stroke="#d9d5cd"/>',
            f'<text x="{x + 10}" y="108" class="small muted">{day.strftime("%a").upper()}</text>',
            f'<text x="{x + 10}" y="128" class="label">{day.strftime("%b")} {day.day}</text>',
            f'<line x1="{x}" y1="136" x2="{x}" y2="494" stroke="#e4e6e9"/>',
        ])
        locations = [stay.get("location", "") for stay in spec.get("stays", []) if _stay_covers(stay, day)]
        if locations:
            parts.append(f'<text x="{x + 9}" y="{row_y["city"] + 27}" class="label">{_esc(_short(locations[0]))}</text>')

    for stay_index, stay in enumerate(spec.get("stays", [])):
        check_in = date.fromisoformat(stay["check_in"])
        check_out = date.fromisoformat(stay["check_out"])
        start_index = max(0, (check_in - start).days)
        end_index = min(len(days), (check_out - start).days)
        if end_index <= 0 or start_index >= len(days):
            continue
        x = left + start_index * day_width + 5
        bar_width = max(30, (end_index - start_index) * day_width - 10)
        fill, stroke = STATUS_COLORS.get(stay.get("status", "planned"), STATUS_COLORS["planned"])
        y = row_y["hotel"] + 9 + min(stay_index, 1) * 20
        parts.extend([
            f'<rect x="{x}" y="{y}" width="{bar_width}" height="18" rx="5" fill="{fill}" stroke="{stroke}"/>',
            f'<text x="{x + 7}" y="{y + 13}" class="small">{_esc(_short(stay.get("label"), max(12, int(bar_width / 8))))}</text>',
        ])

    entries: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for event in spec.get("events", []):
        entries[(event["date"], event["period"])].append((event.get("title", "Event"), event.get("status", "planned")))
    for free in spec.get("free_periods", []):
        entries[(free["date"], free["period"])].append((free.get("label", "Free"), "free"))

    for index, day in enumerate(days):
        x = left + index * day_width + 5
        for period in PERIODS:
            items = entries.get((day.isoformat(), period), [])
            if not items:
                continue
            y = row_y[period] + 7
            for offset, (label, status) in enumerate(items[:2]):
                if status == "free":
                    fill, stroke = "#ffffff", "#8f969e"
                else:
                    fill, stroke = STATUS_COLORS.get(status, STATUS_COLORS["planned"])
                item_y = y + offset * 21
                parts.extend([
                    f'<rect x="{x}" y="{item_y}" width="{day_width - 10}" height="18" rx="4" fill="{fill}" stroke="{stroke}" stroke-dasharray="{("4 3" if status == "free" else "none")}"/>',
                    f'<text x="{x + 6}" y="{item_y + 13}" class="small">{_esc(_short(label, 18))}</text>',
                ])

        travel = [leg for leg in spec.get("travel", []) if leg.get("date") == day.isoformat()]
        for offset, leg in enumerate(travel[:2]):
            y = row_y["travel"] + 8 + offset * 21
            label = leg.get("label") or f'{leg.get("from", "")} → {leg.get("to", "")}'
            parts.extend([
                f'<path d="M {x + 5} {y + 9} H {x + day_width - 18}" stroke="#6846a5" stroke-width="2"/>',
                f'<path d="M {x + day_width - 24} {y + 4} L {x + day_width - 17} {y + 9} L {x + day_width - 24} {y + 14}" fill="none" stroke="#6846a5" stroke-width="2"/>',
                f'<text x="{x + 7}" y="{y + 6}" class="small">{_esc(_short(label, 17))}</text>',
            ])

    warnings = [item for item in findings if item["severity"] == "warning"]
    summary = "No structural warnings" if not warnings else f"{len(warnings)} structural warning(s) · see artifact.json"
    parts.extend([
        f'<rect x="28" y="520" width="{width - 58}" height="28" rx="7" fill="#f0eee9"/>',
        f'<text x="42" y="539" class="small muted">{_esc(summary)}</text>',
        "</svg>",
    ])
    return "\n".join(parts)


def _stay_covers(stay: dict[str, Any], day: date) -> bool:
    try:
        return date.fromisoformat(stay["check_in"]) <= day < date.fromisoformat(stay["check_out"])
    except (KeyError, TypeError, ValueError):
        return False


