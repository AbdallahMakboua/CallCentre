# AI-Powered IT ServiceDesk SaaS — DevOps Architecture

> Version 1.0 | Docker, Kubernetes, Terraform & CI/CD Plan | Pre-Implementation

---

## Table of Contents

1. [DevOps Philosophy](#1-devops-philosophy)
2. [Local Development — Docker Compose](#2-local-development--docker-compose)
3. [Container Strategy](#3-container-strategy)
4. [Kubernetes Architecture](#4-kubernetes-architecture)
5. [Terraform Infrastructure as Code](#5-terraform-infrastructure-as-code)
6. [CI/CD Pipeline](#6-cicd-pipeline)
7. [Environment Strategy](#7-environment-strategy)
8. [Monitoring and Observability](#8-monitoring-and-observability)
9. [Secrets Management](#9-secrets-management)
10. [Disaster Recovery](#10-disaster-recovery)
11. [Cost Estimation](#11-cost-estimation)

---

## 1. DevOps Philosophy

| Principle | Implementation |
|---|---|
| **Infrastructure as Code** | Everything in Git. No manual AWS console changes. Terraform for infra, Kustomize for K8s. |
| **Immutable Infrastructure** | Containers are built once, promoted through environments. No patching running containers. |
| **GitOps** | Deployment state matches Git state. Merge to main = deploy to staging. Tag = deploy to production. |
| **Zero-Downtime Deploys** | Rolling updates with health checks. Database migrations are backward-compatible. |
| **Environment Parity** | Dev, staging, and production use the same container images. Only config differs. |
| **Shift Left Security** | Security scanning in CI. Dependency audits. Image vulnerability scanning. No secrets in code. |

---

## 2. Local Development — Docker Compose

### 2.1 docker-compose.yml Architecture

```mermaid
graph TD
    subgraph Docker Compose - Local Dev
        NGINX[Nginx Reverse Proxy :80]
        API[FastAPI App :8000]
        FRONTEND[Vite Dev Server :3000]
        WORKER[Celery Worker]
        BEAT[Celery Beat]
        FLOWER[Flower Monitor :5555]
        PG[(PostgreSQL :5432)]
        REDIS[(Redis :6379)]
        MAILHOG[Mailhog :8025]
    end

    NGINX --> API
    NGINX --> FRONTEND
    API --> PG
    API --> REDIS
    WORKER --> PG
    WORKER --> REDIS
    WORKER --> MAILHOG
    BEAT --> REDIS
    FLOWER --> REDIS
```

### 2.2 Docker Compose Definition

```yaml
# infrastructure/docker-compose.yml

version: "3.9"

services:
  # ─── Backend API ───────────────────────────────────────
  api:
    build:
      context: ../backend
      dockerfile: Dockerfile
      target: development
    command: >
      uvicorn app.main:app 
      --host 0.0.0.0 --port 8000 
      --reload --reload-dir app
    volumes:
      - ../backend/app:/code/app
      - ../backend/tests:/code/tests
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+asyncpg://servicedesk:servicedesk@postgres:5432/servicedesk
      - REDIS_URL=redis://redis:6379/0
      - CELERY_BROKER_URL=redis://redis:6379/1
      - SECRET_KEY=dev-secret-key-change-in-production
      - ENVIRONMENT=development
      - CORS_ORIGINS=http://localhost:3000
      - AWS_SES_ENDPOINT=http://mailhog:1025
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

  # ─── Celery Worker ─────────────────────────────────────
  worker:
    build:
      context: ../backend
      dockerfile: Dockerfile
      target: development
    command: >
      celery -A app.celery_app worker 
      --loglevel=info --concurrency=2
    volumes:
      - ../backend/app:/code/app
    environment:
      - DATABASE_URL=postgresql+asyncpg://servicedesk:servicedesk@postgres:5432/servicedesk
      - REDIS_URL=redis://redis:6379/0
      - CELERY_BROKER_URL=redis://redis:6379/1
      - SECRET_KEY=dev-secret-key-change-in-production
      - ENVIRONMENT=development
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

  # ─── Celery Beat Scheduler ─────────────────────────────
  beat:
    build:
      context: ../backend
      dockerfile: Dockerfile
      target: development
    command: >
      celery -A app.celery_app beat 
      --loglevel=info
    volumes:
      - ../backend/app:/code/app
    environment:
      - CELERY_BROKER_URL=redis://redis:6379/1
    depends_on:
      redis:
        condition: service_healthy

  # ─── Flower (Celery Monitor) ───────────────────────────
  flower:
    build:
      context: ../backend
      dockerfile: Dockerfile
      target: development
    command: >
      celery -A app.celery_app flower 
      --port=5555
    ports:
      - "5555:5555"
    environment:
      - CELERY_BROKER_URL=redis://redis:6379/1
    depends_on:
      redis:
        condition: service_healthy

  # ─── Frontend Dev Server ───────────────────────────────
  frontend:
    build:
      context: ../frontend
      dockerfile: Dockerfile
      target: development
    command: npm run dev -- --host 0.0.0.0
    volumes:
      - ../frontend/src:/code/src
      - ../frontend/public:/code/public
    ports:
      - "3000:3000"
    environment:
      - VITE_API_URL=http://localhost:8000

  # ─── PostgreSQL ────────────────────────────────────────
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: servicedesk
      POSTGRES_USER: servicedesk
      POSTGRES_PASSWORD: servicedesk
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init-db.sql:/docker-entrypoint-initdb.d/init.sql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U servicedesk"]
      interval: 5s
      timeout: 5s
      retries: 5

  # ─── Redis ─────────────────────────────────────────────
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 5s
      retries: 5

  # ─── Mailhog (Email Testing) ──────────────────────────
  mailhog:
    image: mailhog/mailhog
    ports:
      - "1025:1025"   # SMTP
      - "8025:8025"   # Web UI

volumes:
  postgres_data:
  redis_data:
```

### 2.3 Database Initialization Script

```sql
-- infrastructure/init-db.sql
-- Runs on first postgres start

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Create test database for integration tests
CREATE DATABASE servicedesk_test;
GRANT ALL PRIVILEGES ON DATABASE servicedesk_test TO servicedesk;
```

### 2.4 Developer Workflow Commands

```makefile
# Makefile at project root

.PHONY: up down restart logs test migrate seed

# Start all services
up:
	docker compose -f infrastructure/docker-compose.yml up -d

# Stop all services
down:
	docker compose -f infrastructure/docker-compose.yml down

# Restart specific service
restart:
	docker compose -f infrastructure/docker-compose.yml restart $(service)

# View logs
logs:
	docker compose -f infrastructure/docker-compose.yml logs -f $(service)

# Run backend tests
test:
	docker compose -f infrastructure/docker-compose.yml exec api pytest -v

# Run tests with coverage
test-cov:
	docker compose -f infrastructure/docker-compose.yml exec api pytest --cov=app --cov-report=html

# Run database migrations
migrate:
	docker compose -f infrastructure/docker-compose.yml exec api alembic upgrade head

# Create new migration
migration:
	docker compose -f infrastructure/docker-compose.yml exec api alembic revision --autogenerate -m "$(message)"

# Seed development data
seed:
	docker compose -f infrastructure/docker-compose.yml exec api python -m scripts.seed_data

# Lint and format
lint:
	docker compose -f infrastructure/docker-compose.yml exec api ruff check app/ tests/
	docker compose -f infrastructure/docker-compose.yml exec api mypy app/

# Format code
format:
	docker compose -f infrastructure/docker-compose.yml exec api ruff format app/ tests/

# Full reset: nuke volumes and rebuild
reset:
	docker compose -f infrastructure/docker-compose.yml down -v
	docker compose -f infrastructure/docker-compose.yml up -d --build
```

---

## 3. Container Strategy

### 3.1 Backend Dockerfile

```dockerfile
# backend/Dockerfile

# ─── Stage 1: Base ───────────────────────────────────────
FROM python:3.12-slim AS base

WORKDIR /code

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

COPY . .

# ─── Stage 2: Development ────────────────────────────────
FROM base AS development

RUN pip install --no-cache-dir ".[dev]"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ─── Stage 3: Production ─────────────────────────────────
FROM base AS production

RUN adduser --disabled-password --no-create-home appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8000/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

### 3.2 Frontend Dockerfile

```dockerfile
# frontend/Dockerfile

# ─── Stage 1: Dependencies ───────────────────────────────
FROM node:20-alpine AS deps

WORKDIR /code
COPY package.json package-lock.json ./
RUN npm ci

# ─── Stage 2: Development ────────────────────────────────
FROM deps AS development

COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

# ─── Stage 3: Build ──────────────────────────────────────
FROM deps AS build

COPY . .
RUN npm run build

# ─── Stage 4: Production (Nginx) ─────────────────────────
FROM nginx:alpine AS production

COPY --from=build /code/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -qO- http://localhost/health || exit 1
```

### 3.3 Image Tagging Strategy

```
Registry: AWS ECR

Tag Format:
├── Development: {service}:dev-{short-sha}
├── Staging:     {service}:staging-{short-sha}
├── Production:  {service}:v{semver}
└── Latest:      {service}:latest (always points to last production)

Examples:
├── servicedesk-api:dev-abc123f
├── servicedesk-api:staging-abc123f
├── servicedesk-api:v1.2.3
├── servicedesk-frontend:v1.2.3
└── servicedesk-worker:v1.2.3
```

### 3.4 Image Security

- Base images pinned to specific versions (no `latest`)
- Non-root user in production images
- No secrets baked into images
- Multi-stage builds minimize attack surface
- Trivy vulnerability scanning in CI
- Images signed with cosign

---

## 4. Kubernetes Architecture

### 4.1 Cluster Layout

```mermaid
graph TB
    subgraph EKS Cluster
        subgraph Namespace: servicedesk-staging
            S_API[API Deployment x2]
            S_WORKER[Worker Deployment x2]
            S_BEAT[Beat Deployment x1]
        end

        subgraph Namespace: servicedesk-production
            P_API[API Deployment x3-10]
            P_WORKER[Worker Deployment x3-8]
            P_BEAT[Beat Deployment x1]
        end

        subgraph Namespace: monitoring
            PROM[Prometheus]
            GRAF[Grafana]
        end

        subgraph Namespace: ingress
            ALB_CTRL[AWS ALB Controller]
        end
    end
```

### 4.2 Kustomize Structure

```
infrastructure/k8s/
├── base/
│   ├── kustomization.yaml
│   ├── namespace.yaml
│   ├── api/
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── hpa.yaml
│   ├── worker/
│   │   ├── deployment.yaml
│   │   └── hpa.yaml
│   ├── beat/
│   │   └── deployment.yaml
│   ├── configmap.yaml
│   ├── secrets.yaml          # ExternalSecret references
│   ├── ingress.yaml
│   ├── network-policies.yaml
│   └── pdb.yaml
├── overlays/
│   ├── staging/
│   │   ├── kustomization.yaml
│   │   ├── patches/
│   │   │   ├── api-replicas.yaml
│   │   │   └── resource-limits.yaml
│   │   └── configmap-patch.yaml
│   └── production/
│       ├── kustomization.yaml
│       ├── patches/
│       │   ├── api-replicas.yaml
│       │   ├── resource-limits.yaml
│       │   └── hpa-scaling.yaml
│       └── configmap-patch.yaml
```

### 4.3 API Deployment

```yaml
# infrastructure/k8s/base/api/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: servicedesk-api
  labels:
    app: servicedesk
    component: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: servicedesk
      component: api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: servicedesk
        component: api
    spec:
      serviceAccountName: servicedesk-api
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: servicedesk-api:latest  # Overridden per env
          ports:
            - containerPort: 8000
              protocol: TCP
          resources:
            requests:
              memory: "512Mi"
              cpu: "250m"
            limits:
              memory: "1Gi"
              cpu: "500m"
          envFrom:
            - configMapRef:
                name: servicedesk-config
            - secretRef:
                name: servicedesk-secrets
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 15
            periodSeconds: 20
            timeoutSeconds: 5
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
        # PgBouncer sidecar for connection pooling
        - name: pgbouncer
          image: edoburu/pgbouncer:1.21.0
          ports:
            - containerPort: 5432
          resources:
            requests:
              memory: "64Mi"
              cpu: "50m"
            limits:
              memory: "128Mi"
              cpu: "100m"
          envFrom:
            - secretRef:
                name: pgbouncer-config
```

### 4.4 Horizontal Pod Autoscaler

```yaml
# infrastructure/k8s/base/api/hpa.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: servicedesk-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: servicedesk-api
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 60
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 1
          periodSeconds: 120
```

### 4.5 Worker Deployment

```yaml
# infrastructure/k8s/base/worker/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: servicedesk-worker
  labels:
    app: servicedesk
    component: worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: servicedesk
      component: worker
  template:
    spec:
      containers:
        - name: worker
          image: servicedesk-api:latest  # Same image, different command
          command:
            - celery
            - -A
            - app.celery_app
            - worker
            - --loglevel=info
            - --concurrency=4
          resources:
            requests:
              memory: "1Gi"
              cpu: "500m"
            limits:
              memory: "2Gi"
              cpu: "1000m"
          envFrom:
            - configMapRef:
                name: servicedesk-config
            - secretRef:
                name: servicedesk-secrets
          livenessProbe:
            exec:
              command:
                - celery
                - -A
                - app.celery_app
                - inspect
                - ping
            initialDelaySeconds: 30
            periodSeconds: 60
            timeoutSeconds: 10
```

### 4.6 Network Policies

```yaml
# infrastructure/k8s/base/network-policies.yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-network-policy
spec:
  podSelector:
    matchLabels:
      component: api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: ingress
      ports:
        - port: 8000
  egress:
    # Allow DNS
    - to: []
      ports:
        - port: 53
          protocol: UDP
    # Allow PostgreSQL (RDS)
    - to:
        - ipBlock:
            cidr: 10.0.0.0/16  # VPC CIDR
      ports:
        - port: 5432
    # Allow Redis (ElastiCache)
    - to:
        - ipBlock:
            cidr: 10.0.0.0/16
      ports:
        - port: 6379
    # Allow external HTTPS (Claude API, Stripe)
    - to: []
      ports:
        - port: 443
```

### 4.7 Pod Disruption Budget

```yaml
# infrastructure/k8s/base/pdb.yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: servicedesk-api-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: servicedesk
      component: api
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: servicedesk-worker-pdb
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: servicedesk
      component: worker
```

### 4.8 Ingress

```yaml
# infrastructure/k8s/base/ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: servicedesk-ingress
  annotations:
    kubernetes.io/ingress.class: alb
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/certificate-arn: ${ACM_CERT_ARN}
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
    alb.ingress.kubernetes.io/ssl-redirect: "443"
    alb.ingress.kubernetes.io/healthcheck-path: /health
spec:
  rules:
    - host: api.servicedesk.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: servicedesk-api
                port:
                  number: 8000
```

---

## 5. Terraform Infrastructure as Code

### 5.1 Module Structure

```
infrastructure/terraform/
├── main.tf                    # Root module - orchestrates all modules
├── variables.tf               # Input variables
├── outputs.tf                 # Output values
├── providers.tf               # AWS provider config
├── backend.tf                 # S3 remote state backend
├── versions.tf                # Terraform version constraints
├── modules/
│   ├── vpc/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── eks/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── rds/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── elasticache/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── s3/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── cloudfront/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── ses/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── secrets/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── iam/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── environments/
│   ├── staging.tfvars
│   └── production.tfvars
```

### 5.2 VPC Module

```hcl
# infrastructure/terraform/modules/vpc/main.tf

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "${var.project}-${var.environment}-vpc"
    Environment = var.environment
    Project     = var.project
  }
}

# Public Subnets (2 AZs for ALB)
resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, count.index)
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = true

  tags = {
    Name = "${var.project}-${var.environment}-public-${count.index}"
    "kubernetes.io/role/elb" = "1"
  }
}

# Private Subnets (2 AZs for EKS, RDS, ElastiCache)
resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.vpc_cidr, 8, count.index + 10)
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = {
    Name = "${var.project}-${var.environment}-private-${count.index}"
    "kubernetes.io/role/internal-elb" = "1"
  }
}

# Internet Gateway
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id
}

# NAT Gateway (for private subnet outbound)
resource "aws_eip" "nat" {
  domain = "vpc"
}

resource "aws_nat_gateway" "main" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public[0].id
}

# Route Tables
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main.id
  }
}
```

### 5.3 EKS Module

```hcl
# infrastructure/terraform/modules/eks/main.tf

resource "aws_eks_cluster" "main" {
  name     = "${var.project}-${var.environment}"
  role_arn = aws_iam_role.eks_cluster.arn
  version  = "1.29"

  vpc_config {
    subnet_ids              = var.private_subnet_ids
    endpoint_private_access = true
    endpoint_public_access  = true
    security_group_ids      = [aws_security_group.eks_cluster.id]
  }

  encryption_config {
    provider {
      key_arn = aws_kms_key.eks.arn
    }
    resources = ["secrets"]
  }

  enabled_cluster_log_types = [
    "api", "audit", "authenticator", "controllerManager", "scheduler"
  ]
}

resource "aws_eks_node_group" "main" {
  cluster_name    = aws_eks_cluster.main.name
  node_group_name = "${var.project}-${var.environment}-workers"
  node_role_arn   = aws_iam_role.eks_nodes.arn
  subnet_ids      = var.private_subnet_ids

  instance_types = var.node_instance_types
  capacity_type  = "ON_DEMAND"

  scaling_config {
    desired_size = var.node_desired_size
    min_size     = var.node_min_size
    max_size     = var.node_max_size
  }

  update_config {
    max_unavailable = 1
  }

  labels = {
    Environment = var.environment
    Project     = var.project
  }
}
```

### 5.4 RDS Module

```hcl
# infrastructure/terraform/modules/rds/main.tf

resource "aws_db_subnet_group" "main" {
  name       = "${var.project}-${var.environment}"
  subnet_ids = var.private_subnet_ids
}

resource "aws_db_instance" "main" {
  identifier     = "${var.project}-${var.environment}"
  engine         = "postgres"
  engine_version = "16.1"
  instance_class = var.instance_class  # db.r6g.xlarge for production
  
  allocated_storage     = var.allocated_storage
  max_allocated_storage = var.max_allocated_storage
  storage_type          = "gp3"
  storage_encrypted     = true
  kms_key_id           = aws_kms_key.rds.arn
  
  db_name  = "servicedesk"
  username = "servicedesk_admin"
  password = random_password.db_password.result

  multi_az               = var.environment == "production" ? true : false
  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.rds.id]

  backup_retention_period = var.environment == "production" ? 30 : 7
  backup_window          = "03:00-04:00"
  maintenance_window     = "Mon:04:00-Mon:05:00"
  
  deletion_protection = var.environment == "production" ? true : false
  skip_final_snapshot = var.environment == "production" ? false : true
  
  performance_insights_enabled = true
  monitoring_interval         = 60
  monitoring_role_arn         = aws_iam_role.rds_monitoring.arn

  parameter_group_name = aws_db_parameter_group.main.name

  tags = {
    Environment = var.environment
    Project     = var.project
  }
}

resource "aws_db_parameter_group" "main" {
  family = "postgres16"
  name   = "${var.project}-${var.environment}"

  parameter {
    name  = "shared_preload_libraries"
    value = "pg_stat_statements"
  }

  parameter {
    name  = "log_min_duration_statement"
    value = "1000"  # Log queries taking > 1s
  }

  parameter {
    name  = "max_connections"
    value = "200"
  }
}

# Store password in Secrets Manager
resource "aws_secretsmanager_secret" "db_password" {
  name = "${var.project}/${var.environment}/db-password"
}

resource "aws_secretsmanager_secret_version" "db_password" {
  secret_id     = aws_secretsmanager_secret.db_password.id
  secret_string = random_password.db_password.result
}
```

### 5.5 ElastiCache Module

```hcl
# infrastructure/terraform/modules/elasticache/main.tf

resource "aws_elasticache_subnet_group" "main" {
  name       = "${var.project}-${var.environment}"
  subnet_ids = var.private_subnet_ids
}

resource "aws_elasticache_replication_group" "main" {
  replication_group_id = "${var.project}-${var.environment}"
  description          = "ServiceDesk Redis cluster"
  
  node_type            = var.node_type  # cache.r6g.large for production
  num_cache_clusters   = var.environment == "production" ? 2 : 1
  
  engine               = "redis"
  engine_version       = "7.0"
  port                 = 6379
  parameter_group_name = "default.redis7"
  
  subnet_group_name    = aws_elasticache_subnet_group.main.name
  security_group_ids   = [aws_security_group.redis.id]
  
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  
  automatic_failover_enabled = var.environment == "production" ? true : false
  
  snapshot_retention_limit = var.environment == "production" ? 7 : 1
  snapshot_window         = "05:00-06:00"
  maintenance_window      = "Mon:06:00-Mon:07:00"

  tags = {
    Environment = var.environment
    Project     = var.project
  }
}
```

### 5.6 S3 and CloudFront Modules

```hcl
# infrastructure/terraform/modules/s3/main.tf

# Static frontend hosting
resource "aws_s3_bucket" "frontend" {
  bucket = "${var.project}-${var.environment}-frontend"
}

resource "aws_s3_bucket_public_access_block" "frontend" {
  bucket = aws_s3_bucket.frontend.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# File uploads
resource "aws_s3_bucket" "uploads" {
  bucket = "${var.project}-${var.environment}-uploads"
}

resource "aws_s3_bucket_versioning" "uploads" {
  bucket = aws_s3_bucket.uploads.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "uploads" {
  bucket = aws_s3_bucket.uploads.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  rule {
    id     = "archive-old-uploads"
    status = "Enabled"

    transition {
      days          = 90
      storage_class = "GLACIER"
    }
  }
}

# FAISS indexes
resource "aws_s3_bucket" "faiss" {
  bucket = "${var.project}-${var.environment}-faiss-indexes"
}
```

### 5.7 Environment Variables

```hcl
# infrastructure/terraform/environments/staging.tfvars

project     = "servicedesk"
environment = "staging"
region      = "us-east-1"

# VPC
vpc_cidr = "10.0.0.0/16"

# EKS
node_instance_types = ["t3.large"]
node_desired_size   = 2
node_min_size       = 2
node_max_size       = 4

# RDS
rds_instance_class     = "db.t3.large"
rds_allocated_storage  = 100
rds_max_allocated_storage = 200

# ElastiCache
redis_node_type = "cache.t3.medium"
```

```hcl
# infrastructure/terraform/environments/production.tfvars

project     = "servicedesk"
environment = "production"
region      = "us-east-1"

# VPC
vpc_cidr = "10.1.0.0/16"

# EKS
node_instance_types = ["r6g.xlarge"]
node_desired_size   = 3
node_min_size       = 3
node_max_size       = 10

# RDS
rds_instance_class     = "db.r6g.xlarge"
rds_allocated_storage  = 500
rds_max_allocated_storage = 2000

# ElastiCache
redis_node_type = "cache.r6g.large"
```

### 5.8 Remote State

```hcl
# infrastructure/terraform/backend.tf

terraform {
  backend "s3" {
    bucket         = "servicedesk-terraform-state"
    key            = "infrastructure/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "servicedesk-terraform-locks"
    encrypt        = true
  }
}
```

---

## 6. CI/CD Pipeline

### 6.1 Pipeline Overview

```mermaid
graph TD
    PUSH[Git Push to any branch] --> CI[CI Pipeline]

    CI --> LINT[Lint + Type Check]
    CI --> TEST[Run Tests]
    CI --> SCAN[Security Scan]

    LINT --> GATE{All Pass?}
    TEST --> GATE
    SCAN --> GATE

    GATE -->|No| FAIL[❌ Block PR]
    GATE -->|Yes| BUILD[Build Docker Images]

    BUILD --> PUSH_ECR[Push to ECR]

    PUSH_ECR --> DEP_STAGING{Merge to main?}
    DEP_STAGING -->|Yes| STAGING[Deploy to Staging]
    STAGING --> SMOKE[Smoke Tests on Staging]

    SMOKE --> TAG{Git Tag v*?}
    TAG -->|Yes| APPROVE[Manual Approval]
    APPROVE --> PROD[Deploy to Production]
    PROD --> VERIFY[Post-Deploy Verification]
```

### 6.2 CI Workflow

```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main, "feature/**", "fix/**"]
  pull_request:
    branches: [main]

env:
  PYTHON_VERSION: "3.12"
  NODE_VERSION: "20"

jobs:
  # ─── Backend Lint ──────────────────────────────────────
  backend-lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
      - name: Install dependencies
        run: |
          cd backend
          pip install ".[dev]"
      - name: Ruff lint
        run: cd backend && ruff check app/ tests/
      - name: Ruff format check
        run: cd backend && ruff format --check app/ tests/
      - name: Mypy type check
        run: cd backend && mypy app/

  # ─── Frontend Lint ─────────────────────────────────────
  frontend-lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - name: Install dependencies
        run: cd frontend && npm ci
      - name: ESLint
        run: cd frontend && npm run lint
      - name: TypeScript check
        run: cd frontend && npx tsc --noEmit

  # ─── Backend Tests ─────────────────────────────────────
  backend-tests:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: servicedesk_test
          POSTGRES_USER: test
          POSTGRES_PASSWORD: test
        ports:
          - 5432:5432
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      redis:
        image: redis:7
        ports:
          - 6379:6379
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
      - name: Install dependencies
        run: |
          cd backend
          pip install ".[dev]"
      - name: Run tests with coverage
        env:
          DATABASE_URL: postgresql+asyncpg://test:test@localhost:5432/servicedesk_test
          REDIS_URL: redis://localhost:6379/0
          SECRET_KEY: test-secret-key
          ENVIRONMENT: test
        run: |
          cd backend
          pytest --cov=app --cov-report=xml --cov-fail-under=80 -v
      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v4
        with:
          file: backend/coverage.xml
          flags: backend

  # ─── Frontend Tests ────────────────────────────────────
  frontend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - name: Install dependencies
        run: cd frontend && npm ci
      - name: Run tests with coverage
        run: cd frontend && npm run test -- --coverage --run
      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v4
        with:
          file: frontend/coverage/lcov.info
          flags: frontend

  # ─── Security Scan ─────────────────────────────────────
  security-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run Trivy vulnerability scanner
        uses: aquasecurity/trivy-action@master
        with:
          scan-type: fs
          scan-ref: .
          severity: CRITICAL,HIGH
          exit-code: 1
      - name: Python security scan (Bandit)
        run: |
          pip install bandit
          cd backend && bandit -r app/ -ll
      - name: NPM audit
        run: cd frontend && npm audit --audit-level=high

  # ─── Build Images ──────────────────────────────────────
  build:
    needs: [backend-lint, frontend-lint, backend-tests, frontend-tests, security-scan]
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    permissions:
      id-token: write
      contents: read

    steps:
      - uses: actions/checkout@v4
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
          aws-region: us-east-1

      - name: Login to Amazon ECR
        id: ecr-login
        uses: aws-actions/amazon-ecr-login@v2

      - name: Build and push API image
        run: |
          docker build -t ${{ steps.ecr-login.outputs.registry }}/servicedesk-api:${{ github.sha }} \
            --target production \
            backend/
          docker push ${{ steps.ecr-login.outputs.registry }}/servicedesk-api:${{ github.sha }}

      - name: Build and push Frontend image
        run: |
          docker build -t ${{ steps.ecr-login.outputs.registry }}/servicedesk-frontend:${{ github.sha }} \
            --target production \
            frontend/
          docker push ${{ steps.ecr-login.outputs.registry }}/servicedesk-frontend:${{ github.sha }}
```

### 6.3 Staging Deployment Workflow

```yaml
# .github/workflows/cd-staging.yml
name: Deploy to Staging

on:
  push:
    branches: [main]

jobs:
  deploy-staging:
    runs-on: ubuntu-latest
    environment: staging
    permissions:
      id-token: write
      contents: read

    steps:
      - uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN_STAGING }}
          aws-region: us-east-1

      - name: Update kubeconfig
        run: aws eks update-kubeconfig --name servicedesk-staging

      - name: Run database migrations
        run: |
          kubectl exec deploy/servicedesk-api -n servicedesk-staging -- \
            alembic upgrade head

      - name: Deploy to staging
        run: |
          cd infrastructure/k8s
          kustomize build overlays/staging | \
            sed "s|servicedesk-api:latest|${{ secrets.ECR_REGISTRY }}/servicedesk-api:${{ github.sha }}|g" | \
            kubectl apply -f -

      - name: Wait for rollout
        run: |
          kubectl rollout status deploy/servicedesk-api -n servicedesk-staging --timeout=300s
          kubectl rollout status deploy/servicedesk-worker -n servicedesk-staging --timeout=300s

      - name: Run smoke tests
        run: |
          cd backend
          SMOKE_TEST_URL=https://staging-api.servicedesk.com pytest tests/smoke/ -v

      - name: Notify Slack
        if: always()
        uses: 8398a7/action-slack@v3
        with:
          status: ${{ job.status }}
          text: "Staging deployment: ${{ job.status }}"
        env:
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK }}
```

### 6.4 Production Deployment Workflow

```yaml
# .github/workflows/cd-production.yml
name: Deploy to Production

on:
  push:
    tags:
      - "v*"

jobs:
  deploy-production:
    runs-on: ubuntu-latest
    environment: production  # Requires manual approval
    permissions:
      id-token: write
      contents: read

    steps:
      - uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN_PRODUCTION }}
          aws-region: us-east-1

      - name: Update kubeconfig
        run: aws eks update-kubeconfig --name servicedesk-production

      - name: Run database migrations
        run: |
          kubectl exec deploy/servicedesk-api -n servicedesk-production -- \
            alembic upgrade head

      - name: Deploy to production
        run: |
          cd infrastructure/k8s
          kustomize build overlays/production | \
            sed "s|servicedesk-api:latest|${{ secrets.ECR_REGISTRY }}/servicedesk-api:${{ github.ref_name }}|g" | \
            kubectl apply -f -

      - name: Wait for rollout
        run: |
          kubectl rollout status deploy/servicedesk-api -n servicedesk-production --timeout=600s
          kubectl rollout status deploy/servicedesk-worker -n servicedesk-production --timeout=600s

      - name: Post-deploy verification
        run: |
          # Check health endpoints
          curl -f https://api.servicedesk.com/health
          curl -f https://api.servicedesk.com/health/ready
          
          # Run smoke tests against production
          cd backend
          SMOKE_TEST_URL=https://api.servicedesk.com pytest tests/smoke/ -v

      - name: Notify Slack
        if: always()
        uses: 8398a7/action-slack@v3
        with:
          status: ${{ job.status }}
          text: "Production deployment ${{ github.ref_name }}: ${{ job.status }}"
        env:
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK }}

  # ─── Rollback job (manual trigger) ─────────────────────
  rollback:
    runs-on: ubuntu-latest
    if: failure()
    needs: deploy-production
    environment: production
    steps:
      - name: Rollback deployment
        run: |
          kubectl rollout undo deploy/servicedesk-api -n servicedesk-production
          kubectl rollout undo deploy/servicedesk-worker -n servicedesk-production
```

---

## 7. Environment Strategy

### 7.1 Environment Matrix

| Aspect | Local Dev | Staging | Production |
|---|---|---|---|
| **Purpose** | Development and testing | Pre-production validation | Live customer traffic |
| **Database** | Docker PostgreSQL | RDS db.t3.large | RDS db.r6g.xlarge (Multi-AZ) |
| **Redis** | Docker Redis | ElastiCache cache.t3.medium | ElastiCache cache.r6g.large |
| **AI** | Mocked Claude API | Claude Haiku (real) | Claude Haiku (real) |
| **Stripe** | Test mode | Test mode | Live mode |
| **Email** | Mailhog (local SMTP) | SES (sandbox) | SES (production) |
| **Domain** | localhost | staging.servicedesk.com | servicedesk.com |
| **SSL** | None | ACM certificate | ACM certificate |
| **Replicas** | 1 each | 2 API / 2 Worker | 3-10 API / 3-8 Worker |
| **Monitoring** | Docker logs | CloudWatch basic | CloudWatch + Sentry + PagerDuty |
| **Deploy** | Manual | Auto on merge to main | Manual approval on tag |

### 7.2 Environment Configuration

```
Environment variables per context:

SHARED (all environments):
├── PROJECT_NAME=servicedesk
├── API_V1_PREFIX=/api/v1
├── AI_MODEL=claude-3-haiku-20240307
├── AI_CONFIDENCE_THRESHOLD=0.75
├── DUPLICATE_DETECTION_THRESHOLD=0.92
├── SLA_CHECK_INTERVAL_SECONDS=60
└── DASHBOARD_CACHE_TTL_SECONDS=60

PER-ENVIRONMENT:
├── DATABASE_URL=<varies>
├── REDIS_URL=<varies>
├── SECRET_KEY=<from Secrets Manager>
├── ANTHROPIC_API_KEY=<from Secrets Manager>
├── STRIPE_SECRET_KEY=<from Secrets Manager>
├── STRIPE_WEBHOOK_SECRET=<from Secrets Manager>
├── AWS_S3_BUCKET_UPLOADS=<varies>
├── AWS_S3_BUCKET_FAISS=<varies>
├── CORS_ORIGINS=<varies>
├── ENVIRONMENT=<development|staging|production>
└── LOG_LEVEL=<DEBUG|INFO|WARNING>
```

---

## 8. Monitoring and Observability

### 8.1 Monitoring Stack

```mermaid
graph LR
    subgraph Application
        API[API Pods]
        WORKER[Worker Pods]
    end

    subgraph Observability
        CW[CloudWatch Metrics]
        LOGS[CloudWatch Logs]
        SENTRY[Sentry Error Tracking]
        PROM[Prometheus]
        GRAF[Grafana Dashboards]
    end

    subgraph Alerting
        SNS[AWS SNS]
        PD[PagerDuty]
        SLACK[Slack]
    end

    API -->|metrics| CW
    API -->|logs| LOGS
    API -->|errors| SENTRY
    API -->|metrics| PROM
    WORKER -->|metrics| CW
    WORKER -->|logs| LOGS
    WORKER -->|errors| SENTRY

    CW -->|alarms| SNS
    SNS --> PD
    SNS --> SLACK
    PROM --> GRAF
```

### 8.2 Key Metrics and Alarms

| Metric | Warning Threshold | Critical Threshold | Action |
|---|---|---|---|
| API Error Rate (5xx) | > 1% | > 5% | Alert on-call, investigate |
| API P99 Latency | > 500ms | > 2000ms | Scale up, investigate |
| Database CPU | > 70% | > 90% | Investigate queries, upgrade |
| Database Connections | > 150/200 | > 180/200 | Scale connection pool |
| Redis Memory | > 70% | > 90% | Eviction policy review |
| Celery Queue Depth | > 500 | > 2000 | Scale workers |
| Disk Usage | > 70% | > 90% | Expand storage |
| Pod Restarts | > 3/hour | > 10/hour | Investigate OOM/crash |
| SLA Breach Rate | > 5% | > 10% | Review SLA policies |
| AI Resolution Rate | < 50% | < 30% | Review KB quality |

### 8.3 Health Endpoints

```python
# app/health.py

@router.get("/health")
async def health():
    """Liveness probe — is the process running."""
    return {"status": "ok"}

@router.get("/health/ready")
async def readiness():
    """Readiness probe — can the app serve traffic."""
    checks = {}
    
    # Check database
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"
    
    # Check Redis
    try:
        await redis.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"
    
    all_ok = all(v == "ok" for v in checks.values())
    return JSONResponse(
        status_code=200 if all_ok else 503,
        content={"status": "ready" if all_ok else "not_ready", "checks": checks}
    )
```

### 8.4 Structured Logging

```python
# All logs in JSON format for CloudWatch parsing
{
    "timestamp": "2026-02-20T21:00:00Z",
    "level": "INFO",
    "logger": "app.modules.tickets.service",
    "message": "Ticket created",
    "tenant_id": "uuid-xxx",
    "user_id": "uuid-yyy",
    "ticket_id": "uuid-zzz",
    "request_id": "req-abc123",
    "duration_ms": 45
}
```

---

## 9. Secrets Management

### 9.1 Strategy

```
Secret Storage:
├── AWS Secrets Manager: All production secrets
│   ├── servicedesk/production/database-url
│   ├── servicedesk/production/redis-url
│   ├── servicedesk/production/jwt-secret-key
│   ├── servicedesk/production/anthropic-api-key
│   ├── servicedesk/production/stripe-secret-key
│   └── servicedesk/production/stripe-webhook-secret
│
├── Kubernetes Secrets: Synced from Secrets Manager via External Secrets Operator
│   └── servicedesk-secrets (K8s Secret object)
│
├── GitHub Actions Secrets: CI/CD specific
│   ├── AWS_ROLE_ARN
│   ├── ECR_REGISTRY
│   └── SLACK_WEBHOOK
│
└── Local Dev: .env file (in .gitignore)
    └── .env.example (template checked into Git)
```

### 9.2 External Secrets Operator

```yaml
# infrastructure/k8s/base/external-secret.yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: servicedesk-secrets
spec:
  refreshInterval: 1h
  secretStoreRef:
    kind: ClusterSecretStore
    name: aws-secrets-manager
  target:
    name: servicedesk-secrets
    creationPolicy: Owner
  data:
    - secretKey: DATABASE_URL
      remoteRef:
        key: servicedesk/production/database-url
    - secretKey: REDIS_URL
      remoteRef:
        key: servicedesk/production/redis-url
    - secretKey: SECRET_KEY
      remoteRef:
        key: servicedesk/production/jwt-secret-key
    - secretKey: ANTHROPIC_API_KEY
      remoteRef:
        key: servicedesk/production/anthropic-api-key
    - secretKey: STRIPE_SECRET_KEY
      remoteRef:
        key: servicedesk/production/stripe-secret-key
    - secretKey: STRIPE_WEBHOOK_SECRET
      remoteRef:
        key: servicedesk/production/stripe-webhook-secret
```

### 9.3 Secret Rotation

| Secret | Rotation Period | Method |
|---|---|---|
| JWT signing key | 90 days | Automated via Secrets Manager rotation Lambda |
| Database password | 90 days | Automated, connection pool handles reconnect |
| Stripe API keys | On compromise | Manual rotation via Stripe dashboard |
| Anthropic API keys | On compromise | Manual rotation |

---

## 10. Disaster Recovery

### 10.1 Backup Strategy

| Component | Backup Method | Frequency | Retention | RTO | RPO |
|---|---|---|---|---|---|
| PostgreSQL | RDS automated snapshots | Daily + continuous WAL | 30 days | 1 hour | 5 minutes |
| PostgreSQL | Cross-region snapshot copy | Daily | 7 days | 4 hours | 24 hours |
| Redis | ElastiCache snapshots | Daily | 7 days | 30 min | 24 hours |
| S3 Uploads | Versioning + cross-region replication | Continuous | Indefinite | 0 | 0 |
| FAISS Indexes | S3 (source of truth) | On change | Indefinite | 5 min | 0 |
| Terraform State | S3 versioning | On every apply | Indefinite | 5 min | 0 |

### 10.2 Recovery Procedures

```
Scenario 1: Single Pod Failure
├── Detection: K8s liveness probe
├── Recovery: Automatic pod restart
├── RTO: < 30 seconds
└── Impact: None (other pods serve traffic)

Scenario 2: Database Failure (Single AZ)
├── Detection: RDS health check
├── Recovery: Automatic Multi-AZ failover
├── RTO: < 5 minutes
└── Impact: Brief connection errors during failover

Scenario 3: Full Region Failure
├── Detection: Route 53 health checks
├── Recovery: Manual failover to DR region
├── RTO: < 4 hours
├── RPO: < 24 hours (cross-region snapshot)
└── Procedure:
    1. Promote cross-region RDS read replica
    2. Deploy K8s stack to DR region
    3. Update Route 53 DNS to DR region
    4. Verify all services operational

Scenario 4: Data Corruption / Accidental Deletion
├── Detection: Application monitoring or user report
├── Recovery: Point-in-time RDS restore
├── RTO: < 1 hour
├── RPO: < 5 minutes (WAL-based)
└── Procedure:
    1. Create RDS clone from point-in-time
    2. Extract clean data from clone
    3. Apply to production database
    4. Verify data integrity
```

### 10.3 Runbook Template

```markdown
## Runbook: [Incident Type]

### Detection
- How was the issue detected?
- What alerts fired?

### Assessment
- What is the impact? (users affected, data at risk)
- What is the severity? (P1/P2/P3/P4)

### Resolution Steps
1. Step 1
2. Step 2
3. Step 3

### Verification
- How to confirm the issue is resolved

### Post-Incident
- Update this runbook
- Create follow-up tasks
- Schedule post-mortem if P1/P2
```

---

## 11. Cost Estimation

### 11.1 Monthly AWS Costs (Production)

| Service | Configuration | Estimated Monthly Cost |
|---|---|---|
| **EKS Cluster** | 1 cluster | $73 |
| **EC2 (EKS Nodes)** | 3x r6g.xlarge on-demand | $460 |
| **RDS PostgreSQL** | db.r6g.xlarge Multi-AZ | $580 |
| **ElastiCache Redis** | cache.r6g.large x2 | $290 |
| **S3** | 500GB storage + requests | $15 |
| **CloudFront** | 1TB transfer | $85 |
| **ALB** | 1 ALB + traffic | $30 |
| **NAT Gateway** | 1 gateway + data | $45 |
| **Route 53** | 1 hosted zone + queries | $5 |
| **Secrets Manager** | 10 secrets | $5 |
| **SES** | 100K emails | $10 |
| **CloudWatch** | Logs + metrics + alarms | $50 |
| **ECR** | Image storage | $10 |
| **Data Transfer** | Outbound | $50 |
| **Total** | | **~$1,708/month** |

### 11.2 Cost Optimization Strategies

| Strategy | Savings | When to Apply |
|---|---|---|
| **Reserved Instances (1yr)** | 30-40% on RDS, ElastiCache | After 3 months of stable load |
| **Spot Instances for workers** | 60-70% on Celery worker nodes | After validating fault tolerance |
| **Graviton (ARM) instances** | 20% over x86 | Already using r6g |
| **S3 Intelligent-Tiering** | Variable | For upload storage |
| **Right-sizing** | Variable | After performance testing reveals actual needs |

### 11.3 Staging Environment Cost

Staging runs at ~30% of production cost (~$500/month) by using:
- Smaller instance types (t3 instead of r6g)
- Single-AZ database (no Multi-AZ)
- Fewer replicas (2 instead of 3+)
- No CloudFront (direct ALB access)

---

## Appendix: Complete Infrastructure File Tree

```
infrastructure/
├── docker-compose.yml           # Local development
├── init-db.sql                  # PostgreSQL initialization
├── terraform/
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── providers.tf
│   ├── backend.tf
│   ├── versions.tf
│   ├── modules/
│   │   ├── vpc/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── eks/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── rds/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── elasticache/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── s3/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── cloudfront/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── ses/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   ├── secrets/
│   │   │   ├── main.tf
│   │   │   ├── variables.tf
│   │   │   └── outputs.tf
│   │   └── iam/
│   │       ├── main.tf
│   │       ├── variables.tf
│   │       └── outputs.tf
│   └── environments/
│       ├── staging.tfvars
│       └── production.tfvars
├── k8s/
│   ├── base/
│   │   ├── kustomization.yaml
│   │   ├── namespace.yaml
│   │   ├── api/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── hpa.yaml
│   │   ├── worker/
│   │   │   ├── deployment.yaml
│   │   │   └── hpa.yaml
│   │   ├── beat/
│   │   │   └── deployment.yaml
│   │   ├── configmap.yaml
│   │   ├── external-secret.yaml
│   │   ├── ingress.yaml
│   │   ├── network-policies.yaml
│   │   └── pdb.yaml
│   └── overlays/
│       ├── staging/
│       │   ├── kustomization.yaml
│       │   ├── patches/
│       │   │   ├── api-replicas.yaml
│       │   │   └── resource-limits.yaml
│       │   └── configmap-patch.yaml
│       └── production/
│           ├── kustomization.yaml
│           ├── patches/
│           │   ├── api-replicas.yaml
│           │   ├── resource-limits.yaml
│           │   └── hpa-scaling.yaml
│           └── configmap-patch.yaml
└── .github/
    └── workflows/
        ├── ci.yml
        ├── cd-staging.yml
        └── cd-production.yml
```
