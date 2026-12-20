# Accounts Login Chunk

Lifecycle state: `ready_for_plan`.

Requirements: `REQ-ACCT-001`, `REQ-ACCT-002`.

Scenarios: `SCN-ACCT-LOGIN-SUCCESS`, `SCN-ACCT-LOGIN-INVALID`, `SCN-ACCT-PROFILE`.

Acceptance criteria:

- Valid credentials create a session and show the account profile.
- Invalid credentials do not create a session.
- Authenticated profile access shows the login state.
