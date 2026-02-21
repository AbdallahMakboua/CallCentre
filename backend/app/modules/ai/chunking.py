"""Text chunking utilities for Knowledge Base articles."""
from __future__ import annotations

import re
from typing import Generator

from pydantic import BaseModel


class ChunkConfig(BaseModel):
    """Configuration for text chunking."""
    
    max_chunk_size: int = 500
    overlap_size: int = 50
    min_chunk_size: int = 100
    separator_pattern: str = r'[.!?]\s+'
    paragraph_separator: str = '\n\n'


class TextChunk(BaseModel):
    """Represents a text chunk with metadata."""
    
    text: str
    start_position: int
    end_position: int
    chunk_index: int
    word_count: int
    
    @property
    def length(self) -> int:
        """Get the character length of the chunk."""
        return len(self.text)


class TextChunker:
    """Handles intelligent text chunking for embedding generation."""
    
    def __init__(self, config: ChunkConfig | None = None) -> None:
        """Initialize the text chunker with configuration.
        
        Args:
            config: Chunking configuration, defaults to ChunkConfig()
        """
        self.config = config or ChunkConfig()
        self.sentence_pattern = re.compile(self.config.separator_pattern)
    
    async def chunk_text(self, text: str, preserve_structure: bool = True) -> list[TextChunk]:
        """Chunk text into smaller segments optimized for embedding.
        
        Args:
            text: The text content to chunk
            preserve_structure: Whether to preserve paragraph structure when chunking
            
        Returns:
            List of TextChunk objects
        """
        if not text or len(text.strip()) < self.config.min_chunk_size:
            return []
        
        # Clean and normalize the text
        normalized_text = self._normalize_text(text)
        
        if preserve_structure:
            # Try paragraph-based chunking first
            paragraphs = normalized_text.split(self.config.paragraph_separator)
            if len(paragraphs) > 1:
                return await self._chunk_by_paragraphs(paragraphs)
        
        # Fall back to sentence-based chunking
        return await self._chunk_by_sentences(normalized_text)
    
    def _normalize_text(self, text: str) -> str:
        """Normalize text by removing excessive whitespace and fixing formatting.
        
        Args:
            text: Raw text to normalize
            
        Returns:
            Normalized text
        """
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Fix common formatting issues
        text = re.sub(r'\s+([.!?])', r'\1', text)  # Remove space before punctuation
        text = re.sub(r'([.!?])\s*([A-Z])', r'\1 \2', text)  # Ensure space after punctuation
        
        # Clean up paragraph separators
        text = re.sub(r'\n\s*\n', '\n\n', text)
        
        return text.strip()
    
    async def _chunk_by_paragraphs(self, paragraphs: list[str]) -> list[TextChunk]:
        """Chunk text by grouping paragraphs that fit within size limits.
        
        Args:
            paragraphs: List of paragraph strings
            
        Returns:
            List of TextChunk objects
        """
        chunks: list[TextChunk] = []
        current_chunk = ""
        current_start = 0
        chunk_index = 0
        
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            
            # If paragraph alone exceeds max size, split it further
            if len(paragraph) > self.config.max_chunk_size:
                # Save current chunk if it exists
                if current_chunk:
                    chunks.append(self._create_chunk(
                        current_chunk.strip(), 
                        current_start,
                        current_start + len(current_chunk),
                        chunk_index
                    ))
                    chunk_index += 1
                
                # Split the large paragraph
                para_chunks = await self._chunk_by_sentences(paragraph)
                for para_chunk in para_chunks:
                    chunks.append(self._create_chunk(
                        para_chunk.text,
                        current_start + para_chunk.start_position,
                        current_start + para_chunk.end_position,
                        chunk_index
                    ))
                    chunk_index += 1
                
                current_chunk = ""
                current_start += len(paragraph) + 2  # Account for paragraph separator
                continue
            
            # Try to add paragraph to current chunk
            test_chunk = current_chunk + ("\n\n" if current_chunk else "") + paragraph
            
            if len(test_chunk) <= self.config.max_chunk_size:
                current_chunk = test_chunk
            else:
                # Save current chunk and start new one
                if current_chunk:
                    chunks.append(self._create_chunk(
                        current_chunk.strip(),
                        current_start,
                        current_start + len(current_chunk),
                        chunk_index
                    ))
                    chunk_index += 1
                
                # Handle overlap if chunk is large enough
                if len(current_chunk) > self.config.overlap_size:
                    current_start += len(current_chunk) - self.config.overlap_size
                    overlap_text = current_chunk[-self.config.overlap_size:].lstrip()
                    current_chunk = overlap_text + "\n\n" + paragraph
                else:
                    current_start += len(current_chunk) + 2
                    current_chunk = paragraph
        
        # Add final chunk if it exists
        if current_chunk and len(current_chunk.strip()) >= self.config.min_chunk_size:
            chunks.append(self._create_chunk(
                current_chunk.strip(),
                current_start,
                current_start + len(current_chunk),
                chunk_index
            ))
        
        return chunks
    
    async def _chunk_by_sentences(self, text: str) -> list[TextChunk]:
        """Chunk text by grouping sentences that fit within size limits.
        
        Args:
            text: Text to chunk by sentences
            
        Returns:
            List of TextChunk objects
        """
        sentences = self._split_sentences(text)
        if not sentences:
            return []
        
        chunks: list[TextChunk] = []
        current_chunk = ""
        current_start = 0
        chunk_index = 0
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # If single sentence exceeds max size, split it by words
            if len(sentence) > self.config.max_chunk_size:
                if current_chunk:
                    # Save current chunk
                    chunks.append(self._create_chunk(
                        current_chunk.strip(),
                        current_start,
                        current_start + len(current_chunk),
                        chunk_index
                    ))
                    chunk_index += 1
                
                # Split sentence by words
                word_chunks = self._chunk_by_words(sentence, current_start + len(current_chunk))
                for word_chunk in word_chunks:
                    chunks.append(self._create_chunk(
                        word_chunk.text,
                        word_chunk.start_position,
                        word_chunk.end_position,
                        chunk_index
                    ))
                    chunk_index += 1
                
                current_chunk = ""
                current_start += len(sentence) + 1
                continue
            
            # Try to add sentence to current chunk
            test_chunk = current_chunk + (" " if current_chunk else "") + sentence
            
            if len(test_chunk) <= self.config.max_chunk_size:
                current_chunk = test_chunk
            else:
                # Save current chunk and start new one with overlap
                if current_chunk:
                    chunks.append(self._create_chunk(
                        current_chunk.strip(),
                        current_start,
                        current_start + len(current_chunk),
                        chunk_index
                    ))
                    chunk_index += 1
                
                # Add overlap from previous chunk
                if len(current_chunk) > self.config.overlap_size:
                    current_start += len(current_chunk) - self.config.overlap_size
                    overlap_text = current_chunk[-self.config.overlap_size:].lstrip()
                    current_chunk = overlap_text + " " + sentence
                else:
                    current_start += len(current_chunk) + 1
                    current_chunk = sentence
        
        # Add final chunk if it's large enough
        if current_chunk and len(current_chunk.strip()) >= self.config.min_chunk_size:
            chunks.append(self._create_chunk(
                current_chunk.strip(),
                current_start,
                current_start + len(current_chunk),
                chunk_index
            ))
        
        return chunks
    
    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences using regex pattern.
        
        Args:
            text: Text to split into sentences
            
        Returns:
            List of sentence strings
        """
        sentences = self.sentence_pattern.split(text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _chunk_by_words(self, text: str, start_offset: int = 0) -> Generator[TextChunk, None, None]:
        """Split overly long text by words as a last resort.
        
        Args:
            text: Text to split by words
            start_offset: Starting position offset
            
        Yields:
            TextChunk objects
        """
        words = text.split()
        current_chunk = ""
        current_start = start_offset
        chunk_index = 0
        
        for word in words:
            test_chunk = current_chunk + (" " if current_chunk else "") + word
            
            if len(test_chunk) <= self.config.max_chunk_size:
                current_chunk = test_chunk
            else:
                if current_chunk:
                    yield TextChunk(
                        text=current_chunk,
                        start_position=current_start,
                        end_position=current_start + len(current_chunk),
                        chunk_index=chunk_index,
                        word_count=len(current_chunk.split())
                    )
                    chunk_index += 1
                    current_start += len(current_chunk) + 1
                
                current_chunk = word
        
        # Yield final chunk if it exists
        if current_chunk:
            yield TextChunk(
                text=current_chunk,
                start_position=current_start,
                end_position=current_start + len(current_chunk),
                chunk_index=chunk_index,
                word_count=len(current_chunk.split())
            )
    
    def _create_chunk(self, text: str, start: int, end: int, index: int) -> TextChunk:
        """Create a TextChunk object with metadata.
        
        Args:
            text: Chunk text content
            start: Start position in original text
            end: End position in original text
            index: Chunk index
            
        Returns:
            TextChunk object
        """
        return TextChunk(
            text=text,
            start_position=start,
            end_position=end,
            chunk_index=index,
            word_count=len(text.split())
        )


# Default chunker instance
default_chunker = TextChunker()


async def chunk_article_content(
    title: str, 
    content: str, 
    chunker: TextChunker | None = None
) -> list[TextChunk]:
    """Convenience function to chunk KB article content with title.
    
    Args:
        title: Article title
        content: Article content
        chunker: Optional custom chunker, uses default if None
        
    Returns:
        List of TextChunk objects
    """
    if chunker is None:
        chunker = default_chunker
    
    # Combine title and content with clear separation
    full_text = f"{title}\n\n{content}"
    
    return await chunker.chunk_text(full_text, preserve_structure=True)