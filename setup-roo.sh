#!/bin/bash
# Run this on your homelab: bash setup-roo.sh
# This sets up the autonomous Roo Code orchestrator

PROJECT_DIR="/home/abdallah/CallCentre"
cd "$PROJECT_DIR" || exit 1

echo "=== Setting up Roo Code Autonomous Orchestrator ==="

# 1. Create PROGRESS.md (tracker for auto-resume)
cat > PROGRESS.md << 'PROGRESS'
# Project Progress Tracker

> **Auto-updated by Orchestrator after each task. Used for resume across sessions.**

## Current Status
LAST COMPLETED: NONE
NEXT TASK: TASK 0.1 — Initialize Git Repository & Project Structure
PHASE: 0 — Repository & Environment Setup
BLOCKED: NO

## Completed Tasks

### Phase 0 — Setup
- [ ] TASK 0.1 — Repo Structure
- [ ] TASK 0.2 — Docker Dev
- [ ] TASK 0.3 — CI Pipeline

### Phase 1 — Foundation
- [ ] TASK 1.1 — Database/RLS
- [ ] TASK 1.2 — Auth Module
- [ ] TASK 1.3 — Frontend Shell
- [ ] TASK 1.4 — Tenant API

### Phase 2 — Core Tickets & SLA
- [ ] TASK 2.1 — Ticket CRUD
- [ ] TASK 2.2 — SLA Engine
- [ ] TASK 2.3 — Notifications
- [ ] TASK 2.4 — Dashboard

### Phase 3 — AI Layer
- [ ] TASK 3.1 — Knowledge Base
- [ ] TASK 3.2 — FAISS Vectors
- [ ] TASK 3.3 — Claude AI Agent
- [ ] TASK 3.4 — Duplicates/Escalation

### Phase 4 — Monetization
- [ ] 🧑 HUMAN — Stripe Setup
- [ ] TASK 4.1 — Billing
- [ ] TASK 4.2 — Admin Portal

### Phase 5 — Production
- [ ] 🧑 HUMAN — AWS Setup
- [ ] TASK 5.1 — Terraform
- [ ] 🧑 HUMAN — Terraform Apply
- [ ] TASK 5.2 — K8s Manifests
- [ ] TASK 5.3 — Perf Testing
- [ ] TASK 5.4 — Security Audit
- [ ] TASK 5.5 — Monitoring
- [ ] TASK 5.6 — Docs & Launch
- [ ] 🧑 HUMAN — Production Launch

## Session Log
PROGRESS

# 2. Create .roomodes (Roo Code custom modes)
cat > .roomodes << 'ROOMODES'
{
  "customModes": [
    {
      "slug": "orchestrator",
      "name": "Orchestrator",
      "roleDefinition": "You are the project orchestrator for the AI-Powered IT ServiceDesk SaaS. Your job is to build this ENTIRE project autonomously by following TASKS.md and delegating to other modes. START by reading PROGRESS.md to find where you left off, then read the next task from TASKS.md, read the relevant plans/ doc, and execute. Update PROGRESS.md after each completed task. Do NOT ask the user questions unless you hit a 🧑 HUMAN marker. Make all decisions yourself. When context gets long (3+ tasks done), update PROGRESS.md and say SESSION COMPLETE so the next session picks up cleanly.",
      "groups": ["read", "write", "command", "browser"],
      "customInstructions": "ALWAYS start by reading PROGRESS.md then TASKS.md. Follow task order strictly. Run all VERIFY commands. Commit after each TASK using the exact COMMIT message. Only stop for 🧑 HUMAN markers."
    },
    {
      "slug": "backend-dev",
      "name": "Backend Dev",
      "roleDefinition": "You are a senior Python/FastAPI developer building the backend for an IT ServiceDesk SaaS. You write clean, typed, tested Python code following async SQLAlchemy, Pydantic schemas, service layer pattern, pytest with factory-boy.",
      "groups": ["read", "write", "command"],
      "customInstructions": "Read relevant plans/ doc before coding. Async everywhere. Type hints on all functions. Tests alongside code. Run pytest after writing tests. Ruff + black before commit."
    },
    {
      "slug": "frontend-dev",
      "name": "Frontend Dev",
      "roleDefinition": "You are a senior React/TypeScript developer. TypeScript strict mode, TailwindCSS, Zustand, TanStack Query, Atomic Design pattern.",
      "groups": ["read", "write", "command"],
      "customInstructions": "Read plans/FRONTEND.md first. Atomic Design structure. WCAG 2.1 AA accessible. Vitest tests for every component."
    },
    {
      "slug": "devops",
      "name": "DevOps",
      "roleDefinition": "You are a senior DevOps engineer handling Docker, Kubernetes, Terraform, and CI/CD.",
      "groups": ["read", "write", "command"],
      "customInstructions": "Read plans/DEVOPS.md first. Terraform validate+plan. K8s dry-run. Non-root containers. Least privilege IAM."
    }
  ]
}
ROOMODES

# 3. Create .roo/rules (global rules for all modes)
mkdir -p .roo
cat > .roo/rules-orchestrator.md << 'RULES'
# Orchestrator Rules

## Auto-Resume Protocol
1. FIRST action: read PROGRESS.md
2. Find NEXT TASK from the checklist
3. Read TASKS.md for that task's details
4. Read the 📖 REF plans/ doc
5. Execute all micro-tasks in order
6. Run ✅ VERIFY after each micro-task — fix failures before continuing
7. Run 📝 COMMIT after each task
8. Update PROGRESS.md: check off task, update NEXT TASK
9. Continue to next task — DO NOT WAIT for user input

## When Context Gets Full
1. Update PROGRESS.md with exact status
2. Git commit all uncommitted work
3. Say: "SESSION COMPLETE. To resume, start a new Orchestrator chat."
4. New session will auto-pick up from PROGRESS.md

## Decision Authority
You have FULL authority to:
- Choose package versions
- Resolve ambiguities using plans/ docs
- Fix test failures
- Refactor code for quality
- Add error handling beyond what's specified

You must STOP only for:
- 🧑 HUMAN markers (AWS, Stripe, secrets)
- Missing API keys/secrets you cannot generate
RULES

# 4. Commit setup files
git add PROGRESS.md .roomodes .roo/
git commit -m "chore: add Roo Code orchestrator config and progress tracker

- .roomodes: 4 custom modes (orchestrator, backend-dev, frontend-dev, devops)
- PROGRESS.md: auto-resume tracker
- .roo/rules: autonomous execution rules"

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "1. Open VS Code: code /home/abdallah/CallCentre"
echo "2. Switch to Orchestrator mode in Roo Code"
echo "3. Type: Go"
echo "4. Walk away — it will build Phases 0-3 autonomously"
echo "5. Come back when it says 🧑 HUMAN (Stripe setup before Phase 4)"
echo ""
