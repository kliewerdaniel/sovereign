"""Document loader: read text, markdown, PDF, and JSON files."""

import os
import uuid
from typing import List, Dict, Any


class DocumentLoader:
    """Load documents from filesystem for ingestion into memory layer."""

    SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf", ".json"}

    def load_file(self, filepath: str, provenance: str = "") -> List[Dict[str, Any]]:
        ext = os.path.splitext(filepath)[1].lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            return []

        if ext == ".pdf":
            content = self._read_pdf(filepath)
        elif ext == ".json":
            content = self._read_text(filepath)
        else:
            content = self._read_text(filepath)

        doc_type = {
            ".txt": "text",
            ".md": "markdown",
            ".markdown": "markdown",
            ".pdf": "pdf",
            ".json": "json",
        }.get(ext, "text")

        return [
            {
                "id": str(uuid.uuid4()),
                "content": content,
                "source": filepath,
                "doc_type": doc_type,
                "provenance": provenance or f"Loaded from {filepath}",
            }
        ]

    def load_directory(self, dirpath: str, provenance: str = "") -> List[Dict[str, Any]]:
        documents = []
        for root, _dirs, files in os.walk(dirpath):
            for fname in sorted(files):
                ext = os.path.splitext(fname)[1].lower()
                if ext in self.SUPPORTED_EXTENSIONS:
                    filepath = os.path.join(root, fname)
                    documents.extend(self.load_file(filepath, provenance))
        return documents

    def load_text(self, text: str, source: str = "direct", provenance: str = "") -> List[Dict[str, Any]]:
        return [
            {
                "id": str(uuid.uuid4()),
                "content": text,
                "source": source,
                "doc_type": "text",
                "provenance": provenance or "Direct text input",
            }
        ]

    def _read_text(self, filepath: str) -> str:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    def _read_pdf(self, filepath: str) -> str:
        try:
            from pypdf import PdfReader
            reader = PdfReader(filepath)
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except ImportError:
            return f"[PDF content from {filepath} - install pypdf for extraction]"