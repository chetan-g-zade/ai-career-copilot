-- ============================================================
-- AI Career Copilot — Postgres Initialization
-- Runs once on first container start.
-- All schema migrations handled by Alembic.
-- ============================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";    -- for fuzzy text search
CREATE EXTENSION IF NOT EXISTS "btree_gin";  -- for GIN indexes on scalar types

-- Set default timezone
SET timezone = 'UTC';
