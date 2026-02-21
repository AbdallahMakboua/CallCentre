"""Exceptions for Knowledge Base module."""


class KBException(Exception):
    """Base exception for KB module."""
    pass


class CategoryNotFound(KBException):
    """Raised when a KB category is not found."""
    
    def __init__(self, category_id: str):
        self.category_id = category_id
        super().__init__(f"Category not found: {category_id}")


class CategorySlugExists(KBException):
    """Raised when trying to create/update category with duplicate slug."""
    
    def __init__(self, slug: str):
        self.slug = slug
        super().__init__(f"Category slug already exists: {slug}")


class CategoryHasChildren(KBException):
    """Raised when trying to delete category that has child categories."""
    
    def __init__(self, category_id: str):
        self.category_id = category_id
        super().__init__(f"Cannot delete category {category_id}: has child categories")


class CategoryCircularReference(KBException):
    """Raised when category parent would create circular reference."""
    
    def __init__(self, category_id: str, parent_id: str):
        self.category_id = category_id
        self.parent_id = parent_id
        super().__init__(f"Circular reference: category {category_id} cannot have parent {parent_id}")


class ArticleNotFound(KBException):
    """Raised when a KB article is not found."""
    
    def __init__(self, article_id: str):
        self.article_id = article_id
        super().__init__(f"Article not found: {article_id}")


class ArticleSlugExists(KBException):
    """Raised when trying to create/update article with duplicate slug."""
    
    def __init__(self, slug: str):
        self.slug = slug
        super().__init__(f"Article slug already exists: {slug}")


class ArticleNotPublished(KBException):
    """Raised when trying to access draft/archived article without permission."""
    
    def __init__(self, article_id: str):
        self.article_id = article_id
        super().__init__(f"Article {article_id} is not published")


class InvalidSearchQuery(KBException):
    """Raised when search query is invalid."""
    
    def __init__(self, message: str):
        super().__init__(f"Invalid search query: {message}")


class VectorSearchUnavailable(KBException):
    """Raised when FAISS vector search is not available."""
    
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        super().__init__(f"Vector search unavailable for tenant {tenant_id}")


class EmbeddingGenerationFailed(KBException):
    """Raised when embedding generation fails."""
    
    def __init__(self, text: str, error: str):
        self.text = text[:100] + "..." if len(text) > 100 else text
        self.error = error
        super().__init__(f"Failed to generate embedding for text '{self.text}': {error}")


class DocumentProcessingFailed(KBException):
    """Raised when document upload/processing fails."""
    
    def __init__(self, filename: str, error: str):
        self.filename = filename
        self.error = error
        super().__init__(f"Failed to process document '{filename}': {error}")
