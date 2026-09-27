from datetime import datetime, timezone
from typing import List, Dict, Any
import numpy as np

from app.rag.embed_store import LocalEmbedStore

class LoanRetriever:
    def __init__(self, embed_store: LocalEmbedStore):
        self.store = embed_store
        
    def retrieve_bank_context(self, loan_type: str, requested_amount: float, tenure_months: int, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        1. FIRST apply deterministic structural pre-filter using parsed_fields.
        2. THEN run semantic search over the remaining candidate chunks.
        """
        valid_indices = []
        now = datetime.now(timezone.utc)
        
        # 1. Deterministic Pre-filter
        for idx, candidate in enumerate(self.store.metadata_store):
            snap_id = candidate.get("bank_id")
            
            # Skip chunks that belong to older versions of snapshots
            if snap_id in self.store.snapshot_hashes and candidate.get("snapshot_hash") != self.store.snapshot_hashes[snap_id]:
                continue
                
            parsed = candidate.get("parsed_fields", {})
            
            # Filter by loan type (if parsed)
            c_loan_type = candidate.get("loan_type", "")
            if c_loan_type and loan_type.lower() not in c_loan_type.lower():
                continue
                
            # Filter by amount (if bounds exist in parsed fields)
            min_amount = parsed.get("min_loan_amount")
            max_amount = parsed.get("max_loan_amount")
            if min_amount is not None and requested_amount < min_amount:
                continue
            if max_amount is not None and requested_amount > max_amount:
                continue
                
            # Filter by tenure (if bounds exist in parsed fields)
            min_tenure = parsed.get("min_tenure_months")
            max_tenure = parsed.get("max_tenure_months")
            if min_tenure is not None and tenure_months < min_tenure:
                continue
            if max_tenure is not None and tenure_months > max_tenure:
                continue
                
            valid_indices.append(idx)
            
        if not valid_indices:
            return []
            
        # 2. Semantic search over the REMAINING candidate chunks
        query = f"Personal loan interest rates and eligibility for {requested_amount} over {tenure_months} months."
        query_embedding = self.store.model.encode([query], convert_to_numpy=True)[0]
        
        scored_candidates = []
        for idx in valid_indices:
            # Reconstruct embedding from FAISS IndexFlatL2
            emb = self.store.index.reconstruct(idx)
            
            # Calculate L2 distance
            distance = np.linalg.norm(emb - query_embedding)
            
            candidate = self.store.metadata_store[idx].copy()
            candidate["score"] = float(distance)
            
            # Staleness check (configurable threshold: 7 days)
            fetched_at_str = candidate.get("fetched_at")
            is_stale = False
            if fetched_at_str:
                try:
                    # Clean the Z if present for isoformat compatibility across older python versions
                    fetched_at_str = fetched_at_str.replace("Z", "+00:00")
                    fetched_at = datetime.fromisoformat(fetched_at_str)
                    
                    # If fetched_at is naive, assume UTC
                    if fetched_at.tzinfo is None:
                        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
                        
                    if (now - fetched_at).days > 7:
                        is_stale = True
                except ValueError:
                    pass
                    
            candidate["stale"] = is_stale
            scored_candidates.append(candidate)
            
        # Sort by L2 distance (lower is closer/better)
        scored_candidates.sort(key=lambda x: x["score"])
        
        return scored_candidates[:top_k]
