# Loan Tracking Data Model

This document outlines the MongoDB schema for the post-loan tracking feature, which manages active loans and their repayment schedules.

## 1. `user_loans` Collection
Stores the top-level metadata for each active or historical loan a user has taken.

```javascript
{
  "loan_id": "ObjectId",             // Unique identifier for the loan
  "user_id": "string",               // Tenant identifier
  "bank_name": "string",             // Name of the lender
  "loan_type": "string",             // Type of loan (e.g., "personal", "home", "vehicle")
  "principal_amount": "float",       // Total principal borrowed
  "interest_rate": "float",          // Annual interest rate (%)
  "tenure_months": "int",            // Total duration in months
  "emi_amount": "float",             // Pre-computed EMI amount (using compute_emi)
  "start_date": "datetime",          // Start date of the loan repayment
  "status": "string",                // "active" | "closed" | "defaulted"
  "linked_recommendation_id": "string | null",  // ID of the recommendation session if applicable
  "created_at": "datetime",          // Timestamp of record creation
  "updated_at": "datetime"           // Timestamp of last update
}
```
**Indexes**:
- `{ "user_id": 1, "status": 1 }` - Efficient querying of a user's active/past loans.

## 2. `loan_payments` Collection
Stores the individual monthly scheduled payments (amortization schedule) for a given loan. This avoids embedding unbounded arrays into the main loan document.

```javascript
{
  "payment_id": "string",            // Unique identifier for the scheduled payment
  "loan_id": "string",               // Reference to user_loans
  "user_id": "string",               // Tenant identifier
  "month_number": "int",             // 1-indexed position in the schedule
  "due_date": "datetime",            // Scheduled date for the payment
  "emi_amount": "float",             // Amount due for this month
  "principal_component": "float",    // Portion of EMI going to principal
  "interest_component": "float",     // Portion of EMI going to interest
  "remaining_balance_after": "float",// Outstanding principal after this payment
  "paid": "boolean",                 // Has this payment been completed?
  "paid_date": "datetime | null",    // When it was paid, if applicable
  "matched_transaction_id": "string | null", // ID of real transaction if auto-matched
  "payment_source": "string"         // "manual" | "auto_matched"
}
```
**Indexes**:
- `{ "user_id": 1, "loan_id": 1 }` - Efficient querying of a user's schedule for a specific loan.
