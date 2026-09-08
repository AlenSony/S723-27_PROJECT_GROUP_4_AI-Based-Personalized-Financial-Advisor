from app.rag.loan_retriever import retrieve_loans

results = retrieve_loans(
    "best home loan for salaried employee"
)

for r in results:
    print(r)
    print("-" * 50)