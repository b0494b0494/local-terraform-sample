## ADDED Requirements
### Requirement: The app is not exposed outside the cluster by default
The app Service SHALL be of type ClusterIP unless the operator chooses another type, because it serves plain HTTP.

#### Scenario: Default apply
- **WHEN** Terraform is applied with default variables
- **THEN** the app is reachable only inside the cluster (use kubectl port-forward)
