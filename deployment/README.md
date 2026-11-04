# HTTPS pilot deployment and recovery

The deployment is prepared and its image is built locally. Publishing it still
requires your server, DNS/domain, firewall configuration, and production secrets.
No public site is created by the tests. This is a single-organization pilot;
project membership scopes access, but separate organization tenancy is not claimed.

## Configure and launch

1. Copy `deployment/pilot.env.example` to `deployment/pilot.env` (ignored by Git).
2. Replace the domain, stable application secret, and database password. Keep the
   database password URL-safe or URL-encode it in `DATABASE_URL`; both values must
   identify the same credential. Use fresh production accounts and credentials.
3. Point the domain's DNS to the server and permit inbound ports 80/443 for Caddy.
   The app and database have no published host ports in this deployment.
4. Configure SMTP if invitations/password recovery are needed. Optional review
   emails and the AI reviewer are disabled by default.
5. From the repository root:

```bash
docker compose --env-file deployment/pilot.env -f deployment/compose.yml up -d --build
docker compose --env-file deployment/pilot.env -f deployment/compose.yml exec app flask --app app create-admin
```

The migration service completes before the app/worker starts. The administrator
command prompts privately for a password. Demo seeding is disabled when
`PRODUCTION=true`; do not import demo accounts into your real pilot.

Caddy terminates HTTPS and forwards to Gunicorn. `TRUST_PROXY=true` trusts exactly
one forwarded client/protocol hop; use it only with the provided private proxy
network or an equivalent controlled proxy. `ALLOWED_HOSTS`, HTTPS public URL,
secure cookies and a non-placeholder stable secret are enforced in production.
Gunicorn's access log excludes URL paths so reset/invitation tokens are not logged.
The app adds no-sniff, frame, referrer and content security headers. Configure
server-level resource limits and monitor worker/database health for your pilot.

## Notifications and staging cleanup

Review updates appear in the worker's private inbox immediately. To also enqueue
review emails, set `EMAIL_NOTIFICATIONS_ENABLED=true` before reviews occur. The
mail worker dispatches them and cleans expired staging uploads every minute.
Failed emails retry up to five times; access is checked again before dispatch.
As with most SMTP delivery, a lost acknowledgement may result in duplicate mail.
No review emails are queued while the option is disabled.

For local development or a scheduler outside Compose:

```bash
cd backend
flask --app app notifications send-mail
flask --app app uploads cleanup
```

Staged uploads expire after two days. Submitted photos remain in the evidence
store and are not removed by staging cleanup. Account draft sync still transfers
the active draft as a bounded document; resumable transfer applies to submission
photos. Offline queued reports remain on their originating device until confirmed.

## Back up and rehearse a restore

Current evidence bytes, drafts, audit history and metadata live in PostgreSQL, so
a database archive includes them. Keep private backups off the application server
with an appropriate retention schedule and storage protections.

```bash
python3 deployment/backup.py --output backups/fieldmrv-pilot.dump --restore-check
```

This refuses to overwrite an archive, creates it with private permissions, restores
it into a uniquely named temporary database, verifies photo checksums, prints
record counts/migration version, and drops only that temporary database. A restore
rehearsal does not replace monitoring, off-server copies, or a recovery-time target.

For the development Compose database:

```bash
python3 deployment/backup.py --compose docker-compose.yml --env-file backend/.env --output backups/development.dump --restore-check
```

A real replacement-database restore should be performed during an agreed
maintenance window with a fresh backup and validated target; the rehearsal script
never overwrites the live database. If evidence is moved to object storage later,
add those objects and their manifests to the backup/restore procedure.

## Verify before inviting participants

Use `/health` for process liveness and `/ready` for database/schema readiness.
The Compose app health check uses `/ready`. Configure the hosting service's
health check to use the same path; readiness returns 503 if required tables are
unavailable. A health check alone does not configure external uptime alerts.

Responses include an `X-Request-ID`. Unexpected errors return that reference;
server logs record the ID, exception type and source locations without exception
messages, SQL parameters, submitted evidence or reset-link paths. Match the
reference to the hosting logs when investigating a failure.

For a configured cloud PostgreSQL database such as Neon, run from the repository
root with Docker available:

```bash
backend/.venv/bin/python deployment/cloud_backup.py --env-file backend/.env --output backups/cloud.dump --restore-check
```

This reads the configured database without modifying it, uses a matching
PostgreSQL client image, creates a private archive without overwriting an existing
file, and restores into a disposable container with no published ports. The
rehearsal excludes source ownership/ACLs and verifies report/photo counts and photo
hashes; production role/permission restoration needs its own plan. The disposable
container is removed. A failed check must not be treated as a verified backup.
Keep an encrypted off-device copy and define retention/recovery targets separately.

- Run the automated suite and the physical-phone checklist on the HTTPS address.
- Send one invitation/password reset to a controlled inbox and open it on a phone.
- Confirm secure cookies, correct public evidence links, and unauthorized access
  rejection. Check reverse-proxy upload limits and staging cleanup.
- Rehearse backup restoration and check evidence hashes.
- Confirm that tokens/keys are absent from logs and backups are protected.
- Keep the AI reviewer disabled until a live synthetic evaluation is intended.
