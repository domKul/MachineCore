# ADR 0003: Stage 2 accounts and organization access

- Status: accepted
- Date: 2026-12-09
- Context: Stage 2 of the approved MachineCore v2.0 implementation

## Decision

- Browser authentication uses Django sessions with same-site cookies and CSRF protection. Public signup remains disabled.
- Account activation requires a single-use, expiring email verification token. Password reset uses Django's signed, expiring reset tokens.
- Organization invitations contain a cryptographically random token; only its SHA-256 hash is stored. Invitations are expiring, single-use and revocable. A new invited account gains an active membership only after email verification.
- Every organization request resolves membership on the server. An organization ID in the session or request is only a selector and grants no access by itself.
- Company owners and administrators manage company settings, members and invitations. Only an owner can grant or manage the owner role; the last active owner cannot be removed or demoted.
- A platform administrator is not a company role and receives no default customer-data access. Provisioning a company requires an initial owner email and sends that owner an invitation; the platform administrator is not added as a company member.

## Consequences

- The first owner is responsible for accepting the invitation and verifying the email before the company becomes usable.
- SMTP configuration is required outside local development. Delivery failures are logged without logging tokens.
- Organization/project capability checks remain in application use cases; Stage 3 will add project-level scope enforcement.
- Invitation and email verification tokens are stored as hashes, so a resend rotates the token and invalidates its prior value.

## Validation

Backend tests cover invitation hashing and single-use behavior, email verification before membership activation, owner-role protections, platform provisioning without customer membership, and denial of a foreign organization selector.
