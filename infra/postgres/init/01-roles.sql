-- ParcelProof database identities (B02, decision D-012).
--
-- Idempotent: re-running converges attributes and passwords, so the file is
-- safe as an init script and as a repeatable repair.
--
-- Passwords arrive from the container environment through psql \getenv.
-- No secret is stored in this file, and none is printed.

\set ON_ERROR_STOP on

\getenv owner_pw    PARCELPROOF_OWNER_PASSWORD
\getenv migrator_pw PARCELPROOF_MIGRATOR_PASSWORD
\getenv app_pw      PARCELPROOF_APP_PASSWORD
\getenv maint_pw    PARCELPROOF_MAINT_PASSWORD
\getenv n8n_pw      N8N_DB_PASSWORD

\if :{?owner_pw}
\else
  \warn 'FATAL: PARCELPROOF_OWNER_PASSWORD is not set'
  SELECT 1 / 0 AS abort_missing_owner_password;
\endif

\if :{?migrator_pw}
\else
  \warn 'FATAL: PARCELPROOF_MIGRATOR_PASSWORD is not set'
  SELECT 1 / 0 AS abort_missing_migrator_password;
\endif

\if :{?app_pw}
\else
  \warn 'FATAL: PARCELPROOF_APP_PASSWORD is not set'
  SELECT 1 / 0 AS abort_missing_app_password;
\endif

\if :{?maint_pw}
\else
  \warn 'FATAL: PARCELPROOF_MAINT_PASSWORD is not set'
  SELECT 1 / 0 AS abort_missing_maint_password;
\endif

\if :{?n8n_pw}
\else
  \warn 'FATAL: N8N_DB_PASSWORD is not set'
  SELECT 1 / 0 AS abort_missing_n8n_password;
\endif

-- Every identity is a plain login role: never superuser, never able to create
-- databases or other roles, never able to replicate or bypass row security.

SELECT format(
  'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_owner', :'owner_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'parcelproof_owner')
\gexec
SELECT format(
  'ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_owner', :'owner_pw')
\gexec

SELECT format(
  'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_migrator', :'migrator_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'parcelproof_migrator')
\gexec
SELECT format(
  'ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_migrator', :'migrator_pw')
\gexec

SELECT format(
  'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_app', :'app_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'parcelproof_app')
\gexec
SELECT format(
  'ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_app', :'app_pw')
\gexec

SELECT format(
  'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_maint', :'maint_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'parcelproof_maint')
\gexec
SELECT format(
  'ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'parcelproof_maint', :'maint_pw')
\gexec

SELECT format(
  'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'n8n_owner', :'n8n_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'n8n_owner')
\gexec
SELECT format(
  'ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
  'n8n_owner', :'n8n_pw')
\gexec

-- The migration identity must act as the owner (SET ROLE parcelproof_owner) so
-- every object is owned by parcelproof_owner and the default privileges below
-- always apply. Membership is granted WITH INHERIT FALSE (the PostgreSQL 16+
-- per-membership option, which overrides the role attribute) so a plain
-- migrator session cannot create objects it would own itself.
ALTER ROLE parcelproof_migrator NOINHERIT;
GRANT parcelproof_owner TO parcelproof_migrator WITH INHERIT FALSE;
