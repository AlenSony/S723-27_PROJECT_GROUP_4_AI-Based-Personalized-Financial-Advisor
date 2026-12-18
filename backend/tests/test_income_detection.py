import pytest
from app.ml.income_detection import (
    detect_recurring_income_sources,
    classify_income,
    compute_monthly_income_expenditure,
    build_monthly_report
)

def test_detect_recurring_income_sources():
    # 4 monthly credits on similar days-of-month and consistent amounts
    transactions_good = [
        {"date": "2023-01-02T00:00:00", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-02-03T00:00:00", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-03-01T00:00:00", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-04-02T00:00:00", "amount": 1050.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        
        # only 2 occurrences
        {"date": "2023-01-02T00:00:00", "amount": 2000.0, "payee_id": "emp2", "is_expense": False, "category": "Transfer"},
        {"date": "2023-02-02T00:00:00", "amount": 2000.0, "payee_id": "emp2", "is_expense": False, "category": "Transfer"},
        
        # inconsistent amounts / scattered days
        {"date": "2023-01-01T00:00:00", "amount": 500.0, "payee_id": "emp3", "is_expense": False, "category": "Transfer"},
        {"date": "2023-02-15T00:00:00", "amount": 3000.0, "payee_id": "emp3", "is_expense": False, "category": "Transfer"},
        {"date": "2023-03-25T00:00:00", "amount": 100.0, "payee_id": "emp3", "is_expense": False, "category": "Transfer"},
    ]
    
    result = detect_recurring_income_sources(transactions_good)
    assert "emp1" in result
    assert "emp2" not in result
    assert "emp3" not in result
    
    emp1_res = result["emp1"]
    assert emp1_res["occurrences"] == 4
    assert emp1_res["avg_amount"] == 1012.5
    assert emp1_res["day_of_month_spread"] == 2  # 3 - 1
    assert emp1_res["confidence"] > 0

def test_classify_income():
    transactions = [
        # already categorized "Salary/Income"
        {"date": "2023-01-01", "amount": 5000.0, "is_expense": False, "category": "Salary/Income"},
        # recurring payee
        {"date": "2023-01-02", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-02-03", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-03-01", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        # non-income credit
        {"date": "2023-01-10", "amount": 50.0, "is_expense": False, "category": "Refund"},
        # debit unmodified
        {"date": "2023-01-11", "amount": 200.0, "is_expense": True, "category": "Food"},
    ]
    
    classified = classify_income(transactions)
    
    # 0: salary_labeled
    assert classified[0]["income_type"] == "salary_labeled"
    # 1, 2, 3: recurring_income
    assert classified[1]["income_type"] == "recurring_income"
    assert classified[2]["income_type"] == "recurring_income"
    assert classified[3]["income_type"] == "recurring_income"
    # A refund is a return of funds, even if an older income_type says otherwise.
    assert classified[4]["income_type"] == "refund"
    # 5: debit untouched
    assert "income_type" not in classified[5]

def test_compute_monthly_income_expenditure():
    transactions = [
        {"date": "2023-01-01", "amount": 1000.0, "is_expense": False, "income_type": "salary_labeled", "category": "Salary/Income"},
        {"date": "2023-01-10", "amount": 200.0, "is_expense": True, "category": "Food"},
        {"date": "2023-01-15", "amount": 100.0, "is_expense": False, "income_type": "one_off_income", "category": "Refund"},
        
        {"date": "2023-02-01", "amount": 1000.0, "is_expense": False, "income_type": "salary_labeled", "category": "Salary/Income"},
        {"date": "2023-02-05", "amount": 300.0, "is_expense": True, "category": "Food"},
        {"date": "2023-02-10", "amount": 150.0, "is_expense": True, "category": "Transport"},
        
        {"date": "2023-03-01", "amount": 1000.0, "is_expense": False, "income_type": "salary_labeled", "category": "Salary/Income"},
        {"date": "2023-03-05", "amount": 500.0, "is_expense": True, "category": "Shopping"},
    ]
    
    result = compute_monthly_income_expenditure(transactions)
    assert len(result) == 3
    
    # 2023-01 (first, so is_partial_month)
    assert result[0]["month"] == "2023-01"
    assert result[0]["is_partial_month"] is True
    assert result[0]["total_income"] == 1000.0
    assert result[0]["salary_income"] == 1000.0
    assert result[0]["other_income"] == 0.0
    assert result[0]["total_expenditure"] == 200.0
    assert result[0]["net"] == 800.0
    assert result[0]["expenditure_by_category"] == {"Food": 200.0}
    
    # 2023-02
    assert result[1]["month"] == "2023-02"
    assert result[1]["is_partial_month"] is False
    assert result[1]["total_income"] == 1000.0
    assert result[1]["total_expenditure"] == 450.0
    assert result[1]["net"] == 550.0
    assert result[1]["expenditure_by_category"] == {"Food": 300.0, "Transport": 150.0}
    
    # 2023-03 (last, so is_partial_month)
    assert result[2]["month"] == "2023-03"
    assert result[2]["is_partial_month"] is True
    assert result[2]["expenditure_by_category"] == {"Shopping": 500.0}

def test_build_monthly_report():
    transactions = [
        {"date": "2023-01-02", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-02-03", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-03-01", "amount": 1000.0, "payee_id": "emp1", "is_expense": False, "category": "Transfer"},
        {"date": "2023-01-10", "amount": 200.0, "is_expense": True, "category": "Food"},
    ]
    report = build_monthly_report(transactions)
    
    assert "monthly" in report
    assert "recurring_income_sources" in report
    assert "emp1" in report["recurring_income_sources"]
    
    monthly = report["monthly"]
    assert len(monthly) == 3
    assert monthly[0]["salary_income"] == 1000.0 # recognized as salary due to recurring
    assert monthly[0]["total_expenditure"] == 200.0
