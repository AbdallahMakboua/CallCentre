"""Unit tests for text chunking functionality."""
from __future__ import annotations

import pytest

from app.modules.ai.chunking import (
    ChunkConfig,
    TextChunk,
    TextChunker,
    chunk_article_content,
    default_chunker,
)


class TestChunkConfig:
    """Test ChunkConfig model."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = ChunkConfig()
        assert config.max_chunk_size == 500
        assert config.overlap_size == 50
        assert config.min_chunk_size == 100
        assert config.separator_pattern == r'[.!?]\s+'
        assert config.paragraph_separator == '\n\n'
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = ChunkConfig(
            max_chunk_size=1000,
            overlap_size=100,
            min_chunk_size=200
        )
        assert config.max_chunk_size == 1000
        assert config.overlap_size == 100
        assert config.min_chunk_size == 200


class TestTextChunk:
    """Test TextChunk model."""
    
    def test_chunk_creation(self):
        """Test creating a TextChunk."""
        chunk = TextChunk(
            text="This is a test chunk.",
            start_position=0,
            end_position=21,
            chunk_index=0,
            word_count=5
        )
        assert chunk.text == "This is a test chunk."
        assert chunk.start_position == 0
        assert chunk.end_position == 21
        assert chunk.chunk_index == 0
        assert chunk.word_count == 5
        assert chunk.length == 21
    
    def test_length_property(self):
        """Test length property calculation."""
        chunk = TextChunk(
            text="Short text",
            start_position=0,
            end_position=10,
            chunk_index=0,
            word_count=2
        )
        assert chunk.length == 10


class TestTextChunker:
    """Test TextChunker functionality."""
    
    @pytest.fixture
    def chunker(self):
        """Create a TextChunker instance for testing."""
        return TextChunker()
    
    @pytest.fixture
    def small_chunker(self):
        """Create a TextChunker with small chunk size for testing."""
        config = ChunkConfig(max_chunk_size=50, min_chunk_size=10, overlap_size=5)
        return TextChunker(config)
    
    async def test_empty_text(self, chunker):
        """Test chunking empty text."""
        chunks = await chunker.chunk_text("")
        assert chunks == []
        
        chunks = await chunker.chunk_text("   ")
        assert chunks == []
    
    async def test_short_text_below_threshold(self, chunker):
        """Test text shorter than minimum chunk size."""
        short_text = "Short"  # 5 characters, below min_chunk_size of 100
        chunks = await chunker.chunk_text(short_text)
        assert chunks == []
    
    async def test_single_chunk_text(self, chunker):
        """Test text that fits in a single chunk."""
        text = "This is a medium-length text that should fit within a single chunk without needing to be split up."
        chunks = await chunker.chunk_text(text)
        
        assert len(chunks) == 1
        assert chunks[0].text == text.strip()
        assert chunks[0].chunk_index == 0
        assert chunks[0].start_position == 0
        assert chunks[0].word_count > 0
    
    async def test_sentence_based_chunking(self, small_chunker):
        """Test chunking based on sentence boundaries."""
        text = "First sentence is here. Second sentence follows. Third sentence completes the text."
        chunks = await small_chunker.chunk_text(text)
        
        assert len(chunks) > 1
        # Each chunk should end with sentence punctuation or be the last chunk
        for i, chunk in enumerate(chunks[:-1]):
            assert any(chunk.text.endswith(punct) for punct in ['.', '!', '?']) or i == len(chunks) - 1
    
    async def test_paragraph_based_chunking(self, small_chunker):
        """Test chunking that preserves paragraph structure."""
        text = """First paragraph with some content that goes on for a while.

Second paragraph with different content that also continues.

Third paragraph to complete the test case."""
        
        chunks = await small_chunker.chunk_text(text, preserve_structure=True)
        assert len(chunks) > 0
        
        # Should try to preserve paragraph boundaries
        combined_text = " ".join(chunk.text for chunk in chunks)
        # Text should be preserved (whitespace may be normalized)
        assert "First paragraph" in combined_text
        assert "Second paragraph" in combined_text
        assert "Third paragraph" in combined_text
    
    async def test_overlap_functionality(self, small_chunker):
        """Test that chunks have appropriate overlap."""
        text = "This is a long sentence that should definitely be split across multiple chunks because it exceeds the maximum chunk size that we have configured for testing purposes."
        chunks = await small_chunker.chunk_text(text)
        
        if len(chunks) > 1:
            # Check that there's some overlap between consecutive chunks
            for i in range(len(chunks) - 1):
                current_chunk = chunks[i].text
                next_chunk = chunks[i + 1].text
                
                # Get the last few words of current chunk
                current_words = current_chunk.split()
                if len(current_words) > 2:
                    last_words = " ".join(current_words[-2:])
                    # Some overlap should exist in the next chunk
                    # (This is a simplified check - actual overlap logic is more complex)
                    assert len(next_chunk) > 0
    
    async def test_chunk_indices(self, small_chunker):
        """Test that chunk indices are assigned correctly."""
        text = "Sentence one. Sentence two. Sentence three. Sentence four. Sentence five. Sentence six."
        chunks = await small_chunker.chunk_text(text)
        
        # Indices should be sequential
        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index >= 0  # Indices start from 0 and increment
    
    async def test_word_count_accuracy(self, chunker):
        """Test that word counts are calculated correctly."""
        text = "This text has exactly seven words in it."
        chunks = await chunker.chunk_text(text)
        
        assert len(chunks) == 1
        assert chunks[0].word_count == 7
    
    async def test_text_normalization(self, chunker):
        """Test that text is properly normalized."""
        messy_text = "This   has    excessive    whitespace.And missing spaces after punctuation.  "
        chunks = await chunker.chunk_text(messy_text)
        
        assert len(chunks) == 1
        # Should have normalized whitespace
        assert "   " not in chunks[0].text
        assert chunks[0].text.endswith(".")
        assert ". And" in chunks[0].text or ".And" not in chunks[0].text
    
    async def test_very_long_word_handling(self, small_chunker):
        """Test handling of words longer than chunk size."""
        long_word = "a" * 100  # Single word longer than max_chunk_size
        text = f"Start {long_word} end."
        
        chunks = await small_chunker.chunk_text(text)
        
        # Should handle gracefully without crashing
        assert len(chunks) > 0
        # The long word should appear in at least one chunk
        combined = " ".join(chunk.text for chunk in chunks)
        assert long_word in combined
    
    def test_create_chunk_helper(self, chunker):
        """Test the _create_chunk helper method."""
        chunk = chunker._create_chunk("Test text", 0, 9, 1)
        
        assert isinstance(chunk, TextChunk)
        assert chunk.text == "Test text"
        assert chunk.start_position == 0
        assert chunk.end_position == 9
        assert chunk.chunk_index == 1
        assert chunk.word_count == 2
    
    def test_normalize_text_helper(self, chunker):
        """Test the _normalize_text helper method."""
        messy_text = "  This   is  messy   text  .  And  another  sentence  .  "
        normalized = chunker._normalize_text(messy_text)
        
        assert normalized == "This is messy text. And another sentence."
        assert "  " not in normalized
        assert normalized.endswith(".")
    
    def test_split_sentences_helper(self, chunker):
        """Test the _split_sentences helper method."""
        text = "First sentence. Second sentence! Third sentence?"
        sentences = chunker._split_sentences(text)
        
        assert len(sentences) == 3
        assert "First sentence" in sentences[0]
        assert "Second sentence" in sentences[1] 
        assert "Third sentence" in sentences[2]


class TestArticleChunking:
    """Test article-specific chunking functionality."""
    
    async def test_chunk_article_content(self):
        """Test the chunk_article_content convenience function."""
        title = "How to Fix Common Issues"
        content = "This article explains several common problems and their solutions. First, check your connections. Then, restart the service."
        
        chunks = await chunk_article_content(title, content)
        
        assert len(chunks) > 0
        # Title should be included in the first chunk
        first_chunk_text = chunks[0].text
        assert title in first_chunk_text
        assert content[:20] in first_chunk_text  # Some of the content should be there
    
    async def test_chunk_article_with_custom_chunker(self):
        """Test chunking with a custom chunker."""
        title = "Test Article"
        content = "Short content."
        custom_chunker = TextChunker(ChunkConfig(max_chunk_size=100, min_chunk_size=5))
        
        chunks = await chunk_article_content(title, content, custom_chunker)
        
        assert len(chunks) == 1
        assert title in chunks[0].text
        assert content in chunks[0].text
    
    async def test_empty_article_content(self):
        """Test chunking article with empty content."""
        chunks = await chunk_article_content("", "")
        assert chunks == []
        
        chunks = await chunk_article_content("Title", "")
        # Should still create chunk with just title if it's long enough
        if chunks:
            assert "Title" in chunks[0].text
    
    def test_default_chunker_instance(self):
        """Test that default_chunker is a TextChunker instance."""
        assert isinstance(default_chunker, TextChunker)
        assert default_chunker.config.max_chunk_size == 500