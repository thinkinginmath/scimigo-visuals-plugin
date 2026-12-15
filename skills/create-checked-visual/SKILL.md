---
name: create-checked-visual
description: >-
  Turn a roadmap, release plan, project timeline, recurring weekly calendar, multi-day travel plan, or single-flight ticket into a
  deterministic, checked SVG backed by a persisted, revisable artifact. Use for
  plans with dates, tracks, milestones, dependencies, stays, transportation,
  reservations, flights, recurring classes or appointments, free periods, or
  conflicts, and for organisation charts with reporting lines, vacant seats,
  dotted-line reporting, or assistants. Also use when revising or inspecting
  an artifact previously created by this skill. Do not use for statistical charts.
---

# Create Checked Visual

Create the visual from structured data, not by hand-writing SVG. Treat the
persisted JSON artifact as the source of truth and SVG as its projection.

## Workflow

1. Call `list_visual_types` when the kind of visual is not already obvious, and
   `get_visual_type` for the one you choose. Do not infer the shape: a guessed
   payload is rejected by the same checks, and a parameter of the wrong type is
   read as absent rather than flagged.
2. Extract only facts supported by the user's input. Mark uncertain items as
   `tentative`; do not invent bookings, confirmation numbers, terminals,
   passenger names, dates, dependencies, times, locations or reporting lines.
3. Call `create_visual` with the chosen `visual_type` and its `spec`.
4. Read `validation.findings`. Correct error findings before presenting the
   result; report warnings that materially affect the plan.
5. Call `show_visual` to display the result inline. Also return the artifact ID
   and export URLs for later revision. `urls.svg` is always present and is the
   artifact of record; `urls.png` appears when a raster was produced and suits
   surfaces that do not render SVG inline; `urls.preview` is a viewable page.
   `render.formats` lists what exists.

## Choosing a visual type

Two kinds sit behind one vocabulary. Which engine draws a visual is not the
user's concern and should not appear in what you tell them.

| The user wants | `visual_type` | Kind |
| --- | --- | --- |
| a release or project plan | `roadmap` | plan |
| a multi-day trip | `travel-itinerary` | plan |
| a single flight ticket | `flight-ticket` | plan |
| a recurring class, work, or appointment schedule | `weekly-calendar` | plan |
| reporting structure | `org-chart` | plan |
| a maths or technical figure | the figure id from `list_visual_types` — via the `create-math-visual` skill | figure |

A **plan** is checked for semantic conflicts — dependency cycles, uncovered
nights, reporting cycles, people reporting to a vacant seat — and carries
revision history. A **figure** is drawn from parameters and checked against
the claims its template publishes in `get_visual_type(...).checks` (a
max-flow/min-cut certificate, a search tree's balance, a planar embedding's
crossings) and for having actually drawn something; revising one merge-patches
its parameters and redraws. Figure requests are owned by the
`create-math-visual` skill — follow it for template discovery, exact parameter
construction, and recovery from `FIGURE_REFUSED`, `BLANK_FIGURE`, or
`RENDERER_UNAVAILABLE` — rather than the plan-oriented steps here.

A `flight-ticket` is a single-flight card, not a multi-day trip. Its
confirmation number and both airport terminals are required; a passenger name
is optional. The card carries the note "This is not a boarding pass."

## Revise a visual

Call `get_visual` first. Preserve the existing artifact lineage and change the
structured source rather than editing SVG. Call `revise_visual` with the
artifact ID and a minimal RFC 7396 JSON Merge Patch. Arrays are replaced as a
whole. Read [revision-patch.json](assets/revision-patch.json) for the patch shape,
then call `show_visual` for the new revision.

## Sharing and deletion

A new artifact is **private**: only its owner can see it, and every link the
tools return carries a signed grant that expires after 24 hours. Call
`get_visual` or `show_visual` again for a fresh link. Do not describe a
private link as shareable.

- When the user asks to share, call `share_visual` with `visibility: "link"`
  (anyone holding the unguessable link can view it, indefinitely) or
  `"public"` (also indexable by search engines). The returned `urls` are
  then permanent. `create_visual` also accepts `visibility` when the user
  has asked for a shared artifact up front.
- To take a shared artifact back, call `share_visual` with `"private"`; to
  revoke a link that has spread, pass `rotate_link: true` — every earlier
  link stops working at once.
- `delete_visual` removes the artifact, every revision, and every link
  permanently. Confirm with the user before calling it.

## Inspect without rendering

Call `inspect_visual` when the user wants the current findings without another
revision.

The checker establishes local consistency only. Do not claim that a route is
geographically feasible, that a reservation exists, that external schedules
are current, or that a card is an official boarding pass unless another
trusted source establishes those facts.

## Failure handling

- For malformed input, correct the JSON and retry once.
- For `DATE_OUT_OF_RANGE`, revise the affected item or ask the user if the date
  is material.
- For `DEPENDENCY_TIMING_CONFLICT`, the plan contradicts itself: an item starts
  before the item it depends on finishes. Ask whether the overlap is intended
  before changing dates — compressing a schedule this way is deliberate as often
  as it is a mistake — and if it is intended, drop the dependency rather than
  leaving a stated prerequisite the dates deny.
- For `SLOT_CONFLICT`, preserve both items and surface the conflict.
- For `TIME_CONFLICT`, preserve both weekly events and surface the overlap. The
  renderer draws them side by side; do not invent a new time to resolve it.
- For `TIME_OUT_OF_RANGE` on a weekly calendar, expand the display window or
  correct the event time. The service will not store a calendar that hides an event.
- For `UNCOVERED_NIGHT`, distinguish an intentional overnight journey from a
  missing hotel.
- For a `flight-ticket` `MISSING_FIELD` for `confirmation_number` or a terminal,
  ask the user for the missing fact; do not fill it in. `passenger_name` is
  optional, so omit it when it was not provided.
- For `PAYLOAD_TOO_LARGE`, `STRING_TOO_LONG`, `COLLECTION_TOO_LARGE`,
  `OBJECT_TOO_LARGE`, or `PAYLOAD_TOO_DEEP`, the plan exceeds a service limit.
  Shorten labels and descriptions or split the plan into several artifacts.
  Retrying the same payload will not succeed.
- For `FIGURE_REFUSED`, a figure template checked the request and found it
  false as stated; the finding names the check and the witness. Follow the
  `create-math-visual` skill: correct the claim or the input, not the shape.
- For `RENDERER_UNAVAILABLE` (HTTP 503), the service refused to store a degraded
  render. Nothing was written and no quota was consumed. Retry once after a short
  wait; if it persists, report the outage rather than editing the plan.
- Run `python3 scripts/artifact_tool.py doctor` when execution itself fails.

## Local fallback

When the hosted MCP server is unavailable, the included standard-library
renderers for travel itineraries and single-flight tickets remain usable
locally:

```bash
python3 scripts/artifact_tool.py render input.json --output-dir output
```

A raw spec is routed by its shape; an artifact envelope keeps its
`artifact_type`. The local fallback does not persist hosted identity or revision
history.
