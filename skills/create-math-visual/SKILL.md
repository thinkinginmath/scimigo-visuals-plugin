---
name: create-math-visual
description: >-
  Create deterministic mathematical or computer-science figures as checked SVG
  and PNG artifacts. Use for exact geometry, trigonometry, function graphs,
  coordinate planes, matrix transformations, graph theory, data structures, or
  algorithm-state diagrams. Do not use for statistical analysis, decorative
  illustration, or requests whose required output is an animation or video.
---

# Straightedge Math Visuals

Build a figure from the parameters published by Straightedge. Do not hand-write
SVG and do not guess a template's payload shape.

## Workflow

1. Call `list_visual_types` with a short domain query such as `circle`,
   `function`, `matrix`, `graph`, or `tree`. Select an entry whose `kind` is
   `figure`.
2. Call `get_visual_type` for the selected type. Use its `parameters`, defaults,
   and worked `example` as the contract for the request. The `example` is a
   complete envelope, `{"type": ..., "params": {...}}`; the `spec` you send to
   `create_visual` has the shape of `example.params` alone. Sending the whole
   envelope nests every parameter one level too deep, so the template reads
   each one as absent and silently draws its defaults.
3. Convert the user's mathematical intent into those parameters without
   changing its meaning. Preserve exact numeric values when the template
   accepts them. For example, `unit_circle.angle` is a number in degrees; do not
   send a string such as `"pi/4"`.
4. Call `create_visual`, then read `validation.findings`. Repair an error before
   presenting the result. Do not describe a figure as mathematically checked
   beyond the checks reported by the tool.
5. Call `show_visual`. Return the artifact ID and both export URLs when present:
   SVG is the editable artifact of record and PNG is the portable preview.

## Revisions

When the user changes an existing figure, call `get_visual` first and preserve
its artifact identity. Call `revise_visual` with only the changed parameters —
the patch is merged into the stored parameters per RFC 7396, though arrays are
replaced as a whole — then display the new revision. A figure revision redraws
from parameters; it does not edit SVG paths directly.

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

## Boundaries

- Prefer a plan type and the `create-checked-visual` workflow when the request
  is really a roadmap, itinerary, weekly calendar, or org chart.
- Current hosted outputs are SVG and PNG. Do not promise Manim or MP4 output.
- A successful render verifies that the figure contains data marks. It does not
  prove that every requested annotation is present, prove a theorem, or validate
  facts the user supplied.
- If no published figure type expresses the request, explain the missing
  capability rather than approximating it with an unrelated template.

For `BLANK_FIGURE`, call `get_visual_type` again and correct the parameter type
or nesting. For `RENDERER_UNAVAILABLE`, retry once; if it persists, report the
service outage rather than silently substituting another renderer.
