-- ParcelProof databases, schema and least-privilege grants (B02, D-012).
--
-- Two databases with distinct owners:
--   parcelproof  owned by parcelproof_owner  (application)
--   n8n          owned by n8n_owner          (automation, separate failure domain)
--
-- Idempotent: every statement converges on re-run.
-- No secret appears in this file.

\set ON_ERROR_STOP on

-- ---------------------------------------------------------------- parcelproof
SELECT 'CREATE DATABASE parcelproof OWNER parcelproof_owner ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'parcelproof')
\gexec

ALTER DATABASE parcelproof OWNER TO parcelproof_owner;
-- PUBLIC loses CONNECT so only the listed identities reach this database.
REVOKE ALL ON DATABASE parcelproof FROM PUBLIC;
GRANT CONNECT ON DATABASE parcelproof
  TO parcelproof_owner, parcelproof_migrator, parcelproof_app, parcelproof_maint;

\connect parcelproof

-- The application schema is owned by parcelproof_owner, never by a runtime role.
REVOKE ALL ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA IF NOT EXISTS app AUTHORIZATION parcelproof_owner;
REVOKE ALL ON SCHEMA app FROM PUBLIC;
GRANT USAGE ON SCHEMA app TO parcelproof_app, parcelproof_maint;

-- Future objects created by the owner in `app` get exactly these privileges.
-- parcelproof_app: read/write, never DELETE and never DDL.
-- parcelproof_maint: read only by default; retention grants DELETE explicitly
-- on the purgeable tables (B24), not cluster-wide.
ALTER DEFAULT PRIVILEGES FOR ROLE parcelproof_owner IN SCHEMA app
  GRANT SELECT, INSERT, UPDATE ON TABLES TO parcelproof_app;
ALTER DEFAULT PRIVILEGES FOR ROLE parcelproof_owner IN SCHEMA app
  GRANT USAGE, SELECT ON SEQUENCES TO parcelproof_app;
ALTER DEFAULT PRIVILEGES FOR ROLE parcelproof_owner IN SCHEMA app
  GRANT EXECUTE ON FUNCTIONS TO parcelproof_app;
ALTER DEFAULT PRIVILEGES FOR ROLE parcelproof_owner IN SCHEMA app
  GRANT SELECT ON TABLES TO parcelproof_maint;
ALTER DEFAULT PRIVILEGES FOR ROLE parcelproof_owner IN SCHEMA app
  GRANT SELECT ON SEQUENCES TO parcelproof_maint;
ALTER DEFAULT PRIVILEGES FOR ROLE parcelproof_owner IN SCHEMA app
  GRANT EXECUTE ON FUNCTIONS TO parcelproof_maint;

-- ------------------------------------------------------------------------ n8n
\connect postgres

SELECT 'CREATE DATABASE n8n OWNER n8n_owner ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'n8n')
\gexec

ALTER DATABASE n8n OWNER TO n8n_owner;
-- Only the owner (and the bootstrap superuser) may connect. No ParcelProof
-- application identity is granted access to the automation database.
REVOKE ALL ON DATABASE n8n FROM PUBLIC;

\connect n8n

ALTER SCHEMA public OWNER TO n8n_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO n8n_owner;
