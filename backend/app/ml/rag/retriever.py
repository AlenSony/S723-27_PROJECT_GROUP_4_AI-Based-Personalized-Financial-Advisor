import faiss
import pickle

from sentence_transformers import (
    SentenceTransformer
)

model = SentenceTransformer(
    "all-MiniLM-L6-v2"
)

index = faiss.read_index(
    "app/ml/rag/vector_store/loan_index.faiss"
)

with open(
    "app/ml/rag/vector_store/documents.pkl",
    "rb"
) as f:
    docs = pickle.load(f)


def retrieve(query):

    vector = model.encode([query])

    _, indices = index.search(
        vector,
        3
    )

    return [
        docs[i]
        for i in indices[0]
    ]