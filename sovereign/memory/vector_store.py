"""Vector store: dense semantic similarity retrieval via ChromaDB."""

import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

import chromadb
from chromadb.config import Settings


class SovereignVectorStore:
    """Local-first vector store with zero cloud dependency."""

    def __init__(self, config: Dict[str, Any]):
        self.persist_directory = config.get("persist_directory", "./data/chromadb")
        self.collection_name = config.get("collection_name", "sovereign_documents")

        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=Settings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def embed_and_store(self, documents: List[Dict[str, Any]]) -> List[str]:
        doc_ids = []
        for doc in documents:
            doc_id = doc.get("id", str(uuid.uuid4()))
            self.collection.add(
                documents=[doc["content"]],
                metadatas=[
                    {
                        "source": doc.get("source", "unknown"),
                        "doc_type": doc.get("doc_type", "text"),
                        "created_at": datetime.utcnow().isoformat(),
                        "provenance": doc.get("provenance", ""),
                    }
                ],
                ids=[doc_id],
            )
            doc_ids.append(doc_id)
        return doc_ids

    def query(
        self,
        query_text: str,
        n_results: int = 10,
        where_filter: Optional[Dict] = None,
    ) -> List[Dict[str, Any]]:
        results = self.collection.query(
            query_texts=[query_text],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )
        return [
            {
                "id": results["ids"][0][i],
                "content": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "relevance_score": 1.0 - results["distances"][0][i],
            }
            for i in range(len(results["ids"][0]))
        ]

    def delete(self, document_ids: List[str]) -> None:
        self.collection.delete(ids=document_ids)

    def count(self) -> int:
        return self.collection.count()