# AI-Powered IT ServiceDesk SaaS — Complete Task Breakdown

> **Purpose**: This document breaks the entire project into executable tasks and micro-tasks designed for AI-assisted development. Each task includes context, acceptance criteria, verification commands, and git commit instructions.

---

## 📋 Table of Contents

1. [How to Use This Document](#how-to-use-this-document)
2. [Legend & Conventions](#legend--conventions)
3. [Phase 0 — Repository & Environment Setup](#phase-0--repository--environment-setup)
4. [Phase 1 — Foundation](#phase-1--foundation)
5. [Phase 2 — Core Tickets & SLA](#phase-2--core-tickets--sla)
6. [Phase 3 — AI Layer](#phase-3--ai-layer)
7. [Phase 4 — Monetization & Billing](#phase-4--monetization--billing)
8. [Phase 5 — Production & Deployment](#phase-5--production--deployment)
9. [🧑 Human Interaction Points (AWS & Secrets)](#-human-interaction-points-aws--secrets)
10. [Appendix: Task Dependency Graph](#appendix-task-dependency-graph)

---

## How to Use This Document

### For the AI Model executing tasks:
1. **Read the full task** before writing any code — context, files, acceptance criteria
2. **Follow the micro-task order** — they are sequenced for dependency resolution
3. **Run ALL verification commands** after each micro-task — do NOT skip
4. **Commit after each TASK (not micro-task)** using the exact commit message format provided
5. **Stop at 🧑 HUMAN markers** — these require the project owner to act
6. **Reference architecture docs** in `plans/` for any design questions

### For the Project Owner:
- Search for `🧑 HUMAN ACTION REQUIRED` — these are YOUR steps
- You will need to act on AWS, Stripe, Anthropic API keys, and DNS
- After each human action, paste confirmation back so the AI can proceed

---

## Legend & Conventions

| Symbol | Meaning |
|--------|---------|
| `🤖 TASK` | A complete unit of work (commit boundary) |
| `  └─ μ` | Micro-task within a task |
| `✅ VERIFY` | Verification command(s) — MUST pass before moving on |
| `📝 COMMIT` | Git commit instruction |
| `🧑 HUMAN` | Requires human/owner interaction |
| `📂 FILES` | Files to create or modify |
| `🔗 DEPENDS` | Prerequisite tasks |
| `📖 REF` | Reference doc in `plans/` |

**Branch strategy**: `main` ← `develop` ← `feature/<phase>/<task-id>`

**Commit format**: `<type>(<scope>): <description>` — e.g., `feat(auth): add JWT token generation`

---

## Phase 0 — Repository & Environment Setup

### 🤖 TASK 0.1 — Initialize Git Repository & Project Structure

> **Context**: Create the monorepo with backend (Python/FastAPI), frontend (React/TypeScript), infrastructure (Terraform/K8s), and plans directories.
> **📖 REF**: `plans/ARCHITECTURE.md` — Project Directory Structure section

#### └─ μ 0.1.1 — Create repository and root files

**📂 FILES**:
```
.gitignore
README.md
LICENSE
Makefile
.editorconfig
.pre-commit-config.yaml
```

**Instructions**:
- Initialize git repo: `git init`
- Create `.gitignore` with Python, Node, Docker, IDE, OS, env patterns
- Create `README.md` with project name, description, tech stack summary, and setup instructions placeholder
- Create `Makefile` with targets: `help`, `install`, `dev`, `test`, `lint`, `format`, `docker-up`, `docker-down`, `migrate`, `seed`
- Create `.editorconfig` (4-space indent Python, 2-space TypeScript, UTF-8, LF line endings)
- Create `.pre-commit-config.yaml` with hooks: trailing-whitespace, end-of-file-fixer, check-yaml, ruff, black, mypy, eslint

**✅ VERIFY**:
```bash
test -f .gitignore && test -f README.md && test -f Makefile && echo "PASS" || echo "FAIL"
```

#### └─ μ 0.1.2 — Create backend directory structure

**📂 FILES**:
```
backend/
├── pyproject.toml
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/          (empty, with .gitkeep)
├── app/
│   ├── __init__.py
│   ├── main.py            (FastAPI app factory)
│   ├── config.py           (Pydantic Settings)
│   ├── database.py         (SQLAlchemy async engine + session)
│   ├── dependencies.py     (common FastAPI dependencies)
│   ├── middleware/
│   │   ├── __init__.py
│   │   ├── tenant.py
│   │   ├── logging.py
│   │   └── cors.py
│   └── modules/
│       ├── __init__.py
│       ├── auth/
│       ├── tenants/
│       ├── tickets/
│       ├── ai/
│       ├── kb/
│       ├── sla/
│       ├── billing/
│       ├── notifications/
│       └── dashboard/
├── tests/
│   ├── conftest.py
│   ├── factories/
│   ├── unit/
│   ├── integration/
│   └── e2e/
└── scripts/
    └── seed.py
```

**Instructions**:
- Each module dir (`auth/`, `tenants/`, etc.) gets: `__init__.py`, `router.py`, `service.py`, `models.py`, `schemas.py`, `exceptions.py`
- `pyproject.toml`: Python 3.12, dependencies (fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, alembic, pydantic-settings, python-jose, passlib, celery, redis, httpx)
- Dev dependencies: pytest, pytest-asyncio, httpx, factory-boy, respx, freezegun, ruff, black, mypy
- `app/config.py`: Pydantic BaseSettings loading from env vars (DATABASE_URL, REDIS_URL, SECRET_KEY, ANTHROPIC_API_KEY, STRIPE_SECRET_KEY, etc.)

**✅ VERIFY**:
```bash
find backend/app/modules -name "__init__.py" | wc -l  # Should be >= 10
python -c "import tomllib; tomllib.load(open('backend/pyproject.toml','rb'))" && echo "PASS"
```

#### └─ μ 0.1.3 — Create frontend directory structure

**📂 FILES**:
```
frontend/
├── package.json
├── tsconfig.json
├── vite.config.ts
├── index.html
├── .eslintrc.cjs
├── tailwind.config.ts
├── postcss.config.js
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── routes/
│   ├── components/
│   │   ├── atoms/
│   │   ├── molecules/
│   │   ├── organisms/
│   │   └── templates/
│   ├── hooks/
│   ├── stores/
│   ├── services/
│   │   └── api.ts          (Axios instance + interceptors)
│   ├── types/
│   └── styles/
│       └── globals.css
└── tests/
    ├── setup.ts
    ├── unit/
    ├── integration/
    └── e2e/
```

**Instructions**:
- `package.json`: React 18, TypeScript, Vite, TailwindCSS 3, Zustand, TanStack Query v5, React Router v6, Axios, Vitest, React Testing Library, Playwright, ESLint, Prettier
- `tsconfig.json`: strict mode, path aliases (`@/` → `src/`)
- `vite.config.ts`: proxy `/api` to `http://localhost:8000`
- `tailwind.config.ts`: custom colors from design system (primary blue #2563EB, etc.), Inter font
- `src/services/api.ts`: Axios instance with baseURL `/api/v1/`, JWT interceptor that reads from memory (not localStorage), 401 → refresh token flow

**✅ VERIFY**:
```bash
test -f frontend/package.json && test -f frontend/tsconfig.json && echo "PASS"
cat frontend/package.json | python -c "import sys,json; json.load(sys.stdin)" && echo "Valid JSON"
```

#### └─ μ 0.1.4 — Create infrastructure directory structure

**📂 FILES**:
```
infra/
├── docker/
│   ├── docker-compose.yml
│   ├── docker-compose.prod.yml
│   ├── backend/
│   │   └── Dockerfile
│   └── frontend/
│       └── Dockerfile
├── terraform/
│   ├── environments/
│   │   ├── staging/
│   │   └── production/
│   └── modules/
│       ├── vpc/
│       ├── eks/
│       ├── rds/
│       ├── elasticache/
│       ├── s3/
│       ├── cloudfront/
│       ├── ses/
│       ├── secrets/
│       └── iam/
└── k8s/
    ├── base/
    └── overlays/
        ├── staging/
        └── production/
```

**Instructions**:
- `docker-compose.yml`: 8 services (api, worker, beat, flower, frontend, postgres:16, redis:7, mailhog)
- Backend `Dockerfile`: Multi-stage (dev + prod), Python 3.12-slim, non-root user, health check
- Frontend `Dockerfile`: Multi-stage (build + nginx), Node 20-alpine for build, nginx:alpine for serve
- All Terraform modules get: `main.tf`, `variables.tf`, `outputs.tf`

**✅ VERIFY**:
```bash
docker compose -f infra/docker/docker-compose.yml config --quiet && echo "PASS" || echo "FAIL"
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "chore(init): scaffold monorepo with backend, frontend, and infra structure

- Python/FastAPI backend with 9 domain modules
- React/TypeScript frontend with Atomic Design structure
- Docker Compose with 8 services
- Terraform modules for 9 AWS services
- Pre-commit hooks, Makefile, editorconfig"
```

---

### 🤖 TASK 0.2 — Docker Development Environment

> **Context**: Get a working local dev environment with hot-reload for both backend and frontend.
> **🔗 DEPENDS**: TASK 0.1
> **📖 REF**: `plans/DEVOPS.md` — Docker Compose section

#### └─ μ 0.2.1 — Write backend Dockerfile

**📂 FILES**: `infra/docker/backend/Dockerfile`

**Instructions**:
```dockerfile
# Stage 1: Development
FROM python:3.12-slim AS dev
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev && rm -rf /var/lib/apt/lists/*
COPY backend/pyproject.toml .
RUN pip install -e ".[dev]"
COPY backend/ .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# Stage 2: Production
FROM python:3.12-slim AS prod
# ... non-root user, gunicorn, health check
```

**✅ VERIFY**:
```bash
docker build -f infra/docker/backend/Dockerfile --target dev -t servicedesk-api:dev .
echo $?  # Must be 0
```

#### └─ μ 0.2.2 — Write frontend Dockerfile

**📂 FILES**: `infra/docker/frontend/Dockerfile`

**✅ VERIFY**:
```bash
docker build -f infra/docker/frontend/Dockerfile --target dev -t servicedesk-frontend:dev .
```

#### └─ μ 0.2.3 — Complete docker-compose.yml with env files

**📂 FILES**: `infra/docker/docker-compose.yml`, `.env.example`, `infra/docker/.env.dev`

**Instructions**:
- `.env.example` with ALL env vars documented (no real secrets)
- Services: api (port 8000), frontend (port 3000), postgres (port 5432), redis (port 6379), celery worker, celery beat, flower (port 5555), mailhog (port 8025)
- Volumes: postgres_data, redis_data
- Networks: servicedesk-net
- Health checks on all services

**✅ VERIFY**:
```bash
cd infra/docker
docker compose up -d
sleep 15
docker compose ps  # All services should be "healthy" or "running"
curl -f http://localhost:8000/health && echo "API OK"
curl -f http://localhost:3000 && echo "Frontend OK"
docker compose down -v
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "chore(docker): add development Docker environment

- Multi-stage Dockerfiles for backend and frontend
- Docker Compose with 8 services (api, worker, beat, flower, frontend, postgres, redis, mailhog)
- Health checks on all services
- .env.example with documented variables"
```

---

### 🤖 TASK 0.3 — CI Pipeline (GitHub Actions)

> **Context**: Automated testing on every push/PR.
> **🔗 DEPENDS**: TASK 0.1
> **📖 REF**: `plans/DEVOPS.md` — CI/CD section

#### └─ μ 0.3.1 — Create CI workflow

**📂 FILES**: `.github/workflows/ci.yml`

**Instructions**:
- Triggers: push to `develop`/`main`, PR to `develop`/`main`
- Jobs:
  1. `lint`: ruff + black + mypy (backend), eslint + prettier (frontend)
  2. `test-backend`: pytest with PostgreSQL + Redis service containers, coverage report
  3. `test-frontend`: vitest with coverage
  4. `build`: Docker build for both images (no push, just verify they build)
- Coverage thresholds: 80% minimum, fail CI if below
- Cache: pip cache, npm cache, Docker layer cache

**✅ VERIFY**:
```bash
# Validate YAML syntax
python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))" && echo "Valid YAML"
```

#### └─ μ 0.3.2 — Create staging deploy workflow

**📂 FILES**: `.github/workflows/deploy-staging.yml`

**Instructions**:
- Trigger: push to `develop` (after CI passes)
- Steps: build → push to ECR → deploy to EKS staging
- Uses OIDC for AWS auth (no long-lived keys)

#### └─ μ 0.3.3 — Create production deploy workflow

**📂 FILES**: `.github/workflows/deploy-production.yml`

**Instructions**:
- Trigger: push to `main` with **manual approval gate**
- Steps: build → push to ECR → deploy to EKS production
- Requires `production-deploy` environment approval

**📝 COMMIT**:
```bash
git add -A
git commit -m "ci: add GitHub Actions workflows for CI, staging, and production deploy

- CI: lint, test (80% coverage gate), build verification
- Staging: auto-deploy on develop merge
- Production: manual approval required
- OIDC auth for AWS, Docker layer caching"
```

---

## Phase 1 — Foundation

### 🤖 TASK 1.1 — Database Setup & Multi-Tenancy

> **Context**: Core database with tenant isolation via RLS. Every table gets `tenant_id` and RLS policies.
> **🔗 DEPENDS**: TASK 0.2
> **📖 REF**: `plans/DATAMODEL.md` — Full schema, `plans/ARCHITECTURE.md` — Multi-tenancy section

#### └─ μ 1.1.1 — SQLAlchemy base models and tenant mixin

**📂 FILES**: `backend/app/database.py`, `backend/app/models/base.py`, `backend/app/models/mixins.py`

**Instructions**:
- `database.py`: AsyncEngine + async_sessionmaker using `DATABASE_URL` from config
- `base.py`: Declarative base with `id` (UUID, server_default), `created_at`, `updated_at`
- `mixins.py`: `TenantMixin` adding `tenant_id` (UUID, FK, NOT NULL, indexed)
- Session event hook: `SET app.current_tenant = '<tenant_id>'` on each connection checkout

**✅ VERIFY**:
```bash
cd backend
python -c "from app.models.base import Base; from app.models.mixins import TenantMixin; print('PASS')"
```

#### └─ μ 1.1.2 — Tenant module models and initial migration

**📂 FILES**:
- `backend/app/modules/tenants/models.py` (Tenant, TenantSettings)
- `backend/alembic/versions/001_create_tenants.py`

**Instructions**:
- `Tenant`: id, name, slug (unique), domain, plan (ENUM: free/starter/professional/enterprise), status (active/suspended/cancelled), settings (JSONB), created_at, updated_at
- `TenantSettings`: tenant_id (FK), ai_enabled, max_agents, max_tickets_per_month, custom_branding
- Create ENUM types: `tenant_plan`, `tenant_status`
- Migration: create tables, ENUM types, indexes on slug and domain

**✅ VERIFY**:
```bash
cd infra/docker && docker compose up -d postgres
cd ../../backend
alembic upgrade head
alembic check  # No pending migrations
python -c "
from sqlalchemy import create_engine, inspect
engine = create_engine('postgresql://...')  # Use local connection
inspector = inspect(engine)
tables = inspector.get_table_names()
assert 'tenants' in tables, 'tenants table missing'
assert 'tenant_settings' in tables, 'tenant_settings table missing'
print('PASS')
"
```

#### └─ μ 1.1.3 — RLS policies migration

**📂 FILES**: `backend/alembic/versions/002_enable_rls.py`

**Instructions**:
- Enable RLS on all tenant-scoped tables
- Create policy: `tenant_isolation_policy` — `USING (tenant_id = current_setting('app.current_tenant')::uuid)`
- Apply to SELECT, INSERT, UPDATE, DELETE
- Create `app_user` role (non-superuser) that the application connects as
- Ensure superuser/migration role bypasses RLS

**✅ VERIFY**:
```bash
# Test RLS works
psql -U postgres -d servicedesk -c "
SET ROLE app_user;
SET app.current_tenant = '00000000-0000-0000-0000-000000000001';
SELECT count(*) FROM tenants;  -- Should only see tenant 1's data
RESET ROLE;
"
```

#### └─ μ 1.1.4 — Tenant context middleware

**📂 FILES**: `backend/app/middleware/tenant.py`

**Instructions**:
- FastAPI middleware that:
  1. Extracts `tenant_id` from JWT token claims
  2. Sets `app.current_tenant` on the database session
  3. Injects `tenant_id` into request state for service layer access
- Skip for public routes (login, register, health)

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/middleware/test_tenant.py -v
# Test: request with valid tenant_id sets DB session var
# Test: request without tenant_id on protected route returns 401
# Test: request to /health bypasses tenant check
```

#### └─ μ 1.1.5 — Write tests for multi-tenancy isolation

**📂 FILES**: `backend/tests/integration/test_tenant_isolation.py`

**Instructions**:
- Create 2 tenants with separate data
- Test: Tenant A cannot see Tenant B's data (SELECT)
- Test: Tenant A cannot modify Tenant B's data (UPDATE, DELETE)
- Test: INSERT without tenant_id fails
- Test: Direct SQL without `app.current_tenant` set returns no rows

**✅ VERIFY**:
```bash
cd backend && pytest tests/integration/test_tenant_isolation.py -v --tb=short
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(tenants): add multi-tenant database with RLS isolation

- SQLAlchemy async engine with tenant context middleware
- Tenant + TenantSettings models with plan/status enums
- Row-Level Security policies on all tenant-scoped tables
- Integration tests proving cross-tenant data isolation"
```

---

### 🤖 TASK 1.2 — Authentication Module

> **Context**: JWT-based auth with access/refresh tokens, password hashing, RBAC with 4 roles.
> **🔗 DEPENDS**: TASK 1.1
> **📖 REF**: `plans/ARCHITECTURE.md` — Auth section

#### └─ μ 1.2.1 — User model and migration

**📂 FILES**:
- `backend/app/modules/auth/models.py`
- `backend/alembic/versions/003_create_users.py`

**Instructions**:
- `User`: id, tenant_id, email, hashed_password, full_name, role (ENUM: admin/agent/customer/ai_bot), is_active, last_login, created_at, updated_at
- Unique constraint on (tenant_id, email) — same email can exist in different tenants
- Index on (tenant_id, email) for login lookups
- RLS policy on users table

#### └─ μ 1.2.2 — Password hashing and JWT utilities

**📂 FILES**:
- `backend/app/modules/auth/security.py`
- `backend/app/modules/auth/tokens.py`

**Instructions**:
- `security.py`: bcrypt hash + verify via passlib
- `tokens.py`:
  - `create_access_token(user_id, tenant_id, role)` → JWT, 15min expiry
  - `create_refresh_token(user_id, tenant_id)` → JWT, 7day expiry, stored hash in Redis
  - `verify_token(token)` → decoded claims or raise
  - Token payload: `{sub: user_id, tid: tenant_id, role: role, exp: timestamp, jti: uuid}`

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/auth/test_security.py -v  # Hash/verify round-trip
pytest tests/unit/auth/test_tokens.py -v    # Create/verify, expired token, invalid token
```

#### └─ μ 1.2.3 — Auth schemas (Pydantic)

**📂 FILES**: `backend/app/modules/auth/schemas.py`

**Instructions**:
- `RegisterRequest`: email (EmailStr), password (min 8, regex for complexity), full_name, tenant_slug
- `LoginRequest`: email, password
- `LoginResponse`: access_token, refresh_token, token_type, expires_in, user (UserResponse)
- `UserResponse`: id, email, full_name, role, is_active, created_at
- `RefreshRequest`: refresh_token
- `PasswordResetRequest`, `PasswordResetConfirm`

#### └─ μ 1.2.4 — Auth service layer

**📂 FILES**: `backend/app/modules/auth/service.py`

**Instructions**:
- `AuthService` class with:
  - `register(data) → User` — validate tenant exists, check email unique, hash password, create user, return
  - `login(email, password) → tokens` — find user by (tenant_id, email), verify password, generate tokens, update last_login
  - `refresh(refresh_token) → new tokens` — verify refresh token, check not revoked (Redis), rotate both tokens
  - `logout(user_id)` — revoke refresh token in Redis
  - `get_current_user(token) → User` — dependency for protected routes

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/auth/test_service.py -v
# Tests: register success, duplicate email, invalid tenant, login success, wrong password, 
#        refresh success, refresh with revoked token, logout
```

#### └─ μ 1.2.5 — Auth API routes

**📂 FILES**: `backend/app/modules/auth/router.py`

**Instructions**:
- `POST /api/v1/auth/register` → 201 + user
- `POST /api/v1/auth/login` → 200 + tokens
- `POST /api/v1/auth/refresh` → 200 + new tokens
- `POST /api/v1/auth/logout` → 204
- `GET /api/v1/auth/me` → 200 + current user
- `POST /api/v1/auth/password-reset` → 202 (sends email)
- `POST /api/v1/auth/password-reset/confirm` → 200
- All routes return RFC 7807 errors

**✅ VERIFY**:
```bash
cd backend
pytest tests/integration/auth/test_routes.py -v
# Full flow: register → login → access protected route → refresh → logout → access fails
```

#### └─ μ 1.2.6 — RBAC dependency and permission decorators

**📂 FILES**: `backend/app/modules/auth/permissions.py`

**Instructions**:
- `require_roles(*roles)` — FastAPI dependency that checks JWT role claim
- `require_admin` — shortcut for admin only
- `require_agent_or_admin` — shortcut
- Returns 403 with clear error message if role insufficient

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/auth/test_permissions.py -v
# Tests: admin can access admin route, customer cannot, agent can access agent routes
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(auth): JWT authentication with RBAC and refresh token rotation

- User model with tenant-scoped unique email
- bcrypt password hashing, JWT access (15m) + refresh (7d) tokens
- Token rotation on refresh, Redis-backed revocation
- RBAC with 4 roles: admin, agent, customer, ai_bot
- Full API: register, login, refresh, logout, me, password-reset
- Integration tests covering complete auth flow"
```

---

### 🤖 TASK 1.3 — Frontend Shell & Auth UI

> **Context**: Application shell with sidebar, top bar, routing, and login/register pages.
> **🔗 DEPENDS**: TASK 0.1 (frontend structure), TASK 1.2 (auth API)
> **📖 REF**: `plans/FRONTEND.md` — Application Shell, Auth pages

#### └─ μ 1.3.1 — Design system tokens and base styles

**📂 FILES**: `frontend/src/styles/globals.css`, `frontend/tailwind.config.ts`

**Instructions**:
- CSS variables for color palette: primary (blue), semantic (success/warning/error/info), status colors, priority colors
- Dark mode support via `prefers-color-scheme` and manual toggle class
- Inter font import, typography scale
- Tailwind config: extend with custom colors from CSS vars, spacing scale

**✅ VERIFY**:
```bash
cd frontend && npm run build  # Must compile without errors
```

#### └─ μ 1.3.2 — Auth store (Zustand)

**📂 FILES**: `frontend/src/stores/authStore.ts`

**Instructions**:
- State: `user`, `accessToken`, `refreshToken`, `isAuthenticated`, `isLoading`
- Actions: `login(email, password)`, `register(data)`, `logout()`, `refreshTokens()`, `loadUser()`
- Tokens stored in memory (NOT localStorage) for security
- On app init: attempt silent refresh

**✅ VERIFY**:
```bash
cd frontend && npx vitest run src/stores/authStore.test.ts
```

#### └─ μ 1.3.3 — Login and Register pages

**📂 FILES**:
- `frontend/src/routes/Login.tsx`
- `frontend/src/routes/Register.tsx`

**Instructions**:
- Login: email + password form, error display, "forgot password" link, redirect to dashboard on success
- Register: email + password + full_name + tenant_slug, password strength indicator, terms checkbox
- Both: accessible (ARIA labels, keyboard navigation), loading states, error handling

**✅ VERIFY**:
```bash
cd frontend && npx vitest run src/routes/Login.test.tsx src/routes/Register.test.tsx
# Tests: renders form, submits, shows error on invalid, redirects on success
```

#### └─ μ 1.3.4 — Application shell (sidebar + topbar + router)

**📂 FILES**:
- `frontend/src/components/organisms/Sidebar.tsx`
- `frontend/src/components/organisms/TopBar.tsx`
- `frontend/src/components/templates/AppLayout.tsx`
- `frontend/src/App.tsx` (router setup)

**Instructions**:
- Sidebar: navigation links (Dashboard, Tickets, Knowledge Base, AI Chat, Billing, Admin), collapsed state, active indicator, role-based visibility
- TopBar: search bar, notification bell, user avatar + dropdown (profile, settings, logout)
- AppLayout: sidebar + topbar + main content area
- Router: protected routes wrapper, redirect unauthenticated users to /login
- Mobile: sidebar becomes drawer/hamburger

**✅ VERIFY**:
```bash
cd frontend
npx vitest run src/components/organisms/ --reporter=verbose
npx playwright test tests/e2e/shell.spec.ts  # Visual check: shell renders, navigation works
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(frontend): application shell with auth UI and routing

- Design system tokens (colors, typography, spacing, dark mode)
- Zustand auth store with in-memory token storage
- Login + Register pages with validation and error handling
- App shell: sidebar navigation, top bar, role-based routes
- Protected route wrapper, mobile-responsive sidebar"
```

---

### 🤖 TASK 1.4 — Tenant Management API

> **Context**: CRUD for tenants, admin-only tenant settings, onboarding flow.
> **🔗 DEPENDS**: TASK 1.1, TASK 1.2
> **📖 REF**: `plans/DATAMODEL.md` — Tenants tables

#### └─ μ 1.4.1 — Tenant schemas and service

**📂 FILES**:
- `backend/app/modules/tenants/schemas.py`
- `backend/app/modules/tenants/service.py`

**Instructions**:
- Schemas: `TenantCreate` (name, slug), `TenantResponse`, `TenantUpdate`, `TenantSettingsUpdate`
- Service: `create_tenant()`, `get_tenant()`, `update_tenant()`, `update_settings()`, `list_tenants()` (super-admin only)
- On create: auto-provision initial admin user, default settings

#### └─ μ 1.4.2 — Tenant API routes

**📂 FILES**: `backend/app/modules/tenants/router.py`

**Instructions**:
- `POST /api/v1/tenants` → create (public, for onboarding)
- `GET /api/v1/tenants/current` → get current tenant
- `PATCH /api/v1/tenants/current` → update (admin only)
- `GET /api/v1/tenants/current/settings` → get settings
- `PATCH /api/v1/tenants/current/settings` → update settings (admin only)

#### └─ μ 1.4.3 — Tests

**📂 FILES**: `backend/tests/integration/tenants/test_routes.py`

**✅ VERIFY**:
```bash
cd backend && pytest tests/integration/tenants/ -v --tb=short
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(tenants): tenant management API with onboarding

- Tenant CRUD with auto-provisioned admin user
- Tenant settings management (admin-only)
- Slug uniqueness, plan validation
- Integration tests for all endpoints"
```

---

## Phase 2 — Core Tickets & SLA

### 🤖 TASK 2.1 — Ticket Models & CRUD

> **Context**: Full ticket lifecycle — create, update, assign, close with status transitions.
> **🔗 DEPENDS**: TASK 1.1, TASK 1.2
> **📖 REF**: `plans/DATAMODEL.md` — Tickets section, `plans/ARCHITECTURE.md` — Ticket module

#### └─ μ 2.1.1 — Ticket models and migration

**📂 FILES**:
- `backend/app/modules/tickets/models.py`
- `backend/alembic/versions/004_create_tickets.py`

**Instructions**:
- `Ticket`: id, tenant_id, ticket_number (auto-increment per tenant), title, description, status (ENUM: open/in_progress/pending/resolved/closed), priority (ENUM: low/medium/high/urgent), category, tags (ARRAY), requester_id (FK→users), assignee_id (FK→users, nullable), source (ENUM: web/email/api/ai), metadata (JSONB), resolved_at, closed_at, created_at, updated_at
- `TicketComment`: id, tenant_id, ticket_id (FK), author_id (FK→users), content, is_internal (bool), attachments (JSONB), created_at
- `TicketActivity`: id, tenant_id, ticket_id (FK), actor_id, action (ENUM), old_value, new_value, created_at
- Indexes: (tenant_id, status), (tenant_id, assignee_id), (tenant_id, requester_id), (tenant_id, created_at DESC), full-text GIN on title+description

#### └─ μ 2.1.2 — Ticket schemas

**📂 FILES**: `backend/app/modules/tickets/schemas.py`

**Instructions**:
- `TicketCreate`: title, description, priority (optional, default medium), category (optional), tags (optional)
- `TicketUpdate`: status, priority, category, assignee_id, tags (all optional)
- `TicketResponse`: all fields + requester (UserBrief) + assignee (UserBrief)
- `TicketListResponse`: paginated (cursor-based) with total count
- `CommentCreate`: content, is_internal
- `CommentResponse`: content, author, created_at
- Cursor pagination: `cursor` (encoded created_at + id), `limit` (default 25, max 100)

#### └─ μ 2.1.3 — Ticket service

**📂 FILES**: `backend/app/modules/tickets/service.py`

**Instructions**:
- `create_ticket(data, requester_id)` → auto-generate ticket_number, set status=open, log activity
- `get_ticket(ticket_id)` → with comments + activities eager loaded
- `list_tickets(filters, pagination)` → filter by status, priority, assignee, requester, search text; cursor pagination
- `update_ticket(ticket_id, data, actor_id)` → validate status transitions (state machine), log each field change as activity
- `assign_ticket(ticket_id, assignee_id, actor_id)` → validate assignee is agent/admin in same tenant
- `add_comment(ticket_id, data, author_id)` → create comment, if external → trigger notification
- Status transitions allowed:
  - open → in_progress, pending, resolved, closed
  - in_progress → pending, resolved, closed
  - pending → in_progress, resolved, closed
  - resolved → closed, open (reopen)
  - closed → open (reopen)

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/tickets/test_service.py -v
# Tests: create, update each field, invalid status transition, assign, comment, search
```

#### └─ μ 2.1.4 — Ticket API routes

**📂 FILES**: `backend/app/modules/tickets/router.py`

**Instructions**:
- `POST /api/v1/tickets` → 201 (customer/agent/admin)
- `GET /api/v1/tickets` → 200 paginated (agents see all, customers see own)
- `GET /api/v1/tickets/{id}` → 200 (agents see all, customers see own)
- `PATCH /api/v1/tickets/{id}` → 200 (agents/admin can change any field, customers can only update description)
- `POST /api/v1/tickets/{id}/assign` → 200 (agent/admin only)
- `POST /api/v1/tickets/{id}/comments` → 201
- `GET /api/v1/tickets/{id}/comments` → 200 (internal comments hidden from customers)
- `GET /api/v1/tickets/{id}/activities` → 200

**✅ VERIFY**:
```bash
cd backend && pytest tests/integration/tickets/test_routes.py -v --tb=short
# Full lifecycle: create → assign → comment → update status → resolve → close
# RBAC: customer can't see internal comments, can't assign
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(tickets): full ticket CRUD with status state machine

- Ticket, TicketComment, TicketActivity models
- State machine for status transitions with validation
- Cursor-based pagination with multi-field filtering
- Activity logging on every change
- RBAC: customers see own tickets, agents see all
- Internal comments hidden from customers"
```

---

### 🤖 TASK 2.2 — SLA Engine

> **Context**: SLA policies with response/resolution time targets, breach detection, and escalation.
> **🔗 DEPENDS**: TASK 2.1
> **📖 REF**: `plans/DATAMODEL.md` — SLA tables, `plans/ARCHITECTURE.md` — SLA module

#### └─ μ 2.2.1 — SLA models and migration

**📂 FILES**:
- `backend/app/modules/sla/models.py`
- `backend/alembic/versions/005_create_sla.py`

**Instructions**:
- `SLAPolicy`: id, tenant_id, name, description, priority (FK to priority enum), response_time_minutes, resolution_time_minutes, business_hours_only (bool), is_active
- `SLAInstance`: id, tenant_id, ticket_id (FK), policy_id (FK), response_due_at, resolution_due_at, response_met_at (nullable), resolution_met_at (nullable), response_breached (bool), resolution_breached (bool)
- Default SLA policies per priority: urgent (1h/4h), high (4h/8h), medium (8h/24h), low (24h/72h)

#### └─ μ 2.2.2 — SLA service with business hours calculation

**📂 FILES**: `backend/app/modules/sla/service.py`

**Instructions**:
- `attach_sla(ticket)` → find matching policy by priority, calculate due times (respecting business hours if configured)
- `check_response(ticket)` → when first agent response/assignment happens, mark response_met_at
- `check_breach()` → Celery periodic task (every minute) scanning for breached SLAs, triggers escalation
- Business hours calculator: configurable per-tenant (default 9-5 M-F), skip holidays
- `get_sla_metrics(tenant_id, date_range)` → compliance rates, average response/resolution times

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/sla/test_service.py -v
# Tests: SLA attached on ticket create, business hours calculation, breach detection,
#        response met on first reply, metrics calculation
pytest tests/unit/sla/test_business_hours.py -v
# Tests: same-day, overnight, weekend, holiday edge cases
```

#### └─ μ 2.2.3 — SLA API routes

**📂 FILES**: `backend/app/modules/sla/router.py`

**Instructions**:
- `GET /api/v1/sla/policies` → list (admin)
- `POST /api/v1/sla/policies` → create (admin)
- `PATCH /api/v1/sla/policies/{id}` → update (admin)
- `GET /api/v1/sla/metrics` → dashboard metrics (admin/agent)
- `GET /api/v1/tickets/{id}/sla` → SLA status for ticket

**✅ VERIFY**:
```bash
cd backend && pytest tests/integration/sla/ -v
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(sla): SLA engine with business hours and breach detection

- SLA policies per priority level with business hours support
- Auto-attach SLA on ticket creation
- Celery task for periodic breach scanning
- Response/resolution time tracking
- SLA metrics API for dashboard"
```

---

### 🤖 TASK 2.3 — Email Notifications

> **Context**: Transactional email on ticket events.
> **🔗 DEPENDS**: TASK 2.1
> **📖 REF**: `plans/ARCHITECTURE.md` — Notifications module

#### └─ μ 2.3.1 — Notification models and templates

**📂 FILES**:
- `backend/app/modules/notifications/models.py`
- `backend/app/modules/notifications/templates/`

**Instructions**:
- `NotificationPreference`: user_id, channel (email/in_app), event_type, enabled
- Email templates (Jinja2): ticket_created, ticket_assigned, ticket_updated, ticket_commented, sla_breach_warning, sla_breached
- Template base with company logo, footer, unsubscribe link

#### └─ μ 2.3.2 — Notification service (Celery tasks)

**📂 FILES**: `backend/app/modules/notifications/service.py`, `backend/app/modules/notifications/tasks.py`

**Instructions**:
- `send_notification(user_id, event_type, context)` → check preferences, queue Celery task
- Celery task: render template, send via SES (dev: Mailhog SMTP)
- In-app notifications: store in DB, expose via API
- Rate limiting: max 10 emails per user per hour

**✅ VERIFY**:
```bash
cd backend && pytest tests/unit/notifications/ -v
# Test: notification sent for ticket_created, respects preferences, rate limited
# In dev: check Mailhog at http://localhost:8025
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(notifications): email notifications for ticket events

- Jinja2 email templates for all ticket lifecycle events
- Celery async email sending (SES in prod, Mailhog in dev)
- User notification preferences
- Rate limiting (10/user/hour)"
```

---

### 🤖 TASK 2.4 — Dashboard API & Frontend

> **Context**: Real-time metrics dashboard for agents and admins.
> **🔗 DEPENDS**: TASK 2.1, TASK 2.2
> **📖 REF**: `plans/FRONTEND.md` — Dashboard page, `plans/ARCHITECTURE.md` — Dashboard module

#### └─ μ 2.4.1 — Dashboard materialized views and API

**📂 FILES**:
- `backend/alembic/versions/006_dashboard_views.py`
- `backend/app/modules/dashboard/service.py`
- `backend/app/modules/dashboard/router.py`

**Instructions**:
- Materialized views: `mv_ticket_stats` (by status, priority, daily counts), `mv_agent_performance` (per agent: assigned, resolved, avg resolution time)
- Celery task to refresh views every 5 minutes
- API:
  - `GET /api/v1/dashboard/summary` → open tickets, avg response time, SLA compliance %, unassigned count
  - `GET /api/v1/dashboard/trends` → daily ticket volume for last 30 days
  - `GET /api/v1/dashboard/agents` → agent leaderboard

#### └─ μ 2.4.2 — Dashboard frontend page

**📂 FILES**:
- `frontend/src/routes/Dashboard.tsx`
- `frontend/src/components/organisms/StatCard.tsx`
- `frontend/src/components/organisms/TrendChart.tsx`
- `frontend/src/components/organisms/AgentLeaderboard.tsx`

**Instructions**:
- 4 stat cards at top: Open Tickets, Avg Response Time, SLA Compliance %, Unassigned
- Line chart: ticket volume trend (last 30 days)
- Table: agent leaderboard with metrics
- Auto-refresh every 60 seconds (TanStack Query refetchInterval)
- Skeleton loading states

**✅ VERIFY**:
```bash
cd frontend && npx vitest run src/routes/Dashboard.test.tsx
# Tests: renders stat cards, chart loads, auto-refresh works, loading skeleton shown
```

#### └─ μ 2.4.3 — Ticket list and detail frontend pages

**📂 FILES**:
- `frontend/src/routes/TicketList.tsx`
- `frontend/src/routes/TicketDetail.tsx`
- `frontend/src/routes/NewTicket.tsx`

**Instructions**:
- Ticket List: table with sorting, filtering (status, priority, assignee), search, cursor pagination
- Ticket Detail: header (status badge, priority, SLA countdown), description, comments timeline, activity log sidebar, assign/status actions
- New Ticket: form with title, description, priority selector, category, file attachments

**✅ VERIFY**:
```bash
cd frontend && npx vitest run src/routes/Ticket*.test.tsx
cd frontend && npx playwright test tests/e2e/tickets.spec.ts
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(dashboard): metrics dashboard and ticket management UI

- Dashboard: stat cards, trend chart, agent leaderboard
- Ticket list: sort, filter, search, pagination
- Ticket detail: full lifecycle management with comments/activity
- New ticket form with validation
- Auto-refresh, skeleton loading states"
```

---

## Phase 3 — AI Layer

### 🤖 TASK 3.1 — Knowledge Base Module

> **Context**: Articles that feed the AI's RAG pipeline.
> **🔗 DEPENDS**: TASK 1.1, TASK 1.2
> **📖 REF**: `plans/DATAMODEL.md` — KB tables, `plans/ARCHITECTURE.md` — KB module

#### └─ μ 3.1.1 — KB models and migration

**📂 FILES**:
- `backend/app/modules/kb/models.py`
- `backend/alembic/versions/007_create_kb.py`

**Instructions**:
- `KBArticle`: id, tenant_id, title, content (text), content_html, slug, category_id (FK), status (draft/published/archived), author_id, view_count, helpful_count, not_helpful_count, metadata (JSONB), published_at, created_at, updated_at
- `KBCategory`: id, tenant_id, name, slug, parent_id (self-ref for nesting), sort_order
- `KBArticleVector`: id, article_id (FK), chunk_index, chunk_text, embedding (JSONB — will move to FAISS), created_at
- GIN index on title+content for full-text search

#### └─ μ 3.1.2 — KB service and API

**📂 FILES**:
- `backend/app/modules/kb/service.py`
- `backend/app/modules/kb/router.py`

**Instructions**:
- CRUD for articles and categories
- Markdown → HTML rendering on save
- On publish: trigger vector embedding generation (Celery task, stub for now)
- Public-facing API (no auth required for published articles within tenant)
- API:
  - `GET /api/v1/kb/articles` → paginated, filterable by category/status/search
  - `GET /api/v1/kb/articles/{slug}` → by slug, increment view_count
  - `POST /api/v1/kb/articles` → create (agent/admin)
  - `PATCH /api/v1/kb/articles/{id}` → update (agent/admin)
  - `POST /api/v1/kb/articles/{id}/feedback` → helpful/not-helpful
  - `GET /api/v1/kb/categories` → tree structure

**✅ VERIFY**:
```bash
cd backend && pytest tests/integration/kb/ -v
```

#### └─ μ 3.1.3 — KB frontend pages

**📂 FILES**:
- `frontend/src/routes/KnowledgeBase.tsx`
- `frontend/src/routes/KBArticle.tsx`
- `frontend/src/routes/KBEditor.tsx`

**✅ VERIFY**:
```bash
cd frontend && npx vitest run src/routes/KB*.test.tsx src/routes/Knowledge*.test.tsx
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(kb): knowledge base with articles, categories, and search

- Article CRUD with markdown rendering
- Category tree structure
- Full-text search with GIN index
- Public article viewing, feedback system
- KB frontend: browse, read, edit pages"
```

---

### 🤖 TASK 3.2 — FAISS Vector Search

> **Context**: Embed KB articles into FAISS for semantic search, used by the AI agent.
> **🔗 DEPENDS**: TASK 3.1
> **📖 REF**: `plans/ARCHITECTURE.md` — AI Pipeline section

#### └─ μ 3.2.1 — Text chunking and embedding service

**📂 FILES**:
- `backend/app/modules/ai/embeddings.py`
- `backend/app/modules/ai/chunking.py`

**Instructions**:
- `chunking.py`: Split article content into ~500 token chunks with 50-token overlap, preserving sentence boundaries
- `embeddings.py`: Generate embeddings via Anthropic Voyage API (or sentence-transformers as fallback)
- Celery task: on article publish → chunk → embed → store in FAISS index
- FAISS index stored on disk, loaded into memory on app startup
- Per-tenant FAISS indexes (separate index per tenant_id)

#### └─ μ 3.2.2 — FAISS index management

**📂 FILES**: `backend/app/modules/ai/vector_store.py`

**Instructions**:
- `VectorStore` class:
  - `add_article(tenant_id, article_id, chunks, embeddings)` → add to tenant's FAISS index
  - `remove_article(tenant_id, article_id)` → remove from index
  - `search(tenant_id, query_embedding, top_k=5)` → return (article_id, chunk_text, score) tuples
  - `rebuild_index(tenant_id)` → full rebuild from DB
  - `save_index(tenant_id)` / `load_index(tenant_id)` → disk persistence (S3 in production)
- Thread-safe read access (FAISS supports concurrent reads)

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/ai/test_vector_store.py -v
# Tests: add articles, search returns relevant results, remove article, rebuild, save/load round-trip
pytest tests/integration/ai/test_embeddings.py -v  # With mock embedding API
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(ai): FAISS vector search for knowledge base articles

- Text chunking with sentence boundary preservation
- Embedding generation via Voyage API
- Per-tenant FAISS indexes with disk persistence
- Celery task for async index updates on article publish
- Thread-safe concurrent read access"
```

---

### 🤖 TASK 3.3 — Claude AI Agent

> **Context**: RAG pipeline — user asks question → vector search KB → build prompt with context → Claude Haiku generates response → confidence check → auto-respond or escalate.
> **🔗 DEPENDS**: TASK 3.2, TASK 2.1
> **📖 REF**: `plans/ARCHITECTURE.md` — AI Pipeline section

#### └─ μ 3.3.1 — AI service and prompt engineering

**📂 FILES**:
- `backend/app/modules/ai/service.py`
- `backend/app/modules/ai/prompts.py`

**Instructions**:
- `prompts.py`:
  - System prompt: "You are a helpful IT support agent for {company_name}. Answer based ONLY on the provided knowledge base articles. If unsure, say so."
  - Context template: inject top-K KB chunks with source citations
  - Response format: answer + confidence score (0-1) + source article IDs
- `AIService`:
  - `generate_response(tenant_id, user_message, conversation_history)`:
    1. Embed user query
    2. FAISS search → top 5 relevant KB chunks
    3. Build prompt with context
    4. Call Claude Haiku API
    5. Parse response (answer + confidence)
    6. If confidence < 0.7 → flag for human escalation
    7. Return response with metadata (sources, confidence, latency)
  - `suggest_response(ticket_id)` → generate suggested response for agent review
  - Rate limiting: per-tenant, per-user limits based on plan

#### └─ μ 3.3.2 — AI chat API and escalation

**📂 FILES**: `backend/app/modules/ai/router.py`

**Instructions**:
- `POST /api/v1/ai/chat` → send message, get AI response (customer)
- `GET /api/v1/ai/conversations` → list conversations (customer: own, agent: all)
- `GET /api/v1/ai/conversations/{id}` → full conversation with messages
- `POST /api/v1/ai/conversations/{id}/escalate` → manually escalate to human (creates ticket if none exists)
- `GET /api/v1/ai/suggestions/{ticket_id}` → get AI-suggested response (agent)
- Auto-escalation: if AI confidence < 0.7, automatically create ticket and notify available agent

#### └─ μ 3.3.3 — AI testing (4-layer approach)

**📂 FILES**:
- `backend/tests/unit/ai/test_service.py` — mock Claude API
- `backend/tests/integration/ai/test_pipeline.py` — mock Claude, real FAISS
- `backend/tests/smoke/ai/test_live_api.py` — live Claude API (CI-skipped, manual)
- `backend/tests/quality/ai/test_eval_dataset.py` — evaluation dataset with expected answers

**Instructions**:
- Unit: mock Claude responses, test prompt construction, confidence parsing, escalation logic
- Integration: real FAISS with test articles, mock Claude, test full pipeline
- Smoke: actual Claude API call with simple query (skipped in CI, run manually)
- Quality eval: 50+ Q&A pairs with expected answers, measure answer relevance score

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/ai/ -v
pytest tests/integration/ai/ -v
# Smoke test (manual, requires ANTHROPIC_API_KEY):
# pytest tests/smoke/ai/ -v --run-smoke
```

#### └─ μ 3.3.4 — AI Chat frontend page

**📂 FILES**:
- `frontend/src/routes/AIChat.tsx`
- `frontend/src/components/organisms/ChatMessage.tsx`
- `frontend/src/components/organisms/ChatInput.tsx`

**Instructions**:
- Chat interface: message bubbles (user/AI), typing indicator, source citations with links to KB articles
- Confidence indicator: green (>0.8), yellow (0.5-0.8), red (<0.5)
- "Talk to a human" button → escalate
- Conversation history sidebar

**✅ VERIFY**:
```bash
cd frontend && npx vitest run src/routes/AIChat.test.tsx
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(ai): Claude AI agent with RAG pipeline and escalation

- RAG: embed query → FAISS search → Claude Haiku response
- Confidence-based auto-escalation (< 0.7 → human)
- Agent suggestion API for ticket responses
- 4-layer test strategy (unit/integration/smoke/eval)
- Chat UI with source citations and escalation button"
```

---

### 🤖 TASK 3.4 — Duplicate Detection & Escalation Queue

> **Context**: Detect duplicate tickets via vector similarity, manage escalation queue for agents.
> **🔗 DEPENDS**: TASK 3.2, TASK 2.1

#### └─ μ 3.4.1 — Duplicate detection service

**📂 FILES**: `backend/app/modules/ai/duplicates.py`

**Instructions**:
- On new ticket create: embed title+description → search existing open tickets → if similarity > 0.85, flag as potential duplicate
- `DuplicateCandidate`: ticket_id, similar_ticket_id, similarity_score
- API: `GET /api/v1/tickets/{id}/duplicates` → list potential duplicates
- Agent can: merge tickets, link as related, dismiss suggestion

#### └─ μ 3.4.2 — Escalation queue

**📂 FILES**:
- `backend/app/modules/tickets/escalation.py`
- `frontend/src/routes/EscalationQueue.tsx`

**Instructions**:
- Escalation queue: tickets escalated from AI, SLA breached tickets, manually escalated
- Priority ordering: SLA breached > urgent > high > medium > low
- Agent assignment: round-robin or manual claim
- API: `GET /api/v1/escalations` → queue for current agent, `POST /api/v1/escalations/{id}/claim`

**✅ VERIFY**:
```bash
cd backend && pytest tests/integration/ai/test_duplicates.py tests/integration/tickets/test_escalation.py -v
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(ai): duplicate detection and escalation queue

- Vector similarity-based duplicate ticket detection
- Escalation queue with priority ordering
- Agent claim/assign workflow
- Merge and link duplicate tickets"
```

---

## Phase 4 — Monetization & Billing

### 🧑 HUMAN ACTION REQUIRED — Stripe Setup

> **⏰ WHEN**: Before starting TASK 4.1
> **WHAT YOU NEED TO DO**:
> 1. Create a Stripe account at https://stripe.com
> 2. Get your **test mode** API keys (publishable + secret)
> 3. Create 4 Products in Stripe Dashboard:
>    - Free ($0/mo), Starter ($29/mo), Professional ($99/mo), Enterprise ($299/mo)
> 4. Create Prices for each Product (monthly recurring)
> 5. Set up a Webhook endpoint URL (will be `https://your-domain/api/v1/billing/webhooks/stripe`)
> 6. Get the Webhook signing secret
> 7. Add to `.env`:
>    ```
>    STRIPE_SECRET_KEY=sk_test_...
>    STRIPE_PUBLISHABLE_KEY=pk_test_...
>    STRIPE_WEBHOOK_SECRET=whsec_...
>    STRIPE_PRICE_FREE=price_...
>    STRIPE_PRICE_STARTER=price_...
>    STRIPE_PRICE_PROFESSIONAL=price_...
>    STRIPE_PRICE_ENTERPRISE=price_...
>    ```
> 8. **Paste your confirmation here** so the AI can proceed with TASK 4.1.

---

### 🤖 TASK 4.1 — Stripe Billing Integration

> **Context**: Subscription billing with Stripe, feature gating by plan.
> **🔗 DEPENDS**: TASK 1.4, 🧑 Stripe Setup
> **📖 REF**: `plans/ARCHITECTURE.md` — Billing module

#### └─ μ 4.1.1 — Billing models and migration

**📂 FILES**:
- `backend/app/modules/billing/models.py`
- `backend/alembic/versions/008_create_billing.py`

**Instructions**:
- `Subscription`: id, tenant_id, stripe_customer_id, stripe_subscription_id, plan, status (active/past_due/cancelled/trialing), current_period_start, current_period_end, cancel_at_period_end
- `Invoice`: id, tenant_id, stripe_invoice_id, amount_cents, currency, status, paid_at, pdf_url
- `UsageRecord`: id, tenant_id, metric (tickets_created/ai_queries/agents_active), count, period_start, period_end

#### └─ μ 4.1.2 — Stripe service

**📂 FILES**: `backend/app/modules/billing/service.py`

**Instructions**:
- `create_customer(tenant)` → Stripe customer
- `create_subscription(tenant_id, price_id)` → Stripe subscription
- `change_plan(tenant_id, new_price_id)` → upgrade/downgrade
- `cancel_subscription(tenant_id)` → cancel at period end
- `get_invoices(tenant_id)` → list from Stripe
- `record_usage(tenant_id, metric)` → increment usage counter

#### └─ μ 4.1.3 — Stripe webhook handler

**📂 FILES**: `backend/app/modules/billing/webhooks.py`

**Instructions**:
- `POST /api/v1/billing/webhooks/stripe` → verify signature, handle events:
  - `customer.subscription.updated` → sync status
  - `customer.subscription.deleted` → mark cancelled, downgrade to free
  - `invoice.paid` → store invoice, reset usage counters
  - `invoice.payment_failed` → notify admin, set past_due
- Idempotent: check event ID before processing

#### └─ μ 4.1.4 — Feature gating middleware

**📂 FILES**: `backend/app/modules/billing/feature_gate.py`

**Instructions**:
- `require_plan(*plans)` → FastAPI dependency
- Plan limits:
  - Free: 3 agents, 100 tickets/mo, no AI
  - Starter: 10 agents, 1000 tickets/mo, basic AI
  - Professional: 50 agents, unlimited tickets, full AI, SLA
  - Enterprise: unlimited everything, custom branding, API access
- Returns 402 Payment Required with upgrade info when limit reached

**✅ VERIFY**:
```bash
cd backend
pytest tests/unit/billing/ -v
pytest tests/integration/billing/test_webhooks.py -v  # With Stripe mock
# Use Stripe CLI for local webhook testing:
# stripe listen --forward-to localhost:8000/api/v1/billing/webhooks/stripe
```

#### └─ μ 4.1.5 — Billing frontend page

**📂 FILES**:
- `frontend/src/routes/Billing.tsx`
- `frontend/src/components/organisms/PlanSelector.tsx`
- `frontend/src/components/organisms/InvoiceHistory.tsx`

**✅ VERIFY**:
```bash
cd frontend && npx vitest run src/routes/Billing.test.tsx
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(billing): Stripe subscription billing with feature gating

- Stripe customer/subscription management
- Webhook handler for subscription lifecycle events
- Plan-based feature gating (free/starter/pro/enterprise)
- Usage tracking (tickets, AI queries, agents)
- Billing UI: plan selector, invoice history"
```

---

### 🤖 TASK 4.2 — Admin Portal & UI Polish

> **Context**: Admin pages for user/tenant management, plus WCAG 2.1 AA compliance.
> **🔗 DEPENDS**: TASK 1.2, TASK 1.4, TASK 4.1
> **📖 REF**: `plans/FRONTEND.md` — Admin page, Accessibility section

#### └─ μ 4.2.1 — Admin user management

**📂 FILES**:
- `backend/app/modules/auth/admin_router.py`
- `frontend/src/routes/AdminUsers.tsx`

**Instructions**:
- API: `GET/POST/PATCH/DELETE /api/v1/admin/users` (admin only)
- Invite user by email, assign role, deactivate/reactivate
- Frontend: user table with search, invite modal, role editor

#### └─ μ 4.2.2 — Admin settings page

**📂 FILES**: `frontend/src/routes/AdminSettings.tsx`

**Instructions**:
- Sections: General (company name, logo), Business Hours, SLA Policies, Email Templates, API Keys
- Each section saves independently
- Audit log viewer (read-only)

#### └─ μ 4.2.3 — Accessibility audit and fixes

**📂 FILES**: Multiple component files

**Instructions**:
- Run axe-core on every page, fix all violations
- Keyboard navigation: Tab order, focus management, skip links
- ARIA: labels on all interactive elements, live regions for notifications
- Color contrast: minimum 4.5:1 for text, 3:1 for large text
- Screen reader: test with NVDA/VoiceOver flow
- Keyboard shortcuts: `?` for help, `n` for new ticket, `g d` for dashboard

**✅ VERIFY**:
```bash
cd frontend
npx playwright test tests/e2e/accessibility.spec.ts  # axe-core integration
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "feat(admin): admin portal with user management and WCAG 2.1 AA compliance

- Admin user management: invite, roles, deactivate
- Settings: business hours, SLA policies, email templates
- WCAG 2.1 AA: keyboard navigation, ARIA labels, contrast ratios
- Keyboard shortcuts for power users"
```

---

## Phase 5 — Production & Deployment

### 🧑 HUMAN ACTION REQUIRED — AWS Account Setup

> **⏰ WHEN**: Before starting TASK 5.1
> **WHAT YOU NEED TO DO**:
>
> **1. AWS Account & IAM (30 min)**
> - Create or access your AWS account
> - Create an IAM user `servicedesk-deploy` with AdministratorAccess (temporary, scope down later)
> - Generate access key + secret key
> - Install AWS CLI: `brew install awscli` / `apt install awscli`
> - Configure: `aws configure` (enter access key, secret key, region `us-east-1`)
> - Verify: `aws sts get-caller-identity`
>
> **2. Domain & SSL (15 min)**
> - Register or transfer a domain (e.g., via Route 53 or external registrar)
> - If using Route 53: create hosted zone, note the nameservers
> - Request ACM certificate for `*.yourdomain.com` and `yourdomain.com`
> - Validate via DNS (add CNAME records)
>
> **3. Terraform State Backend (10 min)**
> ```bash
> # Create S3 bucket for Terraform state
> aws s3 mb s3://servicedesk-terraform-state-YOURID --region us-east-1
> aws s3api put-bucket-versioning --bucket servicedesk-terraform-state-YOURID --versioning-configuration Status=Enabled
>
> # Create DynamoDB table for state locking
> aws dynamodb create-table \
>   --table-name servicedesk-terraform-locks \
>   --attribute-definitions AttributeName=LockID,AttributeType=S \
>   --key-schema AttributeName=LockID,KeyType=HASH \
>   --billing-mode PAY_PER_REQUEST
> ```
>
> **4. ECR Repositories (5 min)**
> ```bash
> aws ecr create-repository --repository-name servicedesk/api
> aws ecr create-repository --repository-name servicedesk/frontend
> ```
>
> **5. Secrets in AWS Secrets Manager (10 min)**
> - Store these secrets (use AWS Console or CLI):
>   - `servicedesk/prod/db-password` → your chosen DB password
>   - `servicedesk/prod/jwt-secret` → generate: `openssl rand -hex 64`
>   - `servicedesk/prod/anthropic-api-key` → your Anthropic API key
>   - `servicedesk/prod/stripe-secret-key` → your Stripe live secret key
>   - `servicedesk/prod/stripe-webhook-secret` → your Stripe live webhook secret
>
> **6. GitHub Repository Secrets (10 min)**
> - Go to your GitHub repo → Settings → Secrets and variables → Actions
> - Add:
>   - `AWS_ACCOUNT_ID` → your 12-digit AWS account ID
>   - `AWS_REGION` → `us-east-1`
>   - (OIDC role ARN will be created by Terraform)
>
> **7. Anthropic API Key (5 min)**
> - Go to https://console.anthropic.com
> - Create an API key for production
> - Store in AWS Secrets Manager (step 5 above)
>
> **⏱ Total estimated time: ~90 minutes**
> **Paste confirmation with your domain, region, and S3 bucket name so the AI can proceed.**

---

### 🤖 TASK 5.1 — Terraform Infrastructure

> **Context**: Provision all AWS resources.
> **🔗 DEPENDS**: 🧑 AWS Setup
> **📖 REF**: `plans/DEVOPS.md` — Terraform section

#### └─ μ 5.1.1 — Terraform backend and provider config

**📂 FILES**: `infra/terraform/environments/production/main.tf`, `infra/terraform/environments/production/terraform.tfvars`

**Instructions**:
- Backend: S3 + DynamoDB (from human setup step 3)
- Provider: AWS with region from `var.aws_region`
- `terraform.tfvars`: domain, environment=production, db_instance_class, etc.

#### └─ μ 5.1.2 — VPC module

**📂 FILES**: `infra/terraform/modules/vpc/`

**Instructions**:
- 3 public subnets, 3 private subnets across 3 AZs
- NAT Gateway (single for cost, multi for HA later)
- VPC Flow Logs to CloudWatch

#### └─ μ 5.1.3 — RDS module

**📂 FILES**: `infra/terraform/modules/rds/`

**Instructions**:
- PostgreSQL 16, Multi-AZ
- Private subnet group
- Encryption at rest (KMS)
- Automated backups (7 days), snapshot on delete
- Security group: inbound 5432 from EKS only

#### └─ μ 5.1.4 — ElastiCache module

**📂 FILES**: `infra/terraform/modules/elasticache/`

**Instructions**:
- Redis 7, cluster mode disabled (single node for start)
- Private subnet, encryption in transit

#### └─ μ 5.1.5 — EKS module

**📂 FILES**: `infra/terraform/modules/eks/`

**Instructions**:
- EKS 1.29+, managed node group (t3.medium, 2-6 nodes with autoscaling)
- OIDC provider for IRSA (IAM Roles for Service Accounts)
- Add-ons: CoreDNS, kube-proxy, VPC CNI, EBS CSI
- aws-auth configmap for deploy user

#### └─ μ 5.1.6 — S3 + CloudFront module

**📂 FILES**: `infra/terraform/modules/s3/`, `infra/terraform/modules/cloudfront/`

**Instructions**:
- S3 bucket for frontend static assets + FAISS indexes + attachments
- CloudFront distribution: frontend origin + API origin (/api/* → ALB)
- ACM certificate, custom domain

#### └─ μ 5.1.7 — SES + IAM + Secrets modules

**📂 FILES**: `infra/terraform/modules/ses/`, `infra/terraform/modules/iam/`, `infra/terraform/modules/secrets/`

**Instructions**:
- SES: domain verification, DKIM
- IAM: EKS node role, deploy role, application roles (IRSA)
- Secrets: External Secrets Operator references

**✅ VERIFY**:
```bash
cd infra/terraform/environments/production
terraform init
terraform validate
terraform plan  # Review before apply!
```

### 🧑 HUMAN ACTION REQUIRED — Terraform Apply

> **⏰ WHEN**: After TASK 5.1 `terraform plan` output is reviewed
> **WHAT YOU NEED TO DO**:
> 1. Review the `terraform plan` output carefully
> 2. Run: `terraform apply` (type `yes` to confirm)
> 3. Note the outputs: EKS cluster name, RDS endpoint, Redis endpoint, CloudFront domain
> 4. Configure kubectl: `aws eks update-kubeconfig --name servicedesk-production --region us-east-1`
> 5. Verify: `kubectl get nodes` — should show 2+ nodes
> 6. **Paste the Terraform outputs here** so the AI can continue.

**📝 COMMIT**:
```bash
git add -A
git commit -m "infra(terraform): AWS infrastructure modules

- VPC with 3-AZ public/private subnets
- EKS 1.29 with managed node groups and IRSA
- RDS PostgreSQL 16 Multi-AZ with encryption
- ElastiCache Redis 7
- S3 + CloudFront for static assets
- SES for transactional email
- IAM roles and Secrets Manager integration"
```

---

### 🤖 TASK 5.2 — Kubernetes Manifests

> **Context**: K8s deployment manifests for all application components.
> **🔗 DEPENDS**: TASK 5.1
> **📖 REF**: `plans/DEVOPS.md` — Kubernetes section

#### └─ μ 5.2.1 — Base manifests (Kustomize)

**📂 FILES**: `infra/k8s/base/`

**Instructions**:
- Namespace: `servicedesk`
- Deployments: api (2 replicas), worker (2), beat (1), frontend (2)
- Services: api (ClusterIP), frontend (ClusterIP)
- Ingress: ALB ingress controller rules
- ConfigMaps: app config (non-secret)
- HPA: api (2-10 pods, CPU 70%), worker (2-8 pods, queue length)
- PDB: api (minAvailable: 1), worker (minAvailable: 1)
- NetworkPolicies: api→postgres, api→redis, worker→postgres, worker→redis
- PgBouncer sidecar on API pods
- External Secrets: sync from AWS Secrets Manager
- Health checks: liveness (/health), readiness (/ready), startup (30s)

#### └─ μ 5.2.2 — Production overlay

**📂 FILES**: `infra/k8s/overlays/production/`

**Instructions**:
- Higher replica counts, resource limits
- Production-specific env vars (RDS endpoint, Redis endpoint from Terraform)
- Node affinity rules

#### └─ μ 5.2.3 — Staging overlay

**📂 FILES**: `infra/k8s/overlays/staging/`

**Instructions**:
- Lower replicas (1 each), smaller resources
- Staging-specific endpoints

**✅ VERIFY**:
```bash
cd infra/k8s
kustomize build overlays/production | kubectl apply --dry-run=client -f -
echo "Manifests valid"
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "infra(k8s): Kubernetes manifests with Kustomize overlays

- Base manifests for all application components
- HPA, PDB, NetworkPolicies for production readiness
- PgBouncer sidecar for connection pooling
- External Secrets Operator integration
- Staging and production overlays"
```

---

### 🤖 TASK 5.3 — Performance Testing

> **Context**: Load testing to verify performance targets.
> **🔗 DEPENDS**: TASK 2.1, TASK 3.3
> **📖 REF**: `plans/TESTING.md` — Performance section

#### └─ μ 5.3.1 — Locust load test scenarios

**📂 FILES**: `backend/tests/performance/locustfile.py`

**Instructions**:
- Scenarios:
  - Ticket CRUD: create, list, update, comment (60% of traffic)
  - AI chat: send message, receive response (20% of traffic)
  - KB browsing: list articles, read article (15% of traffic)
  - Dashboard: load metrics (5% of traffic)
- Targets:
  - Ticket list: < 200ms p95
  - Ticket create: < 300ms p95
  - AI response: < 3s p95
  - Dashboard: < 500ms p95
  - 99.9% uptime under 1000 concurrent users

**✅ VERIFY**:
```bash
cd backend/tests/performance
locust --headless -u 100 -r 10 --run-time 5m --host http://localhost:8000
# Check: all p95 latencies within targets, 0% error rate
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "test(perf): Locust load testing with latency targets

- 4 traffic scenarios weighted by real-world distribution
- p95 latency targets for all major endpoints
- Concurrent user simulation up to 1000 users"
```

---

### 🤖 TASK 5.4 — Security Audit & Hardening

> **Context**: Security review and hardening before production launch.
> **🔗 DEPENDS**: All Phase 1-4 tasks

#### └─ μ 5.4.1 — Security test suite

**📂 FILES**: `backend/tests/security/`

**Instructions**:
- `test_auth_attacks.py`: brute force protection (rate limit), token theft (refresh rotation), session fixation
- `test_rbac.py`: test every endpoint with every role, verify 403 on unauthorized
- `test_injection.py`: SQL injection (parameterized queries), XSS (input sanitization), CSRF protection
- `test_rls.py`: attempt cross-tenant access via direct DB, API, and forged tokens

#### └─ μ 5.4.2 — Dependency scanning and headers

**Instructions**:
- Run: `pip audit`, `npm audit`
- Add security headers middleware: HSTS, CSP, X-Content-Type-Options, X-Frame-Options
- Enable WAF rules in CloudFront (Terraform module addition)
- API rate limiting: 100 req/min per user, 1000 req/min per tenant

**✅ VERIFY**:
```bash
cd backend && pytest tests/security/ -v
pip audit
cd ../frontend && npm audit
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "security: audit and hardening for production

- Security test suite: auth attacks, RBAC, injection, RLS
- Security headers: HSTS, CSP, X-Content-Type-Options
- Dependency vulnerability scanning
- API rate limiting per user and tenant"
```

---

### 🤖 TASK 5.5 — Monitoring & Observability

> **Context**: Logging, metrics, alerts for production.
> **🔗 DEPENDS**: TASK 5.1, TASK 5.2
> **📖 REF**: `plans/DEVOPS.md` — Monitoring section

#### └─ μ 5.5.1 — Structured logging

**📂 FILES**: `backend/app/middleware/logging.py`

**Instructions**:
- JSON structured logging: request_id, tenant_id, user_id, method, path, status, latency, timestamp
- Log to stdout (captured by CloudWatch via Fluent Bit)
- Correlation ID propagation across async tasks

#### └─ μ 5.5.2 — Prometheus metrics endpoint

**📂 FILES**: `backend/app/metrics.py`

**Instructions**:
- `/metrics` endpoint (Prometheus format)
- Metrics: request_duration_seconds, requests_total, active_connections, ticket_created_total, ai_response_duration_seconds, sla_breach_total, celery_task_duration_seconds

#### └─ μ 5.5.3 — Sentry error tracking

**Instructions**:
- Install `sentry-sdk[fastapi]`
- Configure with DSN from env var
- Capture unhandled exceptions, add user context (tenant_id, user_id)
- Source maps for frontend

#### └─ μ 5.5.4 — CloudWatch alarms (Terraform)

**📂 FILES**: Add to Terraform

**Instructions**:
- Alarms: API 5xx > 1%, API p95 > 2s, RDS CPU > 80%, Redis memory > 80%, EKS node count = 0, SLA breach rate > 10%
- SNS topic → email notification

**📝 COMMIT**:
```bash
git add -A
git commit -m "ops(monitoring): structured logging, Prometheus metrics, Sentry, CloudWatch alarms

- JSON structured logging with correlation IDs
- Prometheus metrics for all key application metrics
- Sentry error tracking with tenant/user context
- CloudWatch alarms with SNS email notifications"
```

---

### 🤖 TASK 5.6 — Documentation & Launch Checklist

> **Context**: Final documentation and launch preparation.
> **🔗 DEPENDS**: All previous tasks

#### └─ μ 5.6.1 — API documentation (OpenAPI)

**Instructions**:
- Verify FastAPI auto-generated OpenAPI spec at `/docs`
- Add docstrings to all endpoints with examples
- Generate Redoc static page at `/redoc`

#### └─ μ 5.6.2 — Deployment runbook

**📂 FILES**: `docs/RUNBOOK.md`

**Instructions**:
- How to deploy (automated via CI/CD)
- How to rollback (kubectl rollout undo)
- How to scale (HPA config + manual override)
- Database migration procedure
- Incident response playbook
- On-call rotation setup

#### └─ μ 5.6.3 — User documentation

**📂 FILES**: `docs/USER_GUIDE.md`

**Instructions**:
- Getting started guide for each role (admin, agent, customer)
- Feature walkthroughs with screenshots
- FAQ

#### └─ μ 5.6.4 — Launch checklist

**📂 FILES**: `docs/LAUNCH_CHECKLIST.md`

**Instructions**:
```
[ ] All tests passing (CI green)
[ ] Security audit complete
[ ] Performance targets met
[ ] Terraform infrastructure provisioned
[ ] K8s manifests deployed to staging
[ ] Staging smoke tests passing
[ ] DNS configured (domain → CloudFront)
[ ] SSL certificate active
[ ] Stripe webhooks verified in production
[ ] SES domain verified, out of sandbox
[ ] Monitoring alarms configured
[ ] Sentry capturing errors
[ ] Backup/restore tested
[ ] Runbook reviewed by team
[ ] Production deploy via CI/CD
```

**📝 COMMIT**:
```bash
git add -A
git commit -m "docs: API docs, deployment runbook, user guide, launch checklist

- OpenAPI docs with examples for all endpoints
- Deployment runbook with rollback and scaling procedures
- User guide for all roles
- Launch checklist for production readiness"
```

---

### 🧑 HUMAN ACTION REQUIRED — Production Launch

> **⏰ WHEN**: After ALL tasks complete and launch checklist is green
> **WHAT YOU NEED TO DO**:
> 1. Run through `docs/LAUNCH_CHECKLIST.md` — check every box
> 2. Deploy to staging: merge to `develop` → auto-deploys
> 3. Run staging smoke tests manually
> 4. Configure DNS: point domain to CloudFront distribution
> 5. Take SES out of sandbox mode (AWS Support request)
> 6. Switch Stripe from test mode to live mode
> 7. Deploy to production: merge `develop` → `main`, approve the deploy in GitHub Actions
> 8. Verify production: health check, create test tenant, send test ticket
> 9. 🎉 You're live!

---

## 🧑 Human Interaction Points (AWS & Secrets) — Summary

| # | When | Action | Estimated Time |
|---|------|--------|----------------|
| 1 | Before Phase 4 | Stripe account + products + API keys | 30 min |
| 2 | Before Phase 5 | AWS account + IAM + CLI setup | 30 min |
| 3 | Before Phase 5 | Domain + SSL certificate | 15 min |
| 4 | Before Phase 5 | Terraform state backend (S3 + DynamoDB) | 10 min |
| 5 | Before Phase 5 | ECR repositories | 5 min |
| 6 | Before Phase 5 | Secrets in AWS Secrets Manager | 10 min |
| 7 | Before Phase 5 | GitHub repo secrets | 10 min |
| 8 | Before Phase 5 | Anthropic API key (production) | 5 min |
| 9 | During Phase 5 | Review + apply `terraform plan` | 20 min |
| 10 | After all tasks | Production launch sequence | 60 min |

**Total human time: ~3-4 hours** (spread across the project)

---

## Appendix: Task Dependency Graph

```
PHASE 0: Setup
  0.1 Repo Structure ──────┬──────────────────────────┐
  0.2 Docker Dev ←── 0.1   │                          │
  0.3 CI Pipeline ←── 0.1  │                          │
                            │                          │
PHASE 1: Foundation         │                          │
  1.1 Database/RLS ←── 0.2 ┘                          │
  1.2 Auth ←── 1.1                                     │
  1.3 Frontend Shell ←── 0.1 + 1.2                     │
  1.4 Tenant API ←── 1.1 + 1.2                        │
                                                       │
PHASE 2: Core                                          │
  2.1 Tickets ←── 1.1 + 1.2                           │
  2.2 SLA Engine ←── 2.1                               │
  2.3 Notifications ←── 2.1                            │
  2.4 Dashboard ←── 2.1 + 2.2                         │
                                                       │
PHASE 3: AI                                            │
  3.1 Knowledge Base ←── 1.1 + 1.2                    │
  3.2 FAISS Vectors ←── 3.1                            │
  3.3 Claude AI Agent ←── 3.2 + 2.1                   │
  3.4 Duplicates/Escalation ←── 3.2 + 2.1             │
                                                       │
  🧑 Stripe Setup (before Phase 4)                    │
                                                       │
PHASE 4: Monetization                                  │
  4.1 Billing ←── 1.4 + 🧑 Stripe                    │
  4.2 Admin Portal ←── 1.2 + 1.4 + 4.1               │
                                                       │
  🧑 AWS Setup (before Phase 5)                       │
                                                       │
PHASE 5: Production                                    │
  5.1 Terraform ←── 🧑 AWS ─────────────────────────┘
  🧑 Terraform Apply
  5.2 K8s Manifests ←── 5.1
  5.3 Perf Testing ←── 2.1 + 3.3
  5.4 Security Audit ←── All Phase 1-4
  5.5 Monitoring ←── 5.1 + 5.2
  5.6 Docs & Launch ←── ALL
  🧑 Production Launch
```

---

## Task Count Summary

| Phase | Tasks | Micro-tasks | Commits |
|-------|-------|-------------|---------|
| Phase 0 — Setup | 3 | 10 | 3 |
| Phase 1 — Foundation | 4 | 16 | 4 |
| Phase 2 — Core | 4 | 10 | 4 |
| Phase 3 — AI | 4 | 11 | 4 |
| Phase 4 — Monetization | 2 | 8 | 2 |
| Phase 5 — Production | 6 | 13 | 6 |
| **TOTAL** | **23 tasks** | **68 micro-tasks** | **23 commits** |
| 🧑 Human actions | **4 interaction points** | | |
