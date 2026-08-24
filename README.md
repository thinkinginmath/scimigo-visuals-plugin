# SciMigo Visuals — Claude Code plugin

Create **checked, revisable visual plans** (roadmaps, itineraries, weekly
calendars, org charts) and **exact mathematical figures** (unit circles,
function graphs, constructions, matrix transformations, graphs, data
structures) as persisted SVG/PNG artifacts, from conversation.

Every visual is validated before it is presented — plans for semantic
conflicts such as dependency cycles or uncovered nights, figures for having
actually drawn their data — and every artifact keeps a stable identity with
immutable revision history, so "move the milestone to March" edits the same
artifact instead of regenerating it.

## Install (private beta)

```bash
claude --plugin-dir /path/to/scimigo-visuals-plugin
```

or add this directory to your plugin configuration. Then authenticate the
MCP server: run **`/mcp`** inside Claude Code, select **`scimigo-visuals`**,
and choose **Authenticate**. Your browser opens the SciMigo sign-in page —
continue with **Google** or **GitHub** (the same account as the other
SciMigo products). Tokens are issued per person and refresh automatically;
you will not be asked again on later sessions.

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

Email hello@scimigo.com. Include the artifact ID for artifact-specific
questions.
