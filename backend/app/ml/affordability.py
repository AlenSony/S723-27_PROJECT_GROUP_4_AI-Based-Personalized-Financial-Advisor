from app.ml.emi_calculator import calculate_emi

def calculate_affordability(
    monthly_income,
    monthly_expenses,
    existing_emi=0
):
    surplus = monthly_income - monthly_expenses

    # RBI-style conservative rule
    max_emi_allowed = monthly_income * 0.30

    remaining_emi_capacity = max_emi_allowed - existing_emi

    return {
        "surplus": surplus,
        "max_emi_allowed": max_emi_allowed,
        "remaining_emi_capacity": max(
            remaining_emi_capacity,
            0
        )
    }
