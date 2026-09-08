from pydantic import BaseModel


class LoanRequest(BaseModel):
    age: int
    gender: str
    education: str
    monthly_income: float
    credit_score: int

    loan_amount: float
    interest_rate: float
    tenure_years: int

    monthly_expenses: float
    existing_emi: float = 0