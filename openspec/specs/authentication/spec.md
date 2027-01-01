# authentication Specification

## Purpose

トークンの検証とデモ用資格情報の扱いを定める。Flask と FastAPI の両方に適用し、変更するときは OpenSpec の change を経由する。

## Requirements

### Requirement: Token verification
The system SHALL accept a JWT only when its HS256 signature and expiry are valid.

#### Scenario: Forged or tampered token
- **WHEN** a token has a wrong signature, `alg: none`, or an edited payload
- **THEN** the request is rejected as unauthenticated

### Requirement: Demo credentials
The system MUST NOT ship default passwords; a demo user SHALL exist only when its password is provided by environment variable.

#### Scenario: Password not set
- **WHEN** `DEMO_ADMIN_PASSWORD` is unset
- **THEN** the admin user cannot log in
