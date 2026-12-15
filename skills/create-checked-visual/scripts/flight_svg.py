"""Checked, deterministic single-flight ticket infographic.

The public SciMigo Visuals service has a checked multi-day travel-itinerary
family, but no single-flight ticket family. This module is the flight family:
it validates a small structured spec, then projects a deterministic SVG from
it. The only disclaimer on the card is that it is not a boarding pass.

The module stays standard-library only so it can be vendored beside the
create-checked-visual CLI and imported directly by the hosted service.
"""
from __future__ import annotations

import html
import re
import unicodedata
from datetime import date
from typing import Any


WIDTH = 1600
HEIGHT = 1000

PASSENGER_FONT_SIZE = 20
PASSENGER_WIDTH = 332
PASSENGER_LINE_HEIGHT = 27
WIDTH_SAFETY = 1.08

# Field limits keep a single-line ticket legible instead of letting a long
# label run into the next column. They are also published as maxLength in the
# service schema.
LIMITS = {
    "title": 36,
    "passenger_name": 30,
    "confirmation_number": 14,
    "airport": 3,
    "terminal": 22,
    "city": 30,
    "number": 10,
    "duration": 10,
    "aircraft": 22,
    "fare_class": 24,
    "meal": 22,
    "seat": 6,
}

COLORS = {
    "paper": "#F3EDE1",
    "card": "#FFFDF9",
    "ink": "#0F2547",
    "stub": "#0F2547",
    "muted": "#707789",
    "quiet": "#8A8173",
    "line": "#E9E2D4",
    "panel": "#FAF7F0",
    "panel_line": "#EEE7DA",
    "blue": "#1F4FD8",
    "orange": "#FF8A3D",
    "stub_label": "#A9B8D0",
    "stub_quiet": "#C7D3E5",
}


def finding(code: str, severity: str, message: str, path: str = "$") -> dict[str, str]:
    return {"code": code, "severity": severity, "message": message, "path": path}


def _text(
    value: Any,
    path: str,
    findings: list[dict[str, str]],
    *,
    required: bool,
    limit: int,
    label: str,
) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            findings.append(finding("MISSING_FIELD", "error", f"Missing required field {label!r}.", path))
        return None
    if not isinstance(value, str):
        findings.append(finding("INVALID_STRING", "error", f"{label!r} must be a string.", path))
        return None
    if "\n" in value or "\r" in value:
        findings.append(finding(
            "INVALID_STRING",
            "error",
            f"{label!r} must be a single line.",
            path,
        ))
        return None
    value = value.strip()
    if len(value) > limit:
        findings.append(finding(
            "STRING_TOO_LONG",
            "error",
            f"{label!r} is longer than the {limit}-character display limit.",
            path,
        ))
        return None
    return value


def _required(
    spec: dict[str, Any],
    key: str,
    path: str,
    findings: list[dict[str, str]],
    label: str | None = None,
) -> str | None:
    return _text(
        spec.get(key),
        f"{path}.{key}",
        findings,
        required=True,
        limit=LIMITS[key],
        label=label or key,
    )


def _optional(
    spec: dict[str, Any],
    key: str,
    path: str,
    findings: list[dict[str, str]],
) -> str | None:
    return _text(
        spec.get(key),
        f"{path}.{key}",
        findings,
        required=False,
        limit=LIMITS[key],
        label=key,
    )


def _airport(
    spec: dict[str, Any],
    key: str,
    path: str,
    findings: list[dict[str, str]],
) -> None:
    """Check the code before its length, so "Chicago" is an invalid airport
    rather than a generic too-long string."""
    value = spec.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        findings.append(finding("MISSING_FIELD", "error", f"Missing required field {key!r}.", f"{path}.{key}"))
        return
    if not isinstance(value, str):
        findings.append(finding("INVALID_STRING", "error", f"{key!r} must be a string.", f"{path}.{key}"))
        return
    value = value.strip()
    if not re.fullmatch(r"[A-Z0-9]{3}", value):
        findings.append(finding(
            "INVALID_AIRPORT",
            "error",
            "Airport code must be three uppercase letters or digits.",
            f"{path}.{key}",
        ))


def _parse_date(value: Any, path: str, findings: list[dict[str, str]]) -> date | None:
    if not isinstance(value, str):
        findings.append(finding("INVALID_DATE", "error", "Expected an ISO date string.", path))
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        findings.append(finding("INVALID_DATE", "error", f"Invalid ISO date: {value!r}.", path))
        return None


def _parse_time(value: Any, path: str, findings: list[dict[str, str]]) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        findings.append(finding("INVALID_TIME", "error", "Expected a 24-hour HH:MM time.", path))
        return None
    return value


def inspect_spec(spec: dict[str, Any]) -> list[dict[str, str]]:
    """Validate the supplied ticket facts and return structural findings."""
    findings: list[dict[str, str]] = []

    if not isinstance(spec, dict):
        return [finding("INVALID_SPEC", "error", "The flight spec must be an object.")]

    _required(spec, "title", "$", findings)
    _required(spec, "confirmation_number", "$", findings)
    _optional(spec, "passenger_name", "$", findings)

    for side in ("departure", "arrival"):
        value = spec.get(side)
        path = f"$.{side}"
        if not isinstance(value, dict):
            findings.append(finding("MISSING_FIELD", "error", f"{side!r} must be an object.", path))
            continue
        _airport(value, "airport", path, findings)
        _required(value, "terminal", path, findings)
        _required(value, "city", path, findings)
        _parse_date(value.get("date"), f"{path}.date", findings)
        _parse_time(value.get("time"), f"{path}.time", findings)

    flight = spec.get("flight")
    if not isinstance(flight, dict):
        findings.append(finding("MISSING_FIELD", "error", "'flight' must be an object.", "$.flight"))
    else:
        for key in ("number", "duration", "aircraft", "fare_class", "meal", "seat"):
            _required(flight, key, "$.flight", findings)

    return findings


def _errors(findings: list[dict[str, str]]) -> bool:
    return any(item["severity"] == "error" for item in findings)


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _glyph_em(ch: str) -> float:
    """A conservative advance-width estimate for the sans-serif stack.

    The rasterising host may substitute a different face, so the estimate is
    deliberately wider than Arial/Helvetica metrics rather than tying the
    layout to one installed font.
    """
    if ch == " ":
        return 0.30
    if ch in "-–—":
        return 0.40
    if ch in "'’":
        return 0.25
    if ch in ".,":
        return 0.33
    if ch.isdigit():
        return 0.62
    if ch.isupper():
        if ch in "MW":
            return 0.98
        if ch in "IJ":
            return 0.42
        return 0.74
    if ch.islower():
        if ch in "mw":
            return 0.94
        if ch in "ilj":
            return 0.31
        return 0.56
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 1.0
    return 0.68


def _estimated_width(text: str, font_size: int) -> float:
    return sum(_glyph_em(ch) for ch in text) * font_size * WIDTH_SAFETY


def _passenger_layout(name: str) -> tuple[list[str], int]:
    """Fit a passenger name without clipping it against the stub's edge.

    Up to 30 characters are accepted. A name that cannot safely fit on one
    line is split into two, preferably at a space or hyphen, and a two-line
    layout is still capped so a wide fallback font cannot run off the card.
    """
    if _estimated_width(name, PASSENGER_FONT_SIZE) <= PASSENGER_WIDTH:
        return [name], PASSENGER_FONT_SIZE

    candidates: list[tuple[bool, float, int, str, str]] = []
    for index in range(1, len(name)):
        if unicodedata.combining(name[index]):
            continue
        first = name[:index].rstrip()
        second = name[index:].lstrip()
        if not first or not second:
            continue
        if name[index] in "-–—":
            # Keep a hyphen at the end of the preceding line rather than
            # starting a line with it.
            continue
        at_boundary = (
            name[index - 1].isspace()
            or name[index].isspace()
            or name[index - 1] in "-–—"
        )
        widest = max(
            _estimated_width(first, PASSENGER_FONT_SIZE),
            _estimated_width(second, PASSENGER_FONT_SIZE),
        )
        candidates.append((not at_boundary, widest, abs(len(first) - len(second)), first, second))

    if not candidates:
        return [name], PASSENGER_FONT_SIZE

    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    for _, widest, _, first, second in candidates:
        if widest <= PASSENGER_WIDTH:
            return [first, second], PASSENGER_FONT_SIZE

    # A two-line name fits at normal size for every accepted length and glyph
    # class; this fallback keeps the render safe if that assumption changes.
    widest, first, second = min(
        ((item[1], item[3], item[4]) for item in candidates),
        key=lambda item: item[0],
    )
    size = int(PASSENGER_FONT_SIZE * PASSENGER_WIDTH / widest)
    return [first, second], max(12, min(PASSENGER_FONT_SIZE, size))


def _long_date(value: date) -> str:
    return f"{value.strftime('%a').upper()}, {value.strftime('%b').upper()} {value.day}, {value.year}"


def _clock_time(value: str) -> tuple[str, str]:
    hour, minute = (int(part) for part in value.split(":"))
    suffix = "AM" if hour < 12 else "PM"
    hour12 = hour % 12 or 12
    return f"{hour12}:{minute:02d}", suffix


def _endpoint_side(label: str, endpoint: dict[str, Any], x: int) -> list[str]:
    """One departure or arrival column, shared by both ends of the route."""
    parsed = date.fromisoformat(endpoint["date"])
    time, suffix = _clock_time(endpoint["time"])
    return [
        (
            f'<text x="{x}" y="232" class="endpoint-label">{_esc(label)}'
            f'<tspan fill="{COLORS["quiet"]}" font-weight="600">'
            f' · {_esc(endpoint["terminal"].upper())}</tspan></text>'
        ),
        f'<text x="{x}" y="262" class="date">{_esc(_long_date(parsed))}</text>',
        (
            f'<text x="{x}" y="356" class="clock" font-size="68">'
            f'{_esc(time)}<tspan dx="4" dy="-26" font-size="24" font-weight="600"> {_esc(suffix)}</tspan>'
            "</text>"
        ),
        f'<text x="{x}" y="464" class="airport">{_esc(endpoint["airport"])}</text>',
        f'<text x="{x}" y="502" class="city">{_esc(endpoint["city"])}</text>',
    ]


def _header_confirmation(confirmation: str) -> list[str]:
    return [
        f'<rect x="812" y="128" width="278" height="58" rx="18" fill="#F4EFE6"/>',
        f'<text x="834" y="150" class="confirm-label">CONFIRMATION</text>',
        f'<text x="834" y="176" class="confirm-value">{_esc(confirmation)}</text>',
    ]


def _stub_note() -> list[str]:
    return [
        '<line x1="1158" y1="806" x2="1490" y2="806" stroke="#FFFFFF" '
        'stroke-opacity="0.16" stroke-width="1.5"/>',
        '<text x="1324" y="846" text-anchor="middle" class="stub-note">'
        "This is not a boarding pass.</text>",
    ]


def render_svg(spec: dict[str, Any], findings: list[dict[str, str]] | None = None) -> str:
    """Return the SVG for a valid flight spec, or an empty string on errors."""
    checked = inspect_spec(spec) if findings is None else findings
    if _errors(checked):
        return ""

    departure = spec["departure"]
    arrival = spec["arrival"]
    flight = spec["flight"]
    title = spec["title"].strip().upper()
    confirmation = spec["confirmation_number"].strip()
    passenger = (spec.get("passenger_name") or "").strip()
    passenger_lines, passenger_size = (
        _passenger_layout(passenger) if passenger else ([], PASSENGER_FONT_SIZE)
    )

    parts: list[str] = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
            f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc" '
            'lang="en">'
        ),
        f'<title id="title">{_esc(spec["title"])}: {_esc(departure["airport"])} to '
        f'{_esc(arrival["airport"])}</title>',
        (
            f'<desc id="desc">Flight {_esc(flight["number"])} from '
            f'{_esc(departure["airport"])} to {_esc(arrival["airport"])}. '
            f'Departs {_esc(departure["city"])} {_esc(_long_date(date.fromisoformat(departure["date"])))} '
            f'at {_esc(departure["time"])}, arrives {_esc(arrival["city"])} at '
            f'{_esc(arrival["time"])}. Seat {_esc(flight["seat"])}. '
            'This is not a boarding pass.</desc>'
        ),
        "<defs>",
        (
            '<filter id="cardShadow" x="-10%" y="-10%" width="120%" height="130%">'
            '<feDropShadow dx="0" dy="22" stdDeviation="26" flood-color="#162033" '
            'flood-opacity="0.14"/></filter>'
        ),
        (
            '<pattern id="paperDots" width="28" height="28" patternUnits="userSpaceOnUse">'
            f'<circle cx="2" cy="2" r="1" fill="{COLORS["line"]}" opacity="0.7"/>'
            "</pattern>"
        ),
        (
            f'<mask id="ticketMask" maskUnits="userSpaceOnUse" x="0" y="0" width="{WIDTH}" height="{HEIGHT}">'
            f'<rect width="{WIDTH}" height="{HEIGHT}" fill="black"/>'
            f'<rect x="72" y="92" width="1456" height="816" rx="34" fill="white"/>'
            f'<circle cx="1120" cy="92" r="22" fill="black"/>'
            f'<circle cx="1120" cy="908" r="22" fill="black"/>'
            "</mask>"
        ),
        (
            '<linearGradient id="seatGlow" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{COLORS["orange"]}" stop-opacity="0.10"/>'
            f'<stop offset="1" stop-color="{COLORS["orange"]}" stop-opacity="0"/>'
            "</linearGradient>"
        ),
        (
            '<radialGradient id="peachGlow" cx="50%" cy="50%" r="50%">'
            '<stop offset="0" stop-color="#FFDCC0" stop-opacity="0.95"/>'
            '<stop offset="0.55" stop-color="#FFDCC0" stop-opacity="0.38"/>'
            '<stop offset="1" stop-color="#FFDCC0" stop-opacity="0"/>'
            "</radialGradient>"
        ),
        (
            '<radialGradient id="blueGlow" cx="50%" cy="50%" r="50%">'
            '<stop offset="0" stop-color="#D9E6FF" stop-opacity="0.92"/>'
            '<stop offset="0.55" stop-color="#D9E6FF" stop-opacity="0.34"/>'
            '<stop offset="1" stop-color="#D9E6FF" stop-opacity="0"/>'
            "</radialGradient>"
        ),
        "<style><![CDATA["
        "text { font-family: 'Avenir Next', 'Helvetica Neue', Helvetica, Arial, sans-serif; "
        f"fill: {COLORS['ink']}; font-variant-numeric: tabular-nums; }}"
        ".title { font-size: 22px; font-weight: 700; letter-spacing: 2.4px; }"
        f".endpoint-label {{ font-size: 13px; font-weight: 700; letter-spacing: 1.8px; fill: {COLORS['blue']}; }}"
        ".date { font-size: 17px; font-weight: 600; letter-spacing: 1.3px; }"
        ".clock { font-weight: 700; letter-spacing: -2.2px; }"
        ".airport { font-size: 98px; font-weight: 700; letter-spacing: -2.5px; }"
        f".city {{ font-size: 18px; font-weight: 500; fill: {COLORS['muted']}; }}"
        f".confirm-label {{ font-size: 10px; font-weight: 700; letter-spacing: 1.4px; fill: {COLORS['quiet']}; }}"
        ".confirm-value { font-size: 24px; font-weight: 700; letter-spacing: -0.3px; }"
        ".section-label { font-size: 13px; font-weight: 700; letter-spacing: 1.8px; }"
        f".field-label {{ font-size: 11px; font-weight: 700; letter-spacing: 1.2px; fill: {COLORS['quiet']}; }}"
        ".field-value { font-size: 22px; font-weight: 600; letter-spacing: -0.2px; }"
        f".field-value.blue {{ fill: {COLORS['blue']}; }}"
        ".field-value.large { font-size: 24px; font-weight: 700; }"
        f".foot {{ font-size: 12px; font-weight: 500; fill: {COLORS['quiet']}; }}"
        f".stub-label {{ font-size: 12px; font-weight: 700; letter-spacing: 2px; fill: {COLORS['stub_label']}; }}"
        ".stub-value { font-weight: 700; fill: white; }"
        f".stub-quiet {{ font-size: 19px; font-weight: 500; fill: {COLORS['stub_quiet']}; }}"
        f".stub-note {{ font-size: 11.5px; font-weight: 500; fill: {COLORS['stub_label']}; }}"
        "]]></style>",
        "</defs>",
        # Warm paper, with two very soft colour fields behind the ticket.
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{COLORS["paper"]}"/>',
        '<circle cx="1510" cy="40" r="520" fill="url(#peachGlow)"/>',
        '<circle cx="30" cy="980" r="540" fill="url(#blueGlow)"/>',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#paperDots)" opacity="0.55"/>',
        # Shadow under a ticketed card whose edge is perforated.
        '<g filter="url(#cardShadow)"><g mask="url(#ticketMask)">'
        f'<rect x="72" y="92" width="1456" height="816" rx="34" fill="{COLORS["card"]}"/>'
        "</g></g>",
        '<g mask="url(#ticketMask)">',
        f'<rect x="72" y="92" width="1456" height="816" rx="34" fill="{COLORS["card"]}"/>',
        f'<rect x="1120" y="92" width="408" height="816" fill="{COLORS["stub"]}"/>',
        # A soft warm light behind the seat number.
        '<circle cx="1450" cy="190" r="190" fill="url(#seatGlow)"/>',
        # Perforation.
        f'<line x1="1120" y1="116" x2="1120" y2="884" stroke="#C7D2E4" stroke-width="2" '
        'stroke-dasharray="3 8" opacity="0.75"/>',
        # Header.
        f'<text x="116" y="160" class="title">{_esc(title)}</text>',
        *_header_confirmation(confirmation),
        # Departure and arrival.
        *_endpoint_side("DEPART", departure, 116),
        *_endpoint_side("ARRIVE", arrival, 820),
        # Route centre.
        '<text x="617" y="232" text-anchor="middle" class="endpoint-label">DURATION</text>',
        f'<text x="617" y="270" text-anchor="middle" style="font-size:27px;font-weight:700;fill:{COLORS["ink"]}">'
        f'{_esc(flight["duration"])}</text>',
        f'<path d="M 470 386 Q 617 268 764 386" fill="none" stroke="{COLORS["blue"]}" '
        'stroke-width="2.5" stroke-linecap="round" stroke-dasharray="2 9"/>',
        f'<circle cx="470" cy="386" r="6" fill="{COLORS["card"]}" stroke="{COLORS["blue"]}" stroke-width="3"/>',
        f'<circle cx="764" cy="386" r="6" fill="{COLORS["card"]}" stroke="{COLORS["blue"]}" stroke-width="3"/>',
        (
            f'<g transform="translate(617 324) scale(0.58)" fill="{COLORS["blue"]}">'
            '<path d="M46 0 C40 -3 30 -5 18 -5 L-8 -5 C-24 -5 -34 -3 -38 0 '
            'C-34 3 -24 5 -8 5 L18 5 C30 5 40 3 46 0Z"/>'
            '<path d="M2 -5 L-22 -31 L-12 -31 L12 -5Z"/>'
            '<path d="M2 5 L-22 31 L-12 31 L12 5Z"/>'
            '<path d="M-28 -4 L-39 -16 L-32 -16 L-20 -4Z"/>'
            '<path d="M-28 4 L-39 16 L-32 16 L-20 4Z"/>'
            "</g>"
        ),
        # Divider before the detail panel.
        f'<line x1="116" y1="526" x2="1090" y2="526" stroke="{COLORS["line"]}" stroke-width="1.5"/>',
        # Detail panel.
        '<text x="116" y="560" class="section-label">FLIGHT DETAILS</text>',
        f'<rect x="116" y="576" width="974" height="210" rx="18" fill="{COLORS["panel"]}" '
        f'stroke="{COLORS["panel_line"]}" stroke-width="1.5"/>',
        f'<line x1="456" y1="594" x2="456" y2="768" stroke="{COLORS["panel_line"]}" stroke-width="1.5"/>',
        f'<line x1="786" y1="594" x2="786" y2="768" stroke="{COLORS["panel_line"]}" stroke-width="1.5"/>',
        f'<line x1="140" y1="674" x2="1066" y2="674" stroke="{COLORS["panel_line"]}" stroke-width="1.5"/>',
    ]

    fields = [
        (140, 614, 648, "FLIGHT", flight["number"], ""),
        (480, 614, 648, "AIRCRAFT", flight["aircraft"], ""),
        (810, 614, 648, "DURATION", flight["duration"], ""),
        (140, 706, 740, "FARE CLASS", flight["fare_class"], ""),
        (480, 706, 740, "MEAL", flight["meal"], " blue"),
        (810, 706, 740, "SEAT", flight["seat"], " large"),
    ]
    for x, label_y, value_y, label, value, value_class in fields:
        parts.extend([
            f'<text x="{x}" y="{label_y}" class="field-label">{_esc(label)}</text>',
            f'<text x="{x}" y="{value_y}" class="field-value{value_class}">{_esc(value)}</text>',
        ])

    # Optional passenger block in the stub. When present, the following stub
    # fields move down together, so the note stays clear of the last value.
    shift = 79 + max(0, len(passenger_lines) - 1) * PASSENGER_LINE_HEIGHT if passenger else 0
    parts.extend([
        # Footnote inside the white ticket.
        '<text x="116" y="850" class="foot">Times are shown in local time at each airport.</text>',
        # Stub.
        '<text x="1158" y="170" class="stub-label">SEAT</text>',
        '<text x="1158" y="286" class="stub-value" font-size="106" letter-spacing="-2">'
        f'{_esc(flight["seat"])}</text>',
        f'<rect x="1158" y="309" width="46" height="4" rx="2" fill="{COLORS["orange"]}"/>',
        '<line x1="1158" y1="339" x2="1490" y2="339" stroke="#FFFFFF" stroke-opacity="0.16" stroke-width="1.5"/>',
    ])

    if passenger:
        parts.append('<text x="1158" y="376" class="stub-label">PASSENGER</text>')
        for line_index, line in enumerate(passenger_lines):
            parts.append(
                f'<text x="1158" y="{412 + line_index * PASSENGER_LINE_HEIGHT}" '
                f'class="stub-value" font-size="{passenger_size}" data-field="passenger">'
                f'{_esc(line)}</text>'
            )

    parts.extend([
        f'<text x="1158" y="{379 + shift}" class="stub-label">FLIGHT</text>',
        f'<text x="1158" y="{420 + shift}" class="stub-value" font-size="34" letter-spacing="0.2">'
        f'{_esc(flight["number"])}</text>',
        f'<text x="1158" y="{469 + shift}" class="stub-label">ROUTE</text>',
        f'<text x="1158" y="{508 + shift}" class="stub-value" font-size="27" fill="{COLORS["orange"]}">'
        f'{_esc(departure["airport"])} <tspan font-family="Helvetica, Arial, sans-serif">→</tspan> '
        f'{_esc(arrival["airport"])}</text>',
        f'<text x="1158" y="{557 + shift}" class="stub-label">DATE</text>',
        f'<text x="1158" y="{592 + shift}" class="stub-value" font-size="20">'
        f'{_esc(_long_date(date.fromisoformat(departure["date"])))}</text>',
        f'<text x="1158" y="{641 + shift}" class="stub-label">FARE</text>',
        f'<text x="1158" y="{676 + shift}" class="stub-quiet">{_esc(flight["fare_class"])}</text>',
        *_stub_note(),
        # Card edge on top of both panels.
        f'<rect x="72" y="92" width="1456" height="816" rx="34" fill="none" '
        f'stroke="{COLORS["line"]}" stroke-width="1.4"/>',
        "</g>",
        "</svg>",
    ])
    return "\n".join(parts)
