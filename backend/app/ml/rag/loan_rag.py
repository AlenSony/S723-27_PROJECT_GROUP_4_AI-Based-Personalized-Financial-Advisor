from app.ml.rag.retriever import (
    retrieve
)


def get_latest_loan_options(
    query
):

    results = retrieve(query)

    return {
        "recommendations": results
    }