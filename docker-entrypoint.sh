#!/bin/sh
# Give every worker process in this container the same JWT secret.
# Replicas still need an explicit JWT_SECRET to accept each other's tokens.
set -e
if [ "${#JWT_SECRET}" -lt 32 ]; then
    echo "JWT_SECRET is unset or shorter than 32 chars; generating one for this container" >&2
    JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
    export JWT_SECRET
fi
exec "$@"
