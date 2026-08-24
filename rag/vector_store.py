"""
Vector DB with HNSW ANN Indexing and Metadata Filtering.
"""
import os
import hashlib
import chromadb
from chromadb import Documents, EmbeddingFunction, Embeddings
from typing import List, Dict, Any, Optional


class FastDeterministicEmbeddingFunction(EmbeddingFunction[Documents]):
    """100% Offline deterministic embedding function (128-dim normalized)."""
    
    def __init__(self, dim: int = 128):
        self.dim = dim

    def name(self) -> str:
        return "fast_deterministic"

    def __call__(self, input: Documents) -> Embeddings:
        embeddings = []
        for text in input:
            vec = []
            for i in range(self.dim):
                h = hashlib.sha256(f"{text}_{i}".encode("utf-8")).hexdigest()
                val = (int(h[:8], 16) / 0xFFFFFFFF) * 2.0 - 1.0
                vec.append(val)
            # L2 normalize
            norm = sum(x * x for x in vec) ** 0.5 or 1.0
            embeddings.append([x / norm for x in vec])
        return embeddings


class VectorStoreManager:
    def __init__(
        self,
        collection_name: str = "company_docs",
        persist_dir: str = "./db/chroma",
        embedding_function: Optional[Any] = None,
    ):
        os.makedirs(persist_dir, exist_ok=True)
        self.client = chromadb.PersistentClient(path=persist_dir)
        ef = embedding_function or FastDeterministicEmbeddingFunction()
        
        try:
            self.collection = self.client.get_collection(name=collection_name, embedding_function=ef)
        except Exception:
            try:
                self.collection = self.client.create_collection(
                    name=collection_name,
                    metadata={"hnsw:space": "cosine"},
                    embedding_function=ef,
                )
            except Exception:
                self.client.delete_collection(name=collection_name)
                self.collection = self.client.create_collection(
                    name=collection_name,
                    metadata={"hnsw:space": "cosine"},
                    embedding_function=ef,
                )

    def add_chunks(self, ids: List[str], documents: List[str], metadatas: List[Dict[str, Any]]) -> None:
        self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)

    def delete_chunks(self, ids: List[str]) -> None:
        """Remove document chunks from the persistent collection."""
        self.collection.delete(ids=ids)

    def list_all_documents(self) -> List[Dict[str, Any]]:
        """Return all indexed documents for Admin inspection."""
        data = self.collection.get()
        docs = []
        if data and data.get("ids"):
            for i in range(len(data["ids"])):
                docs.append({
                    "id": data["ids"][i],
                    "content": data["documents"][i] if data.get("documents") else "",
                    "metadata": data["metadatas"][i] if data.get("metadatas") else {},
                })
        return docs

    def similarity_search(self, query: str, top_k: int = 5, where_filter: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        results = self.collection.query(
            query_texts=[query],
            n_results=top_k,
            where=where_filter
        )
        parsed = []
        if results and results.get("documents") and results["documents"][0]:
            for i in range(len(results["documents"][0])):
                parsed.append({
                    "id": results["ids"][0][i],
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i] if results.get("metadatas") else {}
                })
        return parsed
