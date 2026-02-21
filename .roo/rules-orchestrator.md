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
