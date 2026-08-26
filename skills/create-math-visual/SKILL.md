---
name: create-math-visual
description: >-
  Create deterministic mathematical or computer-science figures as checked SVG
  and PNG artifacts. Use for exact geometry, trigonometry, function graphs,
  coordinate planes, matrix transformations, graph theory and graph algorithms
  (traversal, shortest paths, spanning trees, max flow and min cut, matching,
  colouring, Euler circuits, bridges and articulation vertices), flow networks,
  planar embeddings, search trees, disjoint sets, priority queues, adjacency
  representations, algorithm-state storyboards, and animated SVG traces of any
  of these. Do not use for statistical analysis, decorative illustration, or
  requests whose required output is a video file or a Manim scene.
---

# Straightedge Math Visuals

Build a figure from the parameters published by Straightedge. Do not hand-write
SVG and do not guess a template's payload shape.

## Workflow

1. Call `list_visual_types` with a short domain query such as `circle`,
   `function`, `matrix`, `graph`, `algorithm`, `trace`, `flow`, `planar`,
   `tree`, `heap`, or `set`. Select an entry whose `kind` is `figure`.
2. Call `get_visual_type` for the selected type. Use its `parameters`, defaults,
   and worked `example` as the contract for the request. The `example` is a
   complete envelope, `{"type": ..., "params": {...}}`; the `spec` you send to
   `create_visual` has the shape of `example.params` alone. Sending the whole
   envelope nests every parameter one level too deep, so the template reads
   each one as absent and silently draws its defaults. Read `checks` — it
   names exactly what this template verifies before drawing — and `motion`:
   `static`, `animated`, or `optional` (animated when `animate` is true).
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

## Graph and algorithm figures

`graph_algorithm` runs one of `dijkstra`, `bellman_ford`, `kruskal`, `prim`,
`topological_sort`, `scc`, `max_flow`, `greedy_coloring`, `bipartite_matching`,
`vertex_cover`, `euler`, or `low_link` on the graph you pass as `nodes`
(`[{"id": ...}]`) and `edges` (`[{"from": ..., "to": ..., "weight"?: ...}]`),
and draws every intermediate state the algorithm actually reached. Rules the
template enforces, so build the request to satisfy them:

- `dijkstra`, `bellman_ford`, `kruskal`, and `prim` need a `weight` on every
  edge; Dijkstra needs them nonnegative.
- `bipartite_matching` and `vertex_cover` need `partitions.left` and
  `partitions.right` listing every vertex once.
- `max_flow` needs `directed: true`, capacities as `weight`, and distinct
  `source` and `sink`; `topological_sort` and `scc` need `directed: true`;
  `low_link` and `euler` need an undirected graph.
- At most 11 vertices. `animate: true` gives an animated SVG (up to 24
  frames); `animate: false` gives a printable storyboard (up to 12 panels).

`graph_traversal` (BFS/DFS with `start` and `neighbor_order`), `network_flow`
(a flow with its residual graph, a cut, and a max-flow/min-cut claim),
`planar_graph` (a claimed straight-line embedding, `faces` as a count),
`block_cut_tree`, `graph_representation`, `search_tree`, `disjoint_set`, and
`priority_queue` follow the same pattern: give real instances and, where the
template accepts one, the claimed result (`expect`, `claim_max_flow`), which
it checks rather than prints. `algorithm_trace` composes any figures into
ordered panels (`steps[].visual = {"type", "params"}`) and `animated_trace`
into frames; a child that refuses, or a false `transition`, refuses the whole.

## Boundaries

- Prefer a plan type and the `create-checked-visual` workflow when the request
  is really a roadmap, itinerary, weekly calendar, or org chart.
- Hosted outputs are SVG and PNG. A figure whose `motion` is `animated` or
  `optional` renders as an animated SVG with native timing and no extra
  dependencies; its PNG is the first frame only, so present the SVG when the
  motion matters. Do not promise Manim scenes or video files.
- A successful render verifies the checks listed in `get_visual_type(...).checks`
  for that template — for many templates that is a real claim (a max-flow /
  min-cut certificate, AVL balance, Euler's identity, a heap's minimum) — plus
  that the figure contains data marks. Claim those checks and no others: a
  render does not prove that every requested annotation is present or validate
  facts the user supplied that the template does not read.
- If no published figure type expresses the request, explain the missing
  capability rather than approximating it with an unrelated template.

## Failure handling

- `FIGURE_REFUSED`: the template checked the request and it is false as stated
  — a negative edge under Dijkstra, an odd cycle in a claimed bipartition, a
  crossing in a claimed planar embedding, a claimed minimum that is not the
  minimum. The finding names the check and, where there is one, the witness.
  Report that to the user and correct the claim or the input; do not retry
  with reshaped parameters, which cannot fix it.
- `BLANK_FIGURE`: the figure drew its frame and no data, which means a
  parameter was of the wrong type or nested one level too deep. Call
  `get_visual_type` again and correct the parameter type or nesting.
- `RENDERER_UNAVAILABLE`: retry once; if it persists, report the service
  outage rather than silently substituting another renderer.
