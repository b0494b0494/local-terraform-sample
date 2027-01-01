# infrastructure Specification

## Purpose

Terraform / Kubernetes 構成が守るべき検証条件と安全な既定値を定める。変更するときは OpenSpec の change を経由する。

## Requirements

### Requirement: Valid configuration
The Terraform configuration SHALL pass `terraform validate` and `terraform fmt -check`.

#### Scenario: Verification run
- **WHEN** `scripts/verify.sh terraform` is executed
- **THEN** it exits successfully without contacting a cluster

### Requirement: No hardcoded secrets
Passwords and keys MUST come from variables or generated values.

#### Scenario: Apply without secret variables
- **WHEN** no password variable is set
- **THEN** database, Grafana and JWT secrets are randomly generated

### Requirement: Least privilege workload
Application pods SHALL run as non-root without a mounted service account token, and the app Role MUST NOT grant access to Secrets.

#### Scenario: Inspecting the Role
- **WHEN** the application Role is rendered
- **THEN** `secrets` is not among its resources
