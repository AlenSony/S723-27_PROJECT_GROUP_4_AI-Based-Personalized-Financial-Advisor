import uuid
import re
from typing import List, Dict, Any

def create_chunks(snapshot: Dict[str, Any], max_tokens: int = 300) -> List[Dict[str, Any]]:
    """
    Splits the raw_text of a bank loan snapshot into semantic chunks.
    Aware of paragraphs to avoid mid-sentence splits.
    """
    raw_text = snapshot.get("raw_text", "")
    if not raw_text:
        return []
        
    # Split by double newlines to separate paragraphs
    paragraphs = [p.strip() for p in re.split(r'\n\s*\n', raw_text) if p.strip()]
    
    chunks = []
    current_chunk_text = ""
    
    def estimate_tokens(text: str) -> int:
        # Rough token estimation (1 word ~ 1.3 tokens)
        return int(len(text.split()) * 1.3)
        
    for p in paragraphs:
        if estimate_tokens(p) > max_tokens:
            # Paragraph is too large, split by sentences safely
            sentences = re.split(r'(?<=[.!?])\s+', p)
            for s in sentences:
                if estimate_tokens(current_chunk_text + " " + s) > max_tokens and current_chunk_text:
                    chunks.append(current_chunk_text.strip())
                    current_chunk_text = s
                else:
                    current_chunk_text += " " + s
        else:
            if estimate_tokens(current_chunk_text + "\n\n" + p) > max_tokens and current_chunk_text:
                chunks.append(current_chunk_text.strip())
                current_chunk_text = p
            else:
                current_chunk_text += "\n\n" + p if current_chunk_text else p
                
    if current_chunk_text:
        chunks.append(current_chunk_text.strip())
        
    chunk_records = []
    for chunk_text in chunks:
        chunk_records.append({
            "chunk_id": str(uuid.uuid4()),
            "bank_id": snapshot.get("bank_id"),
            "bank_name": snapshot.get("bank_name", snapshot.get("bank_id")),
            "loan_type": snapshot.get("loan_type"),
            "source_url": snapshot.get("url"),
            "fetched_at": snapshot.get("fetched_at"),
            "text": chunk_text,
            "parsed_fields": snapshot.get("parsed_fields", {})
        })
        
    return chunk_records
