# Security

## Reporting

Report vulnerabilities to **hello@scimigo.com** with `[SECURITY]` in the
subject. Please do not open public issues for security reports. We aim to
acknowledge within 72 hours.

## Scope

- This plugin contains no secrets and stores no credentials: authentication is
  an OAuth 2.1 authorization-code flow with PKCE against
  `https://visuals.scimigo.com`, and tokens are held by Claude Code's own
  credential storage.
- Sign-in is federated to your existing Google or GitHub account through
  scimigo.com; this plugin never sees a password, and the service stores no
  provider tokens. Revoke access from Claude Code's `/mcp` menu at any time.
- The bundled skill scripts are standard-library-only local renderers and make
  no network calls.

## Data handling

Artifacts you create are stored by the hosted service under your
authenticated identity and are not visible to other users. Preview links are
unguessable-URL, `noindex` pages; treat them as bearer links.
