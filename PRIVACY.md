# Privacy

This document describes what the SciMigo Visuals hosted service stores when
you use this plugin, for how long, and how to remove it. Effective
2026-08-26; changes are made in this repository's history, so the version
that applied on any date can be read from `git log`.

## What is stored

- **Artifacts you create**: the structured specification you submit (plan or
  figure parameters), every immutable revision of it, the rendered SVG/PNG,
  and the artifact's identifiers. Artifacts are stored under your
  authenticated identity and are not visible to any other user.
- **Usage events**: per-request records of the action (create, revise,
  export), its status, timing, and your owner identifier — used for quotas
  and abuse detection. Usage events do **not** contain artifact content.
- **Identity**: you sign in with your SciMigo account (Google or GitHub via
  scimigo.com). The service stores only the resulting stable user identifier
  as the artifact owner — no provider tokens, and no password.
- **OAuth records**: registered client metadata and SHA-256 digests of
  authorization codes and refresh tokens. Tokens are never stored in
  recoverable form.

## What is logged

Service logs (systemd journal) contain request paths, status codes, and
client IPs. Request and artifact **content is not written to logs**. Sign-in
completions are rate-limited and failures are counted per IP.

## Retention and deletion

Artifacts are retained until you delete them. **Self-serve deletion**: ask
Claude to delete an artifact (the `delete_visual` tool) and every revision,
render, and link is removed immediately and permanently. To delete your
entire account data (all artifacts, usage events, OAuth grants), email
**hello@scimigo.com** from the account's sign-in address; deletion is
confirmed within 7 days.

## Share links

Every artifact is **private by default**: only you can view it, through links
that carry a signed grant and expire after 24 hours; nothing is published to
the CDN. When you choose to share, `share_visual` sets the artifact to `link`
(anyone holding the unguessable link can view it, indefinitely, `noindex`) or
`public` (also indexable). Move it back to `private` at any time, or pass
`rotate_link` to revoke a link that has spread — every earlier link and CDN
object is retired immediately.

## Third parties

Rendered SVG/PNG files are stored in Cloudflare R2 object storage under
unguessable keys. No analytics, advertising, or tracking services receive
your data.

## Contact

hello@scimigo.com — use `[PRIVACY]` in the subject for data requests.
