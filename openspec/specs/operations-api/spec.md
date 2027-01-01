# operations-api Specification

## Purpose

管理系エンドポイントの認可と、応答で公開してよい情報の範囲を定める。Flask と FastAPI の両方に適用し、変更するときは OpenSpec の change を経由する。

## Requirements

### Requirement: Administrative endpoints
`/cache/clear` and `/db/query` SHALL require a valid token with the admin role, in both Flask and FastAPI where the endpoint exists.

#### Scenario: Anonymous or non-admin caller
- **WHEN** the caller has no token or lacks the admin role
- **THEN** the response is 401 or 403

### Requirement: No client-supplied SQL
`/db/query` MUST execute only predefined named queries.

#### Scenario: SQL in request body
- **WHEN** the body contains `query` or an unknown `name`
- **THEN** the response is 400 and nothing is executed

### Requirement: Limited disclosure
Responses MUST NOT include exception text, and `/info` MUST NOT include the database host, port or name.

#### Scenario: Reading info
- **WHEN** a client calls `/info`
- **THEN** no database location is returned
