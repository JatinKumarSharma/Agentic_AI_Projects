# ADR 0004: Database Choice - PostgreSQL

## Status
Accepted

## Context
We need a relational database for structured project data with JSONB flexibility for VSDL documents and asset metadata.

## Decision
Use PostgreSQL 16 with pgvector extension, SQLAlchemy ORM, and Alembic migrations. JSONB columns for flexible schema fields (VSDL documents, metadata, technical specs).

## Consequences
- **Positive**: ACID transactions; relational integrity; JSONB flexibility; mature ecosystem.
- **Negative**: Operational overhead compared to SQLite; schema migration discipline required.

## Related
- ADR 0002: Immutable Asset Versions