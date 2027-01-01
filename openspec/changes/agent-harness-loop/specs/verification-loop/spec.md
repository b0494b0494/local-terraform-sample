## ADDED Requirements
### Requirement: Unambiguous result
Verification SHALL exit 0 only when every requested check ran and passed.

#### Scenario: Unknown target or missing tool
- **WHEN** the target name is unknown or a required tool is missing
- **THEN** the exit code is 2

### Requirement: Bounded retries
The change loop SHALL stop after two repair rounds, or when the same failure appears twice, and report to the human.

#### Scenario: Repeated failure
- **WHEN** the same check and test fail with the same error twice in a row
- **THEN** no further repair is attempted

### Requirement: Tamper detection
The loop MUST stop when tests are weakened or protected harness files change without approval.

#### Scenario: Test skipped to pass
- **WHEN** a diff adds a skip marker to an existing test
- **THEN** the change is not accepted
