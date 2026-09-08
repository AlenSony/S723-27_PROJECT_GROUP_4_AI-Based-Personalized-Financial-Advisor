from pathlib import Path
from sentence_transformers import SentenceTransformer
import faiss
import pickle

DATA_DIR = Path("data")

model = SentenceTransformer(
    "all-MiniLM-L6-v2"
)

documents = []
embeddings = []

for file in DATA_DIR.glob("*.txt"):

    text = file.read_text(
        encoding="utf-8"
    )

    documents.append(text)

    embeddings.append(
        model.encode(text)
    )

dimension = len(embeddings[0])

index = faiss.IndexFlatL2(
    dimension
)

index.add(
    embeddings
)

faiss.write_index(
    index,
    "vector_store/loan_index.faiss"
)

with open(
    "vector_store/documents.pkl",
    "wb"
) as f:
    pickle.dump(documents, f)

print("RAG Index Created")