# MongoDB Database Schema Documentation

This document defines the schema of the MongoDB database (`financial_advisor`) used across the application backend.

Transaction review fields on `transactions`: optional `transfer_reference` (string), `matched_transfer_id` (counterpart transaction ID or null), `manual_category` (user-confirmed category), and `corrected_at` (UTC timestamp). Existing `category` remains the machine classification. Repository reads apply the manual category and expose derived `is_internal_transfer` and `needs_review` flags, updating the effective role/source/confidence. IDs and source-statement links are unchanged by corrections. Matching is restricted to the same owner and distinct nondefault account labels. Spending analysis cache version is 3.

---

## Database Overview

- **Database Name**: `financial_advisor` (configured via `MONGODB_DB_NAME`, default: `financial_advisor`)
- **Driver**: Motor (`motor.motor_asyncio`) with PyMongo / Pydantic v2
- **Collections Summary**:
  1. [`users`](#1-users)
  2. [`statements`](#2-statements)
  3. [`transactions`](#3-transactions)
  4. [`user_payee_profiles`](#4-user_payee_profiles)
  5. [`monthly_summaries`](#5-monthly_summaries)
  6. [`user_risk_profiles`](#6-user_risk_profiles)
  7. [`user_risk_profile_history`](#7-user_risk_profile_history)
  8. [`spending_analysis`](#8-spending_analysis)
  9. [`user_budget_caps`](#9-user_budget_caps)
  10. [`loan_schemes`](#10-loan_schemes)
  11. [`chat_conversations`](#11-chat_conversations)
  12. [`categories`](#12-categories)
  13. `spending_analysis_state` — per-user cache revision; `_id` is the owner's ObjectId, `revision` is an atomically incremented integer.

---

## 1. `users`

Stores registered user accounts, authentication credentials, and user-level preferences.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `email` | Single Field | Unique index for authentication lookup |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Unique user identifier |
| `email` | `String` | Yes | Normalized lowercase email address (unique) |
| `name` | `String` | Yes | Full name of the user |
| `hashed_password` | `String` | Yes | Bcrypt-hashed password string |
| `created_at` | `Date` (UTC) | Yes | Account creation timestamp |
| `current_balance_override` | `Double` | No | Optional manual override for current cash balance / liquid reserves |

---

## 2. `statements`

Tracks bank statement upload and parsing jobs, processing state, file metadata, and batch ingestion statistics.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index (`job_id`) |
| `user_id: 1, created_at: -1` | Compound | Chronological lookup of statements per user |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Statement job identifier (`job_id`) |
| `user_id` | `ObjectId` \| `String` | Yes | Reference to owner `users._id` |
| `status` | `String` | Yes | Status of the processing job: `"processing"`, `"done"`, or `"failed"` |
| `filename` | `String` | Yes | Original filename of the uploaded statement |
| `error` | `String` | No | Error message if processing failed (null on success) |
| `created_at` | `Date` (UTC) | Yes | Upload timestamp |
| `date_range` | `Object` | No | Bounding date range of parsed transactions (null if none found) |
| `date_range.start` | `String` | No | Earliest transaction date (`"YYYY-MM-DD"`) |
| `date_range.end` | `String` | No | Latest transaction date (`"YYYY-MM-DD"`) |
| `statement_period_end` | `String` | No | Extracted or calculated statement period closing date (`"YYYY-MM-DD"`) |
| `closing_balance` | `Double` | No | Statement closing balance extracted from PDF metadata |
| `transaction_count` | `Integer` | No | Total transactions parsed from the statement |
| `new_transaction_count` | `Integer` | No | Count of newly inserted transactions |
| `duplicate_count` | `Integer` | No | Count of deduplicated / skipped transactions |

---

## 3. `transactions`

Stores granular financial transactions enriched with categories, spend types, counterparty data, and ML rules versioning.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index (deterministic transaction hash ID) |
| `user_id: 1, date: 1` | Compound | Chronological transaction queries per user |
| `user_id: 1, category: 1` | Compound | Category filtering per user |
| `user_id: 1, payee_id: 1` | Compound | Counterparty lookups per user |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `String` | Yes | Version 2 owner/account/direction/narration/occurrence-scoped ID (`v2:<sha256>`); see README migration instructions |
| `user_id` | `ObjectId` | Yes | Reference to owner `users._id` |
| `account_id` | `String` | Yes (v2) | Stable upload account alias; empty string is the default account namespace |
| `identity_version` | `Integer` | Yes (v2) | Transaction identity format version, currently `2` |
| `occurrence_index` | `Integer` | Yes (v2) | Zero-based slot for otherwise identical rows within a statement |
| `date` | `String` | Yes | Transaction date in `"YYYY-MM-DD"` format |
| `description` | `String` | Yes | Raw narrative / description from statement |
| `amount` | `Double` | Yes | Monetary amount (absolute value) |
| `is_expense` | `Boolean` | Yes | `true` if debit/expense, `false` if credit/income |
| `payee_id` | `String` | No | Normalized counterparty/payee entity identifier |
| `normalized_text` | `String` | No | Pre-processed description text used by categorizer |
| `category` | `String` | Yes | Assigned category (e.g. `"Food & Delivery"`, `"Salary"`, `"Transfer"`) |
| `spend_type` | `String` | Yes | High-level spend bucket (`"needs"`, `"wants"`, `"investments"`, `"transfers_out"`, `"income"`) |
| `source` | `String` | Yes | Categorization source (`"rule_exact"`, `"rule_keyword"`, `"llm"`, `"fallback"`, `"error"`) |
| `confidence` | `Double` | Yes | Categorization confidence score (`0.0` - `1.0`) |
| `expense_pattern` | `String` | Yes | Expense frequency pattern (`"one_off"`, `"recurring"`) |
| `financial_role` | `String` | Yes | Role in financial planning (`"Essential"`, `"Discretionary"`, `"Savings"`, `"Recurring Obligation"`, `"Social Transfer"`, `"Unclassified"`) |
| `trust_tier` | `String` | Yes | Categorization trust tier (`"totals_only"`, `"full"`) |
| `rules_version` | `String` | Yes | Version of classification rules applied (e.g. `"1.0.0"`) |
| `source_statement_ids` | `Array[String]` | Yes | List of statement `job_id`s that referenced this transaction |
| `first_seen_at` | `Date` (UTC) | Yes | Timestamp of initial insertion |
| `last_updated_at` | `Date` (UTC) | Yes | Timestamp of most recent update/re-categorization |

---

## 4. `user_payee_profiles`

Caches per-user counterparty analysis for transactions in the `Transfer` category to distinguish recurring obligations, investments, and social transfers.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `user_id: 1, payee_id: 1` | Compound | Unique constraint per user-payee pair |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Document identifier |
| `user_id` | `ObjectId` | Yes | Reference to owner `users._id` |
| `payee_id` | `String` | Yes | Normalized payee identifier |
| `label` | `String` | Yes | Classified payee label (e.g. `"Social/Discretionary (Transfer)"`, `"Self-Transfer/Savings"`, `"Family Support"`) |
| `occurrence_count` | `Integer` | Yes | Total count of transfers with this payee |
| `avg_amount` | `Double` | Yes | Average transfer amount |
| `credit_ratio` | `Double` | Yes | Proportion of incoming credits to total transfers (`0.0` - `1.0`) |
| `confidence` | `Double` | Yes | Classification confidence score (`0.5` - `1.0`) |
| `last_updated_at` | `Date` (UTC) | Yes | Timestamp of last profile computation |

---

## 5. `monthly_summaries`

Pre-aggregated monthly financial indicators and savings metrics per user.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `user_id: 1, month: 1` | Compound | Unique constraint per user-month |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Document identifier |
| `user_id` | `ObjectId` | Yes | Reference to owner `users._id` |
| `month` | `String` | Yes | Calendar month in `"YYYY-MM"` format |
| `is_partial_month` | `Boolean` | Yes | Whether the month is incomplete based on statement boundaries |
| `total_income` | `Double` | Yes | Total monthly income / inflow |
| `salary_income` | `Double` | Yes | Salary component of income |
| `other_income` | `Double` | Yes | Non-salary income component |
| `total_essential` | `Double` | Yes | Total essential / needs expenditure |
| `total_discretionary` | `Double` | Yes | Total discretionary / wants expenditure |
| `total_savings` | `Double` | Yes | Total savings / investment contributions |
| `total_recurring_obligation` | `Double` | Yes | Total fixed recurring obligations (EMIs, rent, utilities) |
| `total_social_transfer` | `Double` | Yes | Total peer/family transfers |
| `total_unclassified_cash` | `Double` | Yes | Total ATM / unclassified cash withdrawals |
| `total_unclassified` | `Double` | Yes | Total unclassified expenditure |
| `net` | `Double` | Yes | Net total expenditure / outflow |
| `savings_rate` | `Double` | Yes | Savings percentage: `(total_savings / total_income) * 100` |
| `recomputed_at` | `Date` (UTC) | Yes | Timestamp of calculation |

---

## 6. `user_risk_profiles`

Stores the active risk profile for each user, synthesizing psychological risk tolerance and empirical financial risk capacity.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `user_id: 1` | Single Field | Unique index ensuring one active profile per user |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Document identifier |
| `user_id` | `ObjectId` | Yes | Reference to owner `users._id` |
| `tolerance_responses` | `Object` | Yes | Map of question ID to selected answer ID (e.g. `{"q1": "opt_a"}`) |
| `questionnaire_version` | `String` | Yes | Current contract: `grable_lytton_adapted_v3`; earlier/incomplete profiles require reassessment |
| `tolerance_raw_score` | `Integer` / null | No | Seven attitude answers total 7–27 points; null when unassessed |
| `tolerance_score` | `Double` / null | No | Normalized risk tolerance score (`0.0` - `100.0`); null when unassessed |
| `tolerance_category` | `String` / null | No | Conservative, Moderate, or Aggressive; null when unassessed |
| `capacity_score` | `Double` | No | Empirical risk capacity score (`0.0` - `100.0`, null if insufficient data) |
| `capacity_category` | `String` | Yes | Conservative, Moderate, Aggressive, or `insufficient_data` |
| `factor_scores` | `Object` | Yes | Numerical component scores of capacity |
| `factor_scores.income_stability` | `Double` | No | Normalized income stability score |
| `factor_scores.expense_ratio` | `Double` | No | Normalized expense ratio score |
| `factor_scores.savings_buffer` | `Double` | No | Normalized emergency fund buffer score |
| `factor_scores.debt_ratio` | `Double` | No | Normalized debt-to-income ratio score |
| `factor_breakdown` | `Object` | Yes | Qualitative assessment breakdown |
| `factor_breakdown.income_stability` | `String` | Yes | Qualitative description of income stability |
| `factor_breakdown.debt_burden` | `String` | Yes | Qualitative description of debt burden |
| `factor_breakdown.emergency_fund` | `String` | Yes | Qualitative description of emergency fund reserves |
| `factor_breakdown.disposable_income` | `String` | Yes | Qualitative description of disposable income |
| `evidence` | `Object` | Yes | Underlying metrics supporting calculation (income, expenses, variance, etc.) |
| `final_risk_score` | `Double` | Yes | Blended composite risk score (`0.0` - `100.0`) |
| `final_category` | `String` | Yes | Conservative, Moderate, or Aggressive from the blended score and mismatch caps |
| `mismatch` | `Boolean` | Yes | Flag indicating divergence between tolerance and capacity |
| `used_tolerance_only` | `Boolean` | Yes | `true` if capacity was unassessed due to insufficient history |
| `used_capacity_only` | `Boolean` | Yes (v3) | `true` if capacity is available but attitude answers were not supplied |
| `evidence.liquid_reserves` | `Double` | No | Declared available liquid savings; excludes historical investment contributions |
| `evidence.emergency_monthly_cost` | `Double` | No | Essential expenses plus recurring obligations used as the coverage denominator |
| `evidence.emergency_fund_months` | `Double` | No | Liquid reserves divided by essential costs plus recurring obligations; absent if unknown |
| `llm_explanation` | `String` | Yes | Personalized natural language explanation from LLM |
| `computed_at` | `Date` (UTC) | Yes | Timestamp of profile generation |
| `next_reassessment_due` | `Date` (UTC) | Yes | Target date for reassessment (6 months after `computed_at`) |

---

## 7. `user_risk_profile_history`

Maintains an immutable historical audit log of previous risk assessments for each user.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `user_id: 1, computed_at: -1` | Compound | Chronological retrieval of historical assessments |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | History record identifier |
| `user_id` | `ObjectId` | Yes | Reference to owner `users._id` |
| *(all fields from `user_risk_profiles`)* | *Various* | Yes | Snapshot copy of the active profile being replaced |
| `archived_at` | `Date` (UTC) | Yes | Timestamp when the profile was archived into history |

---

## 8. `spending_analysis`

Cache validity additionally requires `data_revision` to match the owner's `spending_analysis_state.revision`, `cache_version` to match `SPENDING_CACHE_VERSION`, and `calendar_month` to match the current YYYY-MM. Unversioned/obsolete rows are ignored. Invalidating inputs increments the user's revision and clears their rows; computations capture revision/calendar context before reading inputs.

Cached monthly category-level spending analysis, baseline metrics, and overspending anomaly detection.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `user_id: 1, month: 1` | Compound | Unique constraint per user-month |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Document identifier |
| `user_id` | `ObjectId` \| `String` | Yes | Reference to owner `users._id` |
| `month` | `String` | Yes | Target month in `"YYYY-MM"` format |
| `is_partial` | `Boolean` | Yes | Indicates if the month has incomplete data |
| `categories` | `Array[Object]` | Yes | Category-level breakdown array |
| `categories[].category` | `String` | Yes | Category name |
| `categories[].total_spent` | `Double` | Yes | Total expenditure in category |
| `categories[].transaction_count`| `Integer` | Yes | Number of transactions in category |
| `categories[].avg_transaction_size` | `Double` | Yes | Mean transaction amount |
| `categories[].baseline_avg` | `Double` | Yes | Historical baseline mean expenditure |
| `categories[].baseline_std` | `Double` | Yes | Historical baseline standard deviation |
| `categories[].baseline_months_used` | `Integer` | Yes | Number of prior months used to compute baseline |
| `categories[].percent_change` | `Double` | Yes | Percentage change vs baseline average |
| `categories[].flagged` | `Boolean` | Yes | Flag indicating overspending anomaly |
| `categories[].severity` | `String` | No | Overspending severity (`"low"`, `"medium"`, `"high"`, or null) |
| `categories[].reason` | `String` | Yes | Explanation for flag or normal status |
| `categories[].rule_used` | `String` | Yes | Detection heuristic applied |
| `categories[].budget_cap` | `Double` | No | Configured budget cap limit if set |
| `categories[].excluded_amount` | `Double` | No | One-off excluded amounts |
| `categories[].effective_spent` | `Double` | No | Effective spend after exclusions |
| `summary` | `String` | Yes | Summary sentence of monthly spending performance |
| `computed_at` | `Date` (UTC) | Yes | Timestamp of calculation |

---

## 9. `user_budget_caps`

Stores per-user, per-category monthly budget caps.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `user_id: 1, category: 1` | Compound | Unique constraint per user-category |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Document identifier |
| `user_id` | `ObjectId` | Yes | Reference to owner `users._id` |
| `category` | `String` | Yes | Category name matching taxonomy (e.g. `"Food & Delivery"`) |
| `amount` | `Double` | Yes | Budget cap amount in local currency (INR) |
| `updated_at` | `Date` (UTC) | Yes | Timestamp of last cap modification |

---

## 10. `loan_schemes`

Benchmark catalog of verified retail loan products used by the loan affordability advisor.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index |
| `loan_type: 1` | Single Field | Index for querying by loan category |
| `min_credit_score: 1` | Single Field | Index for credit score filtering |
| `min_income_monthly: 1`| Single Field | Index for income eligibility filtering |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | Yes | Document identifier |
| `institution` | `String` | Yes | Financial institution / bank name |
| `product_name` | `String` | Yes | Loan product title |
| `loan_type` | `String` | Yes | Category (`"home"`, `"personal"`, `"gold"`, `"education"`, `"vehicle"`) |
| `interest_rate_min` | `Double` | No | Minimum interest rate (%) |
| `interest_rate_max` | `Double` | No | Maximum interest rate (%) |
| `rate_type` | `String` | No | `"floating"` or `"fixed"` |
| `rate_benchmark` | `String` | No | Benchmark reference (e.g. `"EBLR"`, `"MCLR"`) |
| `processing_fee_type` | `String` | No | Fee type (`"percentage"`, `"fixed"`) |
| `processing_fee_value` | `Double` \| `String` | No | Processing fee value or percentage |
| `processing_fee_min_amount` | `Double` | No | Minimum processing fee cap |
| `processing_fee_max_amount` | `Double` | No | Maximum processing fee cap |
| `tenure_min_months` | `Double` \| `Integer` | No | Minimum tenure in months |
| `tenure_max_months` | `Double` \| `Integer` | No | Maximum tenure in months |
| `loan_amount_min` | `Double` | No | Minimum borrowing principal amount |
| `loan_amount_max` | `Double` | No | Maximum borrowing principal amount |
| `min_credit_score` | `Double` \| `Integer` | No | Minimum required credit score |
| `min_income_monthly` | `Double` | No | Minimum monthly income requirement |
| `employment_types_accepted` | `Array[String]` | No | Eligible employment types (e.g. `["salaried", "self_employed"]`) |
| `min_age` | `Double` \| `Integer` | No | Minimum applicant age |
| `max_age` | `Double` \| `Integer` | No | Maximum applicant age |
| `prepayment_charges_applicable` | `Boolean` | No | Flag indicating prepayment penalty |
| `prepayment_charges_details` | `String` | No | Terms governing prepayment |
| `special_features` | `Array[String]` | No | List of product highlights |
| `current_offers` | `String` | No | Special interest or fee waiver offers |
| `source_url` | `String` | No | Lender verification link |
| `last_verified_date` | `String` | No | Date specifications were verified (`"YYYY-MM-DD"`) |

---

## 11. `chat_conversations`

Stores multi-turn conversational history and structured responses for the AI Financial Advisor chatbot.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Default unique index (format: `conv_<hex12>`) |
| `user_id: 1, last_message_at: -1` | Compound | Chronological conversation retrieval per user |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `String` | Yes | Custom conversation identifier (e.g. `"conv_4a5f6b7c8d9e"`) |
| `user_id` | `ObjectId` | Yes | Reference to owner `users._id` |
| `created_at` | `Date` (UTC) | Yes | Conversation creation timestamp |
| `last_message_at` | `Date` (UTC) | Yes | Timestamp of most recent message in the thread |
| `messages` | `Array[Object]` | Yes | Chronological list of message objects |
| `messages[].role` | `String` | Yes | Role (`"user"`, `"assistant"`, `"system"`, `"tool"`) |
| `messages[].content` | `String` | Yes | Message textual content |
| `messages[].timestamp` | `String` | No | ISO 8601 UTC timestamp string |
| `messages[].tool_calls` | `Array[Object]` | No | Internal tool invocation metadata for LLM calls |
| `messages[].tool_call_id` | `String` | No | Correlation ID for tool responses |
| `messages[].structured_response` | `Object` | No | Structured UI card response generated by advisor |
| `messages[].structured_response.summary` | `String` | Yes | Primary response summary |
| `messages[].structured_response.key_figures` | `Array[Object]` | No | Key quantitative figures referenced |
| `messages[].structured_response.key_figures[].label` | `String` | Yes | Figure label |
| `messages[].structured_response.key_figures[].value` | `String` | Yes | Formatted value string |
| `messages[].structured_response.key_figures[].source_tool` | `String` | Yes | Name of tool that provided the value |
| `messages[].structured_response.suggested_actions` | `Array[String]` | No | Actionable guidance recommendations |
| `messages[].structured_response.follow_up_questions` | `Array[String]` | No | Contextual follow-up question chips |
| `messages[].structured_response.disclaimer_required` | `Boolean` | Yes | Whether legal/financial disclaimer must be shown |
| `messages[].structured_response.insufficient_data_note` | `String` | No | Data limitation notice if applicable |
| `messages[].structured_response.schemes` | `Array[Object]` | No | Optional loan product recommendations returned |

---

## 12. `categories`

Reference taxonomy collection mapping spending categories to high-level spend classifications and financial planning roles.

### Indexes
| Index Keys | Type | Details |
| :--- | :--- | :--- |
| `_id` | Primary Key | Category name string (unique) |

### Fields
| Field Name | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `String` | Yes | Category name string (e.g. `"Food & Delivery"`) |
| `name` | `String` | Yes | Display name of the category |
| `spend_type` | `String` | Yes | Spend class (`"needs"`, `"wants"`, `"investments"`, `"transfers_out"`, `"income"`) |
| `financial_role` | `String` | Yes | Financial role (`"Essential"`, `"Discretionary"`, `"Savings"`, `"Recurring Obligation"`, `"Social Transfer"`, `"Unclassified"`) |
