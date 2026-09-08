"""
Deterministic Loan Recommendation Engine.

Analyzes user financial summary, monthly reports, and transactions to generate
auditable loan eligibility metrics and recommendations without LLM inference.
"""

from datetime import datetime, timezone
import uuid
from typing import List, Dict, Any, Optional


class LoanRecommendationEngine:
    """Pure deterministic engine for financial loan evaluation."""

    @staticmethod
    def calculate_metrics(
        monthly_summaries: List[Dict[str, Any]],
        transactions: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Compute key financial eligibility metrics from historical user data."""
        if not monthly_summaries:
            # Fallback defaults if user has no statements uploaded yet
            return {
                "monthly_income": 0.0,
                "monthly_expenses": 0.0,
                "existing_emi": 0.0,
                "savings_rate": 0.0,
                "income_consistency_months": 0,
                "affordability_score": 0.0,
                "income_stability_score": 0.0,
                "savings_score": 0.0,
                "debt_burden_score": 0.0,
                "loan_eligibility_score": 0.0,
            }

        # Average income and expenses across summaries
        total_inc = sum(float(s.get("total_income", 0.0)) for s in monthly_summaries)
        total_exp = sum(
            float(s.get("total_essential", 0.0)) + float(s.get("total_discretionary", 0.0))
            for s in monthly_summaries
        )
        total_emi = sum(float(s.get("total_recurring_obligation", 0.0)) for s in monthly_summaries)
        
        n_months = max(len(monthly_summaries), 1)
        avg_income = total_inc / n_months
        avg_expenses = total_exp / n_months
        avg_emi = total_emi / n_months

        # Count months with non-zero salary/income
        income_months = sum(1 for s in monthly_summaries if float(s.get("total_income", 0.0)) > 5000)

        # Savings rate
        avg_savings_rate = max(0.0, (avg_income - avg_expenses) / avg_income) if avg_income > 0 else 0.0

        # Scores
        # 1. Income stability score (0.0 - 1.0)
        income_stability_score = min(1.0, income_months / max(n_months, 6))

        # 2. Savings score (0.0 - 1.0)
        savings_score = min(1.0, avg_savings_rate / 0.30)  # 30% savings rate = 1.0

        # 3. Debt burden score (0.0 - 1.0) -> high ratio reduces score
        emi_ratio = (avg_emi / avg_income) if avg_income > 0 else 0.0
        debt_burden_score = max(0.0, 1.0 - (emi_ratio / 0.50))  # 50% EMI burden = 0.0

        # 4. Affordability score (0.0 - 1.0) based on free disposable cash after essentials + EMIs
        disposable = max(0.0, avg_income - avg_expenses - avg_emi)
        affordability_score = min(1.0, disposable / (avg_income * 0.40)) if avg_income > 0 else 0.0

        # 5. Composite Loan Eligibility Score
        loan_eligibility_score = round(
            (0.30 * affordability_score) +
            (0.30 * income_stability_score) +
            (0.20 * savings_score) +
            (0.20 * debt_burden_score),
            2
        )

        return {
            "monthly_income": round(avg_income, 2),
            "monthly_expenses": round(avg_expenses, 2),
            "existing_emi": round(avg_emi, 2),
            "savings_rate": round(avg_savings_rate, 2),
            "income_consistency_months": income_months,
            "affordability_score": round(affordability_score, 2),
            "income_stability_score": round(income_stability_score, 2),
            "savings_score": round(savings_score, 2),
            "debt_burden_score": round(debt_burden_score, 2),
            "loan_eligibility_score": loan_eligibility_score,
        }

    @classmethod
    def generate_recommendations(
        cls,
        monthly_summaries: List[Dict[str, Any]],
        transactions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Evaluate deterministic rules to produce structured loan recommendations."""
        metrics = cls.calculate_metrics(monthly_summaries, transactions)
        inc = metrics["monthly_income"]
        savings_rate = metrics["savings_rate"]
        inc_months = metrics["income_consistency_months"]
        emi_ratio = (metrics["existing_emi"] / inc) if inc > 0 else 0.0
        now_str = datetime.now(tz=timezone.utc).isoformat()

        recommendations: List[Dict[str, Any]] = []

        if inc == 0:
            # Fallback informational recommendation if user has no data yet
            rec_id = f"rec_welcome_{uuid.uuid4().hex[:8]}"
            recommendations.append({
                "id": rec_id,
                "recommendation_id": rec_id,
                "loan_type": "personal_loan",
                "priority": "low",
                "title": "Upload Bank Statements to Evaluate Loan Eligibility",
                "summary": "Upload at least 3 to 6 months of bank statements to receive personalized loan recommendations and product matching.",
                "confidence": 0.50,
                "reasoning": [
                    "No historical transaction or monthly income data found.",
                    "Upload bank statements to calculate affordability, debt burden, and eligibility scores."
                ],
                "evidence": metrics,
                "suggested_action": "Go to Statement Upload screen and upload your recent bank PDF statement.",
                "generated_at": now_str
            })
            return recommendations

        # Rule 1: Personal Loan Evaluation
        if inc >= 25000 and savings_rate >= 0.15 and emi_ratio <= 0.45:
            conf = 0.85
            reasoning = [
                f"Net monthly income of ₹{inc:,.0f} meets the ₹25,000 threshold for personal loans.",
                f"Healthy savings rate of {savings_rate * 100:.1f}% indicates reliable surplus cash flow."
            ]

            if inc_months >= 6:
                conf += 0.05
                reasoning.append(f"Salary income recurring consistently over {inc_months} months increases approval confidence.")

            if emi_ratio > 0.40:
                conf -= 0.10
                reasoning.append(f"Notice: EMI burden ratio is currently at {emi_ratio * 100:.1f}% (>40%), which slightly reduces leverage.")
            else:
                reasoning.append(f"Existing EMI debt ratio is low ({emi_ratio * 100:.1f}%), leaving substantial borrowing capacity.")

            conf = round(min(0.98, max(0.60, conf)), 2)
            rec_id = f"rec_pers_{uuid.uuid4().hex[:8]}"

            recommendations.append({
                "id": rec_id,
                "recommendation_id": rec_id,
                "loan_type": "personal_loan",
                "priority": "high" if conf >= 0.85 else "medium",
                "title": "You qualify for a Pre-Approved Personal Loan",
                "summary": f"With a monthly income of ₹{inc:,.0f} and savings rate of {savings_rate * 100:.1f}%, you demonstrate strong repayment metrics for instant personal loans.",
                "confidence": conf,
                "reasoning": reasoning,
                "evidence": metrics,
                "suggested_action": "Explore top personal loan offers with zero pre-payment penalties and flexible tenure up to 5 years.",
                "generated_at": now_str
            })

        # Rule 2: Home Loan Evaluation
        if inc >= 45000 and savings_rate >= 0.20 and emi_ratio <= 0.45:
            conf = 0.88
            reasoning = [
                f"Net monthly income of ₹{inc:,.0f} meets the ₹45,000 benchmark for long-term housing finance.",
                f"Savings rate of {savings_rate * 100:.1f}% demonstrates long-term wealth accumulation capacity.",
                "RBI guidelines allow up to 80%-90% Loan-to-Value (LTV) ratio for home purchases."
            ]
            if inc_months >= 6:
                conf += 0.04
                reasoning.append("6+ months of continuous salary records significantly enhance mortgage eligibility.")

            conf = round(min(0.98, max(0.60, conf)), 2)
            rec_id = f"rec_home_{uuid.uuid4().hex[:8]}"

            recommendations.append({
                "id": rec_id,
                "recommendation_id": rec_id,
                "loan_type": "home_loan",
                "priority": "high",
                "title": "Eligible for Home Loan & Mortgage Products",
                "summary": f"Your financial profile supports a 30-year home loan with competitive interest rates starting around 8.50% p.a.",
                "confidence": conf,
                "reasoning": reasoning,
                "evidence": metrics,
                "suggested_action": "Compare home loan interest rates across SBI, HDFC, and ICICI Bank with zero foreclosure charges.",
                "generated_at": now_str
            })

        # Rule 3: Education Loan Evaluation
        if inc >= 15000 or savings_rate >= 0.10:
            conf = 0.90
            reasoning = [
                "Education loans focus primarily on course prospects and co-borrower stability.",
                f"Current household cash flow of ₹{inc:,.0f}/month satisfies co-borrower financial criteria.",
                "Under Vidya Lakshmi scheme, loans up to ₹4 Lakhs - ₹7.5 Lakhs require no collateral."
            ]
            rec_id = f"rec_edu_{uuid.uuid4().hex[:8]}"

            recommendations.append({
                "id": rec_id,
                "recommendation_id": rec_id,
                "loan_type": "education_loan",
                "priority": "medium",
                "title": "Eligible for Higher Education Loans & Vidya Lakshmi Schemes",
                "summary": "Flexible education loans covering 100% of tuition and living expenses with moratorium periods up to course duration + 1 year.",
                "confidence": conf,
                "reasoning": reasoning,
                "evidence": metrics,
                "suggested_action": "Check Govt Vidya Lakshmi education loan schemes and overseas study loans.",
                "generated_at": now_str
            })

        # Rule 4: Vehicle Loan Evaluation
        if inc >= 22000 and emi_ratio <= 0.45:
            conf = 0.84
            reasoning = [
                f"Monthly income of ₹{inc:,.0f} easily qualifies for auto financing up to 90% of on-road vehicle cost.",
                "Short to medium tenure options (3 to 7 years) fit within your monthly disposable income limits."
            ]
            rec_id = f"rec_veh_{uuid.uuid4().hex[:8]}"

            recommendations.append({
                "id": rec_id,
                "recommendation_id": rec_id,
                "loan_type": "vehicle_loan",
                "priority": "medium",
                "title": "Eligible for New Car & Auto Financing",
                "summary": "Get up to 90% on-road funding with interest rates starting at 8.85% p.a. for new vehicles.",
                "confidence": conf,
                "reasoning": reasoning,
                "evidence": metrics,
                "suggested_action": "View auto loan schemes with low processing fees and instant digital sanction.",
                "generated_at": now_str
            })

        # Rule 5: Government Business / MUDRA Scheme Evaluation
        if inc > 0:
            conf = 0.80
            reasoning = [
                "Eligible for Government micro-business and self-employment funding schemes (PM MUDRA Yojana).",
                "No collateral required for Shishu (up to ₹50,000) and Kishore (up to ₹5 Lakhs) loan categories."
            ]
            rec_id = f"rec_govt_{uuid.uuid4().hex[:8]}"

            recommendations.append({
                "id": rec_id,
                "recommendation_id": rec_id,
                "loan_type": "govt_scheme",
                "priority": "low",
                "title": "Government Loan Schemes & PMMY Mudra Loans",
                "summary": "Collateral-free government credit schemes designed for micro-enterprises, small businesses, and self-employed professionals.",
                "confidence": conf,
                "reasoning": reasoning,
                "evidence": metrics,
                "suggested_action": "Explore PM Mudra Yojana and Stand-Up India schemes for subsidized interest rates.",
                "generated_at": now_str
            })

        # Sort recommendations by priority and confidence
        priority_weight = {"high": 0, "medium": 1, "low": 2}
        recommendations.sort(key=lambda r: (priority_weight.get(r["priority"], 3), -r["confidence"]))

        return recommendations
