# Feature Specification: Account login

## User Scenarios & Testing

### User Story 1 - Sign in (Priority: P1)

**Acceptance Scenarios**

1. **Given** an active account, **When** its credentials are correct, **Then** a session starts.
2. **Given** an active account, **When** its password is wrong, **Then** no session starts.

## Requirements

- **FR-001**: Sign-in MUST authenticate the supplied credentials.
- **FR-002**: Failed sign-in MUST leave the caller unauthenticated.

## Success Criteria

- **SC-001**: All supported incorrect password cases produce zero sessions.
