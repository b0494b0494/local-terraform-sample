## ADDED Requirements
### Requirement: Secret isolation in verification
Verification containers MUST NOT receive files that are ignored by Git.

#### Scenario: Local secret files exist
- **WHEN** `.env` or `*.tfstate` exists and verification runs
- **THEN** those files are not present inside the container

### Requirement: Guarded operations
Cluster-changing commands and pushes SHALL require human confirmation regardless of whether they are run directly, through `make`, or through a script.

#### Scenario: Make target
- **WHEN** an agent runs `make k8s-delete-manifest`
- **THEN** execution waits for confirmation
