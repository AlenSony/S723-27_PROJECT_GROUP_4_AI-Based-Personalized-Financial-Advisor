"""
Loan Knowledge Ingestion Pipeline.

Populates ChromaDB vector database with realistic, structured loan products,
RBI guidelines, NBFC offerings, and Government loan schemes.
"""

import logging
from typing import List, Dict, Any

from app.rag.loan_vector_store import get_loan_collection

logger = logging.getLogger(__name__)

# Sample curated dataset of official Indian loan products & RBI guidelines
LOAN_DATASET: List[Dict[str, Any]] = [
    # ── RBI Guidelines ──
    {
        "loan_id": "rbi_guideline_001",
        "bank_name": "Reserve Bank of India",
        "loan_name": "RBI Guidelines on Prepayment & Foreclosure Charges",
        "loan_type": "rbi_guideline",
        "interest_rate": "N/A",
        "processing_fee": "N/A",
        "min_income": 0,
        "max_tenure": "N/A",
        "eligibility": "All retail individual borrowers taking floating rate loans from Banks & NBFCs",
        "required_documents": "N/A",
        "prepayment_rules": "No foreclosure or prepayment penalty allowed on floating-rate term loans for individual borrowers",
        "source_url": "https://www.rbi.org.in/scripts/BS_CircularIndexDisplay.aspx",
        "last_updated": "2024-01-15",
        "content": "RBI Circular: Banks and NBFCs shall not charge any foreclosure charges or prepayment penalties on floating rate term loans granted to individual borrowers for non-business purposes. Fixed-rate loans may incur prepayment charges as specified in loan agreement."
    },
    {
        "loan_id": "rbi_guideline_002",
        "bank_name": "Reserve Bank of India",
        "loan_name": "RBI LTV Norms for Housing Loans",
        "loan_type": "rbi_guideline",
        "interest_rate": "N/A",
        "processing_fee": "N/A",
        "min_income": 0,
        "max_tenure": "30 years",
        "eligibility": "All home loan applicants",
        "required_documents": "N/A",
        "prepayment_rules": "No prepayment charges on floating rate home loans",
        "source_url": "https://www.rbi.org.in/scripts/BS_CircularIndexDisplay.aspx",
        "last_updated": "2024-02-10",
        "content": "RBI Loan-to-Value (LTV) Ratios: For home loans up to Rs 30 Lakhs, max LTV is 90%. For home loans between Rs 30 Lakhs and Rs 75 Lakhs, max LTV is 80%. For home loans above Rs 75 Lakhs, max LTV is 75%. Stamp duty and registration charges are not included in property value."
    },

    # ── Personal Loans ──
    {
        "loan_id": "hdfc_pers_001",
        "bank_name": "HDFC Bank",
        "loan_name": "HDFC Personal Loan for Salaried Professionals",
        "loan_type": "personal_loan",
        "interest_rate": "10.50% - 15.00% p.a.",
        "processing_fee": "Up to 1.50% or max Rs 4,999",
        "min_income": 25000,
        "max_tenure": "60 months",
        "eligibility": "Salaried employee aged 21-60 with min 1 year total work exp and 6 months at current company",
        "required_documents": "PAN Card, Aadhaar Card, last 3 months salary slips, 6 months bank statement",
        "prepayment_rules": "Allowed after 12 EMIs with 2% to 4% prepayment charge",
        "source_url": "https://www.hdfcbank.com/personal/borrow/popular-loans/personal-loan",
        "last_updated": "2025-01-10",
        "content": "HDFC Personal Loan offers collateral-free instant approval up to Rs 40 Lakhs for salaried individuals with minimum net monthly income of Rs 25,000. Interest rates start at 10.50% p.a. depending on credit score (750+ preferred)."
    },
    {
        "loan_id": "sbi_pers_001",
        "bank_name": "State Bank of India",
        "loan_name": "SBI Xpress Credit Personal Loan",
        "loan_type": "personal_loan",
        "interest_rate": "11.15% - 14.30% p.a.",
        "processing_fee": "1.00% + GST",
        "min_income": 15000,
        "max_tenure": "72 months",
        "eligibility": "Salaried individuals with SBI salary account and minimum 1 year continuous service",
        "required_documents": "PAN, Identity & Address Proof, last 6 months SBI bank statement, Form 16",
        "prepayment_rules": "3% penalty on prepaid amount, nil if closed out of new loan from SBI",
        "source_url": "https://sbi.co.in/web/personal-banking/loans/personal-loans/xpress-credit-personal-loan",
        "last_updated": "2025-01-20",
        "content": "SBI Xpress Credit offers personal loans up to Rs 20 Lakhs for salaried employees with monthly salary >= Rs 15,000. Low processing fee, flexible tenure up to 6 years, and attractive interest rates for defense and PSU employees."
    },

    # ── Home Loans ──
    {
        "loan_id": "sbi_home_001",
        "bank_name": "State Bank of India",
        "loan_name": "SBI Regular Home Loan",
        "loan_type": "home_loan",
        "interest_rate": "8.50% - 9.65% p.a.",
        "processing_fee": "0.35% (min Rs 2,000, max Rs 10,000)",
        "min_income": 25000,
        "max_tenure": "360 months",
        "eligibility": "Resident Indian aged 18-70 years with regular income stream (salaried or self-employed)",
        "required_documents": "Property title documents, Approved building plan, Salary slips / ITR for 3 years, Bank statements",
        "prepayment_rules": "Nil prepayment penalty on floating rate loans",
        "source_url": "https://sbi.co.in/web/personal-banking/loans/housing-loans/regular-home-loan",
        "last_updated": "2025-02-01",
        "content": "SBI Regular Home Loan provides financing for purchase/construction of residential properties. Interest concession for women borrowers (0.05% discount). Maximum tenure up to 30 years with interest calculated on daily reducing balance."
    },
    {
        "loan_id": "icici_home_001",
        "bank_name": "ICICI Bank",
        "loan_name": "ICICI Express Home Loan",
        "loan_type": "home_loan",
        "interest_rate": "8.75% - 9.80% p.a.",
        "processing_fee": "0.50% of loan amount",
        "min_income": 30000,
        "max_tenure": "360 months",
        "eligibility": "Salaried or self-employed individual with stable income history and CIBIL score >= 750",
        "required_documents": "KYC docs, Salary Slips / Form 16, Property documents, 6 months bank statement",
        "prepayment_rules": "Zero charges on partial or full prepayment for floating rate home loans",
        "source_url": "https://www.icicibank.com/personal-banking/loans/home-loan",
        "last_updated": "2025-02-15",
        "content": "ICICI Express Home Loan offers fast digital sanction for home purchase. Includes balance transfer options, step-up repayment facility, and top-up loan facility for home improvement."
    },

    # ── Education Loans ──
    {
        "loan_id": "sbi_edu_001",
        "bank_name": "State Bank of India",
        "loan_name": "SBI Student Loan Scheme (Vidya Lakshmi)",
        "loan_type": "education_loan",
        "interest_rate": "8.15% - 10.50% p.a.",
        "processing_fee": "Nil for loans up to Rs 20 Lakhs",
        "min_income": 0,
        "max_tenure": "180 months",
        "eligibility": "Indian national secured admission to higher education course in India or abroad through entrance test/selection process",
        "required_documents": "Admission letter, Fee structure, Marksheets (10th/12th/Graduation), Co-borrower income proof",
        "prepayment_rules": "Nil penalty for early closure",
        "source_url": "https://sbi.co.in/web/personal-banking/loans/education-loans/student-loan-scheme",
        "last_updated": "2025-01-25",
        "content": "SBI Student Loan Scheme funds higher studies in India (up to Rs 10 Lakhs no collateral) and studies abroad (up to Rs 1.5 Crore). Moratorium period includes course duration plus 1 year. Repayment tenure up to 15 years after moratorium."
    },
    {
        "loan_id": "hdfc_credila_001",
        "bank_name": "HDFC Credila",
        "loan_name": "HDFC Credila Education Loan for Overseas Studies",
        "loan_type": "education_loan",
        "interest_rate": "9.50% - 12.25% p.a.",
        "processing_fee": "1.00% to 1.50%",
        "min_income": 20000,
        "max_tenure": "180 months",
        "eligibility": "Student applying for US, UK, Canada, Australia or European universities with a co-borrower",
        "required_documents": "GRE/GMAT/TOEFL scorecard, University I-20 or admission letter, Co-borrower 8 months bank statement & ITR",
        "prepayment_rules": "No foreclosure charges after 6 months",
        "source_url": "https://www.hdfccredila.com",
        "last_updated": "2025-02-05",
        "content": "HDFC Credila specializes in education loans for foreign studies covering 100% of tuition fee, living expenses, travel, and books. Offers sanction before VISA approval."
    },

    # ── Vehicle Loans ──
    {
        "loan_id": "sbi_auto_001",
        "bank_name": "State Bank of India",
        "loan_name": "SBI New Car Loan Scheme",
        "loan_type": "vehicle_loan",
        "interest_rate": "8.85% - 9.70% p.a.",
        "processing_fee": "Nil under promotional scheme or max Rs 1,500",
        "min_income": 25000,
        "max_tenure": "84 months",
        "eligibility": "Salaried / Self-employed aged 21-67 years with gross annual income >= Rs 3 Lakhs",
        "required_documents": "PAN, Driving License/KYC, 6 months bank statement, Salary slip / ITR, Car proforma invoice",
        "prepayment_rules": "No foreclosure charges after 2 years of EMI payments",
        "source_url": "https://sbi.co.in/web/personal-banking/loans/auto-loans/car-loan",
        "last_updated": "2025-01-18",
        "content": "SBI New Car Loan finances up to 90% of on-road price of new passenger cars, SUVs, and MUVs. Flexible repayment up to 7 years with interest calculated on daily reducing balance."
    },

    # ── NBFC Loans ──
    {
        "loan_id": "bajaj_nbfc_001",
        "bank_name": "Bajaj Finserv",
        "loan_name": "Bajaj Finserv Flexi Personal Loan",
        "loan_type": "personal_loan",
        "interest_rate": "11.00% - 17.00% p.a.",
        "processing_fee": "Up to 3.93% of loan amount",
        "min_income": 22000,
        "max_tenure": "96 months",
        "eligibility": "Indian citizen aged 21-80 with min income Rs 22,000/month and credit score >= 720",
        "required_documents": "Aadhaar Card, PAN Card, Salary Slips, 3 months bank statements",
        "prepayment_rules": "Part-prepayment allowed with zero extra charges under Flexi loan variant",
        "source_url": "https://www.bajajfinserv.in/personal-loan",
        "last_updated": "2025-02-12",
        "content": "Bajaj Finserv Flexi Personal Loan allows borrowers to withdraw money as needed from an approved loan limit and pay interest only on the utilized amount. Loan amount up to Rs 40 Lakhs."
    },

    # ── Government Loan Schemes ──
    {
        "loan_id": "govt_mudra_001",
        "bank_name": "Government of India / PMMY",
        "loan_name": "Pradhan Mantri MUDRA Yojana (PMMY)",
        "loan_type": "govt_scheme",
        "interest_rate": "8.50% - 11.50% p.a.",
        "processing_fee": "Nil for Shishu & Kishore categories",
        "min_income": 0,
        "max_tenure": "60 months",
        "eligibility": "Micro entrepreneurs, small business owners, artisans, shopkeepers, and micro manufacturing units",
        "required_documents": "Business registration, Identity & address proof, Business plan / project report, Quotation of machinery",
        "prepayment_rules": "No prepayment penalty",
        "source_url": "https://www.mudra.org.in",
        "last_updated": "2025-01-05",
        "content": "PM MUDRA Scheme offers collateral-free loans for non-farm micro enterprises: Shishu (up to Rs 50,000), Kishore (Rs 50,000 to Rs 5 Lakhs), and Tarun (Rs 5 Lakhs to Rs 10 Lakhs). Promotes self-employment and micro business setup."
    },
    {
        "loan_id": "govt_standup_001",
        "bank_name": "Government of India / SIDBI",
        "loan_name": "Stand-Up India Scheme for SC/ST and Women",
        "loan_type": "govt_scheme",
        "interest_rate": "Base Rate (MCLR) + 3% + Tenor Premium",
        "processing_fee": "As per bank norms (nominal)",
        "min_income": 0,
        "max_tenure": "84 months",
        "eligibility": "SC/ST and/or Woman entrepreneurs above 18 years seting up greenfield enterprise in manufacturing, services or trading",
        "required_documents": "Caste certificate (if applicable), Business Project Report, Lease deed / land proof, KYC",
        "prepayment_rules": "As per bank floating rate guidelines",
        "source_url": "https://www.standupmitra.in",
        "last_updated": "2025-01-30",
        "content": "Stand-Up India scheme facilitates bank loans between Rs 10 Lakhs and Rs 1 Crore to at least one SC or ST borrower and at least one woman borrower per bank branch for setting up a greenfield enterprise."
    }
]


def ingest_loans(overwrite: bool = True) -> int:
    """Ingest loan dataset into ChromaDB vector store.
    
    Returns the number of ingested records.
    """
    collection = get_loan_collection()
    
    if overwrite:
        existing_count = collection.count()
        if existing_count > 0:
            logger.info("Clearing existing %d records from vector store...", existing_count)
            # Delete all documents by fetching ids
            existing_ids = collection.get()["ids"]
            if existing_ids:
                collection.delete(ids=existing_ids)

    ids = []
    documents = []
    metadatas = []

    for item in LOAN_DATASET:
        doc_id = item["loan_id"]
        ids.append(doc_id)
        documents.append(item["content"])
        
        metadata = {
            "loan_id": item["loan_id"],
            "bank_name": item["bank_name"],
            "loan_name": item["loan_name"],
            "loan_type": item["loan_type"],
            "interest_rate": str(item["interest_rate"]),
            "processing_fee": str(item["processing_fee"]),
            "min_income": float(item["min_income"]),
            "max_tenure": str(item["max_tenure"]),
            "eligibility": str(item["eligibility"]),
            "required_documents": str(item["required_documents"]),
            "prepayment_rules": str(item["prepayment_rules"]),
            "source_url": str(item["source_url"]),
            "last_updated": str(item["last_updated"]),
        }
        metadatas.append(metadata)

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas
    )

    logger.info("Successfully ingested %d loan records into ChromaDB.", len(ids))
    return len(ids)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    count = ingest_loans()
    print(f"Ingested {count} records successfully.")
