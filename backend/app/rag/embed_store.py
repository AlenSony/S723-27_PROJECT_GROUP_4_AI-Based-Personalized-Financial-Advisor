import os
import json
import hashlib
from typing import List, Dict, Any

from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

# We use all-MiniLM-L6-v2 because it is free, lightweight, runs locally without API keys, 
# and has good semantic representation for English text.
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
RAG_DIR = os.path.dirname(__file__)
FAISS_INDEX_PATH = os.path.join(RAG_DIR, "faiss_index.bin")
METADATA_PATH = os.path.join(RAG_DIR, "faiss_metadata.json")

class LocalEmbedStore:
    def __init__(self):
        self.model = SentenceTransformer(EMBEDDING_MODEL)
        self.dimension = self.model.get_sentence_embedding_dimension()
        
        self.index = faiss.IndexFlatL2(self.dimension)
        self.metadata_store = []
        self.snapshot_hashes = {}  # bank_id -> hash of raw_text
        
        self._load_store()
        
    def _load_store(self):
        if os.path.exists(FAISS_INDEX_PATH):
            try:
                self.index = faiss.read_index(FAISS_INDEX_PATH)
            except Exception:
                self.index = faiss.IndexFlatL2(self.dimension)
                
        if os.path.exists(METADATA_PATH):
            try:
                with open(METADATA_PATH, "r") as f:
                    data = json.load(f)
                    self.metadata_store = data.get("metadata", [])
                    self.snapshot_hashes = data.get("hashes", {})
            except Exception:
                pass
                
    def _save_store(self):
        faiss.write_index(self.index, FAISS_INDEX_PATH)
        with open(METADATA_PATH, "w") as f:
            json.dump({
                "metadata": self.metadata_store,
                "hashes": self.snapshot_hashes
            }, f)
            
    def compute_hash(self, text: str) -> str:
        return hashlib.md5(text.encode('utf-8')).hexdigest()
        
    def process_snapshots(self, snapshots: List[Dict[str, Any]], chunking_func):
        """
        Takes raw snapshots, applies re-embedding policy, chunks them, and adds to FAISS.
        Re-embedding policy: Only re-embed if the raw_text hash has changed.
        """
        needs_update = False
        new_chunks = []
        
        for snap in snapshots:
            snap_id = str(snap.get("bank_id"))
            raw_text = snap.get("raw_text", "")
            current_hash = self.compute_hash(raw_text)
            
            # Re-embed only if snapshot is new or has changed
            if snap_id not in self.snapshot_hashes or self.snapshot_hashes[snap_id] != current_hash:
                chunks = chunking_func(snap)
                
                # Tag chunks with the snapshot hash so we can filter out stale chunks in search
                for chunk in chunks:
                    chunk["snapshot_hash"] = current_hash
                    
                new_chunks.extend(chunks)
                self.snapshot_hashes[snap_id] = current_hash
                needs_update = True
                
        if needs_update and new_chunks:
            # We append to FAISS. 
            # Stale chunks from previous hashes of the same bank remain in the index physically,
            # but will be logically ignored during retrieval by checking snapshot_hashes.
            texts = [chunk["text"] for chunk in new_chunks]
            embeddings = self.model.encode(texts, convert_to_numpy=True)
            self.index.add(embeddings)
            self.metadata_store.extend(new_chunks)
            self._save_store()
