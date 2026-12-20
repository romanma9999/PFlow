# Accounts Change Specification

## ADDED Requirements

### Requirement: Account login

ID: REQ-ACCT-002

Users MUST be able to log in with valid account credentials.

#### Scenario: Successful account login

- GIVEN a user with valid credentials
- WHEN the user submits the login form
- THEN an authenticated session is created
- AND the account profile is shown

#### Scenario: Invalid account login

- GIVEN a user with invalid credentials
- WHEN the user submits the login form
- THEN no session is created
- AND an error is shown

## MODIFIED Requirements

### Requirement: Account profile remains readable

ID: REQ-ACCT-001

Authenticated users MUST be able to view their account profile and current login state.

#### Scenario: User views account profile after login

- GIVEN an authenticated user
- WHEN the user opens the account profile page
- THEN the profile summary and login state are displayed

## REMOVED Requirements

### Requirement: Legacy account lookup

ID: REQ-ACCT-000

The unauthenticated account lookup endpoint is removed.

#### Scenario: Legacy lookup is unavailable

- GIVEN an unauthenticated request
- WHEN the request targets the legacy lookup endpoint
- THEN the request is rejected
