# AI-Powered IT ServiceDesk SaaS — Data Model

> Version 1.0 | Database Schema Design | Pre-Implementation

---

## Table of Contents

1. [Data Modeling Principles](#1-data-modeling-principles)
2. [Entity Relationship Diagram](#2-entity-relationship-diagram)
3. [Schema Definitions](#3-schema-definitions)
4. [Index Strategy](#4-index-strategy)
5. [Row-Level Security Policies](#5-row-level-security-policies)
6. [Migration Strategy](#6-migration-strategy)
7. [Materialized Views](#7-materialized-views)
8. [Data Retention and Archival](#8-data-retention-and-archival)

---

## 1. Data Modeling Principles

| Principle | Implementation |
|---|---|
| **UUIDs as Primary Keys** | All tables use `UUID` primary keys generated via `uuid_generate_v4()`. Avoids sequential ID enumeration attacks and simplifies multi-tenant merges. |
| **Tenant Scoping** | Every tenant-owned table has a `tenant_id UUID NOT NULL` foreign key. Composite indexes lead with `tenant_id`. |
| **Soft Deletes** | All major entities use `deleted_at TIMESTAMPTZ NULL` instead of physical deletes. Enables audit trails and recovery. |
| **Audit Columns** | Every table has `created_at`, `updated_at`, `created_by`, `updated_by`. |
| **Enums as DB Types** | Status and category fields use PostgreSQL ENUM types for data integrity and query efficiency. |
| **JSONB for Flexibility** | Tenant settings, notification metadata, and AI context use JSONB columns for schema-flexible data. |
| **Timestamps in UTC** | All `TIMESTAMPTZ` columns store UTC. Application layer handles timezone conversion per tenant settings. |

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    TENANTS ||--o{ USERS : has
    TENANTS ||--o{ TICKETS : has
    TENANTS ||--o{ KB_ARTICLES : has
    TENANTS ||--o{ SLA_POLICIES : has
    TENANTS ||--|| SUBSCRIPTIONS : has
    TENANTS ||--o{ TENANT_SETTINGS : has

    USERS ||--o{ TICKETS : creates
    USERS ||--o{ TICKETS : assigned_to
    USERS ||--o{ TICKET_COMMENTS : writes
    USERS ||--o{ KB_ARTICLES : authors
    USERS ||--o{ NOTIFICATIONS : receives

    TICKETS ||--o{ TICKET_COMMENTS : has
    TICKETS ||--o{ TICKET_ATTACHMENTS : has
    TICKETS ||--o{ TICKET_HISTORY : tracks
    TICKETS ||--o| SLA_TRACKING : has
    TICKETS ||--o{ AI_CONVERSATIONS : has

    AI_CONVERSATIONS ||--o{ AI_MESSAGES : contains
    AI_CONVERSATIONS ||--o| AI_ESCALATIONS : triggers

    KB_ARTICLES ||--o{ KB_CATEGORIES : categorized_by
    KB_ARTICLES ||--o{ KB_EMBEDDINGS : has

    SUBSCRIPTIONS ||--o{ INVOICES : generates
    SUBSCRIPTIONS ||--o{ USAGE_RECORDS : tracks
```

---

## 3. Schema Definitions

### 3.1 Tenants Module

#### `tenants`

The root entity. Every piece of data in the system belongs to a tenant.

```sql
CREATE TABLE tenants (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            VARCHAR(255) NOT NULL,
    slug            VARCHAR(100) NOT NULL UNIQUE,
    domain          VARCHAR(255),
    logo_url        VARCHAR(500),
    status          tenant_status NOT NULL DEFAULT 'active',
    plan            plan_tier NOT NULL DEFAULT 'free',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ
);

CREATE TYPE tenant_status AS ENUM ('active', 'suspended', 'cancelled');
CREATE TYPE plan_tier AS ENUM ('free', 'pro', 'enterprise');
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Unique tenant identifier |
| `name` | VARCHAR(255) | NOT NULL | Company display name |
| `slug` | VARCHAR(100) | UNIQUE, NOT NULL | URL-safe identifier, used in subdomain routing |
| `domain` | VARCHAR(255) | | Custom domain for Enterprise tenants |
| `logo_url` | VARCHAR(500) | | S3 URL for tenant logo |
| `status` | ENUM | NOT NULL | active, suspended, cancelled |
| `plan` | ENUM | NOT NULL | Current subscription tier |
| `created_at` | TIMESTAMPTZ | NOT NULL | |
| `updated_at` | TIMESTAMPTZ | NOT NULL | |
| `deleted_at` | TIMESTAMPTZ | | Soft delete |

#### `tenant_settings`

```sql
CREATE TABLE tenant_settings (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    timezone        VARCHAR(50) NOT NULL DEFAULT 'UTC',
    business_hours  JSONB NOT NULL DEFAULT '{"mon":{"start":"09:00","end":"17:00"},"tue":{"start":"09:00","end":"17:00"},"wed":{"start":"09:00","end":"17:00"},"thu":{"start":"09:00","end":"17:00"},"fri":{"start":"09:00","end":"17:00"}}',
    holidays        JSONB NOT NULL DEFAULT '[]',
    ai_enabled      BOOLEAN NOT NULL DEFAULT true,
    ai_confidence_threshold DECIMAL(3,2) NOT NULL DEFAULT 0.75,
    auto_close_hours INTEGER NOT NULL DEFAULT 48,
    custom_fields   JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tenant_settings UNIQUE (tenant_id)
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `tenant_id` | UUID | FK, UNIQUE | One settings row per tenant |
| `timezone` | VARCHAR(50) | NOT NULL | IANA timezone for SLA calculation |
| `business_hours` | JSONB | NOT NULL | Per-day start/end times for SLA |
| `holidays` | JSONB | NOT NULL | Array of holiday dates excluded from SLA |
| `ai_enabled` | BOOLEAN | NOT NULL | Toggle AI agent on/off |
| `ai_confidence_threshold` | DECIMAL | NOT NULL | Threshold below which AI escalates, range 0.00-1.00 |
| `auto_close_hours` | INTEGER | NOT NULL | Hours after resolution before auto-closing |
| `custom_fields` | JSONB | NOT NULL | Tenant-defined custom ticket fields |

---

### 3.2 Auth Module

#### `users`

```sql
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    email           VARCHAR(255) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    role            user_role NOT NULL DEFAULT 'customer',
    avatar_url      VARCHAR(500),
    is_active       BOOLEAN NOT NULL DEFAULT true,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ,
    CONSTRAINT uq_tenant_email UNIQUE (tenant_id, email)
);

CREATE TYPE user_role AS ENUM ('admin', 'agent', 'customer');
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | |
| `tenant_id` | UUID | FK, NOT NULL | Tenant this user belongs to |
| `email` | VARCHAR(255) | UNIQUE per tenant | Login email |
| `password_hash` | VARCHAR(255) | NOT NULL | bcrypt hash |
| `first_name` | VARCHAR(100) | NOT NULL | |
| `last_name` | VARCHAR(100) | NOT NULL | |
| `role` | ENUM | NOT NULL | admin, agent, customer |
| `avatar_url` | VARCHAR(500) | | Profile picture URL |
| `is_active` | BOOLEAN | NOT NULL | Deactivated users cannot login |
| `last_login_at` | TIMESTAMPTZ | | Tracked for audit |

#### `refresh_tokens`

```sql
CREATE TABLE refresh_tokens (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    token_hash      VARCHAR(255) NOT NULL UNIQUE,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    user_agent      VARCHAR(500),
    ip_address      INET
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `token_hash` | VARCHAR(255) | UNIQUE | SHA-256 hash of the refresh token |
| `expires_at` | TIMESTAMPTZ | NOT NULL | 7-day expiry |
| `revoked_at` | TIMESTAMPTZ | | Set on logout or rotation |
| `user_agent` | VARCHAR(500) | | Browser/device for session management |
| `ip_address` | INET | | For security audit |

#### `password_reset_tokens`

```sql
CREATE TABLE password_reset_tokens (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    token_hash      VARCHAR(255) NOT NULL UNIQUE,
    expires_at      TIMESTAMPTZ NOT NULL,
    used_at         TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

---

### 3.3 Tickets Module

#### `tickets`

The core entity of the system.

```sql
CREATE TABLE tickets (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    ticket_number   SERIAL,
    title           VARCHAR(500) NOT NULL,
    description     TEXT NOT NULL,
    status          ticket_status NOT NULL DEFAULT 'new',
    priority        ticket_priority NOT NULL DEFAULT 'medium',
    category        VARCHAR(100),
    tags            TEXT[] DEFAULT '{}',
    
    created_by      UUID NOT NULL REFERENCES users(id),
    assigned_to     UUID REFERENCES users(id),
    
    sla_policy_id   UUID REFERENCES sla_policies(id),
    
    resolved_at     TIMESTAMPTZ,
    closed_at       TIMESTAMPTZ,
    first_response_at TIMESTAMPTZ,
    
    ai_handled      BOOLEAN NOT NULL DEFAULT false,
    ai_confidence   DECIMAL(3,2),
    
    custom_fields   JSONB NOT NULL DEFAULT '{}',
    
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ,
    
    CONSTRAINT uq_tenant_ticket_number UNIQUE (tenant_id, ticket_number)
);

CREATE TYPE ticket_status AS ENUM (
    'new', 'ai_processing', 'ai_resolved', 
    'escalated', 'assigned', 'in_progress', 
    'waiting_customer', 'resolved', 'closed', 'reopened'
);

CREATE TYPE ticket_priority AS ENUM ('low', 'medium', 'high', 'critical');
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `ticket_number` | SERIAL | UNIQUE per tenant | Human-readable ticket ID like #1234 |
| `title` | VARCHAR(500) | NOT NULL | Short description of the issue |
| `description` | TEXT | NOT NULL | Full issue description |
| `status` | ENUM | NOT NULL | Current ticket lifecycle state |
| `priority` | ENUM | NOT NULL | low, medium, high, critical |
| `category` | VARCHAR(100) | | Issue category like password_reset, network, hardware |
| `tags` | TEXT[] | | Arbitrary tags for filtering |
| `created_by` | UUID | FK, NOT NULL | The customer who created the ticket |
| `assigned_to` | UUID | FK | The agent currently assigned |
| `sla_policy_id` | UUID | FK | SLA policy applied to this ticket |
| `resolved_at` | TIMESTAMPTZ | | When the ticket was marked resolved |
| `closed_at` | TIMESTAMPTZ | | When the ticket was closed |
| `first_response_at` | TIMESTAMPTZ | | Time of first human/AI response for SLA |
| `ai_handled` | BOOLEAN | NOT NULL | Whether AI attempted to resolve |
| `ai_confidence` | DECIMAL | | AI confidence score if applicable |
| `custom_fields` | JSONB | NOT NULL | Tenant-defined custom field values |

#### `ticket_comments`

```sql
CREATE TABLE ticket_comments (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    ticket_id       UUID NOT NULL REFERENCES tickets(id),
    author_id       UUID NOT NULL REFERENCES users(id),
    content         TEXT NOT NULL,
    is_internal     BOOLEAN NOT NULL DEFAULT false,
    is_ai_generated BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `ticket_id` | UUID | FK, NOT NULL | Parent ticket |
| `author_id` | UUID | FK, NOT NULL | User or AI system user who wrote the comment |
| `content` | TEXT | NOT NULL | Comment body, supports Markdown |
| `is_internal` | BOOLEAN | NOT NULL | Internal notes visible only to agents/admins |
| `is_ai_generated` | BOOLEAN | NOT NULL | Flag for AI-generated comments |

#### `ticket_attachments`

```sql
CREATE TABLE ticket_attachments (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    ticket_id       UUID NOT NULL REFERENCES tickets(id),
    uploaded_by     UUID NOT NULL REFERENCES users(id),
    file_name       VARCHAR(255) NOT NULL,
    file_size       BIGINT NOT NULL,
    content_type    VARCHAR(100) NOT NULL,
    s3_key          VARCHAR(500) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `file_name` | VARCHAR(255) | NOT NULL | Original file name |
| `file_size` | BIGINT | NOT NULL | Size in bytes, validated against plan limits |
| `content_type` | VARCHAR(100) | NOT NULL | MIME type |
| `s3_key` | VARCHAR(500) | NOT NULL | S3 object key: `{tenant_id}/tickets/{ticket_id}/{uuid}/{filename}` |

#### `ticket_history`

Immutable audit trail for all ticket changes.

```sql
CREATE TABLE ticket_history (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    ticket_id       UUID NOT NULL REFERENCES tickets(id),
    changed_by      UUID NOT NULL REFERENCES users(id),
    field_name      VARCHAR(100) NOT NULL,
    old_value       TEXT,
    new_value       TEXT,
    change_type     VARCHAR(50) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `field_name` | VARCHAR(100) | NOT NULL | Which field changed: status, priority, assigned_to, etc. |
| `old_value` | TEXT | | Previous value as string |
| `new_value` | TEXT | | New value as string |
| `change_type` | VARCHAR(50) | NOT NULL | created, updated, commented, assigned, escalated, resolved, closed |

---

### 3.4 SLA Module

#### `sla_policies`

```sql
CREATE TABLE sla_policies (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    name                VARCHAR(255) NOT NULL,
    description         TEXT,
    priority            ticket_priority NOT NULL,
    first_response_minutes  INTEGER NOT NULL,
    resolution_minutes      INTEGER NOT NULL,
    applies_to_categories   TEXT[] DEFAULT '{}',
    is_default          BOOLEAN NOT NULL DEFAULT false,
    is_active           BOOLEAN NOT NULL DEFAULT true,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at          TIMESTAMPTZ,
    CONSTRAINT uq_tenant_sla_priority UNIQUE (tenant_id, priority, is_default)
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `name` | VARCHAR(255) | NOT NULL | Policy name, e.g. "Critical - 15 min response" |
| `priority` | ENUM | NOT NULL | Which ticket priority this SLA applies to |
| `first_response_minutes` | INTEGER | NOT NULL | SLA target for first response in business minutes |
| `resolution_minutes` | INTEGER | NOT NULL | SLA target for resolution in business minutes |
| `applies_to_categories` | TEXT[] | | Restrict to specific categories, empty means all |
| `is_default` | BOOLEAN | NOT NULL | One default policy per priority per tenant |

#### `sla_tracking`

```sql
CREATE TABLE sla_tracking (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id               UUID NOT NULL REFERENCES tenants(id),
    ticket_id               UUID NOT NULL REFERENCES tickets(id),
    sla_policy_id           UUID NOT NULL REFERENCES sla_policies(id),
    
    response_due_at         TIMESTAMPTZ NOT NULL,
    resolution_due_at       TIMESTAMPTZ NOT NULL,
    
    first_responded_at      TIMESTAMPTZ,
    resolved_at             TIMESTAMPTZ,
    
    response_breached       BOOLEAN NOT NULL DEFAULT false,
    resolution_breached     BOOLEAN NOT NULL DEFAULT false,
    
    response_breached_at    TIMESTAMPTZ,
    resolution_breached_at  TIMESTAMPTZ,
    
    paused_at               TIMESTAMPTZ,
    total_paused_minutes    INTEGER NOT NULL DEFAULT 0,
    
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    CONSTRAINT uq_ticket_sla UNIQUE (ticket_id)
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `response_due_at` | TIMESTAMPTZ | NOT NULL | Calculated deadline for first response |
| `resolution_due_at` | TIMESTAMPTZ | NOT NULL | Calculated deadline for resolution |
| `response_breached` | BOOLEAN | NOT NULL | Set to true when response SLA is missed |
| `resolution_breached` | BOOLEAN | NOT NULL | Set to true when resolution SLA is missed |
| `paused_at` | TIMESTAMPTZ | | SLA clock pauses when ticket is waiting_customer |
| `total_paused_minutes` | INTEGER | NOT NULL | Accumulated pause time for accurate tracking |

---

### 3.5 AI Module

#### `ai_conversations`

```sql
CREATE TABLE ai_conversations (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    ticket_id       UUID NOT NULL REFERENCES tickets(id),
    user_id         UUID NOT NULL REFERENCES users(id),
    status          ai_conversation_status NOT NULL DEFAULT 'active',
    intent          VARCHAR(100),
    confidence      DECIMAL(3,2),
    kb_articles_used UUID[] DEFAULT '{}',
    resolved        BOOLEAN NOT NULL DEFAULT false,
    escalated       BOOLEAN NOT NULL DEFAULT false,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TYPE ai_conversation_status AS ENUM ('active', 'resolved', 'escalated', 'abandoned');
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `ticket_id` | UUID | FK, NOT NULL | Associated ticket |
| `user_id` | UUID | FK, NOT NULL | Customer interacting with AI |
| `status` | ENUM | NOT NULL | Current conversation state |
| `intent` | VARCHAR(100) | | Classified intent: password_reset, software_install, etc. |
| `confidence` | DECIMAL | | Overall AI confidence for this conversation |
| `kb_articles_used` | UUID[] | | Array of KB article IDs used as context |
| `resolved` | BOOLEAN | NOT NULL | Whether AI successfully resolved the issue |
| `escalated` | BOOLEAN | NOT NULL | Whether conversation was escalated to human |

#### `ai_messages`

```sql
CREATE TABLE ai_messages (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    conversation_id UUID NOT NULL REFERENCES ai_conversations(id),
    role            ai_message_role NOT NULL,
    content         TEXT NOT NULL,
    confidence      DECIMAL(3,2),
    tokens_used     INTEGER,
    model           VARCHAR(100),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TYPE ai_message_role AS ENUM ('user', 'assistant', 'system');
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `conversation_id` | UUID | FK, NOT NULL | Parent conversation |
| `role` | ENUM | NOT NULL | user (customer), assistant (AI), system (prompts) |
| `content` | TEXT | NOT NULL | Message content |
| `confidence` | DECIMAL | | Per-message confidence score |
| `tokens_used` | INTEGER | | Token count for usage tracking/billing |
| `model` | VARCHAR(100) | | Model used, e.g. claude-3-haiku-20240307 |

#### `ai_escalations`

```sql
CREATE TABLE ai_escalations (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    ticket_id           UUID NOT NULL REFERENCES tickets(id),
    conversation_id     UUID NOT NULL REFERENCES ai_conversations(id),
    reason              escalation_reason NOT NULL,
    ai_summary          TEXT,
    priority            ticket_priority NOT NULL,
    assigned_to         UUID REFERENCES users(id),
    picked_up_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TYPE escalation_reason AS ENUM (
    'low_confidence', 'customer_request', 
    'complex_issue', 'sensitive_topic', 'repeated_failure'
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `reason` | ENUM | NOT NULL | Why the AI escalated |
| `ai_summary` | TEXT | | AI-generated summary of the conversation for the agent |
| `assigned_to` | UUID | FK | Agent assigned to handle the escalation |
| `picked_up_at` | TIMESTAMPTZ | | When an agent accepted the escalation |

---

### 3.6 Knowledge Base Module

#### `kb_categories`

```sql
CREATE TABLE kb_categories (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    name            VARCHAR(255) NOT NULL,
    slug            VARCHAR(255) NOT NULL,
    description     TEXT,
    parent_id       UUID REFERENCES kb_categories(id),
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ,
    CONSTRAINT uq_tenant_category_slug UNIQUE (tenant_id, slug)
);
```

#### `kb_articles`

```sql
CREATE TABLE kb_articles (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    category_id     UUID REFERENCES kb_categories(id),
    title           VARCHAR(500) NOT NULL,
    slug            VARCHAR(500) NOT NULL,
    content         TEXT NOT NULL,
    content_html    TEXT,
    status          kb_article_status NOT NULL DEFAULT 'draft',
    author_id       UUID NOT NULL REFERENCES users(id),
    tags            TEXT[] DEFAULT '{}',
    view_count      INTEGER NOT NULL DEFAULT 0,
    helpful_count   INTEGER NOT NULL DEFAULT 0,
    not_helpful_count INTEGER NOT NULL DEFAULT 0,
    version         INTEGER NOT NULL DEFAULT 1,
    published_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ,
    CONSTRAINT uq_tenant_article_slug UNIQUE (tenant_id, slug)
);

CREATE TYPE kb_article_status AS ENUM ('draft', 'published', 'archived');
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `content` | TEXT | NOT NULL | Markdown source content |
| `content_html` | TEXT | | Pre-rendered HTML for display |
| `status` | ENUM | NOT NULL | draft, published, archived |
| `view_count` | INTEGER | NOT NULL | Track article popularity |
| `helpful_count` | INTEGER | NOT NULL | "Was this helpful?" yes votes |
| `not_helpful_count` | INTEGER | NOT NULL | "Was this helpful?" no votes |
| `version` | INTEGER | NOT NULL | Incremented on each edit |

#### `kb_article_versions`

```sql
CREATE TABLE kb_article_versions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    article_id      UUID NOT NULL REFERENCES kb_articles(id),
    version         INTEGER NOT NULL,
    title           VARCHAR(500) NOT NULL,
    content         TEXT NOT NULL,
    changed_by      UUID NOT NULL REFERENCES users(id),
    change_summary  VARCHAR(500),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_article_version UNIQUE (article_id, version)
);
```

#### `kb_embeddings`

```sql
CREATE TABLE kb_embeddings (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    article_id      UUID NOT NULL REFERENCES kb_articles(id),
    chunk_index     INTEGER NOT NULL,
    chunk_text      TEXT NOT NULL,
    embedding       BYTEA NOT NULL,
    model           VARCHAR(100) NOT NULL DEFAULT 'all-MiniLM-L6-v2',
    dimensions      INTEGER NOT NULL DEFAULT 384,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_article_chunk UNIQUE (article_id, chunk_index)
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `chunk_index` | INTEGER | NOT NULL | Position of this chunk within the article |
| `chunk_text` | TEXT | NOT NULL | The text segment that was embedded |
| `embedding` | BYTEA | NOT NULL | Raw embedding vector stored as bytes. FAISS is the runtime index; DB is the source of truth. |
| `model` | VARCHAR(100) | NOT NULL | Model used, for future model upgrades |
| `dimensions` | INTEGER | NOT NULL | Vector dimensions, 384 for MiniLM |

---

### 3.7 Billing Module

#### `subscriptions`

```sql
CREATE TABLE subscriptions (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    stripe_customer_id  VARCHAR(255) NOT NULL UNIQUE,
    stripe_subscription_id VARCHAR(255) UNIQUE,
    plan                plan_tier NOT NULL DEFAULT 'free',
    status              subscription_status NOT NULL DEFAULT 'active',
    current_period_start TIMESTAMPTZ,
    current_period_end  TIMESTAMPTZ,
    cancel_at_period_end BOOLEAN NOT NULL DEFAULT false,
    trial_end           TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tenant_subscription UNIQUE (tenant_id)
);

CREATE TYPE subscription_status AS ENUM (
    'active', 'past_due', 'cancelled', 'trialing', 'incomplete', 'paused'
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `stripe_customer_id` | VARCHAR(255) | UNIQUE, NOT NULL | Stripe customer ID `cus_xxx` |
| `stripe_subscription_id` | VARCHAR(255) | UNIQUE | Stripe subscription ID `sub_xxx`, null for free tier |
| `plan` | ENUM | NOT NULL | Current plan tier |
| `status` | ENUM | NOT NULL | Subscription status synced from Stripe |
| `cancel_at_period_end` | BOOLEAN | NOT NULL | Whether subscription cancels at period end |

#### `invoices`

```sql
CREATE TABLE invoices (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    subscription_id     UUID NOT NULL REFERENCES subscriptions(id),
    stripe_invoice_id   VARCHAR(255) NOT NULL UNIQUE,
    amount_cents        INTEGER NOT NULL,
    currency            VARCHAR(3) NOT NULL DEFAULT 'usd',
    status              invoice_status NOT NULL,
    invoice_url         VARCHAR(500),
    invoice_pdf         VARCHAR(500),
    period_start        TIMESTAMPTZ NOT NULL,
    period_end          TIMESTAMPTZ NOT NULL,
    paid_at             TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TYPE invoice_status AS ENUM ('draft', 'open', 'paid', 'void', 'uncollectible');
```

#### `usage_records`

```sql
CREATE TABLE usage_records (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    period_start    DATE NOT NULL,
    period_end      DATE NOT NULL,
    tickets_created INTEGER NOT NULL DEFAULT 0,
    ai_conversations INTEGER NOT NULL DEFAULT 0,
    kb_articles     INTEGER NOT NULL DEFAULT 0,
    storage_bytes   BIGINT NOT NULL DEFAULT 0,
    active_users    INTEGER NOT NULL DEFAULT 0,
    api_calls       INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tenant_usage_period UNIQUE (tenant_id, period_start)
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `period_start` | DATE | NOT NULL | Start of billing period (monthly) |
| `tickets_created` | INTEGER | NOT NULL | Count of tickets created in this period |
| `ai_conversations` | INTEGER | NOT NULL | Count of AI conversations in this period |
| `storage_bytes` | BIGINT | NOT NULL | Total storage consumed |
| `api_calls` | INTEGER | NOT NULL | Total API calls for rate limiting context |

---

### 3.8 Notifications Module

#### `notifications`

```sql
CREATE TABLE notifications (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    user_id         UUID NOT NULL REFERENCES users(id),
    type            notification_type NOT NULL,
    title           VARCHAR(255) NOT NULL,
    message         TEXT NOT NULL,
    metadata        JSONB NOT NULL DEFAULT '{}',
    read_at         TIMESTAMPTZ,
    email_sent      BOOLEAN NOT NULL DEFAULT false,
    email_sent_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TYPE notification_type AS ENUM (
    'ticket_created', 'ticket_assigned', 'ticket_updated',
    'ticket_commented', 'ticket_resolved', 'ticket_closed',
    'sla_warning', 'sla_breached',
    'escalation_new', 'escalation_assigned',
    'ai_resolution', 'system_announcement'
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `type` | ENUM | NOT NULL | Notification category for filtering and preferences |
| `metadata` | JSONB | NOT NULL | Additional context: ticket_id, comment_id, etc. |
| `read_at` | TIMESTAMPTZ | | Null means unread |
| `email_sent` | BOOLEAN | NOT NULL | Whether email notification was also sent |

#### `notification_preferences`

```sql
CREATE TABLE notification_preferences (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    user_id         UUID NOT NULL REFERENCES users(id),
    notification_type notification_type NOT NULL,
    in_app          BOOLEAN NOT NULL DEFAULT true,
    email           BOOLEAN NOT NULL DEFAULT true,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_notification_pref UNIQUE (user_id, notification_type)
);
```

---

### 3.9 Audit Log

#### `audit_logs`

System-wide immutable audit log for compliance and security.

```sql
CREATE TABLE audit_logs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id),
    user_id         UUID REFERENCES users(id),
    action          VARCHAR(100) NOT NULL,
    resource_type   VARCHAR(100) NOT NULL,
    resource_id     UUID,
    old_values      JSONB,
    new_values      JSONB,
    ip_address      INET,
    user_agent      VARCHAR(500),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

| Column | Type | Constraints | Description |
|---|---|---|---|
| `action` | VARCHAR(100) | NOT NULL | create, update, delete, login, logout, escalate, etc. |
| `resource_type` | VARCHAR(100) | NOT NULL | ticket, user, kb_article, sla_policy, etc. |
| `resource_id` | UUID | | ID of the affected resource |
| `old_values` | JSONB | | Previous state for updates |
| `new_values` | JSONB | | New state for creates/updates |

---

## 4. Index Strategy

### Primary Indexes (auto-created)

All primary keys automatically create B-tree indexes.

### Composite Indexes for Multi-Tenancy

Every frequently-queried table needs `tenant_id` as the leading index column.

```sql
-- Tickets
CREATE INDEX idx_tickets_tenant_status ON tickets(tenant_id, status) WHERE deleted_at IS NULL;
CREATE INDEX idx_tickets_tenant_assigned ON tickets(tenant_id, assigned_to) WHERE deleted_at IS NULL;
CREATE INDEX idx_tickets_tenant_created ON tickets(tenant_id, created_at DESC) WHERE deleted_at IS NULL;
CREATE INDEX idx_tickets_tenant_priority ON tickets(tenant_id, priority) WHERE deleted_at IS NULL;
CREATE INDEX idx_tickets_tenant_category ON tickets(tenant_id, category) WHERE deleted_at IS NULL;
CREATE INDEX idx_tickets_tenant_number ON tickets(tenant_id, ticket_number);

-- Ticket Comments
CREATE INDEX idx_comments_ticket ON ticket_comments(ticket_id, created_at) WHERE deleted_at IS NULL;

-- Ticket History
CREATE INDEX idx_history_ticket ON ticket_history(ticket_id, created_at);

-- Users
CREATE INDEX idx_users_tenant_role ON users(tenant_id, role) WHERE deleted_at IS NULL AND is_active = true;
CREATE INDEX idx_users_tenant_email ON users(tenant_id, email) WHERE deleted_at IS NULL;

-- SLA Tracking
CREATE INDEX idx_sla_tracking_response_due ON sla_tracking(tenant_id, response_due_at) 
    WHERE response_breached = false AND first_responded_at IS NULL;
CREATE INDEX idx_sla_tracking_resolution_due ON sla_tracking(tenant_id, resolution_due_at) 
    WHERE resolution_breached = false AND resolved_at IS NULL;

-- KB Articles
CREATE INDEX idx_kb_articles_tenant_status ON kb_articles(tenant_id, status) WHERE deleted_at IS NULL;
CREATE INDEX idx_kb_articles_tenant_category ON kb_articles(tenant_id, category_id) WHERE deleted_at IS NULL;
CREATE INDEX idx_kb_articles_search ON kb_articles USING GIN(to_tsvector('english', title || ' ' || content)) WHERE deleted_at IS NULL;

-- KB Embeddings
CREATE INDEX idx_kb_embeddings_article ON kb_embeddings(article_id);
CREATE INDEX idx_kb_embeddings_tenant ON kb_embeddings(tenant_id);

-- Notifications
CREATE INDEX idx_notifications_user_unread ON notifications(user_id, created_at DESC) WHERE read_at IS NULL;
CREATE INDEX idx_notifications_tenant_user ON notifications(tenant_id, user_id, created_at DESC);

-- AI Conversations
CREATE INDEX idx_ai_conversations_ticket ON ai_conversations(ticket_id);
CREATE INDEX idx_ai_conversations_tenant ON ai_conversations(tenant_id, created_at DESC);

-- AI Messages
CREATE INDEX idx_ai_messages_conversation ON ai_messages(conversation_id, created_at);

-- Escalations
CREATE INDEX idx_escalations_tenant_pending ON ai_escalations(tenant_id, created_at) 
    WHERE picked_up_at IS NULL;

-- Audit Logs
CREATE INDEX idx_audit_tenant_resource ON audit_logs(tenant_id, resource_type, created_at DESC);
CREATE INDEX idx_audit_tenant_user ON audit_logs(tenant_id, user_id, created_at DESC);

-- Refresh Tokens
CREATE INDEX idx_refresh_tokens_user ON refresh_tokens(user_id) WHERE revoked_at IS NULL;
CREATE INDEX idx_refresh_tokens_expires ON refresh_tokens(expires_at);
```

### Partial Indexes

Many indexes above use `WHERE` clauses (partial indexes) to exclude soft-deleted or inactive records. This keeps the index small and fast.

### GIN Index for Full-Text Search

The `kb_articles` table has a GIN index on `to_tsvector('english', title || ' ' || content)` for PostgreSQL native full-text search, used as a fallback when FAISS is unavailable.

---

## 5. Row-Level Security Policies

```sql
-- Enable RLS on all tenant-scoped tables
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE ticket_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE ticket_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE ticket_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE sla_policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE sla_tracking ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_escalations ENABLE ROW LEVEL SECURITY;
ALTER TABLE kb_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE kb_articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE kb_embeddings ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE notification_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Policy template (applied to each table)
CREATE POLICY tenant_isolation ON tickets
    USING (tenant_id = current_setting('app.current_tenant_id')::uuid);

CREATE POLICY tenant_isolation ON users
    USING (tenant_id = current_setting('app.current_tenant_id')::uuid);

-- ... repeated for all tenant-scoped tables

-- Superuser bypass for migrations and admin operations
CREATE POLICY superuser_bypass ON tickets
    USING (current_setting('app.is_superuser', true)::boolean = true);
```

### How Tenant Context Is Set

```python
# In FastAPI middleware (pseudocode)
async def tenant_middleware(request, call_next):
    tenant_id = get_tenant_id_from_jwt(request)
    async with db.session() as session:
        await session.execute(
            text("SET LOCAL app.current_tenant_id = :tid"),
            {"tid": str(tenant_id)}
        )
        response = await call_next(request)
    return response
```

The `SET LOCAL` ensures the setting is scoped to the current transaction, preventing leakage between concurrent requests.

---

## 6. Migration Strategy

### Tool: Alembic

- All schema changes are managed via Alembic migrations.
- Migrations run as part of the CI/CD deployment pipeline.
- Each migration is tested in CI against a fresh database.

### Migration Rules

1. **Never drop columns in production** — add new columns, deprecate old ones, remove after data migration.
2. **Always add columns as nullable first** — then backfill, then add NOT NULL constraint in a separate migration.
3. **Index creation uses CONCURRENTLY** — `CREATE INDEX CONCURRENTLY` to avoid table locks.
4. **ENUM changes use ALTER TYPE** — PostgreSQL supports `ALTER TYPE ... ADD VALUE`.
5. **Data migrations are separate from schema migrations** — schema changes and data backfills never share a migration file.
6. **Down migrations are always provided** — every upgrade has a corresponding downgrade.

### Migration File Naming

```
migrations/versions/
├── 001_initial_schema.py
├── 002_add_tenants_and_users.py
├── 003_add_tickets.py
├── 004_add_sla.py
├── 005_add_ai_tables.py
├── 006_add_kb_tables.py
├── 007_add_billing.py
├── 008_add_notifications.py
├── 009_add_audit_logs.py
├── 010_add_rls_policies.py
├── 011_add_indexes.py
└── ...
```

---

## 7. Materialized Views

Used for dashboard performance. These views pre-aggregate data that would otherwise require expensive queries.

### `mv_ticket_stats`

```sql
CREATE MATERIALIZED VIEW mv_ticket_stats AS
SELECT
    tenant_id,
    COUNT(*) FILTER (WHERE status NOT IN ('closed')) AS open_tickets,
    COUNT(*) FILTER (WHERE status = 'new') AS new_tickets,
    COUNT(*) FILTER (WHERE status = 'assigned') AS assigned_tickets,
    COUNT(*) FILTER (WHERE status = 'in_progress') AS in_progress_tickets,
    COUNT(*) FILTER (WHERE status = 'resolved') AS resolved_tickets,
    COUNT(*) FILTER (WHERE status = 'closed') AS closed_tickets,
    COUNT(*) FILTER (WHERE status = 'escalated') AS escalated_tickets,
    COUNT(*) FILTER (WHERE priority = 'critical' AND status NOT IN ('closed', 'resolved')) AS critical_open,
    COUNT(*) FILTER (WHERE ai_handled = true AND status IN ('resolved', 'closed')) AS ai_resolved,
    COUNT(*) FILTER (WHERE ai_handled = true) AS ai_attempted,
    AVG(EXTRACT(EPOCH FROM (first_response_at - created_at))/60) 
        FILTER (WHERE first_response_at IS NOT NULL) AS avg_first_response_minutes,
    AVG(EXTRACT(EPOCH FROM (resolved_at - created_at))/60) 
        FILTER (WHERE resolved_at IS NOT NULL) AS avg_resolution_minutes,
    COUNT(*) AS total_tickets
FROM tickets
WHERE deleted_at IS NULL
GROUP BY tenant_id;

CREATE UNIQUE INDEX idx_mv_ticket_stats_tenant ON mv_ticket_stats(tenant_id);
```

### `mv_sla_compliance`

```sql
CREATE MATERIALIZED VIEW mv_sla_compliance AS
SELECT
    t.tenant_id,
    COUNT(*) AS total_tracked,
    COUNT(*) FILTER (WHERE st.response_breached = false AND st.first_responded_at IS NOT NULL) AS response_met,
    COUNT(*) FILTER (WHERE st.response_breached = true) AS response_breached,
    COUNT(*) FILTER (WHERE st.resolution_breached = false AND st.resolved_at IS NOT NULL) AS resolution_met,
    COUNT(*) FILTER (WHERE st.resolution_breached = true) AS resolution_breached,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE st.response_breached = false AND st.first_responded_at IS NOT NULL) 
        / NULLIF(COUNT(*) FILTER (WHERE st.first_responded_at IS NOT NULL OR st.response_breached = true), 0),
        1
    ) AS response_compliance_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE st.resolution_breached = false AND st.resolved_at IS NOT NULL) 
        / NULLIF(COUNT(*) FILTER (WHERE st.resolved_at IS NOT NULL OR st.resolution_breached = true), 0),
        1
    ) AS resolution_compliance_pct
FROM tickets t
JOIN sla_tracking st ON st.ticket_id = t.id
WHERE t.deleted_at IS NULL
GROUP BY t.tenant_id;

CREATE UNIQUE INDEX idx_mv_sla_compliance_tenant ON mv_sla_compliance(tenant_id);
```

### Refresh Schedule

```sql
-- Celery beat task refreshes every 60 seconds
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_ticket_stats;
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_sla_compliance;
```

`CONCURRENTLY` allows reads during refresh — no downtime for dashboard users.

---

## 8. Data Retention and Archival

| Data | Retention | Strategy |
|---|---|---|
| Active tickets | Indefinite | Kept in primary tables |
| Closed tickets | 2 years in primary, then archive | Move to `tickets_archive` partitioned table |
| Audit logs | 3 years | Partitioned by month, old partitions moved to S3 |
| AI conversations | 1 year in primary | Archive to S3 as JSON after 1 year |
| Notifications | 90 days | Hard delete after 90 days via cleanup job |
| Refresh tokens | 30 days | Expired tokens cleaned up daily |
| KB embeddings | Kept while article exists | Deleted when article is hard-deleted |
| Usage records | Indefinite | Small table, kept for billing history |

### Partitioning Strategy for Audit Logs

```sql
CREATE TABLE audit_logs (
    ...
) PARTITION BY RANGE (created_at);

CREATE TABLE audit_logs_2026_01 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
CREATE TABLE audit_logs_2026_02 PARTITION OF audit_logs
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');
-- ... auto-created by monthly Celery task
```

---

## Appendix: Complete Table List

| # | Table | Module | Tenant-Scoped | RLS |
|---|---|---|---|---|
| 1 | `tenants` | Tenants | No (is the tenant) | Yes |
| 2 | `tenant_settings` | Tenants | Yes | Yes |
| 3 | `users` | Auth | Yes | Yes |
| 4 | `refresh_tokens` | Auth | Yes | Yes |
| 5 | `password_reset_tokens` | Auth | Yes | Yes |
| 6 | `tickets` | Tickets | Yes | Yes |
| 7 | `ticket_comments` | Tickets | Yes | Yes |
| 8 | `ticket_attachments` | Tickets | Yes | Yes |
| 9 | `ticket_history` | Tickets | Yes | Yes |
| 10 | `sla_policies` | SLA | Yes | Yes |
| 11 | `sla_tracking` | SLA | Yes | Yes |
| 12 | `ai_conversations` | AI | Yes | Yes |
| 13 | `ai_messages` | AI | Yes | Yes |
| 14 | `ai_escalations` | AI | Yes | Yes |
| 15 | `kb_categories` | KB | Yes | Yes |
| 16 | `kb_articles` | KB | Yes | Yes |
| 17 | `kb_article_versions` | KB | Yes | Yes |
| 18 | `kb_embeddings` | KB | Yes | Yes |
| 19 | `subscriptions` | Billing | Yes | Yes |
| 20 | `invoices` | Billing | Yes | Yes |
| 21 | `usage_records` | Billing | Yes | Yes |
| 22 | `notifications` | Notifications | Yes | Yes |
| 23 | `notification_preferences` | Notifications | Yes | Yes |
| 24 | `audit_logs` | Audit | Yes | Yes |

**Total: 24 tables + 2 materialized views**
