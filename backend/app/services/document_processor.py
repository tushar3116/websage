from langchain_core.documents import Document

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:  # pragma: no cover
    from langchain.text_splitter import RecursiveCharacterTextSplitter

from app.services.extraction import ExtractedWebpage


class DocumentProcessor:
    """Converts extracted webpage content into chunked LangChain Documents."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = min(chunk_overlap, max(0, chunk_size - 1))
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )

    def process(self, webpage: ExtractedWebpage) -> list[Document]:
        """Create and split LangChain Documents with rich webpage metadata."""
        if not webpage.content.strip():
            return []

        headings_summary = " | ".join(webpage.headings[:15])
        base_doc = Document(
            page_content=webpage.content,
            metadata={
                "url": webpage.url,
                "source": webpage.url,
                "title": webpage.title,
                "headings": headings_summary,
            },
        )
        chunks = self.splitter.split_documents([base_doc])
        total_chunks = len(chunks)

        for idx, chunk in enumerate(chunks):
            chunk.metadata["chunk_index"] = idx
            chunk.metadata["total_chunks"] = total_chunks

        return chunks
