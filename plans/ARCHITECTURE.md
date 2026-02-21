# AI-Powered IT ServiceDesk SaaS — System Architecture

> Version 1.0 | Lead Architect Document | Pre-Implementation

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Architecture Principles](#2-architecture-principles)
3. [High-Level Architecture](#3-high-level-architecture)
4. [Service Decomposition](#4-service-decomposition)
5. [Multi-Tenancy Strategy](#5-multi-tenancy-strategy)
6. [AI Pipeline Architecture](#6-ai-pipeline-architecture)
7. [Authentication & Authorization](#7-authentication--authorization)
8. [API Design](#8-api-design)
9. [Data Flow Diagrams](#9-data-flow-diagrams)
10. [Infrastructure Architecture](#10-infrastructure-architecture)
11. [Performance & Scalability](#11-performance--scalability)
12. [Security Architecture](#12-security-architecture)
13. [Technology Justifications](#13-technology-justifications)

---

## 1. System Overview

The IT ServiceDesk SaaS is a multi-tenant, AI-powered ticket management system designed to serve 10,000+ companies. The system combines traditional ITSM capabilities with an AI agent powered by Claude Haiku for automated ticket resolution, knowledge base search via FAISS, and intelligent escalation workflows.

### Core Value Proposition

- **AI-First Resolution**: Tickets are first handled by an AI agent that searches the knowledge base and attempts resolution before involving humans.
- **SLA-Driven**: Every ticket has SLA tracking with automatic escalation on breach.
- **Multi-Tenant Isolation**: Complete data isolation per tenant with shared infrastructure for cost efficiency.
- **Subscription-Based**: Three-tier Stripe billing with feature gating per plan.

---

## 2. Architecture Principles

| Principle | Rationale |
|---|---|
| **Modular Monolith First** | Start as a well-structured monolith with clear module boundaries; extract to microservices only when scale demands it. Reduces operational complexity in early stages. |
| **Multi-Tenant Shared DB with Row-Level Isolation** | Single PostgreSQL database with `tenant_id` on every table. Cost-efficient for 10K tenants vs. database-per-tenant. |
| **TDD from Day One** | Every feature starts with tests. Ensures reliability for a production SaaS product. |
| **API-First Design** | Backend exposes a complete REST API; frontend is a separate SPA. Enables future mobile apps and third-party integrations. |
| **Event-Driven for Async Work** | Celery + Redis for background jobs such as email, AI processing, FAISS indexing, and SLA monitoring. |
| **Infrastructure as Code** | All infrastructure defined in Terraform. Kubernetes manifests for orchestration. No manual setup. |
| **Secure by Default** | JWT auth, RBAC, tenant isolation, input validation, rate limiting, encrypted at rest and in transit. |

### Why Modular Monolith over Microservices

At the scale of a startup serving initial customers, microservices add unnecessary operational overhead: service discovery, distributed tracing, network latency, deployment orchestration. A modular monolith with clear domain boundaries gives us:

- Single deployment unit — simpler CI/CD
- In-process communication — lower latency, no network hops
- Shared database transactions — easier consistency
- Clear extraction paths — modules can become services later

The module boundaries are designed so that extraction to microservices requires changing only the communication layer from function calls to HTTP/gRPC.

---

## 3. High-Level Architecture

```mermaid
graph TB
    subgraph Client Layer
        WEB[React SPA + TailwindCSS]
        EMAIL[Email Client]
    end

    subgraph Edge Layer
        CDN[AWS CloudFront CDN]
        ALB[AWS Application Load Balancer]
    end

    subgraph Application Layer
        API[FastAPI Application Server]
        CELERY[Celery Worker Pool]
    end

    subgraph Data Layer
        PG[(PostgreSQL - RDS)]
        REDIS[(Redis - ElastiCache)]
        S3[AWS S3 - File Storage]
        FAISS[FAISS Vector Index]
    end

    subgraph External Services
        CLAUDE[Claude Haiku API]
        STRIPE[Stripe Billing API]
        SES[AWS SES - Email]
    end

    WEB -->|HTTPS| CDN
    CDN -->|Static Assets| S3
    CDN -->|API Calls| ALB
    EMAIL -->|SMTP/Webhook| ALB
    ALB --> API
    API --> PG
    API --> REDIS
    API --> FAISS
    API --> CELERY
    CELERY --> PG
    CELERY --> REDIS
    CELERY --> CLAUDE
    CELERY --> SES
    CELERY --> FAISS
    CELERY --> STRIPE
    API --> STRIPE
```

### Layer Responsibilities

| Layer | Components | Purpose |
|---|---|---|
| **Client** | React SPA, Email | User interaction surface |
| **Edge** | CloudFront, ALB | Static asset delivery, SSL termination, load balancing, WAF |
| **Application** | FastAPI, Celery | Business logic, API handling, async task processing |
| **Data** | PostgreSQL, Redis, S3, FAISS | Persistent storage, caching, file storage, vector search |
| **External** | Claude, Stripe, SES | AI inference, billing, email delivery |

---

## 4. Service Decomposition

The monolith is organized into domain modules, each with clear boundaries and responsibilities.

```mermaid
graph LR
    subgraph FastAPI Application
        AUTH[auth module]
        TICKETS[tickets module]
        AI[ai module]
        KB[knowledge_base module]
        TENANTS[tenants module]
        BILLING[billing module]
        NOTIFICATIONS[notifications module]
        DASHBOARD[dashboard module]
        SLA[sla module]
    end
```

### Module Breakdown

#### 4.1 Auth Module
- **Responsibility**: User registration, login, JWT token management, RBAC
- **Owns**: `users`, `roles`, `sessions` tables
- **Exposes**: `/api/v1/auth/*` endpoints
- **Dependencies**: Tenants module for tenant context

#### 4.2 Tenants Module
- **Responsibility**: Tenant provisioning, settings, plan enforcement
- **Owns**: `tenants`, `tenant_settings` tables
- **Exposes**: `/api/v1/tenants/*` endpoints
- **Dependencies**: Billing module for plan limits

#### 4.3 Tickets Module
- **Responsibility**: Full ticket lifecycle — create, assign, update, close, comment
- **Owns**: `tickets`, `ticket_comments`, `ticket_attachments`, `ticket_history` tables
- **Exposes**: `/api/v1/tickets/*` endpoints
- **Dependencies**: AI module for auto-classification, SLA module for tracking, Notifications module for alerts

#### 4.4 AI Module
- **Responsibility**: AI agent orchestration, intent classification, response generation, escalation logic
- **Owns**: `ai_conversations`, `ai_escalations` tables
- **Exposes**: `/api/v1/ai/*` endpoints including SSE streaming
- **Dependencies**: KB module for vector search, Claude Haiku API

#### 4.5 Knowledge Base Module
- **Responsibility**: Article management, document upload, FAISS indexing, vector search, duplicate detection
- **Owns**: `kb_articles`, `kb_categories`, `kb_embeddings` tables, FAISS index files
- **Exposes**: `/api/v1/kb/*` endpoints
- **Dependencies**: S3 for file storage

#### 4.6 SLA Module
- **Responsibility**: SLA policy definition, tracking, breach detection, escalation triggers
- **Owns**: `sla_policies`, `sla_tracking` tables
- **Exposes**: `/api/v1/sla/*` endpoints
- **Dependencies**: Tickets module, Notifications module

#### 4.7 Billing Module
- **Responsibility**: Stripe integration, subscription management, usage metering, feature gating
- **Owns**: `subscriptions`, `invoices`, `usage_records` tables
- **Exposes**: `/api/v1/billing/*` endpoints, Stripe webhook handler
- **Dependencies**: Stripe API, Tenants module

#### 4.8 Notifications Module
- **Responsibility**: Email sending, in-app notifications, notification preferences
- **Owns**: `notifications`, `notification_preferences` tables
- **Exposes**: `/api/v1/notifications/*` endpoints
- **Dependencies**: AWS SES, Celery for async delivery

#### 4.9 Dashboard Module
- **Responsibility**: Real-time metrics aggregation, ticket analytics, AI resolution stats
- **Owns**: Materialized views and cache keys — no owned tables
- **Exposes**: `/api/v1/dashboard/*` endpoints
- **Dependencies**: Tickets, AI, SLA modules, Redis for caching

---

## 5. Multi-Tenancy Strategy

### Approach: Shared Database, Shared Schema, Row-Level Isolation

```
┌─────────────────────────────────────┐
│         PostgreSQL Database          │
│                                     │
│  Every table has: tenant_id UUID FK │
│                                     │
│  ┌──────┐ ┌──────┐ ┌──────┐       │
│  │Tenant│ │Tenant│ │Tenant│  ...   │
│  │  A   │ │  B   │ │  C   │       │
│  │ rows │ │ rows │ │ rows │       │
│  └──────┘ └──────┘ └──────┘       │
│                                     │
│  Row-Level Security Policies        │
│  enforce tenant isolation at DB     │
└─────────────────────────────────────┘
```

### Justification

| Option | Pros | Cons | Decision |
|---|---|---|---|
| DB per tenant | Perfect isolation | Expensive at 10K tenants, connection pooling nightmare | ❌ |
| Schema per tenant | Good isolation | Migration complexity, 10K schemas | ❌ |
| Shared schema, row-level | Cost efficient, simple migrations | Must enforce tenant_id everywhere | ✅ |

### Implementation Details

1. **PostgreSQL Row-Level Security (RLS)**: Enabled on all tenant-scoped tables. The `current_setting('app.current_tenant_id')` is set at connection time.
2. **Middleware Enforcement**: FastAPI middleware extracts `tenant_id` from JWT token and sets it on every DB session.
3. **Index Strategy**: Composite indexes with `tenant_id` as the leading column on all frequently-queried tables.
4. **FAISS Isolation**: Per-tenant FAISS indexes stored in S3 and loaded into memory on demand, with LRU eviction for inactive tenants.

### Tenant Context Flow

```mermaid
sequenceDiagram
    participant Client
    participant FastAPI
    participant Middleware
    participant DB

    Client->>FastAPI: Request with JWT
    FastAPI->>Middleware: Extract tenant_id from JWT
    Middleware->>DB: SET app.current_tenant_id = tenant_id
    Middleware->>DB: RLS enforces all queries scoped to tenant
    DB-->>FastAPI: Only tenant data returned
    FastAPI-->>Client: Response
```

---

## 6. AI Pipeline Architecture

### 6.1 Ticket Creation Flow with AI

```mermaid
sequenceDiagram
    participant Customer
    participant API
    participant DupDetector
    participant FAISS
    participant AIAgent
    participant Claude
    participant Queue

    Customer->>API: Create Ticket
    API->>DupDetector: Check for duplicates
    DupDetector->>FAISS: Vector similarity search
    FAISS-->>DupDetector: Similar tickets with scores

    alt Similarity above 0.92 threshold
        DupDetector-->>API: Potential duplicate found
        API-->>Customer: Show similar tickets, ask to confirm
    else No duplicate
        API->>AIAgent: Process new ticket
        AIAgent->>FAISS: Search KB for relevant articles
        FAISS-->>AIAgent: Top-K articles with scores
        AIAgent->>Claude: Generate response with KB context
        Claude-->>AIAgent: AI response with confidence score

        alt Confidence above 0.75
            AIAgent-->>API: AI resolution proposed
            API-->>Customer: Stream AI response via SSE
        else Confidence below 0.75
            AIAgent->>Queue: Escalate to human agent
            Queue-->>API: Ticket queued for human
            API-->>Customer: Ticket escalated notification
        end
    end
```

### 6.2 AI Agent Design

The AI agent uses a **Retrieval-Augmented Generation** pattern:

1. **Intent Classification**: Claude Haiku classifies the ticket into categories such as password_reset, software_install, network_issue, hardware_failure, etc.
2. **KB Retrieval**: FAISS vector search finds the top-5 most relevant KB articles for the classified intent.
3. **Response Generation**: Claude Haiku generates a response using the KB articles as context, with a system prompt enforcing helpful IT support behavior.
4. **Confidence Scoring**: The AI agent evaluates its own confidence. Below 0.75 triggers escalation.
5. **Streaming**: Responses are streamed via Server-Sent Events for real-time UX.

### 6.3 FAISS Architecture

```
Per-Tenant FAISS Strategy:
├── Small tenants (< 1000 articles): Flat index (IVFFlat)
├── Medium tenants (1K-50K articles): IVF with nprobe=10
└── Large tenants (50K+ articles): HNSW index

Index Storage:
├── Primary: S3 (persistent)
├── Runtime: In-memory on worker nodes
└── Eviction: LRU cache, max 500 indexes in memory

Embedding Model: sentence-transformers/all-MiniLM-L6-v2
├── 384-dimensional vectors
├── Fast inference (~5ms per embedding)
└── Runs locally on CPU (no GPU needed)
```

### 6.4 Escalation Queue

When AI confidence is below threshold:

1. Ticket is placed in the **human escalation queue** with priority based on SLA.
2. Available agents are notified via in-app notification + email.
3. The AI conversation context is preserved so the human agent has full history.
4. Round-robin or least-loaded assignment algorithm distributes tickets to agents.

---

## 7. Authentication & Authorization

### 7.1 JWT Strategy

```
Access Token:
├── Lifetime: 15 minutes
├── Contains: user_id, tenant_id, role, permissions
├── Storage: In-memory only (never localStorage)
└── Delivery: HTTP-only secure cookie + response body for SPA

Refresh Token:
├── Lifetime: 7 days
├── Stored: httpOnly secure cookie + DB for revocation
├── Rotation: New refresh token on every use
└── Revocation: Stored in Redis blacklist on logout
```

### 7.2 Role-Based Access Control

```mermaid
graph TD
    ADMIN[Admin - Full tenant access]
    AGENT[Agent - Ticket management]
    CUSTOMER[Customer - Own tickets only]
    AI[AI Agent - System-level ticket ops]

    ADMIN -->|manages| AGENT
    ADMIN -->|manages| CUSTOMER
    ADMIN -->|configures| AI
    AGENT -->|resolves tickets for| CUSTOMER
    AI -->|assists| CUSTOMER
    AI -->|escalates to| AGENT
```

| Role | Permissions |
|---|---|
| **Admin** | Full CRUD on all tenant resources, user management, billing, settings, KB management, SLA configuration |
| **Agent** | View/update assigned tickets, view all tenant tickets, manage KB articles, view dashboard |
| **Customer** | Create tickets, view own tickets, interact with AI agent, search KB, update profile |
| **AI** | System role — create comments, update ticket status, search KB, create escalations |

### 7.3 Permission Model

Permissions are defined as resource-action pairs:

```
tickets:create, tickets:read, tickets:read_all, tickets:update, tickets:delete, tickets:assign
kb:create, kb:read, kb:update, kb:delete
users:create, users:read, users:update, users:delete
billing:read, billing:update
sla:create, sla:read, sla:update, sla:delete
dashboard:read
settings:read, settings:update
```

Roles map to permission sets. Custom roles can be created by Admins on Enterprise plans.

---

## 8. API Design

### 8.1 API Versioning

- URL-based versioning: `/api/v1/...`
- Breaking changes increment version: `/api/v2/...`
- Old versions supported for 12 months after deprecation notice

### 8.2 Endpoint Structure

```
/api/v1/
├── auth/
│   ├── POST   /register
│   ├── POST   /login
│   ├── POST   /refresh
│   ├── POST   /logout
│   └── POST   /forgot-password
├── tenants/
│   ├── GET    /current
│   ├── PUT    /current
│   └── GET    /current/settings
├── users/
│   ├── GET    /                    (Admin)
│   ├── POST   /                    (Admin)
│   ├── GET    /{id}
│   ├── PUT    /{id}
│   └── DELETE /{id}                (Admin)
├── tickets/
│   ├── GET    /                    (paginated, filtered)
│   ├── POST   /
│   ├── GET    /{id}
│   ├── PUT    /{id}
│   ├── DELETE /{id}                (Admin)
│   ├── POST   /{id}/comments
│   ├── GET    /{id}/comments
│   ├── POST   /{id}/assign
│   ├── GET    /{id}/history
│   └── POST   /{id}/attachments
├── ai/
│   ├── POST   /chat                (SSE streaming)
│   ├── GET    /conversations/{id}
│   └── POST   /escalate
├── kb/
│   ├── GET    /articles             (paginated)
│   ├── POST   /articles
│   ├── GET    /articles/{id}
│   ├── PUT    /articles/{id}
│   ├── DELETE /articles/{id}
│   ├── POST   /search               (vector search)
│   ├── GET    /categories
│   └── POST   /upload               (document upload)
├── sla/
│   ├── GET    /policies
│   ├── POST   /policies
│   ├── PUT    /policies/{id}
│   └── DELETE /policies/{id}
├── billing/
│   ├── GET    /subscription
│   ├── POST   /subscription
│   ├── PUT    /subscription
│   ├── GET    /invoices
│   ├── POST   /portal-session       (Stripe customer portal)
│   └── POST   /webhook              (Stripe webhook)
├── notifications/
│   ├── GET    /                     (paginated)
│   ├── PUT    /{id}/read
│   ├── PUT    /read-all
│   └── GET    /preferences
├── dashboard/
│   ├── GET    /overview
│   ├── GET    /ticket-stats
│   ├── GET    /ai-stats
│   └── GET    /sla-stats
```

### 8.3 API Standards

- **Pagination**: Cursor-based for large collections, offset-based for small ones
- **Filtering**: Query parameters: `?status=open&priority=high&assigned_to=uuid`
- **Sorting**: `?sort_by=created_at&sort_order=desc`
- **Response Format**: JSON:API-inspired envelope: `{ "data": ..., "meta": { "total": N, "page": P } }`
- **Errors**: RFC 7807 Problem Details: `{ "type": "...", "title": "...", "status": 422, "detail": "..." }`
- **Rate Limiting**: Per-tenant, per-tier limits. Headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`
- **Idempotency**: POST endpoints accept `Idempotency-Key` header

---

## 9. Data Flow Diagrams

### 9.1 Ticket Lifecycle

```mermaid
stateDiagram-v2
    [*] --> New: Customer creates ticket
    New --> AI_Processing: AI agent picks up
    AI_Processing --> AI_Resolved: Confidence >= 0.75
    AI_Processing --> Escalated: Confidence < 0.75
    AI_Resolved --> Closed: Customer confirms resolution
    AI_Resolved --> Reopened: Customer disagrees
    Escalated --> Assigned: Agent picks ticket
    Assigned --> In_Progress: Agent starts work
    In_Progress --> Waiting_Customer: Agent needs info
    Waiting_Customer --> In_Progress: Customer responds
    In_Progress --> Resolved: Agent resolves
    Resolved --> Closed: Auto-close after 48h or customer confirms
    Resolved --> Reopened: Customer disagrees
    Reopened --> Assigned: Back in queue
    Closed --> [*]
```

### 9.2 SLA Monitoring Flow

```mermaid
sequenceDiagram
    participant Scheduler
    participant SLAWorker
    participant DB
    participant Notifications

    loop Every 60 seconds
        Scheduler->>SLAWorker: Check SLA compliance
        SLAWorker->>DB: Query tickets approaching SLA breach
        DB-->>SLAWorker: At-risk tickets

        alt SLA Warning - 80% time elapsed
            SLAWorker->>Notifications: Send warning to assigned agent
        end

        alt SLA Breached
            SLAWorker->>DB: Mark ticket as SLA breached
            SLAWorker->>Notifications: Alert agent + admin
            SLAWorker->>DB: Auto-escalate priority
        end
    end
```

### 9.3 Billing Event Flow

```mermaid
sequenceDiagram
    participant Stripe
    participant WebhookHandler
    participant BillingModule
    participant TenantModule
    participant DB

    Stripe->>WebhookHandler: Webhook event
    WebhookHandler->>WebhookHandler: Verify signature
    WebhookHandler->>BillingModule: Process event

    alt subscription.updated
        BillingModule->>DB: Update subscription record
        BillingModule->>TenantModule: Update plan limits
    end

    alt invoice.payment_failed
        BillingModule->>DB: Record failed payment
        BillingModule->>TenantModule: Set grace period
    end

    alt customer.subscription.deleted
        BillingModule->>TenantModule: Downgrade to free tier
    end
```

---

## 10. Infrastructure Architecture

### 10.1 AWS Architecture

```mermaid
graph TB
    subgraph AWS Region - us-east-1
        subgraph VPC
            subgraph Public Subnets
                ALB[Application Load Balancer]
                NAT[NAT Gateway]
            end

            subgraph Private Subnets
                subgraph EKS Cluster
                    API_PODS[API Pods x3]
                    WORKER_PODS[Celery Worker Pods x3]
                    BEAT_POD[Celery Beat Pod x1]
                end

                RDS[(RDS PostgreSQL - Multi-AZ)]
                ELASTICACHE[(ElastiCache Redis - Cluster)]
            end
        end

        CF[CloudFront Distribution]
        S3_STATIC[S3 - Static Frontend]
        S3_FILES[S3 - File Uploads]
        SES[SES - Email]
        SECRETS[Secrets Manager]
        ACM[ACM - SSL Certs]
        R53[Route 53 - DNS]
    end

    USERS[Users] --> CF
    CF --> S3_STATIC
    CF --> ALB
    ALB --> API_PODS
    API_PODS --> RDS
    API_PODS --> ELASTICACHE
    API_PODS --> S3_FILES
    WORKER_PODS --> RDS
    WORKER_PODS --> ELASTICACHE
    WORKER_PODS --> SES
    WORKER_PODS --> S3_FILES
```

### 10.2 EKS Pod Architecture

| Pod Type | Replicas | Resources | HPA Trigger |
|---|---|---|---|
| API Server | 3-10 | 512Mi RAM, 250m CPU | CPU > 70% or RPS > 200/pod |
| Celery Worker | 3-8 | 1Gi RAM, 500m CPU | Queue depth > 100 |
| Celery Beat | 1 | 256Mi RAM, 100m CPU | N/A - singleton |
| FAISS Loader | 2-4 | 2Gi RAM, 500m CPU | Memory > 80% |

### 10.3 Database Sizing

| Component | Instance | Storage | Justification |
|---|---|---|---|
| PostgreSQL | db.r6g.xlarge | 500GB GP3 | 4 vCPU, 32GB RAM — handles 10K tenants with connection pooling |
| Redis | cache.r6g.large | N/A | 13GB RAM — session cache, rate limits, Celery broker |

---

## 11. Performance & Scalability

### 11.1 Performance Targets

| Endpoint Category | Target P99 Latency | Strategy |
|---|---|---|
| Auth endpoints | < 100ms | Redis session cache |
| Ticket CRUD | < 150ms | DB indexes, connection pooling |
| Dashboard queries | < 200ms | Materialized views, Redis cache with 60s TTL |
| KB search | < 300ms | FAISS in-memory, preloaded indexes |
| AI response | < 5s TTFB | SSE streaming, Claude Haiku is fast |
| File upload | < 2s | Direct S3 presigned URL upload |

### 11.2 Caching Strategy

```
Cache Layers:
├── L1: Application-level (in-process)
│   ├── Tenant settings: LRU cache, 5-minute TTL
│   ├── Permission sets: LRU cache, 5-minute TTL
│   └── FAISS indexes: LRU cache, max 500 tenants
├── L2: Redis
│   ├── Session data: 15-minute TTL
│   ├── Rate limit counters: Sliding window
│   ├── Dashboard aggregations: 60-second TTL
│   ├── Ticket list queries: 30-second TTL
│   └── KB search results: 5-minute TTL
└── L3: PostgreSQL Materialized Views
    ├── Dashboard stats: Refreshed every 60 seconds
    └── Ticket aggregations: Refreshed every 60 seconds
```

### 11.3 Connection Pooling

- **PgBouncer** sidecar in each API pod: 20 connections per pod
- PostgreSQL max_connections: 200
- Connection pool per tenant: Shared pool, no per-tenant pool at current scale

### 11.4 Scaling Limits per Tier

| Resource | Free | Pro | Enterprise |
|---|---|---|---|
| Tickets/month | 50 | 1,000 | Unlimited |
| KB articles | 20 | 500 | Unlimited |
| AI conversations/month | 20 | 500 | Unlimited |
| Users | 3 | 25 | Unlimited |
| File storage | 100MB | 5GB | 50GB |
| API rate limit | 60/min | 300/min | 1000/min |

---

## 12. Security Architecture

### 12.1 Defense-in-Depth

```
Layer 1: Edge Security
├── AWS WAF on CloudFront + ALB
├── DDoS protection via AWS Shield Standard
├── SSL/TLS termination at ALB with ACM certificates
└── Rate limiting at edge

Layer 2: Application Security
├── JWT validation on every request
├── RBAC permission checks
├── Tenant isolation via RLS
├── Input validation with Pydantic models
├── CORS whitelist
├── CSRF protection
├── SQL injection prevention via SQLAlchemy ORM
└── XSS prevention via React default escaping

Layer 3: Data Security
├── Encryption at rest: RDS encryption, S3 SSE-S3
├── Encryption in transit: TLS 1.3 everywhere
├── Secrets management: AWS Secrets Manager
├── No PII in logs
├── Audit trail for all state changes
└── Stripe PCI compliance via Stripe.js (no card data touches our servers)

Layer 4: Infrastructure Security
├── Private subnets for all compute + data
├── Security groups restrict traffic
├── IAM roles with least privilege
├── K8s RBAC + network policies
└── Regular dependency vulnerability scanning
```

### 12.2 Tenant Data Isolation Enforcement

1. **Database Level**: PostgreSQL RLS policies enforce `tenant_id` on every query.
2. **Application Level**: Middleware injects `tenant_id` from JWT; impossible to query another tenant's data.
3. **API Level**: All resource lookups verify tenant ownership.
4. **Storage Level**: S3 paths include `tenant_id`: `s3://bucket/{tenant_id}/uploads/...`
5. **FAISS Level**: Separate index files per tenant.
6. **Audit Level**: All cross-tenant access attempts logged and alerted.

---

## 13. Technology Justifications

| Technology | Choice | Alternatives Considered | Justification |
|---|---|---|---|
| **Backend Framework** | FastAPI | Django REST, Flask | Async support, auto OpenAPI docs, Pydantic validation, high performance, modern Python |
| **Database** | PostgreSQL | MySQL, MongoDB | ACID compliance, RLS for multi-tenancy, JSONB for flexible data, mature ecosystem |
| **Cache/Broker** | Redis | RabbitMQ, Memcached | Serves dual purpose as cache + Celery broker, pub/sub for real-time, low latency |
| **Task Queue** | Celery | Dramatiq, Huey | Most mature Python task queue, Redis broker support, beat scheduler, monitoring tools |
| **AI Model** | Claude Haiku | GPT-3.5, Llama | Best cost/quality ratio for customer support, fast response times, Anthropic safety features |
| **Vector Search** | FAISS | Pinecone, Weaviate, Milvus | No external dependency, runs in-process, excellent performance, free, battle-tested by Meta |
| **Frontend** | React + Tailwind | Vue, Next.js, Angular | Largest ecosystem, TailwindCSS for rapid consistent UI, excellent component libraries |
| **Auth** | JWT + httpOnly cookies | Session-based, OAuth2 only | Stateless auth scales horizontally, httpOnly cookies prevent XSS token theft |
| **Payments** | Stripe | Paddle, Braintree | Best developer experience, subscription management built-in, global coverage |
| **Container Orchestration** | Kubernetes on EKS | ECS, bare EC2 | Industry standard, auto-scaling, self-healing, portable across clouds |
| **IaC** | Terraform | CloudFormation, Pulumi | Cloud-agnostic, large community, declarative, state management |
| **CI/CD** | GitHub Actions | GitLab CI, CircleCI | GitHub-native, free for public repos, extensive marketplace, YAML-based |

---

## Appendix A: Module Dependency Graph

```mermaid
graph TD
    AUTH[auth] --> TENANTS[tenants]
    TICKETS[tickets] --> AUTH
    TICKETS --> AI[ai]
    TICKETS --> SLA[sla]
    TICKETS --> NOTIFICATIONS[notifications]
    AI --> KB[knowledge_base]
    AI --> TICKETS
    SLA --> TICKETS
    SLA --> NOTIFICATIONS
    BILLING[billing] --> TENANTS
    DASHBOARD[dashboard] --> TICKETS
    DASHBOARD --> AI
    DASHBOARD --> SLA
    NOTIFICATIONS --> AUTH
```

## Appendix B: Project Directory Structure

```
CallCentre/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI app factory
│   │   ├── config.py                # Settings via pydantic-settings
│   │   ├── database.py              # SQLAlchemy engine + session
│   │   ├── dependencies.py          # Shared FastAPI dependencies
│   │   ├── middleware/
│   │   │   ├── tenant.py            # Tenant context middleware
│   │   │   ├── auth.py              # JWT validation middleware
│   │   │   └── rate_limit.py        # Rate limiting middleware
│   │   ├── modules/
│   │   │   ├── auth/
│   │   │   │   ├── router.py
│   │   │   │   ├── service.py
│   │   │   │   ├── models.py
│   │   │   │   ├── schemas.py
│   │   │   │   └── dependencies.py
│   │   │   ├── tenants/
│   │   │   ├── tickets/
│   │   │   ├── ai/
│   │   │   ├── knowledge_base/
│   │   │   ├── sla/
│   │   │   ├── billing/
│   │   │   ├── notifications/
│   │   │   └── dashboard/
│   │   └── shared/
│   │       ├── models.py            # Base model with tenant_id
│   │       ├── schemas.py           # Shared Pydantic schemas
│   │       ├── exceptions.py        # Custom exception classes
│   │       └── utils.py
│   ├── migrations/                   # Alembic migrations
│   ├── tests/
│   │   ├── conftest.py              # Fixtures: test DB, client, auth
│   │   ├── unit/
│   │   ├── integration/
│   │   └── e2e/
│   ├── celery_app.py
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── stores/
│   │   ├── types/
│   │   └── utils/
│   ├── public/
│   ├── package.json
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── Dockerfile
├── infrastructure/
│   ├── terraform/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── modules/
│   ├── k8s/
│   │   ├── base/
│   │   └── overlays/
│   └── docker-compose.yml
├── plans/                            # Architecture documents
├── .github/
│   └── workflows/
│       ├── ci.yml
│       ├── cd-staging.yml
│       └── cd-production.yml
├── .gitignore
├── README.md
└── LICENSE
```
