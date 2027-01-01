## ADDED Requirements
### Requirement: Failed login throttling
Both apps SHALL reject further login attempts for a client and username after 10 failures within 5 minutes, and for a client after 100 failures, per process.

#### Scenario: Password guessing
- **WHEN** a client has failed 10 times for a username and tries that username again
- **THEN** the response is 429

#### Scenario: Shared address
- **WHEN** one username is blocked and another user logs in from the same address
- **THEN** that login is not blocked
