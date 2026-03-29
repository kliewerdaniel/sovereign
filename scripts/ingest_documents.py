#!/usr/bin/env python3
"""Ingest documents from a directory into SOVEREIGN's memory layer."""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sovereign.config.loader import load_config
from sovereign.memory.document_loader import DocumentLoader
from sovereign.memory.vector_store import SovereignVectorStore
from sovereign.memory.knowledge_graph import SovereignKnowledgeGraph


def main():
    parser = argparse.ArgumentParser(description="Ingest documents into SOVEREIGN")
    parser.add_argument("--source", required=True, help="Source directory or file")
    parser.add_argument("--config", default="./config/sovereign.yaml", help="Config file path")
    parser.add_argument("--no-graph", action="store_true", help="Skip knowledge graph construction")
    args = parser.parse_args()

    config = load_config(args.config)
    loader = DocumentLoader()
    vector_store = SovereignVectorStore(config.get("vector_config", {}))
    kg = SovereignKnowledgeGraph(config.get("graph_config", {}))

    # Load documents
    if os.path.isdir(args.source):
        documents = loader.load_directory(args.source)
    elif os.path.isfile(args.source):
        documents = loader.load_file(args.source)
    else:
        print(f"Error: {args.source} not found")
        sys.exit(1)

    if not documents:
        print("No documents found to ingest.")
        sys.exit(0)

    print(f"Loaded {len(documents)} document(s)")

    # Store in vector store
    doc_ids = vector_store.embed_and_store(documents)
    print(f"Stored {len(doc_ids)} embedding(s) in vector store")

    # Build knowledge graph nodes
    if not args.no_graph:
        for doc in documents:
            node = kg.add_node(
                label="DOCUMENT",
                content=doc["content"][:500],
                source_document_id=doc["id"],
                confidence=1.0,
                metadata={"source": doc.get("source"), "doc_type": doc.get("doc_type")},
            )
            print(f"  KG node: {node.id[:8]}... <- {doc.get('source', 'unknown')}")

    print(f"\nIngestion complete. {len(doc_ids)} documents stored.")


if __name__ == "__main__":
    main()