# AI-Powered IT ServiceDesk SaaS — Development Roadmap

> Version 1.0 | Phased Delivery Plan | Pre-Implementation

---

## Table of Contents

1. [Roadmap Philosophy](#1-roadmap-philosophy)
2. [Phase Overview](#2-phase-overview)
3. [Phase 1 — Foundation](#3-phase-1--foundation)
4. [Phase 2 — Core Ticket System](#4-phase-2--core-ticket-system)
5. [Phase 3 — AI Intelligence Layer](#5-phase-3--ai-intelligence-layer)
6. [Phase 4 — Monetization and Polish](#6-phase-4--monetization-and-polish)
7. [Phase 5 — Production Hardening and Launch](#7-phase-5--production-hardening-and-launch)
8. [Dependency Graph](#8-dependency-graph)
9. [Risk Register](#9-risk-register)

---

## 1. Roadmap Philosophy

Each phase delivers a **working, testable increment** of the product. No phase leaves the system in a broken state. The guiding principles:

- **Vertical Slices**: Each phase delivers end-to-end features, not just backend or frontend in isolation.
- **TDD Throughout**: Tests are written before the implementation in every phase.
- **Infrastructure Early**: Docker and CI/CD are set up in Phase 1 so every subsequent phase benefits.
- **AI is Phase 3**: We build the core ITSM system first, then layer AI on top. The product must be useful without AI.
- **Monetization before Launch**: Billing is integrated in Phase 4, not bolted on at the end.

---

## 2. Phase Overview

```mermaid
gantt
    title ServiceDesk SaaS Development Phases
    dateFormat X
    axisFormat %s
    
    section Phase 1
    Project scaffolding           :p1a, 0, 1
    Docker and CI/CD              :p1b, 1, 2
    Auth and multi-tenancy        :p1c, 2, 4
    Database and migrations       :p1d, 2, 4
    
    section Phase 2
    Ticket CRUD                   :p2a, 4, 6
    SLA engine                    :p2b, 6, 7
    Email notifications           :p2c, 7, 8
    Dashboard basics              :p2d, 7, 8
    Frontend - tickets and dash   :p2e, 5, 8
    
    section Phase 3
    Knowledge base                :p3a, 8, 10
    FAISS vector search           :p3b, 9, 11
    AI agent with Claude          :p3c, 10, 12
    Duplicate detection           :p3d, 11, 12
    Escalation queue              :p3e, 11, 13
    Frontend - AI chat and KB     :p3f, 10, 13
    
    section Phase 4
    Stripe billing                :p4a, 13, 15
    Feature gating                :p4b, 14, 15
    Admin portal                  :p4c, 14, 16
    Frontend polish               :p4d, 15, 17
    
    section Phase 5
    Terraform IaC                 :p5a, 17, 19
    K8s manifests                 :p5b, 17, 19
    Performance testing           :p5c, 19, 20
    Security audit                :p5d, 19, 20
    Documentation                 :p5e, 20, 21
    Launch prep                   :p5f, 20, 21
```

---

## 3. Phase 1 — Foundation

### Goal
Establish the project skeleton, infrastructure tooling, authentication, multi-tenancy, and the development workflow. At the end of Phase 1, a developer can register, log in, and see a blank dashboard — fully tested and containerized.

### Deliverables

#### 1.1 Project Scaffolding
- [ ] Initialize backend with FastAPI project structure as per ARCHITECTURE.md Appendix B
- [ ] Initialize frontend with React + TypeScript + TailwindCSS via Vite
- [ ] Configure `pyproject.toml` with all dependencies
- [ ] Configure `package.json` with all frontend dependencies
- [ ] Set up Alembic for database migrations
- [ ] Create shared base models with `tenant_id`, `created_at`, `updated_at` columns
- [ ] Set up Pydantic settings for environment configuration

#### 1.2 Docker and CI/CD
- [ ] Create `Dockerfile` for backend with multi-stage build
- [ ] Create `Dockerfile` for frontend with multi-stage build
- [ ] Create `docker-compose.yml` with: FastAPI, PostgreSQL, Redis, Celery worker, Celery beat
- [ ] Create GitHub Actions CI workflow: lint, type-check, test, build
- [ ] Configure pre-commit hooks: ruff, mypy, black, isort

#### 1.3 Authentication System
- [ ] Write tests for registration endpoint
- [ ] Implement user registration with email/password
- [ ] Write tests for login endpoint
- [ ] Implement JWT login with access/refresh token pair
- [ ] Write tests for token refresh
- [ ] Implement token refresh with rotation
- [ ] Write tests for logout
- [ ] Implement logout with refresh token revocation in Redis
- [ ] Write tests for RBAC middleware
- [ ] Implement role-based permission checks
- [ ] Implement password hashing with bcrypt
- [ ] Implement forgot-password flow with email token

#### 1.4 Multi-Tenancy Foundation
- [ ] Write tests for tenant creation
- [ ] Implement tenant model and provisioning endpoint
- [ ] Write tests for tenant isolation
- [ ] Implement PostgreSQL Row-Level Security policies
- [ ] Implement tenant context middleware that sets `app.current_tenant_id`
- [ ] Write tests verifying cross-tenant data is inaccessible
- [ ] Implement tenant settings model

#### 1.5 Frontend Foundation
- [ ] Set up React Router with route structure
- [ ] Create design system: color palette, typography, spacing scale
- [ ] Build authentication pages: login, register, forgot password
- [ ] Build app shell: sidebar navigation, top bar, content area
- [ ] Set up Axios with JWT interceptor for automatic token refresh
- [ ] Create auth context/store with Zustand
- [ ] Build empty dashboard page shell

### Exit Criteria
- A user can register a new tenant account via the UI
- User can log in and see a dashboard shell
- JWT auth works with access + refresh tokens
- All endpoints have passing tests
- Docker compose brings up the full stack with one command
- CI pipeline passes on every commit

---

## 4. Phase 2 — Core Ticket System

### Goal
Build the complete ticket management system with SLA tracking, email notifications, and a real-time dashboard. At the end of Phase 2, the product is a functional (non-AI) IT service desk.

### Deliverables

#### 2.1 Ticket CRUD
- [ ] Write tests for ticket creation
- [ ] Implement ticket model with all fields: title, description, priority, status, category, assigned_to
- [ ] Write tests for ticket listing with pagination and filtering
- [ ] Implement cursor-based pagination for ticket list
- [ ] Implement filtering by status, priority, category, assigned_to, date range
- [ ] Write tests for ticket update
- [ ] Implement ticket updates with status transition validation
- [ ] Write tests for ticket comments
- [ ] Implement ticket comments with @mention support
- [ ] Write tests for ticket history/audit trail
- [ ] Implement automatic history tracking for all ticket changes
- [ ] Write tests for ticket assignment
- [ ] Implement ticket assignment with round-robin and manual modes
- [ ] Implement file attachment upload via S3 presigned URLs

#### 2.2 SLA Engine
- [ ] Write tests for SLA policy CRUD
- [ ] Implement SLA policy model: response_time, resolution_time per priority
- [ ] Write tests for SLA tracking
- [ ] Implement SLA tracker that calculates time remaining per ticket
- [ ] Write tests for SLA breach detection
- [ ] Implement Celery beat task for SLA monitoring every 60 seconds
- [ ] Implement SLA breach auto-escalation: bump priority, notify agent + admin
- [ ] Implement business hours calculation for SLA - exclude weekends + holidays

#### 2.3 Email Notifications
- [ ] Write tests for notification service
- [ ] Implement notification models and preferences
- [ ] Implement Celery tasks for async email sending via AWS SES
- [ ] Create email templates: ticket created, ticket updated, ticket assigned, SLA warning, SLA breach
- [ ] Implement in-app notification system with read/unread state
- [ ] Write tests for notification preferences

#### 2.4 Dashboard
- [ ] Write tests for dashboard data endpoints
- [ ] Implement PostgreSQL materialized views for ticket stats
- [ ] Implement dashboard API: open tickets, resolution rate, avg response time, SLA compliance %
- [ ] Implement Redis caching for dashboard queries with 60s TTL
- [ ] Implement Celery beat task to refresh materialized views

#### 2.5 Frontend — Tickets and Dashboard
- [ ] Build ticket list page with filtering, sorting, pagination
- [ ] Build ticket detail page with comments, history, status changes
- [ ] Build ticket creation form with category selection
- [ ] Build ticket assignment UI for agents
- [ ] Build dashboard page with charts: ticket volume, status breakdown, SLA compliance
- [ ] Build notification bell with dropdown for in-app notifications
- [ ] Build SLA policy management page for admins
- [ ] Implement real-time ticket updates via polling or SSE

### Exit Criteria
- Full ticket lifecycle works: create, assign, comment, resolve, close
- SLA tracking correctly measures time and triggers escalations
- Email notifications are sent for key ticket events
- Dashboard shows accurate real-time metrics
- All features have 80%+ test coverage
- UI is responsive and works on mobile

---

## 5. Phase 3 — AI Intelligence Layer

### Goal
Add the AI-powered features that differentiate this product: KB-powered AI agent, duplicate detection, intelligent escalation. At the end of Phase 3, the AI agent can resolve common tickets autonomously.

### Deliverables

#### 3.1 Knowledge Base
- [ ] Write tests for KB article CRUD
- [ ] Implement KB article model with categories, tags, tenant scoping
- [ ] Write tests for KB search
- [ ] Implement full-text search for KB articles via PostgreSQL tsvector
- [ ] Implement document upload: accept PDF, DOCX, TXT, Markdown
- [ ] Implement document parsing and text extraction pipeline
- [ ] Implement KB article versioning
- [ ] Build KB frontend: article list, article editor, category management

#### 3.2 FAISS Vector Search
- [ ] Write tests for embedding generation
- [ ] Implement embedding service using sentence-transformers/all-MiniLM-L6-v2
- [ ] Write tests for FAISS index building
- [ ] Implement per-tenant FAISS index creation and storage in S3
- [ ] Implement FAISS index loading with LRU cache on workers
- [ ] Write tests for vector similarity search
- [ ] Implement KB article vector search endpoint
- [ ] Implement Celery task for re-indexing when KB articles change
- [ ] Build search UI in KB section with semantic search results

#### 3.3 AI Agent
- [ ] Write tests for AI conversation management
- [ ] Implement AI conversation model: messages, context, confidence scores
- [ ] Write tests for intent classification
- [ ] Implement Claude Haiku integration for intent classification
- [ ] Write tests for RAG pipeline
- [ ] Implement RAG: retrieve KB context via FAISS, then generate response with Claude
- [ ] Implement SSE streaming endpoint for AI responses
- [ ] Implement AI system prompt engineering for IT support persona
- [ ] Implement confidence scoring on AI responses
- [ ] Build AI chat widget in the ticket creation flow
- [ ] Build AI conversation history view

#### 3.4 Duplicate Detection
- [ ] Write tests for duplicate detection
- [ ] Implement ticket embedding on creation
- [ ] Implement FAISS similarity search against recent tenant tickets
- [ ] Implement threshold-based duplicate flagging with similarity score of 0.92
- [ ] Build duplicate suggestion UI: show similar tickets before confirming creation

#### 3.5 Human Escalation System
- [ ] Write tests for escalation queue
- [ ] Implement escalation model: reason, AI context, priority, queue position
- [ ] Implement escalation triggers: low confidence, customer request, keyword detection
- [ ] Implement agent queue management: pick next, reassign, priority ordering
- [ ] Build escalation queue UI for agents
- [ ] Build escalation detail view with AI conversation context

### Exit Criteria
- KB articles can be created, searched via text and vector similarity
- AI agent can handle common ticket types with appropriate KB context
- AI responses stream to the user in real time
- Duplicate tickets are detected before creation
- Low-confidence AI interactions are escalated to human agents
- Agents can see AI conversation context when handling escalations
- All AI features have comprehensive tests including mocked Claude responses

---

## 6. Phase 4 — Monetization and Polish

### Goal
Integrate Stripe billing, implement feature gating per plan tier, build the admin portal, and polish the entire UI to investor-ready quality. At the end of Phase 4, the product can accept paying customers.

### Deliverables

#### 4.1 Stripe Billing Integration
- [ ] Write tests for subscription lifecycle
- [ ] Implement Stripe customer creation on tenant signup
- [ ] Implement plan selection UI with Free/Pro/Enterprise tiers
- [ ] Implement Stripe Checkout Session for upgrading
- [ ] Implement Stripe Customer Portal for managing subscriptions
- [ ] Write tests for webhook handling
- [ ] Implement Stripe webhook handler: subscription created/updated/deleted, invoice paid/failed
- [ ] Implement subscription model tracking current plan, status, billing period
- [ ] Implement grace period on failed payments: 7 days before downgrade
- [ ] Build billing settings page: current plan, usage, invoices, upgrade/downgrade

#### 4.2 Feature Gating
- [ ] Write tests for feature gate enforcement
- [ ] Implement feature gate middleware that checks plan limits
- [ ] Implement usage tracking: tickets/month, AI conversations/month, KB articles, users, storage
- [ ] Implement soft limits: warn at 80% usage, block at 100%
- [ ] Build usage dashboard showing consumption vs plan limits
- [ ] Implement upgrade prompts in UI when limits are approached

#### 4.3 Admin Portal
- [ ] Build user management page: invite, deactivate, change role
- [ ] Build tenant settings page: company name, logo, timezone, business hours
- [ ] Build SLA policy configuration page
- [ ] Build notification preference management
- [ ] Build API key management for external integrations
- [ ] Build audit log viewer

#### 4.4 Frontend Polish
- [ ] Implement complete responsive design for all pages
- [ ] Add loading states, skeleton screens, and error boundaries
- [ ] Implement toast notification system
- [ ] Add keyboard shortcuts for power users
- [ ] Implement dark mode toggle
- [ ] Add onboarding flow for new tenants: wizard with setup steps
- [ ] Add empty states with helpful CTAs for all list views
- [ ] Performance optimization: code splitting, lazy loading, memoization
- [ ] Accessibility audit: WCAG 2.1 AA compliance
- [ ] Cross-browser testing: Chrome, Firefox, Safari, Edge

### Exit Criteria
- Stripe billing is fully functional with all three tiers
- Feature gating prevents free-tier tenants from exceeding limits
- Admin portal provides full tenant management capabilities
- UI is pixel-perfect, responsive, and accessible
- Onboarding flow guides new users through setup
- All billing features have tests including webhook simulation

---

## 7. Phase 5 — Production Hardening and Launch

### Goal
Prepare the system for production deployment on AWS. All infrastructure is codified, performance is validated, security is audited, and documentation is comprehensive. At the end of Phase 5, the product is launch-ready.

### Deliverables

#### 5.1 Terraform Infrastructure
- [ ] Write Terraform modules for VPC with public/private subnets
- [ ] Write Terraform module for EKS cluster
- [ ] Write Terraform module for RDS PostgreSQL (Multi-AZ)
- [ ] Write Terraform module for ElastiCache Redis (cluster mode)
- [ ] Write Terraform module for S3 buckets (static + uploads)
- [ ] Write Terraform module for CloudFront distribution
- [ ] Write Terraform module for Route 53 DNS
- [ ] Write Terraform module for ACM certificates
- [ ] Write Terraform module for AWS SES
- [ ] Write Terraform module for Secrets Manager
- [ ] Write Terraform module for IAM roles and policies
- [ ] Create staging and production variable files
- [ ] Implement Terraform remote state in S3 with DynamoDB locking

#### 5.2 Kubernetes Manifests
- [ ] Create base Kustomize manifests for API deployment
- [ ] Create base manifests for Celery worker deployment
- [ ] Create base manifests for Celery beat deployment
- [ ] Create ConfigMaps and Secrets for application configuration
- [ ] Create HPA manifests for auto-scaling
- [ ] Create PodDisruptionBudgets for high availability
- [ ] Create NetworkPolicies for pod-to-pod security
- [ ] Create Ingress resource with ALB controller
- [ ] Create staging and production overlays
- [ ] Configure liveness and readiness probes for all pods

#### 5.3 CI/CD Production Pipeline
- [ ] Implement staging deployment GitHub Actions workflow
- [ ] Implement production deployment with manual approval gate
- [ ] Implement database migration as part of deployment pipeline
- [ ] Implement blue-green or rolling deployment strategy
- [ ] Implement rollback mechanism
- [ ] Set up Slack notifications for deployment events

#### 5.4 Performance Testing
- [ ] Write Locust performance test scripts
- [ ] Test: API endpoints under 200ms P99 for non-AI endpoints
- [ ] Test: System handles 1000 concurrent users per tenant
- [ ] Test: Database query plans are optimized with EXPLAIN ANALYZE
- [ ] Test: Redis cache hit rate above 90% for cached endpoints
- [ ] Test: FAISS search under 100ms for 50K-article indexes
- [ ] Identify and fix performance bottlenecks

#### 5.5 Security Audit
- [ ] Run OWASP ZAP scan against all endpoints
- [ ] Run Bandit for Python security issues
- [ ] Run npm audit for frontend dependencies
- [ ] Verify tenant isolation with penetration-style tests
- [ ] Verify JWT implementation against known vulnerabilities
- [ ] Review all environment variables and secrets management
- [ ] Verify S3 bucket policies prevent public access
- [ ] Verify database encryption at rest

#### 5.6 Documentation
- [ ] Write comprehensive README.md with setup instructions
- [ ] Verify OpenAPI/Swagger documentation is complete and accurate
- [ ] Write deployment runbook
- [ ] Write incident response playbook
- [ ] Write API documentation for external integrations
- [ ] Create architecture decision records for key decisions

#### 5.7 Launch Preparation
- [ ] Set up monitoring: CloudWatch metrics, alarms, dashboards
- [ ] Set up centralized logging: CloudWatch Logs or ELK
- [ ] Set up error tracking: Sentry integration
- [ ] Set up uptime monitoring: health check endpoints
- [ ] Create database backup and restore procedures
- [ ] Create disaster recovery plan
- [ ] Execute dry-run deployment to staging
- [ ] Final smoke test on staging environment

### Exit Criteria
- Terraform applies cleanly and creates all AWS resources
- K8s manifests deploy all services with proper scaling
- CI/CD pipeline deploys to staging and production with zero downtime
- All performance targets are met under load
- Security audit reveals zero critical or high issues
- Documentation is complete for developers and operators
- Staging environment is running and passes all smoke tests

---

## 8. Dependency Graph

```mermaid
graph TD
    P1A[1.1 Project Scaffolding] --> P1B[1.2 Docker and CI/CD]
    P1A --> P1C[1.3 Authentication]
    P1A --> P1D[1.4 Multi-Tenancy]
    P1C --> P1E[1.5 Frontend Foundation]
    P1D --> P1E

    P1C --> P2A[2.1 Ticket CRUD]
    P1D --> P2A
    P2A --> P2B[2.2 SLA Engine]
    P2A --> P2C[2.3 Email Notifications]
    P2A --> P2D[2.4 Dashboard]
    P2A --> P2E[2.5 Frontend Tickets]
    P2B --> P2E
    P2C --> P2E
    P2D --> P2E

    P2A --> P3A[3.1 Knowledge Base]
    P3A --> P3B[3.2 FAISS Vector Search]
    P3B --> P3C[3.3 AI Agent]
    P3B --> P3D[3.4 Duplicate Detection]
    P3C --> P3E[3.5 Escalation System]

    P1D --> P4A[4.1 Stripe Billing]
    P4A --> P4B[4.2 Feature Gating]
    P2E --> P4C[4.3 Admin Portal]
    P3E --> P4D[4.4 Frontend Polish]
    P4B --> P4D
    P4C --> P4D

    P4D --> P5A[5.1 Terraform]
    P4D --> P5B[5.2 K8s Manifests]
    P1B --> P5C[5.3 CI/CD Production]
    P5A --> P5C
    P5B --> P5C
    P5C --> P5D[5.4 Performance Testing]
    P5C --> P5E[5.5 Security Audit]
    P5D --> P5F[5.6 Documentation]
    P5E --> P5F
    P5F --> P5G[5.7 Launch Prep]
```

---

## 9. Risk Register

| Risk | Impact | Probability | Mitigation |
|---|---|---|---|
| **Claude Haiku API latency spikes** | High — degrades AI UX | Medium | SSE streaming hides latency; fallback to KB-only response; circuit breaker pattern |
| **FAISS memory pressure at scale** | High — worker OOM | Medium | LRU eviction for inactive tenant indexes; memory limits on pods; scale FAISS workers independently |
| **Multi-tenant data leak** | Critical — legal/trust | Low | RLS at DB level; middleware enforcement; integration tests per phase; penetration testing in Phase 5 |
| **Stripe webhook failures** | Medium — billing inconsistency | Medium | Idempotent webhook handling; webhook retry; daily billing reconciliation job |
| **SLA calculation bugs** | High — customer trust | Medium | Extensive TDD for SLA module; business hour edge cases tested; manual override capability |
| **Frontend performance on large ticket lists** | Medium — UX degradation | Medium | Virtual scrolling; cursor-based pagination; API response size limits |
| **Database bottlenecks at 10K tenants** | High — system-wide | Low | Connection pooling via PgBouncer; read replicas for dashboard; query optimization in Phase 5 |
| **Scope creep per phase** | Medium — delays | High | Strict phase exit criteria; features not meeting exit criteria roll to next phase |
| **Embedding model accuracy** | Medium — poor AI results | Medium | Evaluate multiple models in Phase 3; A/B test; allow per-tenant model selection on Enterprise |

---

## Appendix: Feature-to-Phase Mapping

| Feature | Phase | Dependencies |
|---|---|---|
| User registration and login | Phase 1 | None |
| JWT auth with refresh tokens | Phase 1 | None |
| Multi-tenant data isolation | Phase 1 | None |
| Docker development environment | Phase 1 | None |
| CI pipeline | Phase 1 | None |
| Ticket CRUD | Phase 2 | Auth, Multi-tenancy |
| Ticket comments and history | Phase 2 | Tickets |
| SLA tracking and escalation | Phase 2 | Tickets |
| Email notifications | Phase 2 | Tickets, Celery |
| Dashboard metrics | Phase 2 | Tickets, SLA |
| Knowledge base articles | Phase 3 | Auth, Multi-tenancy |
| FAISS vector search | Phase 3 | KB articles |
| AI agent with Claude | Phase 3 | FAISS, KB |
| Duplicate detection | Phase 3 | FAISS, Tickets |
| Human escalation queue | Phase 3 | AI agent, Tickets |
| Stripe billing | Phase 4 | Multi-tenancy |
| Feature gating | Phase 4 | Billing |
| Admin portal | Phase 4 | All modules |
| UI polish and accessibility | Phase 4 | All frontend |
| Terraform IaC | Phase 5 | Architecture finalized |
| K8s manifests | Phase 5 | Docker, Architecture |
| Performance testing | Phase 5 | Full system |
| Security audit | Phase 5 | Full system |
| Production deployment | Phase 5 | All above |
