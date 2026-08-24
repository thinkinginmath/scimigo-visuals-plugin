# Privacy

This document describes what the SciMigo Visuals hosted service stores when
you use this plugin, for how long, and how to remove it. It applies to the
private beta; it will be revised before any public release.

## What is stored

- **Artifacts you create**: the structured specification you submit (plan or
  figure parameters), every immutable revision of it, the rendered SVG/PNG,
  and the artifact's identifiers. Artifacts are stored under your
  authenticated identity and are not visible to any other user.
- **Usage events**: per-request records of the action (create, revise,
  export), its status, timing, and your owner identifier — used for quotas
  and abuse detection. Usage events do **not** contain artifact content.
- **OAuth records**: registered client metadata and SHA-256 digests of
  authorization codes and refresh tokens. Access codes and tokens are never
  stored in recoverable form.

## What is logged

Service logs (systemd journal) contain request paths, status codes, and
client IPs. Request and artifact **content is not written to logs**. Login
attempts are rate-limited and failures are counted per IP.

## Retention and deletion

Beta data is retained until you ask for its removal. To delete specific
artifacts or your entire account data (artifacts, revisions, usage events,
OAuth grants), email **hello@scimigo.com** from the address associated with
your beta access; deletion is confirmed within 7 days. Self-serve deletion
is planned before public release.

## Share links

`show_visual` / preview URLs are unguessable bearer-style links marked
`noindex`. Anyone holding the link can view that revision, so treat links as
sensitive. To revoke a link during the beta, email hello@scimigo.com and the
artifact's share token will be rotated. Automatic expiry and self-serve
revocation are planned before public release.

## Third parties

Rendered SVG/PNG files are stored in Cloudflare R2 object storage under
unguessable keys. No analytics, advertising, or tracking services receive
your data.

## Contact

hello@scimigo.com — use `[PRIVACY]` in the subject for data requests.
