# Account Login Design

## Design

The login flow validates credentials, creates a session, and redirects users to their account profile.

## Risks

- Session state can drift from profile visibility.
- Legacy lookup removal must not remove current profile access.
