# SciMigo Visuals — Claude Code plugin

Create **checked, revisable visual plans** (roadmaps, travel itineraries,
flight tickets, weekly calendars, org charts) and **exact mathematical and
computer-science figures**
(unit circles, function graphs, constructions, matrix transformations, graph
algorithms traced step by step, flow networks, planar embeddings, search
trees, heaps, disjoint sets, algorithm storyboards and animated SVG traces)
as persisted SVG/PNG artifacts, from conversation.

Every visual is validated before it is presented — plans for semantic
conflicts such as dependency cycles or uncovered nights, figures against the
checks their template publishes (a max-flow/min-cut certificate, a search
tree's balance, a planar embedding's crossings) — and a figure the template
cannot honestly draw is refused with the reason rather than drawn. Every
artifact keeps a stable identity with immutable revision history, so "move
the milestone to March" edits the same artifact instead of regenerating it.
A flight ticket shows its confirmation number, both airport terminals, and an
optional passenger name, with the note "This is not a boarding pass."

## Install

In Claude Code:

```
/plugin marketplace add thinkinginmath/scimigo-visuals-plugin
/plugin install scimigo-visuals@scimigo-visuals
```

or from a local checkout:

```bash
claude --plugin-dir /path/to/scimigo-visuals-plugin
```

Then authenticate the MCP server: run **`/mcp`** inside Claude Code, select
**`scimigo-visuals`**, and choose **Authenticate**. Your browser opens the
SciMigo sign-in page — continue with **Google** or **GitHub** (the same
account as the other SciMigo products). Tokens are issued per person and
refresh automatically; you will not be asked again on later sessions.

## What you get

- `list_visual_types`, `get_visual_type` — discover what can be drawn and the
  exact shape it expects.
- `create_visual`, `revise_visual` — render, persist, and revise checked
  artifacts under a stable identity.
- `get_visual`, `show_visual`, `inspect_visual`, `export_visual` — retrieve,
  display, and export SVG/PNG.
- `share_visual`, `delete_visual` — artifacts are **private by default**
  (owner-only, links expire after 24 hours); share by unguessable link or
  publicly, rotate a link to revoke it, or delete everything permanently.

Two skills route requests: `create-checked-visual` for plans and
`create-math-visual` for mathematical and computer-science figures.

## Support

Email hello@scimigo.com, or open an issue in this repository for anything
that is not account-specific. Include the artifact ID for artifact-specific
questions. See [PRIVACY.md](PRIVACY.md) for what the hosted service stores
and [SECURITY.md](SECURITY.md) for how to report a vulnerability.
