# Local backup, restore and recovery gate (owner item 2, D-F-2)

Tool: `scripts/backup.py`. Gate: `apps/api/src/bso/recovery.py` (migration 0024). Operator
commands: `python -m bso.manage export-disclosure | close-gate | reconcile`.

## What a backup contains

| Part | How | Verified |
|---|---|---|
| Database | `pg_dump -Fc` from an exported `REPEATABLE READ` snapshot. Table *data* excluded: `bso.recovery_state` (so a restore starts closed), `bso.auth_session`, `bso.oidc_login_transaction` (everyone signs in again) | sha256 of the dump file |
| Products | `mc mirror` of `bso-products` to a host directory | sha256 and size of every object |
| Manifest | `backup-manifest.json`: alembic revision, per-table row count + md5 of the authorization and disclosure tables (actor, identities, grants, memberships, reviewer assignments, investigations, evidence links, contributions, consents, withdrawals, processing manifests), every `s3://` reference with its sha256, the object list | Backup fails if any reference does not resolve to an object with its recorded sha256 |

Consistency: the digests and the dump come from the same snapshot. Products are written once
under attempt-scoped keys before the manifest that names them commits, and they are never
overwritten or deleted. So every object the snapshot references exists when the bucket is
copied afterwards. Objects added later are listed as unreferenced.

## Restore (isolated)

`backup.py restore --backup DIR --project bso-restore` performs these steps:
1. Checks the backup's checksums. A corrupted backup is never restored.
2. Starts a fresh compose project from `infra/docker-compose.isolated.yml`, with its own volumes and only `127.0.0.1:18000`.
3. Runs `pg_restore --exit-on-error`, then migrates to head.
4. Closes the gate explicitly. This matters when the backup predates migration 0024, which would otherwise create an open gate row.
5. Creates the scoped storage users and copies the objects back.
6. Verifies that:
   - the objects match the backup checksums;
   - every manifest reference resolves;
   - authorization and disclosure state equals the snapshot;
   - alembic is at head;
   - the gate is closed.

## Recovery gate (fail closed)

While `bso.recovery_state.serving` is false:
- the API answers 503 on every route except `/health`, which reports `recovery_gate: closed`;
- the worker claims no jobs.

A database error while reading the gate also counts as closed.

**A backup cannot restore current consent.** It holds the disclosure state at the snapshot, and
a person may have withdrawn since. The restored system therefore serves nothing until
`bso.manage reconcile` applies a disclosure export taken from the authoritative system
(`bso.manage export-disclosure`). Reconciliation only restricts:
- hidden statuses are applied;
- newer consent and withdrawal rows are added, or brought to the authoritative values;
- contributions missing from the export become `WITHDRAWN`.

It never re-exposes anything. It then records the export's sha256 and a summary, and opens the
gate. If no authoritative export exists (total loss), the gate stays closed. Opening it then is
an owner and governance decision, not an engineering default. M09 owns the full withdrawal ledger
and its propagation.

## Drill

`uv run --frozen python scripts/backup.py drill` runs these steps in disposable projects:
1. Builds a source stack with a real Earth Search NDVI product and two consented contributions.
2. Backs it up.
3. Withdraws one contribution after the backup.
4. Exports disclosure state, then destroys the source.
5. Restores into an isolated project.
6. Checks that the restored system answers 503 to guests and owners.
7. Reconciles.
8. Checks that the tile is served again, the post-backup withdrawal is honoured and the other contribution is served.

Last result (2026-12-08, run 4): 0 failed checks. Backup 0.7 s (0.4 MB); restore to a closed gate 17.1 s; to serving after reconcile 32.2 s; whole drill 1174.7 s, almost all of it the real NDVI download (D-F-12). Full rows: PROJECT_STATE ledger.

The dump excludes the `topology`, `tiger` and `tiger_data` schemas: the PostGIS image creates them in every new database and `CREATE SCHEMA` has no `IF NOT EXISTS` in a dump (D-F-13). A failed drill keeps its backup directory so `backup.py restore` can be retried without a new source run.

## Open (owner decisions, not implemented)

- Retention period and rotation of backups.
- External or off-site storage.
- Encryption at rest of the backup directory, and key custody. Today it is an **unencrypted local directory**: treat it like the database itself.
- Backup schedule and monitoring.
