# AI-Powered IT ServiceDesk SaaS — Testing Strategy

> Version 1.0 | TDD Strategy & Test Coverage Plan | Pre-Implementation

---

## Table of Contents

1. [Testing Philosophy](#1-testing-philosophy)
2. [Test Pyramid](#2-test-pyramid)
3. [TDD Workflow](#3-tdd-workflow)
4. [Backend Testing](#4-backend-testing)
5. [Frontend Testing](#5-frontend-testing)
6. [AI/ML Testing](#6-aiml-testing)
7. [Multi-Tenancy Testing](#7-multi-tenancy-testing)
8. [Performance Testing](#8-performance-testing)
9. [Security Testing](#9-security-testing)
10. [Coverage Requirements](#10-coverage-requirements)
11. [CI Integration](#11-ci-integration)
12. [Test Data Management](#12-test-data-management)

---

## 1. Testing Philosophy

| Principle | Implementation |
|---|---|
| **TDD — Tests First** | Every feature starts with a failing test. Red → Green → Refactor. No exceptions. |
| **Test Behavior, Not Implementation** | Tests assert outcomes, not internal function calls. Refactoring should not break tests. |
| **Fast Feedback Loop** | Unit tests run in < 10 seconds. Full suite in < 5 minutes. |
| **Realistic Integration Tests** | Integration tests use a real PostgreSQL database with RLS enabled, real Redis. |
| **Deterministic AI Tests** | AI tests use mocked Claude responses for determinism. Separate integration suite for live API. |
| **Multi-Tenant Safety Net** | Every data access test verifies tenant isolation. Cross-tenant access attempts must fail. |
| **Minimum 80% Coverage** | Enforced in CI. PRs below 80% are blocked. Critical paths require 95%+. |

---

## 2. Test Pyramid

```mermaid
graph TD
    subgraph Test Pyramid
        E2E[E2E Tests - 5%]
        INT[Integration Tests - 30%]
        UNIT[Unit Tests - 65%]
    end

    E2E -->|Slow, expensive, few| INT
    INT -->|Medium speed, moderate count| UNIT
    UNIT -->|Fast, numerous, focused| UNIT
```

| Layer | Count Target | Speed | What It Tests |
|---|---|---|---|
| **Unit** | ~500+ tests | < 10s total | Business logic, services, utilities, validators, pure functions |
| **Integration** | ~200+ tests | < 3min total | API endpoints, database queries, Redis operations, Celery tasks |
| **E2E** | ~30+ tests | < 10min total | Critical user flows across frontend + backend |

---

## 3. TDD Workflow

### 3.1 The Red-Green-Refactor Cycle

```mermaid
graph LR
    RED[1. Write Failing Test] --> GREEN[2. Write Minimum Code to Pass]
    GREEN --> REFACTOR[3. Refactor While Keeping Green]
    REFACTOR --> RED
```

### 3.2 Feature Development Workflow

For every feature, the development follows this sequence:

```
1. Write API contract test (expected request/response shapes)
2. Write service-level unit tests (business logic)
3. Implement the service layer (make unit tests pass)
4. Write integration test (full endpoint test with DB)
5. Implement the router/endpoint (make integration test pass)
6. Write frontend component test
7. Implement the frontend component
8. Refactor both backend and frontend
9. Verify coverage meets threshold
```

### 3.3 Example: Ticket Creation TDD

```python
# Step 1: Write the test FIRST

class TestCreateTicket:
    """Tests for POST /api/v1/tickets"""

    async def test_create_ticket_success(self, client, auth_headers, tenant):
        """Customer can create a ticket with valid data."""
        payload = {
            "title": "VPN not connecting",
            "description": "I cannot connect to the company VPN from home.",
            "priority": "high",
            "category": "network"
        }
        response = await client.post(
            "/api/v1/tickets",
            json=payload,
            headers=auth_headers
        )
        assert response.status_code == 201
        data = response.json()["data"]
        assert data["title"] == "VPN not connecting"
        assert data["status"] == "new"
        assert data["priority"] == "high"
        assert data["tenant_id"] == str(tenant.id)
        assert data["ticket_number"] is not None

    async def test_create_ticket_missing_title(self, client, auth_headers):
        """Returns 422 when title is missing."""
        payload = {"description": "Some issue"}
        response = await client.post(
            "/api/v1/tickets",
            json=payload,
            headers=auth_headers
        )
        assert response.status_code == 422

    async def test_create_ticket_unauthenticated(self, client):
        """Returns 401 when no auth token provided."""
        payload = {"title": "Test", "description": "Test"}
        response = await client.post("/api/v1/tickets", json=payload)
        assert response.status_code == 401

    async def test_create_ticket_respects_tenant_isolation(
        self, client, auth_headers_tenant_a, auth_headers_tenant_b, db
    ):
        """Ticket created by tenant A is not visible to tenant B."""
        # Create ticket as tenant A
        payload = {"title": "Tenant A ticket", "description": "Test"}
        await client.post(
            "/api/v1/tickets", json=payload,
            headers=auth_headers_tenant_a
        )

        # List tickets as tenant B
        response = await client.get(
            "/api/v1/tickets",
            headers=auth_headers_tenant_b
        )
        tickets = response.json()["data"]
        assert len(tickets) == 0  # Tenant B sees nothing

# Step 2: Run tests — they all FAIL (red)
# Step 3: Implement the minimum code to make them pass (green)
# Step 4: Refactor the implementation (refactor)
```

---

## 4. Backend Testing

### 4.1 Technology Stack

| Tool | Purpose |
|---|---|
| **pytest** | Test runner, fixtures, parameterization |
| **pytest-asyncio** | Async test support for FastAPI |
| **httpx** | Async HTTP client for integration tests via `AsyncClient` |
| **factory-boy** | Test data factories for database models |
| **faker** | Realistic fake data generation |
| **pytest-cov** | Coverage measurement and reporting |
| **freezegun** | Time mocking for SLA tests |
| **respx** | Mock external HTTP calls (Claude API, Stripe) |
| **pytest-xdist** | Parallel test execution for speed |

### 4.2 Test Configuration

```python
# tests/conftest.py — Core fixtures

@pytest.fixture(scope="session")
async def test_db():
    """Create a test database and run migrations."""
    # Create test DB
    # Run Alembic migrations
    # Yield the engine
    # Drop test DB after all tests

@pytest.fixture
async def db_session(test_db):
    """Per-test database session with transaction rollback."""
    async with test_db.connect() as conn:
        transaction = await conn.begin()
        session = AsyncSession(bind=conn)
        yield session
        await transaction.rollback()

@pytest.fixture
async def client(db_session):
    """FastAPI test client with database session override."""
    app.dependency_overrides[get_db] = lambda: db_session
    async with AsyncClient(app=app, base_url="http://test") as c:
        yield c

@pytest.fixture
async def tenant(db_session):
    """Create a test tenant."""
    return await TenantFactory.create(session=db_session)

@pytest.fixture
async def customer_user(db_session, tenant):
    """Create a customer user for the test tenant."""
    return await UserFactory.create(
        session=db_session, tenant=tenant, role="customer"
    )

@pytest.fixture
async def agent_user(db_session, tenant):
    """Create an agent user for the test tenant."""
    return await UserFactory.create(
        session=db_session, tenant=tenant, role="agent"
    )

@pytest.fixture
async def admin_user(db_session, tenant):
    """Create an admin user for the test tenant."""
    return await UserFactory.create(
        session=db_session, tenant=tenant, role="admin"
    )

@pytest.fixture
def auth_headers(customer_user):
    """JWT auth headers for the customer user."""
    token = create_access_token(customer_user)
    return {"Authorization": f"Bearer {token}"}
```

### 4.3 Unit Test Strategy

Unit tests cover the service layer (business logic) in isolation from HTTP and database.

```
tests/unit/
├── test_auth_service.py
│   ├── test_hash_password
│   ├── test_verify_password
│   ├── test_create_access_token
│   ├── test_create_refresh_token
│   ├── test_decode_token_valid
│   ├── test_decode_token_expired
│   ├── test_decode_token_invalid
│   └── test_check_permission
├── test_ticket_service.py
│   ├── test_validate_status_transition
│   ├── test_calculate_ticket_number
│   ├── test_apply_sla_policy
│   └── test_determine_auto_assignment
├── test_sla_service.py
│   ├── test_calculate_business_minutes
│   ├── test_calculate_due_date_with_holidays
│   ├── test_calculate_due_date_across_weekend
│   ├── test_check_sla_breach
│   ├── test_pause_sla_on_waiting_customer
│   └── test_resume_sla_after_customer_response
├── test_ai_service.py
│   ├── test_classify_intent
│   ├── test_build_rag_prompt
│   ├── test_calculate_confidence
│   ├── test_should_escalate_low_confidence
│   ├── test_should_escalate_customer_request
│   └── test_format_kb_context
├── test_billing_service.py
│   ├── test_get_plan_limits
│   ├── test_check_usage_within_limits
│   ├── test_check_usage_exceeded
│   ├── test_calculate_grace_period
│   └── test_webhook_signature_valid
├── test_kb_service.py
│   ├── test_chunk_article_text
│   ├── test_generate_slug
│   └── test_calculate_similarity_score
└── test_notification_service.py
    ├── test_should_send_email_based_on_preference
    ├── test_format_email_template
    └── test_build_notification_payload
```

### 4.4 Integration Test Strategy

Integration tests hit actual API endpoints with a real test database.

```
tests/integration/
├── test_auth_endpoints.py
│   ├── test_register_new_tenant
│   ├── test_register_duplicate_email
│   ├── test_login_success
│   ├── test_login_wrong_password
│   ├── test_login_inactive_user
│   ├── test_refresh_token
│   ├── test_refresh_token_rotation
│   ├── test_refresh_token_reuse_detection
│   ├── test_logout_revokes_token
│   └── test_forgot_password_flow
├── test_ticket_endpoints.py
│   ├── test_create_ticket
│   ├── test_list_tickets_paginated
│   ├── test_list_tickets_filtered_by_status
│   ├── test_list_tickets_filtered_by_priority
│   ├── test_get_ticket_detail
│   ├── test_update_ticket_status
│   ├── test_update_ticket_priority
│   ├── test_assign_ticket
│   ├── test_add_comment
│   ├── test_add_internal_comment_agent_only
│   ├── test_get_ticket_history
│   ├── test_upload_attachment
│   ├── test_customer_sees_only_own_tickets
│   ├── test_agent_sees_all_tenant_tickets
│   └── test_delete_ticket_admin_only
├── test_sla_endpoints.py
│   ├── test_create_sla_policy
│   ├── test_sla_tracking_created_on_ticket
│   ├── test_sla_breach_detection
│   ├── test_sla_pause_on_waiting_customer
│   └── test_sla_compliance_stats
├── test_ai_endpoints.py
│   ├── test_ai_chat_streaming
│   ├── test_ai_escalation_on_low_confidence
│   ├── test_ai_conversation_history
│   └── test_ai_uses_kb_context
├── test_kb_endpoints.py
│   ├── test_create_article
│   ├── test_update_article
│   ├── test_publish_article
│   ├── test_search_articles_text
│   ├── test_search_articles_vector
│   ├── test_upload_document
│   └── test_article_versioning
├── test_billing_endpoints.py
│   ├── test_get_subscription
│   ├── test_create_checkout_session
│   ├── test_stripe_webhook_subscription_created
│   ├── test_stripe_webhook_payment_failed
│   ├── test_stripe_webhook_subscription_deleted
│   └── test_feature_gate_enforcement
├── test_notification_endpoints.py
│   ├── test_list_notifications
│   ├── test_mark_notification_read
│   ├── test_mark_all_read
│   └── test_notification_preferences
├── test_dashboard_endpoints.py
│   ├── test_dashboard_overview
│   ├── test_ticket_stats
│   ├── test_ai_stats
│   └── test_sla_stats
└── test_tenant_isolation.py
    ├── test_tickets_isolated_between_tenants
    ├── test_users_isolated_between_tenants
    ├── test_kb_articles_isolated_between_tenants
    ├── test_notifications_isolated_between_tenants
    ├── test_sla_policies_isolated_between_tenants
    └── test_rls_prevents_direct_sql_cross_tenant
```

### 4.5 Celery Task Testing

```python
# Tests for async Celery tasks

class TestCeleryTasks:
    """Test async background tasks."""

    async def test_send_notification_email(self, mock_ses, db_session):
        """Email notification task sends via SES."""
        task = send_notification_email.s(
            user_id=str(user.id),
            template="ticket_assigned",
            context={"ticket_number": "1234"}
        )
        result = task.apply()
        assert result.successful()
        mock_ses.send_email.assert_called_once()

    async def test_sla_monitor_detects_breach(
        self, db_session, freezer
    ):
        """SLA monitor marks tickets as breached when due date passes."""
        # Create ticket with SLA due in 1 hour
        # Advance time by 2 hours
        freezer.move_to(datetime.now() + timedelta(hours=2))
        # Run SLA monitor task
        check_sla_compliance.apply()
        # Verify ticket SLA is marked as breached
        
    async def test_refresh_materialized_views(self, db_session):
        """Dashboard materialized views are refreshed successfully."""
        result = refresh_dashboard_views.apply()
        assert result.successful()

    async def test_reindex_kb_article(self, db_session, mock_faiss):
        """KB article reindexing generates embeddings and updates FAISS."""
        result = reindex_kb_article.s(article_id=str(article.id)).apply()
        assert result.successful()
        mock_faiss.add_vectors.assert_called_once()
```

---

## 5. Frontend Testing

### 5.1 Technology Stack

| Tool | Purpose |
|---|---|
| **Vitest** | Test runner (Vite-native, fast, Jest-compatible API) |
| **React Testing Library** | Component testing — user-centric approach |
| **MSW (Mock Service Worker)** | API mocking at the network level |
| **Playwright** | E2E browser testing |
| **axe-core** | Accessibility testing |

### 5.2 Component Testing Strategy

```
frontend/src/
├── components/
│   ├── atoms/
│   │   ├── Button/
│   │   │   ├── Button.tsx
│   │   │   └── Button.test.tsx    ← Tests: renders, variants, click handler, disabled, loading
│   │   ├── Input/
│   │   │   ├── Input.tsx
│   │   │   └── Input.test.tsx     ← Tests: renders, value change, error state, disabled
│   │   └── Badge/
│   │       ├── Badge.tsx
│   │       └── Badge.test.tsx     ← Tests: renders variants, correct colors
│   ├── molecules/
│   │   ├── StatCard/
│   │   │   ├── StatCard.tsx
│   │   │   └── StatCard.test.tsx  ← Tests: renders value, trend indicator, icon
│   │   └── StatusBadge/
│   │       ├── StatusBadge.tsx
│   │       └── StatusBadge.test.tsx ← Tests: correct color per status, accessible label
│   └── organisms/
│       ├── TicketTable/
│       │   ├── TicketTable.tsx
│       │   └── TicketTable.test.tsx ← Tests: renders rows, sorting, filtering, pagination, empty state
│       └── CommentThread/
│           ├── CommentThread.tsx
│           └── CommentThread.test.tsx ← Tests: renders comments, internal flag, AI flag, chronological order
```

### 5.3 Test Examples

```typescript
// Button.test.tsx
describe('Button', () => {
  it('renders with primary variant by default', () => {
    render(<Button>Click me</Button>);
    expect(screen.getByRole('button', { name: /click me/i })).toHaveClass('bg-primary-600');
  });

  it('shows loading spinner when loading prop is true', () => {
    render(<Button loading>Submit</Button>);
    expect(screen.getByRole('button')).toBeDisabled();
    expect(screen.getByTestId('spinner')).toBeInTheDocument();
  });

  it('calls onClick handler when clicked', async () => {
    const handleClick = vi.fn();
    render(<Button onClick={handleClick}>Click</Button>);
    await userEvent.click(screen.getByRole('button'));
    expect(handleClick).toHaveBeenCalledOnce();
  });
});

// TicketTable.test.tsx
describe('TicketTable', () => {
  it('renders ticket rows with correct data', () => {
    render(<TicketTable tickets={mockTickets} />);
    expect(screen.getByText('#1234')).toBeInTheDocument();
    expect(screen.getByText('VPN not connecting')).toBeInTheDocument();
  });

  it('shows empty state when no tickets', () => {
    render(<TicketTable tickets={[]} />);
    expect(screen.getByText(/no tickets found/i)).toBeInTheDocument();
  });

  it('filters tickets by status', async () => {
    render(<TicketTable tickets={mockTickets} />);
    await userEvent.selectOptions(
      screen.getByLabelText(/status/i), 'open'
    );
    expect(screen.queryByText('Closed ticket')).not.toBeInTheDocument();
  });
});
```

### 5.4 API Mocking with MSW

```typescript
// mocks/handlers.ts
export const handlers = [
  http.get('/api/v1/tickets', () => {
    return HttpResponse.json({
      data: mockTickets,
      meta: { total: 47, page: 1, per_page: 25 }
    });
  }),

  http.post('/api/v1/tickets', async ({ request }) => {
    const body = await request.json();
    return HttpResponse.json(
      { data: { id: 'uuid-123', ...body, status: 'new', ticket_number: 1235 } },
      { status: 201 }
    );
  }),

  http.get('/api/v1/dashboard/overview', () => {
    return HttpResponse.json({
      data: {
        open_tickets: 47,
        critical_tickets: 3,
        avg_response_minutes: 12,
        sla_compliance_pct: 94.2
      }
    });
  }),
];
```

### 5.5 Page-Level Integration Tests

```typescript
// TicketListPage.test.tsx
describe('TicketListPage', () => {
  it('loads and displays tickets from API', async () => {
    render(<TicketListPage />, { wrapper: TestProviders });
    
    // Shows loading skeleton
    expect(screen.getByTestId('ticket-skeleton')).toBeInTheDocument();

    // Waits for data
    await waitFor(() => {
      expect(screen.getByText('#1234')).toBeInTheDocument();
    });
  });

  it('navigates to ticket detail on row click', async () => {
    render(<TicketListPage />, { wrapper: TestProviders });
    
    await waitFor(() => {
      expect(screen.getByText('#1234')).toBeInTheDocument();
    });

    await userEvent.click(screen.getByText('#1234'));
    expect(mockNavigate).toHaveBeenCalledWith('/tickets/uuid-1234');
  });

  it('shows error state on API failure', async () => {
    server.use(
      http.get('/api/v1/tickets', () => {
        return new HttpResponse(null, { status: 500 });
      })
    );
    
    render(<TicketListPage />, { wrapper: TestProviders });
    
    await waitFor(() => {
      expect(screen.getByText(/something went wrong/i)).toBeInTheDocument();
    });
  });
});
```

---

## 6. AI/ML Testing

### 6.1 Challenge

AI responses are non-deterministic. Testing requires a layered approach:

| Layer | Strategy |
|---|---|
| **Unit tests** | Mock Claude API responses. Test prompt construction, confidence scoring, escalation logic. |
| **Integration tests** | Mock Claude API. Test full flow: ticket → AI processing → response/escalation. |
| **Smoke tests** | Live Claude API. Test that responses are valid, not empty, appropriate format. Run nightly. |
| **Quality tests** | Evaluation dataset of 100 known Q&A pairs. Measure accuracy weekly. |

### 6.2 Mocking Strategy

```python
# tests/conftest.py

@pytest.fixture
def mock_claude(respx_mock):
    """Mock Claude Haiku API responses."""
    respx_mock.post("https://api.anthropic.com/v1/messages").mock(
        return_value=httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "To reset your password, go to Settings > Security > Change Password."}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 150, "output_tokens": 30}
            }
        )
    )
    return respx_mock

@pytest.fixture
def mock_claude_low_confidence(respx_mock):
    """Mock Claude response that triggers escalation."""
    respx_mock.post("https://api.anthropic.com/v1/messages").mock(
        return_value=httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "I am not sure about this issue. Let me connect you with a human agent."}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 200, "output_tokens": 20}
            }
        )
    )
    return respx_mock
```

### 6.3 FAISS Testing

```python
class TestFAISSVectorSearch:
    """Tests for FAISS vector operations."""

    def test_build_index_from_embeddings(self, sample_embeddings):
        """Index is built correctly from embedding vectors."""
        index = build_faiss_index(sample_embeddings)
        assert index.ntotal == len(sample_embeddings)

    def test_search_returns_top_k(self, faiss_index):
        """Search returns exactly K nearest neighbors."""
        query = generate_embedding("password reset")
        results = search_faiss(faiss_index, query, k=5)
        assert len(results) == 5

    def test_search_relevance_ordering(self, faiss_index):
        """Results are ordered by relevance (closest first)."""
        query = generate_embedding("VPN connection issue")
        results = search_faiss(faiss_index, query, k=5)
        distances = [r.distance for r in results]
        assert distances == sorted(distances)

    def test_duplicate_detection_threshold(self, faiss_index):
        """Duplicates are detected above 0.92 threshold."""
        query = generate_embedding("I cannot connect to VPN")
        duplicates = find_duplicates(faiss_index, query, threshold=0.92)
        assert len(duplicates) > 0
        assert all(d.score >= 0.92 for d in duplicates)

    def test_empty_index_returns_no_results(self):
        """Search on empty index returns empty list."""
        empty_index = build_faiss_index([])
        query = generate_embedding("anything")
        results = search_faiss(empty_index, query, k=5)
        assert len(results) == 0

    def test_index_persistence_to_s3(self, faiss_index, mock_s3):
        """Index can be saved to and loaded from S3."""
        save_index_to_s3(faiss_index, tenant_id="test-tenant")
        loaded = load_index_from_s3(tenant_id="test-tenant")
        assert loaded.ntotal == faiss_index.ntotal
```

### 6.4 AI Quality Evaluation Suite

```python
# tests/evaluation/test_ai_quality.py
# Run separately: pytest tests/evaluation/ --run-evaluation

AI_EVAL_DATASET = [
    {
        "input": "How do I reset my password?",
        "expected_intent": "password_reset",
        "expected_keywords": ["settings", "password", "reset"],
        "min_confidence": 0.8
    },
    {
        "input": "My laptop screen is cracked",
        "expected_intent": "hardware_failure",
        "should_escalate": True,
        "min_confidence": 0.0
    },
    # ... 100+ evaluation cases
]

class TestAIQuality:
    @pytest.mark.parametrize("case", AI_EVAL_DATASET)
    async def test_ai_response_quality(self, ai_service, case):
        response = await ai_service.process(case["input"])
        
        if "expected_intent" in case:
            assert response.intent == case["expected_intent"]
        
        if "expected_keywords" in case:
            for keyword in case["expected_keywords"]:
                assert keyword.lower() in response.text.lower()
        
        if case.get("should_escalate"):
            assert response.escalated is True
```

---

## 7. Multi-Tenancy Testing

Multi-tenancy is the highest-risk area. A single tenant isolation bug could be catastrophic for a SaaS product. Every data access path must be tested.

### 7.1 Isolation Test Pattern

```python
class TestTenantIsolation:
    """
    These tests create two tenants and verify that 
    each can only access their own data. 
    Run for every resource type.
    """

    @pytest.fixture
    async def two_tenants(self, db_session):
        """Set up two tenants with data."""
        tenant_a = await TenantFactory.create(name="Company A")
        tenant_b = await TenantFactory.create(name="Company B")
        user_a = await UserFactory.create(tenant=tenant_a, role="admin")
        user_b = await UserFactory.create(tenant=tenant_b, role="admin")
        ticket_a = await TicketFactory.create(tenant=tenant_a, created_by=user_a)
        ticket_b = await TicketFactory.create(tenant=tenant_b, created_by=user_b)
        return {
            "tenant_a": tenant_a, "tenant_b": tenant_b,
            "user_a": user_a, "user_b": user_b,
            "ticket_a": ticket_a, "ticket_b": ticket_b,
        }

    async def test_list_tickets_isolated(self, client, two_tenants):
        """Tenant A cannot see Tenant B tickets."""
        headers_a = make_auth_headers(two_tenants["user_a"])
        response = await client.get("/api/v1/tickets", headers=headers_a)
        ticket_ids = [t["id"] for t in response.json()["data"]]
        assert str(two_tenants["ticket_a"].id) in ticket_ids
        assert str(two_tenants["ticket_b"].id) not in ticket_ids

    async def test_get_ticket_detail_cross_tenant_forbidden(
        self, client, two_tenants
    ):
        """Tenant A cannot access Tenant B ticket by ID."""
        headers_a = make_auth_headers(two_tenants["user_a"])
        response = await client.get(
            f"/api/v1/tickets/{two_tenants['ticket_b'].id}",
            headers=headers_a
        )
        assert response.status_code == 404  # Not 403 — don't leak existence

    async def test_rls_prevents_raw_sql_cross_tenant(self, db_session, two_tenants):
        """Even raw SQL respects RLS when tenant context is set."""
        # Set context to tenant A
        await db_session.execute(
            text("SET LOCAL app.current_tenant_id = :tid"),
            {"tid": str(two_tenants["tenant_a"].id)}
        )
        # Query all tickets (no WHERE clause)
        result = await db_session.execute(text("SELECT id FROM tickets"))
        ids = [str(row[0]) for row in result.fetchall()]
        assert str(two_tenants["ticket_a"].id) in ids
        assert str(two_tenants["ticket_b"].id) not in ids
```

### 7.2 Resources That Must Have Isolation Tests

- [ ] Tickets
- [ ] Ticket comments
- [ ] Ticket attachments
- [ ] Ticket history
- [ ] Users
- [ ] KB articles
- [ ] KB categories
- [ ] KB embeddings (FAISS)
- [ ] SLA policies
- [ ] SLA tracking
- [ ] AI conversations
- [ ] AI messages
- [ ] AI escalations
- [ ] Notifications
- [ ] Subscriptions
- [ ] Dashboard metrics

---

## 8. Performance Testing

### 8.1 Tool: Locust

```python
# tests/performance/locustfile.py

class ServiceDeskUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        """Login and get auth token."""
        response = self.client.post("/api/v1/auth/login", json={
            "email": "loadtest@example.com",
            "password": "testpassword"
        })
        self.token = response.json()["data"]["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    @task(3)
    def list_tickets(self):
        self.client.get("/api/v1/tickets?page=1&per_page=25", headers=self.headers)

    @task(2)
    def get_ticket_detail(self):
        self.client.get("/api/v1/tickets/random-uuid", headers=self.headers)

    @task(1)
    def create_ticket(self):
        self.client.post("/api/v1/tickets", headers=self.headers, json={
            "title": f"Load test ticket {random.randint(1, 10000)}",
            "description": "Performance testing ticket",
            "priority": "medium"
        })

    @task(2)
    def dashboard(self):
        self.client.get("/api/v1/dashboard/overview", headers=self.headers)

    @task(1)
    def kb_search(self):
        self.client.post("/api/v1/kb/search", headers=self.headers, json={
            "query": "password reset"
        })
```

### 8.2 Performance Targets

| Endpoint | Method | P50 | P99 | Target RPS |
|---|---|---|---|---|
| `/api/v1/tickets` | GET | < 50ms | < 150ms | 500 |
| `/api/v1/tickets/:id` | GET | < 30ms | < 100ms | 500 |
| `/api/v1/tickets` | POST | < 80ms | < 200ms | 100 |
| `/api/v1/dashboard/overview` | GET | < 80ms | < 200ms | 200 |
| `/api/v1/kb/search` | POST | < 100ms | < 300ms | 100 |
| `/api/v1/auth/login` | POST | < 100ms | < 200ms | 50 |
| `/api/v1/ai/chat` | POST | < 2s TTFB | < 5s TTFB | 50 |

### 8.3 Database Performance Tests

```python
# tests/performance/test_db_performance.py

class TestDatabasePerformance:
    async def test_ticket_list_with_10k_tickets(self, db_session, tenant):
        """Ticket listing stays fast with 10K tickets per tenant."""
        await create_bulk_tickets(db_session, tenant, count=10_000)
        
        start = time.monotonic()
        result = await ticket_service.list_tickets(
            tenant_id=tenant.id, page=1, per_page=25,
            status="open", sort_by="created_at"
        )
        elapsed_ms = (time.monotonic() - start) * 1000
        
        assert elapsed_ms < 100  # Must be under 100ms
        assert len(result.data) == 25

    async def test_dashboard_query_with_50k_tickets(self, db_session, tenant):
        """Dashboard stats from materialized view stay fast at scale."""
        await create_bulk_tickets(db_session, tenant, count=50_000)
        await refresh_materialized_views(db_session)
        
        start = time.monotonic()
        stats = await dashboard_service.get_overview(tenant.id)
        elapsed_ms = (time.monotonic() - start) * 1000
        
        assert elapsed_ms < 50  # Materialized view = fast
```

---

## 9. Security Testing

### 9.1 Authentication Tests

```python
class TestAuthSecurity:
    async def test_brute_force_protection(self, client):
        """Account is locked after 5 failed login attempts."""
        for i in range(5):
            await client.post("/api/v1/auth/login", json={
                "email": "user@example.com",
                "password": f"wrong{i}"
            })
        response = await client.post("/api/v1/auth/login", json={
            "email": "user@example.com",
            "password": "correct-password"
        })
        assert response.status_code == 429  # Too Many Requests

    async def test_expired_token_rejected(self, client):
        """Expired JWT tokens are rejected."""
        expired_token = create_access_token(user, expires_delta=timedelta(seconds=-1))
        response = await client.get(
            "/api/v1/tickets",
            headers={"Authorization": f"Bearer {expired_token}"}
        )
        assert response.status_code == 401

    async def test_refresh_token_reuse_revokes_family(self, client, user):
        """Using an already-rotated refresh token revokes all user tokens."""
        # Get initial tokens
        login_response = await client.post("/api/v1/auth/login", json={...})
        refresh_token_1 = login_response.cookies["refresh_token"]
        
        # Use refresh token (get new pair)
        await client.post("/api/v1/auth/refresh", cookies={"refresh_token": refresh_token_1})
        
        # Try to reuse old refresh token (should fail and revoke all)
        response = await client.post(
            "/api/v1/auth/refresh",
            cookies={"refresh_token": refresh_token_1}
        )
        assert response.status_code == 401
```

### 9.2 Authorization Tests

```python
class TestRBAC:
    async def test_customer_cannot_assign_tickets(self, client, customer_headers):
        response = await client.post(
            "/api/v1/tickets/uuid/assign",
            json={"agent_id": "uuid"},
            headers=customer_headers
        )
        assert response.status_code == 403

    async def test_customer_cannot_access_admin_endpoints(self, client, customer_headers):
        response = await client.get("/api/v1/admin/users", headers=customer_headers)
        assert response.status_code == 403

    async def test_agent_cannot_manage_billing(self, client, agent_headers):
        response = await client.put("/api/v1/billing/subscription", headers=agent_headers)
        assert response.status_code == 403

    async def test_customer_cannot_view_internal_comments(self, client, customer_headers, ticket_with_internal_comment):
        response = await client.get(
            f"/api/v1/tickets/{ticket.id}/comments",
            headers=customer_headers
        )
        comments = response.json()["data"]
        assert not any(c["is_internal"] for c in comments)
```

### 9.3 Input Validation Tests

```python
class TestInputValidation:
    async def test_xss_in_ticket_title_sanitized(self, client, auth_headers):
        response = await client.post("/api/v1/tickets", headers=auth_headers, json={
            "title": "<script>alert('xss')</script>",
            "description": "test"
        })
        data = response.json()["data"]
        assert "<script>" not in data["title"]

    async def test_sql_injection_in_search(self, client, auth_headers):
        response = await client.post("/api/v1/kb/search", headers=auth_headers, json={
            "query": "'; DROP TABLE tickets; --"
        })
        assert response.status_code in [200, 422]  # No 500

    async def test_oversized_payload_rejected(self, client, auth_headers):
        response = await client.post("/api/v1/tickets", headers=auth_headers, json={
            "title": "Test",
            "description": "x" * 1_000_001  # 1MB+
        })
        assert response.status_code == 422
```

---

## 10. Coverage Requirements

### 10.1 Coverage Thresholds

| Module | Minimum Coverage | Critical Path Coverage |
|---|---|---|
| **auth** | 90% | Token management: 95% |
| **tenants** | 85% | Isolation middleware: 95% |
| **tickets** | 85% | CRUD + status transitions: 90% |
| **sla** | 90% | Breach detection: 95% |
| **ai** | 80% | Escalation logic: 90% |
| **knowledge_base** | 80% | Search: 85% |
| **billing** | 90% | Webhook handling: 95% |
| **notifications** | 80% | - |
| **dashboard** | 75% | - |
| **Frontend components** | 80% | - |
| **Overall** | **80% minimum** | **Critical paths: 90%+** |

### 10.2 Coverage Enforcement

```ini
# pyproject.toml
[tool.pytest.ini_options]
addopts = "--cov=app --cov-report=html --cov-report=term --cov-fail-under=80"

[tool.coverage.run]
source = ["app"]
omit = ["app/migrations/*", "app/config.py"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "if TYPE_CHECKING:",
    "if __name__ == .__main__.",
]
```

```yaml
# .github/workflows/ci.yml (excerpt)
- name: Run tests with coverage
  run: pytest --cov=app --cov-fail-under=80
  
- name: Upload coverage to Codecov
  uses: codecov/codecov-action@v3
```

---

## 11. CI Integration

### 11.1 Test Execution in CI

```mermaid
graph LR
    PUSH[Git Push] --> LINT[Lint + Type Check]
    LINT --> UNIT[Unit Tests]
    UNIT --> INT[Integration Tests]
    INT --> FRONTEND[Frontend Tests]
    FRONTEND --> COV[Coverage Report]
    COV --> GATE{Coverage >= 80%}
    GATE -->|Yes| PASS[✅ Build Passes]
    GATE -->|No| FAIL[❌ Build Fails]
```

### 11.2 CI Pipeline Stages

| Stage | Tools | Duration Target |
|---|---|---|
| Lint | ruff, mypy, eslint, tsc | < 30s |
| Unit Tests | pytest (unit only), vitest | < 30s |
| Integration Tests | pytest (integration), Docker services | < 3min |
| Frontend Tests | vitest + RTL | < 1min |
| Coverage Report | pytest-cov, codecov | < 10s |
| Build | docker build | < 2min |
| **Total** | | **< 7min** |

### 11.3 Test Services in CI

```yaml
# GitHub Actions services for integration tests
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
```

---

## 12. Test Data Management

### 12.1 Factory Pattern

```python
# tests/factories.py

class TenantFactory(factory.Factory):
    class Meta:
        model = Tenant

    id = factory.LazyFunction(uuid4)
    name = factory.Faker("company")
    slug = factory.LazyAttribute(lambda o: slugify(o.name))
    status = "active"
    plan = "pro"

class UserFactory(factory.Factory):
    class Meta:
        model = User

    id = factory.LazyFunction(uuid4)
    tenant = factory.SubFactory(TenantFactory)
    email = factory.Faker("email")
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    password_hash = factory.LazyFunction(lambda: hash_password("testpass123"))
    role = "customer"
    is_active = True

class TicketFactory(factory.Factory):
    class Meta:
        model = Ticket

    id = factory.LazyFunction(uuid4)
    tenant = factory.SubFactory(TenantFactory)
    title = factory.Faker("sentence", nb_words=6)
    description = factory.Faker("paragraph")
    status = "new"
    priority = "medium"
    category = factory.Faker("random_element", elements=["network", "hardware", "software", "access"])
    created_by = factory.SubFactory(UserFactory)
```

### 12.2 Seed Data for Development

```python
# scripts/seed_data.py
# Creates realistic test data for local development

async def seed_development_data():
    """Seed database with realistic data for development."""
    # Create demo tenant
    tenant = await create_tenant(name="Acme Corp", slug="acme", plan="enterprise")
    
    # Create users
    admin = await create_user(tenant, "admin@acme.com", "admin")
    agents = [await create_user(tenant, f"agent{i}@acme.com", "agent") for i in range(5)]
    customers = [await create_user(tenant, f"customer{i}@acme.com", "customer") for i in range(20)]
    
    # Create SLA policies
    await create_default_sla_policies(tenant)
    
    # Create KB articles
    await create_sample_kb_articles(tenant, admin, count=50)
    
    # Create tickets across all statuses
    await create_sample_tickets(tenant, customers, agents, count=200)
    
    # Create AI conversations
    await create_sample_ai_conversations(tenant, customers, count=30)
```

### 12.3 Test Isolation

Every test runs in its own database transaction that is rolled back after the test completes. This ensures:

- Tests are independent — no state leakage between tests
- Tests are fast — no need to rebuild the database
- Tests are deterministic — same results every run
- Parallel execution is safe with `pytest-xdist`

---

## Appendix: Test File Structure

```
tests/
├── conftest.py                    # Global fixtures
├── factories.py                   # Factory-Boy factories
├── helpers.py                     # Test utility functions
├── unit/
│   ├── test_auth_service.py
│   ├── test_ticket_service.py
│   ├── test_sla_service.py
│   ├── test_ai_service.py
│   ├── test_kb_service.py
│   ├── test_billing_service.py
│   └── test_notification_service.py
├── integration/
│   ├── test_auth_endpoints.py
│   ├── test_ticket_endpoints.py
│   ├── test_sla_endpoints.py
│   ├── test_ai_endpoints.py
│   ├── test_kb_endpoints.py
│   ├── test_billing_endpoints.py
│   ├── test_notification_endpoints.py
│   ├── test_dashboard_endpoints.py
│   └── test_tenant_isolation.py
├── e2e/
│   ├── test_ticket_lifecycle.py
│   ├── test_ai_resolution_flow.py
│   ├── test_billing_flow.py
│   └── test_onboarding_flow.py
├── performance/
│   ├── locustfile.py
│   ├── test_db_performance.py
│   └── test_api_performance.py
├── security/
│   ├── test_auth_security.py
│   ├── test_rbac.py
│   └── test_input_validation.py
└── evaluation/
    └── test_ai_quality.py
```
