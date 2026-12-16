#!/bin/sh
# Fresh volume only: one Postgres, three databases (platform data, gateway, Langfuse).
set -e
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres <<SQL
CREATE DATABASE litellm;
CREATE DATABASE langfuse;
SQL
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d platform -f /schema/schema.sql
