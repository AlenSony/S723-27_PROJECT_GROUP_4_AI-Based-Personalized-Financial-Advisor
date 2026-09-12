# Financial Advisor Monorepo

An AI-based personalized financial advisor built with a multi-agent backend and a Flutter frontend.

## Known Narration Patterns

Documented edge cases discovered during regression testing against real Indian
bank statements. These inform the rule design in `backend/app/ml/rules.py`.

### M M Mart / Lulu (Groceries)

**M M Mart** is a grocery store that appeared 19 times in a single statement with
zero rule coverage — the single highest-frequency hidden merchant found across
all testing so far. **Lulu** refers to the Lulu Group hypermarket/mall chain.
Both are matched in the Groceries pattern. Note that the space-separated
"M M MART" normalizes to `m m mart`, so the pattern uses `m\s*m\s*mart` to
handle any whitespace variation.

### Indian Railways / bdpg2.ir (Travel)

A payee showing as `Indian R` with UPI handle `bdpg2.ir@s` (or `bdpg2.irut`)
is **Indian Railways / IRCTC ticket booking via the BillDesk payment gateway**.
Evidence: exact matching debit-then-credit pairs (e.g. a ₹7,868.60 debit
followed by a ₹7,868.60 credit marked "REFU") consistent with ticket booking +
cancellation refund, corroborated by separate POS entries in the same statement
containing the literal text "RAILWAY".

**Critical pattern note:** `normalize_merchant()` converts all periods to
spaces, so a pattern containing a literal `.` will never match normalized text.
The pattern is written as `bdpg2\s*ir`, **not** `bdpg2\.?ir`.

### Unbounded "railway" matching (glued tokens)

In POS-network narrations, the reference number and merchant name can appear
with **zero separator**, e.g. `619417734004RAILWAY`. A pattern requiring a
leading `\b` before `railway` will never match this, because the preceding
character is a digit (a word character), so no word boundary exists. The
`railway` keyword is therefore matched **without a leading boundary
requirement** — it is a standalone pattern entry separate from the main
`\b(...)\b` Travel group.

### ATM rule two-tier split

The same class of rule-ordering bug as the original `wdl tfr` → Transfer fix:
a bare `\batm\b` catch-all was positioned early in RULES, so it intercepted
`POS ATM PURCH...RAILWAY` narrations before the Travel rule (checked later)
could match the embedded merchant name.

**Fix:** split ATM & Cash Withdrawal into two tiers:
1. **Unambiguous, merchant-name-incompatible patterns** (`atm wdl`, `atm cash`,
   `cash withdrawal`) stay in the early position — these are never embedded in
   merchant purchase narrations.
2. **Bare `\batm\b` fallback** moves to the very end of RULES, alongside
   `wdl tfr` and `p2p/p2a`, so any merchant-specific rule gets first shot at
   narrations that happen to route through the ATM network.

This mirrors the principle established by the `wdl tfr` reorder: generic
structural catch-alls must always be checked **after** merchant-specific
patterns, never before.

## Structured Chat Responses

The financial chatbot returns a structured response to ensure all figures stated by the LLM are traceable back to actual data retrieved via tools. 

### Schema
The final LLM response is returned as a JSON object adhering to the `ChatResponseStructure` schema:
- `summary`: The direct prose answer to the user's question.
- `key_figures`: Specific numeric data cited in the summary, formatted as a list of `{"label", "value", "source_tool"}` objects.
- `suggested_actions`: 0-3 short directional next steps (e.g. "consider...").
- `follow_up_questions`: 0-3 natural next questions to guide the conversation.
- `disclaimer_required`: A boolean indicating if the reply covers financial advice or recommendations, prompting a regulatory disclaimer on the frontend.
- `insufficient_data_note`: Propagated limitation reason if a tool returned `{"insufficient_data": true}`.

### Hallucination Detection
The `key_figures` list explicitly includes a `source_tool` for each figure. The backend validates this by cross-checking the `source_tool` against the actual `tool_calls_used` during the turn. 
- If a figure cites a tool that was *not* invoked, the figure is considered a hallucination and is **dropped** before reaching the client. 
- This explicit cross-referencing prevents the LLM from inventing plausible-sounding but completely fabricated numbers.

### Backward Compatibility
For clients that do not yet support the rich `structured_response` object, the backend synthesizes a flat `reply` string by concatenating the `summary` and `suggested_actions`. This ensures the API remains fully backward-compatible while supporting advanced UI features.
