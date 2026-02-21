# AI-Powered IT ServiceDesk SaaS

A multi-tenant, AI-powered IT ticket management system built with FastAPI, React, PostgreSQL, and Claude AI.

## Tech Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy (async), PostgreSQL 16, Redis, Celery
- **Frontend**: React 18, TypeScript, Vite, TailwindCSS 3, Zustand, TanStack Query v5
- **AI**: Claude Haiku (Anthropic), FAISS vector search
- **Infrastructure**: Docker, Kubernetes (EKS), Terraform, AWS

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.12+
- Node.js 20+

### Development

```bash
cp .env.example infra/docker/.env.dev
make docker-up
# API: http://localhost:8000
# Frontend: http://localhost:3000
# API Docs: http://localhost:8000/docs
# Mailhog: http://localhost:8025
# Flower: http://localhost:5555
```

### Testing

```bash
make test
```
