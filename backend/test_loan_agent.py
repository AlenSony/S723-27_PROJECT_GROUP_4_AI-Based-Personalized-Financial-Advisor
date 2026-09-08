from app.rag.loan_retriever import retrieve_loans

def ask_agent(question):

    print("\nUSER:")
    print(question)

    print("\nRAG SEARCHING...")
    loans = retrieve_loans(question)

    print("\nTOP MATCHES:\n")

    for loan in loans:
        print("\nLoan Name:", loan["loan_name"])
        print("Bank:", loan["bank_name"])
        print("Interest Rate:", loan["interest_rate"])
        print("Tenure:", loan["max_tenure"])
        print("Eligibility:", loan["eligibility"])
        print("Similarity:", round(loan["similarity_score"], 3))
        print("-" * 60)

if __name__ == "__main__":

    while True:

        q = input("\nAsk Loan Agent: ")

        if q.lower() == "exit":
            break

        ask_agent(q)