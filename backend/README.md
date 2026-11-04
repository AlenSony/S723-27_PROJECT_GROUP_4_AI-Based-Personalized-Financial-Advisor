# Financial Advisor Backend

This is the backend API for the AI-Based Personalized Financial Advisor application, built with FastAPI, MongoDB, and Python 3.10+.

## Key Features

- **Authentication**: JWT-based user authentication
- **Statement Upload & Parsing**: Asynchronous PDF statement processing with automatic payee extraction and categorization
- **Transaction Analysis**: Recurring transaction detection, income detection, and dynamic financial planning bucket allocation
- **Loan Affordability**: Deterministic FOIR-based loan assessment
- **AI Chat**: LLM-powered assistant with conversation history

## Loan Recommendation System

The application uses a **FOIR (Fixed Obligation to Income Ratio)** based loan affordability system. 

### Core Principles
1. **Deterministic Logic**: The core loan math is purely deterministic (pure Python) to ensure financial accuracy. The LLM is never used to compute or estimate numeric loan values.
2. **No Lender Recommendations**: The system assesses AFFORDABILITY given the user's financial data against hypotheticals supplied by the user. It NEVER recommends specific lenders, loan products, or interest rates.
3. **Data Requirements**: Reliable averages require a minimum of `MIN_COMPLETE_MONTHS = 3` complete (non-partial) months of financial data.

### Assessment Logic
- **FOIR Thresholds**:
  - `<= 40%`: Recommended (Comfortable)
  - `40% - 50%`: Consider with Caution
  - `> 50%`: Not Recommended (High Risk)
- **Precedence Rule**: If a hypothetical loan drops the user's *Disposable Income After Loan* below zero, the verdict is overridden to "Not Recommended" regardless of the FOIR percentage.
- **Formulas**: Uses the standard reducing-balance formula for EMI computation.

### Integration
- `POST /loan-recommendation/assess`: Evaluates a user-supplied loan amount, rate, and tenure.
- `GET /loan-recommendation/capacity`: Provides illustrative max borrowing capacities based on the user's income and existing obligations.

## Financial Chatbot

The application includes a Groq-powered conversational agent that answers financial questions using the user's personal data.

### Tool Registry & Delegation
The LLM's role is strictly limited to extracting parameters from user questions and narrating the results. It NEVER computes financial figures itself. It relies on deterministic tools defined in `app/ml/chat_tools.py`:
- `get_monthly_summary`: Fetches the user's financial bucket totals.
- `get_category_trend`: Fetches expenditure trends for specific categories.
- `assess_loan_affordability_tool`: Evaluates loan affordability using existing transaction history.
- `get_max_safe_loan`: Computes borrowing capacity.

### Security: User ID Injection
The `user_id` parameter is structurally stripped from all LLM-facing schemas using the `strip_user_id_from_schema` helper. The backend explicitly injects the authenticated user's ID into the tool function arguments at execution time. This ensures the LLM can never query or manipulate data belonging to another user.

### System Limits & Quotas
- **Tool Loop Cap**: To prevent infinite tool-calling loops, the agent is restricted to a maximum of 4 tool rounds (`MAX_TOOL_CALL_ROUNDS`) per message.
- **Rate Limiting**: Protected by an in-memory `RateLimiter` (`CHAT_DAILY_MESSAGE_LIMIT` and `CHAT_RPM_LIMIT`) to prevent abuse and safely fallback if Groq's quotas are exhausted.

## Setup & Execution

From the repository root, the easiest local setup is `docker compose up --build`.
It starts MongoDB as `mongo` on port 27017 and the API on port 8000. To run the
API directly, create `backend/.env` with `MONGODB_URI=mongodb://localhost:27017`,
`MONGODB_DB_NAME=financial_advisor`, and a local `JWT_SECRET`, then install and run:

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Compose's default JWT secret is only for local development. Production deployments
must set `APP_ENV=production`, `JWT_SECRET` to a unique random value of at least
32 characters, and `CORS_ORIGINS` to a comma-separated list of exact trusted web
origins. Production startup rejects a missing/short JWT secret and does not fall
back to an in-memory database when MongoDB is unavailable. Set
`MARKET_DATA_DEMO_MODE=true` only when illustrative market data is intended;
otherwise market analysis requires network access to Yahoo Finance.
