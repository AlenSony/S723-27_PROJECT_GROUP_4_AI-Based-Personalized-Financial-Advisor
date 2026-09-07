from app.ml.affordability import calculate_affordability
from app.ml.emi_calculator import calculate_emi


class LoanRecommendationAgent:

    def recommend(
        self,
        monthly_income,
        monthly_expenses,
        loan_amount,
        interest_rate,
        tenure_years,
        existing_emi=0
    ):

        affordability = calculate_affordability(
            monthly_income,
            monthly_expenses,
            existing_emi
        )

        emi = calculate_emi(
            loan_amount,
            interest_rate,
            tenure_years
        )

        affordable = (
            emi <= affordability["remaining_emi_capacity"]
        )
        risk = "Low"

        if emi > affordability["remaining_emi_capacity"]:
            risk = "High"

        return {
            "loan_amount": loan_amount,
            "emi": emi,
            "affordable": affordable,
            "safe_emi_limit": affordability["remaining_emi_capacity"],
            "risk": risk,
            "recommendation":
                "Recommended" if affordable
                else "Not Recommended"
        }
