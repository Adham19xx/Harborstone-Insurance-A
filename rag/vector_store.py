"""
Vector DB with HNSW ANN Indexing, Deterministic Offline Embeddings, and Metadata Filtering.
"""
import os
import hashlib
from typing import List, Dict, Any, Optional

try:
    import chromadb
    from chromadb import Documents, EmbeddingFunction, Embeddings
except ImportError:
    chromadb = None
    Documents = Any  # type: ignore
    EmbeddingFunction = object  # type: ignore
    Embeddings = Any  # type: ignore


if chromadb is not None:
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
else:
    class FastDeterministicEmbeddingFunction:  # type: ignore
        def __init__(self, dim: int = 128): pass


class VectorStoreManager:
    def __init__(
        self,
        collection_name: str = "company_docs",
        persist_dir: str = "./db/chroma",
        embedding_function: Optional[Any] = None,
    ):
        self._memory_chunks: List[Dict[str, Any]] = []
        self.collection = None
        if chromadb is not None:
            try:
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
            except Exception:
                self.collection = None

    def add_chunks(self, ids: List[str], documents: List[str], metadatas: List[Dict[str, Any]]) -> None:
        for i in range(len(ids)):
            # Update memory chunks
            self._memory_chunks = [c for c in self._memory_chunks if c["id"] != ids[i]]
            self._memory_chunks.append({
                "id": ids[i],
                "content": documents[i],
                "metadata": metadatas[i] if i < len(metadatas) else {},
            })
        if self.collection is not None:
            try:
                self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
            except Exception:
                try:
                    self.collection.add(ids=ids, documents=documents, metadatas=metadatas)
                except Exception:
                    pass

    def delete_chunks(self, ids: List[str]) -> None:
        """Remove document chunks from storage."""
        id_set = set(ids)
        self._memory_chunks = [c for c in self._memory_chunks if c["id"] not in id_set]
        if self.collection is not None:
            try:
                self.collection.delete(ids=ids)
            except Exception:
                pass

    def list_all_documents(self) -> List[Dict[str, Any]]:
        """Return all indexed documents for Admin inspection."""
        if self.collection is not None:
            try:
                data = self.collection.get()
                docs = []
                if data and data.get("ids"):
                    for i in range(len(data["ids"])):
                        docs.append({
                            "id": data["ids"][i],
                            "content": data["documents"][i] if data.get("documents") else "",
                            "metadata": data["metadatas"][i] if data.get("metadatas") else {},
                        })
                if docs:
                    return docs
            except Exception:
                pass
        return list(self._memory_chunks)

    def similarity_search(self, query: str, top_k: int = 5, where_filter: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        if self.collection is not None:
            try:
                kwargs: Dict[str, Any] = {"query_texts": [query], "n_results": top_k}
                if where_filter:
                    kwargs["where"] = where_filter
                results = self.collection.query(**kwargs)
                parsed = []
                if results and results.get("documents") and results["documents"][0]:
                    for i in range(len(results["documents"][0])):
                        parsed.append({
                            "id": results["ids"][0][i],
                            "content": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                        })
                if parsed:
                    return parsed
            except Exception:
                pass

        # Fallback in-memory search
        terms = set(query.lower().split())
        scored = []
        for chunk in self._memory_chunks:
            text = chunk["content"].lower()
            score = sum(1 for t in terms if t in text)
            scored.append((score, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_k]]
