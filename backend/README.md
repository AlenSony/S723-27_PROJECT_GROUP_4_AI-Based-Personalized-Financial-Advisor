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
2. **Loan Catalogue and Gated Comparisons**: Authenticated `GET /loan-recommendation/catalogue?loan_type=all` reads published products from `loan_schemes` immediately, without requiring statement history or loan terms. Its `catalogue` verdict identifies unassessed products; missing rates remain null and EMI/cost are omitted. Personalized `/schemes`, `/all-schemes`, and chat recommendations still require a `recommended` affordability verdict, checked at the highest available published rate. Missing amount/tenure/history/rates do not produce recommendations. The Flutter screen starts with browsing and offers a separate Check affordability action. These comparisons are not loan offers or confirmed lender eligibility.

Catalogue regressions: `python -m pytest tests/test_scheme_catalogue.py tests/test_scheme_affordability.py -q`. Tests read real in-memory database records, cover browsing without history, authentication, type aliases, more than 100 stored products, empty catalogue messages, null/zero rates, and retained recommendation gates.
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

Transfer review: authenticated `GET /transactions/review?offset=0&limit=50` lists unclear transfers, detected internal movements, and previous corrections. `POST /transactions/categorize/correct` accepts a stored `transaction_id` and supported `corrected_category`; the description-only stub is replaced. Corrections are owner-scoped and survive reuploads. `transfer_review.py` matches only unique opposite-direction pairs sharing a reference, amount, owner, and distinct account labels within three days. Default accounts are excluded. `transaction_review_service.py` reconciles pairs and refreshes summaries/caches/risk after corrections. Uploads reconcile stored history and rebuild historical summaries. Run `python -m pytest tests/test_transfer_review.py -q`.

Async chat, risk-profile assessment/recomputation, and loan-scheme narration offload synchronous LLM work through `starlette.concurrency.run_in_threadpool`, preserving fallback/error behavior while leaving the event loop responsive. Groq client initialization and model-health updates are synchronized for worker concurrency.

Dashboard summaries and chat turns use `app/db/transaction_read_scope.py` to share a single owner-scoped full-history query per request. Snapshots are discarded at request exit and returned as independent copies; no data is cached across requests. Dashboard analysis captures the spending-cache revision before its shared read, so a concurrent upload cannot publish that snapshot under a newer revision. Cashflow queries use the existing owner/date index with calendar-month bounds. Spending baseline construction and multi-month averages partition history once instead of scanning the full list for each month.

Regression tests: `python -m pytest tests/test_async_execution.py tests/test_transaction_read_optimization.py tests/test_chat_service.py tests/test_llm_gateway.py -q`.

1. Create a `.env` file from the `.env.example`.
2. Ensure MongoDB is running locally or provide a valid URI.
3. Install requirements and run:
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
