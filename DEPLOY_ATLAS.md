# UNG-ATLAS Durable Registry & JANUS Authorization Deployment Notes

**Feature branch:** `feature/tdl-durable-registry-auth`  
**Status:** Implementation candidate; staging and deployment verification required.

## Changes

- Service/capability registry persists in SQLite instead of a process-local dictionary.
- Registry and control-plane API routes require JANUS introspection and scoped permissions.
- Edge heartbeat/node records persist in the shared ATLAS database.
- SCM data uses a configurable persistent database path and protected read/write APIs.
- Production startup rejects an unset `ATLAS_CONTROL_DB` when Railway environment metadata is present.

## Required IAM permissions

The companion UNG-IAM change adds:
- `atlas.registry.read`
- `atlas.control.read`
- an ATLAS service role with `atlas.registry.read/write`, `atlas.control.read/write` and `edge.nodes.read`.

Existing permissions are reused:
- `atlas.registry.write`
- `atlas.control.write`
- `edge.telemetry.write`
- `edge.nodes.read`

Only identities assigned these permissions or `ung.admin` can access protected routes. The ATLAS service credential must be provisioned in JANUS as `UNG_ATLAS_SERVICE_TOKEN`; the secret itself must be stored only in the JANUS deployment secret manager.

## Railway storage configuration

Attach a persistent volume mounted at `/data` and set:

```text
ATLAS_CONTROL_DB=/data/atlas-control.db
UNG_SCM_DB=/data/ung_scm.sqlite3
```

The SQLite design is intended for a single ATLAS writer instance using the persistent volume. Do not scale this SQLite deployment horizontally across independent volumes. A multi-replica control plane requires a shared PostgreSQL backend and coordinated migration before scaling.

## Security boundaries

- JANUS remains the identity authority; ATLAS does not create local credentials.
- Registry writes require `atlas.registry.write`.
- Control-plane reads require `atlas.control.read`; mutations additionally require `atlas.control.write`.
- Edge heartbeat requires `edge.telemetry.write`; node reads require `edge.nodes.read`.
- JANUS outages fail closed for protected endpoints.
- Public `/health` and `/v1/system` remain minimal service metadata endpoints.
- The SCM browser shell remains accessible, but its data APIs require JANUS permissions.

## Validation still required

- Run repository CI and the new persistence/auth tests.
- Verify Railway volume is attached and `ATLAS_CONTROL_DB` points to it.
- Provision the ATLAS service principal and credentials in JANUS.
- Verify an authorized read/write succeeds and unauthorized requests receive 401/403.
- Restart ATLAS and confirm service registry, edge nodes and control-plane records persist.
- Confirm deployment remains single-instance until a shared database backend is implemented.
