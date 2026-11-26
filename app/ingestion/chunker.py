"""Text chunking strategies.

Uses a parent-child strategy:
  - Parent chunks (~800 tokens) are stored in Qdrant with full context.
  - Child chunks (~200 tokens, 50 overlap) are used for retrieval,
    but the parent is returned to the LLM for richer context.

Each chunk carries metadata: document_id, page, chunk_index, is_child.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ingestion.parser import PageContent


@dataclass
class TextChunk:
    text: str
    document_id: str
    document_name: str
    page_number: int
    chunk_index: int
    is_child: bool = False
    parent_chunk_index: int | None = None
    metadata: dict = field(default_factory=dict)

    def to_langchain_doc(self):
        """Convert to LangChain Document for Qdrant ingestion."""
        from langchain_core.documents import Document
        return Document(
            page_content=self.text,
            metadata={
                "document_id": self.document_id,
                "document_name": self.document_name,
                "page_number": self.page_number,
                "chunk_index": self.chunk_index,
                "is_child": self.is_child,
                "parent_chunk_index": self.parent_chunk_index,
                **self.metadata,
            },
        )


def chunk_pages(
    pages: list[PageContent],
    document_id: str,
    document_name: str,
    parent_chunk_size: int = 800,
    child_chunk_size: int = 200,
    child_overlap: int = 50,
) -> list[TextChunk]:
    """Split pages into parent+child chunks with provenance metadata."""

    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=parent_chunk_size,
        chunk_overlap=100,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=child_chunk_size,
        chunk_overlap=child_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    all_chunks: list[TextChunk] = []
    chunk_index = 0

    for page in pages:
        if not page.text.strip():
            continue

        parent_texts = parent_splitter.split_text(page.text)

        for p_idx, parent_text in enumerate(parent_texts):
            parent_chunk = TextChunk(
                text=parent_text,
                document_id=document_id,
                document_name=document_name,
                page_number=page.page_number,
                chunk_index=chunk_index,
                is_child=False,
            )
            all_chunks.append(parent_chunk)
            parent_idx = chunk_index
            chunk_index += 1

            # Child chunks (used for dense retrieval)
            child_texts = child_splitter.split_text(parent_text)
            for child_text in child_texts:
                child_chunk = TextChunk(
                    text=child_text,
                    document_id=document_id,
                    document_name=document_name,
                    page_number=page.page_number,
                    chunk_index=chunk_index,
                    is_child=True,
                    parent_chunk_index=parent_idx,
                )
                all_chunks.append(child_chunk)
                chunk_index += 1

    return all_chunks
