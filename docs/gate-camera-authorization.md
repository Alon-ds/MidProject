# Gate-camera authorization

The public-lots service stores the user permitted to manage each lot's gate camera in
`public_lots.gate_operator_id`. This is a nullable foreign key to `users.id`.

## Security invariant

Being a `host` does **not** authorize camera configuration for every parking lot.
A request to `PUT /v1/lots/{lot_id}/gate` requires both the host role and a matching
`gate_operator_id`. An unassigned lot is denied by default (HTTP 403).

Before processing an uploaded video, the CV service sends the authenticated user's
JWT to `GET /v1/lots/{lot_id}/gate/access` on the lots service. A response of 204
permits starting the run. A 403 or 404 prevents starting it. The CV service does
not trust a lot ID supplied by the browser as proof of ownership.

The event ingestion endpoint `POST /v1/lots/{lot_id}/events` requires the internal
service key and an `operator_id` attributed by the trusted CV service from the
run owner. The public-lots service checks the current lot assignment and host
role before each count mutation, locking the lot row within the transaction.
The internal key must never be exposed to the browser. This is a trusted-service
contract, not an independent user credential. Revocation blocks future crossing
updates; it does not immediately stop processing frames with no crossings.

## Provision an authorized operator

Only a trusted database administrator should assign an operator after verifying the
lot owner's authorization. There is intentionally **no** public self-service grant API.

The following is an example of a one-time administrative SQL change, not an
application endpoint:

```sql
-- Replace the placeholders with an authorized operator and real lot.
-- Run only from a privileged, access-controlled maintenance session.
UPDATE public_lots
SET gate_operator_id = (
    SELECT id FROM users WHERE email = 'operator@example.com'
)
WHERE id = 'tlv_authorized_lot';
```

Verify that exactly one row was updated and that the selected user exists and is
permitted to operate this particular lot. A missing user must not be accepted as
an implicit grant.

To revoke access:

```sql
UPDATE public_lots
SET gate_operator_id = NULL
WHERE id = 'tlv_authorized_lot';
```

## Deployment and compatibility

- Run `alembic upgrade head` before deploying the new API behavior.
- Existing lots start with no assigned gate operator. This is intentionally
  fail-closed and may require provisioning before a previous CV demo works.
- The user-facing host role remains self-service, but lot permissions are not.
- Protect production internal API keys and restrict who can deploy or access the DB.
- Deploy both services together: older CV clients do not send the required operator ID.
- After revocation, the next crossing is denied and the CV run reports failure.
  Immediate cancellation of a run with no crossings is not implemented.
- Validate the public-lots and CV integration tests and run a fresh CI workflow.
