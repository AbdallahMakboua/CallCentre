"""Integration tests for KB routes."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession


class TestKBRoutes:
    """Test KB API routes."""

    @pytest.fixture
    def category_data(self):
        """Test category creation data."""
        return {
            "name": "Getting Started",
            "slug": "getting-started",
            "description": "Articles to help users get started",
            "sort_order": 1,
        }

    @pytest.fixture
    def article_data(self):
        """Test article creation data."""
        return {
            "title": "How to Create a Ticket",
            "slug": "how-to-create-a-ticket",
            "content": "# Creating a Ticket\n\nTo create a ticket, follow these steps:\n\n1. Click the 'New Ticket' button\n2. Fill out the form\n3. Submit",
            "status": "published",
            "tags": ["tutorial", "tickets"],
        }

    # ── Category Tests ────────────────────────────────────────────────────────

    def test_create_category_as_agent(
        self, 
        client: TestClient, 
        agent_headers: dict,
        category_data: dict,
    ):
        """Test category creation as agent."""
        response = client.post("/api/v1/kb/categories", json=category_data, headers=agent_headers)
        
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == category_data["name"]
        assert data["slug"] == category_data["slug"]
        assert data["description"] == category_data["description"]
        assert data["sort_order"] == category_data["sort_order"]
        assert "id" in data
        assert "created_at" in data

    def test_create_category_as_customer_forbidden(
        self, 
        client: TestClient, 
        customer_headers: dict,
        category_data: dict,
    ):
        """Test category creation as customer (should fail)."""
        response = client.post("/api/v1/kb/categories", json=category_data, headers=customer_headers)
        assert response.status_code == 403

    def test_create_category_duplicate_slug(
        self,
        client: TestClient,
        agent_headers: dict,
        category_data: dict,
    ):
        """Test category creation with duplicate slug."""
        # Create first category
        response1 = client.post("/api/v1/kb/categories", json=category_data, headers=agent_headers)
        assert response1.status_code == 201
        
        # Try to create duplicate
        response2 = client.post("/api/v1/kb/categories", json=category_data, headers=agent_headers)
        assert response2.status_code == 400
        assert "slug already exists" in response2.json()["detail"]

    def test_list_categories(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
        category_data: dict,
    ):
        """Test listing categories."""
        # Create a category first
        create_response = client.post("/api/v1/kb/categories", json=category_data, headers=agent_headers)
        assert create_response.status_code == 201
        
        # List categories as customer
        response = client.get("/api/v1/kb/categories", headers=customer_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert "data" in data
        assert "total" in data
        assert data["total"] >= 1
        assert len(data["data"]) >= 1
        assert data["data"][0]["name"] == category_data["name"]

    def test_get_category_tree(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
    ):
        """Test getting category tree."""
        # Create parent category
        parent_data = {
            "name": "Parent Category",
            "slug": "parent-category",
            "sort_order": 1,
        }
        parent_response = client.post("/api/v1/kb/categories", json=parent_data, headers=agent_headers)
        assert parent_response.status_code == 201
        parent_id = parent_response.json()["id"]
        
        # Create child category
        child_data = {
            "name": "Child Category",
            "slug": "child-category",
            "parent_id": parent_id,
            "sort_order": 1,
        }
        child_response = client.post("/api/v1/kb/categories", json=child_data, headers=agent_headers)
        assert child_response.status_code == 201
        
        # Get tree
        response = client.get("/api/v1/kb/categories/tree", headers=customer_headers)
        assert response.status_code == 200
        
        tree = response.json()
        assert isinstance(tree, list)
        # Should have the parent category with children
        parent_node = next((node for node in tree if node["name"] == "Parent Category"), None)
        assert parent_node is not None
        assert len(parent_node["children"]) >= 1
        assert parent_node["children"][0]["name"] == "Child Category"

    def test_update_category(
        self,
        client: TestClient,
        agent_headers: dict,
        category_data: dict,
    ):
        """Test updating category."""
        # Create category
        create_response = client.post("/api/v1/kb/categories", json=category_data, headers=agent_headers)
        assert create_response.status_code == 201
        category_id = create_response.json()["id"]
        
        # Update category
        update_data = {
            "name": "Updated Category Name",
            "description": "Updated description",
        }
        response = client.patch(f"/api/v1/kb/categories/{category_id}", json=update_data, headers=agent_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["description"] == update_data["description"]
        assert data["slug"] == "updated-category-name"  # Should auto-generate from name

    def test_delete_category(
        self,
        client: TestClient,
        agent_headers: dict,
        category_data: dict,
    ):
        """Test deleting category."""
        # Create category
        create_response = client.post("/api/v1/kb/categories", json=category_data, headers=agent_headers)
        assert create_response.status_code == 201
        category_id = create_response.json()["id"]
        
        # Delete category
        response = client.delete(f"/api/v1/kb/categories/{category_id}", headers=agent_headers)
        assert response.status_code == 204
        
        # Verify deletion
        get_response = client.get(f"/api/v1/kb/categories/{category_id}", headers=agent_headers)
        assert get_response.status_code == 404

    # ── Article Tests ─────────────────────────────────────────────────────────

    def test_create_article_as_agent(
        self,
        client: TestClient,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test article creation as agent."""
        response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == article_data["title"]
        assert data["slug"] == article_data["slug"]
        assert data["content"] == article_data["content"]
        assert data["status"] == article_data["status"]
        assert data["tags"] == article_data["tags"]
        assert data["content_html"] is not None  # Markdown should be rendered
        assert data["version"] == 1
        assert "author" in data
        assert "id" in data

    def test_create_article_as_customer_forbidden(
        self,
        client: TestClient,
        customer_headers: dict,
        article_data: dict,
    ):
        """Test article creation as customer (should fail)."""
        response = client.post("/api/v1/kb/articles", json=article_data, headers=customer_headers)
        assert response.status_code == 403

    def test_create_article_with_category(
        self,
        client: TestClient,
        agent_headers: dict,
        category_data: dict,
        article_data: dict,
    ):
        """Test creating article with category."""
        # Create category first
        cat_response = client.post("/api/v1/kb/categories", json=category_data, headers=agent_headers)
        assert cat_response.status_code == 201
        category_id = cat_response.json()["id"]
        
        # Create article with category
        article_data["category_id"] = category_id
        response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert response.status_code == 201
        
        data = response.json()
        assert data["category_id"] == category_id
        assert data["category"]["name"] == category_data["name"]

    def test_list_articles(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test listing articles."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        
        # List articles as customer (should see published articles)
        response = client.get("/api/v1/kb/articles", headers=customer_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert "data" in data
        assert "total" in data
        assert data["total"] >= 1
        assert len(data["data"]) >= 1
        
        # Find our article
        article = next((a for a in data["data"] if a["title"] == article_data["title"]), None)
        assert article is not None
        assert article["status"] == "published"

    def test_list_articles_access_control(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
    ):
        """Test article access control in listing."""
        # Create draft article
        draft_article = {
            "title": "Draft Article",
            "slug": "draft-article",
            "content": "This is a draft article",
            "status": "draft",
            "tags": ["draft"],
        }
        create_response = client.post("/api/v1/kb/articles", json=draft_article, headers=agent_headers)
        assert create_response.status_code == 201
        
        # Customer should not see draft articles
        customer_response = client.get("/api/v1/kb/articles", headers=customer_headers)
        assert customer_response.status_code == 200
        customer_data = customer_response.json()
        draft_in_customer_results = any(
            a["title"] == "Draft Article" for a in customer_data["data"]
        )
        assert not draft_in_customer_results
        
        # Agent should see draft articles
        agent_response = client.get("/api/v1/kb/articles", headers=agent_headers)
        assert agent_response.status_code == 200
        agent_data = agent_response.json()
        draft_in_agent_results = any(
            a["title"] == "Draft Article" for a in agent_data["data"]
        )
        assert draft_in_agent_results

    def test_get_article_by_id(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test getting article by ID."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        article_id = create_response.json()["id"]
        
        # Get article by ID
        response = client.get(f"/api/v1/kb/articles/{article_id}", headers=customer_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == article_id
        assert data["title"] == article_data["title"]
        assert data["view_count"] == 1  # Should increment on view

    def test_get_article_by_slug(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test getting article by slug."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        
        # Get article by slug
        response = client.get(f"/api/v1/kb/articles/slug/{article_data['slug']}", headers=customer_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["slug"] == article_data["slug"]
        assert data["title"] == article_data["title"]

    def test_update_article(
        self,
        client: TestClient,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test updating article."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        article_id = create_response.json()["id"]
        
        # Update article
        update_data = {
            "title": "Updated Article Title",
            "content": "# Updated Content\n\nThis is updated content.",
            "change_summary": "Updated title and content",
        }
        response = client.patch(f"/api/v1/kb/articles/{article_id}", json=update_data, headers=agent_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["title"] == update_data["title"]
        assert data["content"] == update_data["content"]
        assert data["version"] == 2  # Version should increment
        assert data["slug"] == "updated-article-title"  # Should auto-generate

    def test_delete_article(
        self,
        client: TestClient,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test deleting article."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        article_id = create_response.json()["id"]
        
        # Delete article
        response = client.delete(f"/api/v1/kb/articles/{article_id}", headers=agent_headers)
        assert response.status_code == 204
        
        # Verify deletion
        get_response = client.get(f"/api/v1/kb/articles/{article_id}", headers=agent_headers)
        assert get_response.status_code == 404

    def test_submit_article_feedback(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test submitting article feedback."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        article_id = create_response.json()["id"]
        
        # Submit positive feedback
        feedback_data = {"helpful": True}
        response = client.post(
            f"/api/v1/kb/articles/{article_id}/feedback", 
            json=feedback_data, 
            headers=customer_headers
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["helpful_count"] == 1
        assert data["not_helpful_count"] == 0
        assert data["helpfulness_score"] == 1.0

    def test_get_article_versions(
        self,
        client: TestClient,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test getting article version history."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        article_id = create_response.json()["id"]
        
        # Update article to create new version
        update_data = {
            "title": "Updated Title",
            "change_summary": "Updated title",
        }
        client.patch(f"/api/v1/kb/articles/{article_id}", json=update_data, headers=agent_headers)
        
        # Get versions
        response = client.get(f"/api/v1/kb/articles/{article_id}/versions", headers=agent_headers)
        assert response.status_code == 200
        
        versions = response.json()
        assert len(versions) == 2  # Initial + update
        assert versions[0]["version"] == 1
        assert versions[1]["version"] == 2
        assert versions[1]["change_summary"] == "Updated title"

    # ── Search Tests ──────────────────────────────────────────────────────────

    def test_search_articles(
        self,
        client: TestClient,
        customer_headers: dict,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test article search."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        
        # Search for article
        search_data = {
            "query": "create ticket",
            "limit": 10,
            "use_vector_search": False,  # Use full-text search for testing
        }
        response = client.post("/api/v1/kb/search", json=search_data, headers=customer_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert data["query"] == search_data["query"]
        assert "results" in data
        assert "total_found" in data
        assert "search_time_ms" in data
        assert not data["used_vector_search"]  # Should use full-text
        
        # Should find our article
        if data["total_found"] > 0:
            result = data["results"][0]
            assert "article" in result
            assert "relevance_score" in result
            assert result["relevance_score"] > 0

    def test_search_empty_query(
        self,
        client: TestClient,
        customer_headers: dict,
    ):
        """Test search with empty query."""
        search_data = {"query": "   "}
        response = client.post("/api/v1/kb/search", json=search_data, headers=customer_headers)
        assert response.status_code == 400
        assert "Invalid search query" in response.json()["detail"]

    # ── Public Endpoints Tests ───────────────────────────────────────────────

    def test_public_list_articles(
        self,
        client: TestClient,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test public article listing (no auth required)."""
        # Create published article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        
        # Access without authentication
        response = client.get("/api/v1/kb/public/articles")
        assert response.status_code == 200
        
        data = response.json()
        assert "data" in data
        # Should only see published articles
        for article in data["data"]:
            assert article["status"] == "published"

    def test_public_get_article_by_slug(
        self,
        client: TestClient,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test public article access by slug."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        
        # Access without authentication
        response = client.get(f"/api/v1/kb/public/articles/slug/{article_data['slug']}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["slug"] == article_data["slug"]
        assert data["status"] == "published"

    def test_public_search_articles(
        self,
        client: TestClient,
        agent_headers: dict,
        article_data: dict,
    ):
        """Test public article search."""
        # Create article
        create_response = client.post("/api/v1/kb/articles", json=article_data, headers=agent_headers)
        assert create_response.status_code == 201
        
        # Search without authentication
        search_data = {
            "query": "ticket",
            "use_vector_search": False,
        }
        response = client.post("/api/v1/kb/public/search", json=search_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["query"] == search_data["query"]
        # Should only find published articles
        for result in data["results"]:
            assert result["article"]["status"] == "published"

    # ── Document Upload Tests ─────────────────────────────────────────────────

    def test_upload_document(
        self,
        client: TestClient,
        agent_headers: dict,
    ):
        """Test document upload."""
        # Create mock file
        file_content = b"This is a test document content"
        files = {"file": ("test.txt", file_content, "text/plain")}
        
        response = client.post("/api/v1/kb/upload", files=files, headers=agent_headers)
        assert response.status_code == 200
        
        data = response.json()
        assert "message" in data
        assert "articles_created" in data
        assert "processing_time_ms" in data
        assert data["articles_created"] >= 1

    def test_upload_document_as_customer_forbidden(
        self,
        client: TestClient,
        customer_headers: dict,
    ):
        """Test document upload as customer (should fail)."""
        file_content = b"This is a test document content"
        files = {"file": ("test.txt", file_content, "text/plain")}
        
        response = client.post("/api/v1/kb/upload", files=files, headers=customer_headers)
        assert response.status_code == 403