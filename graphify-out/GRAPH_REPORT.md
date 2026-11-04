# Graph Report - financial-advisor  (2026-11-04)

## Corpus Check
- 287 files · ~154,446 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 62 file(s) not represented in the graph (top: (none) 10, .xcconfig 8, .xml 7)

## Summary
- 3841 nodes · 6824 edges · 241 communities (120 shown, 121 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 160 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ee69e680`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Test_rules.py Matches Merchant
- Test_chat_tools.py Get Month
- compute_emi
- Features Widgets Statement_upload
- Api Routes Analytics.py
- typing
- Features Statement_upload Providers
- Api Routes Statements.py
- run_categorization.py
- Parsing Layout_parser.py Page
- test_loan_recommendation_api.py
- Macos Runner Ios
- Features Risk_profile Models
- Core Constants App_colors.dart
- List
- Test_llm_fallback.py Llm_fallback.py Fallback
- Test_layout_parser.py Table Document
- Features Risk_profile Screens
- Features Risk_profile Screens
- Agents Loan_based_recommendation_agent Loan_recommendation.py
- dashboard_screen.dart
- Conftest.py Table Style
- Features Risk_profile Models
- Features Screens Dart
- Test_spending_analyzer.py Months History
- get_latest_data_month
- Test_risk_framing.py Framing Category
- Features Providers Loan_based_recommendation_agent
- Linux Runner My_application.cc
- extract_slots
- test_savings_recommender_regression.py
- dashboard_service.py
- loans_screen.dart
- Dart Features Screens
- loan_assessment_screen.dart
- Features Loan_based_recommendation_agent Models
- Test_financial_planning.py Payee Should
- Test_statement_parser.py Mapped Header
- test_llm_gateway.py
- llm_fallback.py
- Pubspec.yaml Flutter Sdk
- Features Advisor_chat Screens
- Api Routes Auth.py
- Response Chat_response_schema.py Chat
- Parser Bank Bank_detector.py
- call_llm_with_fallback
- Test_statement_parser.py Transaction Parser
- Test_loan_affordability.py Foir Caution
- os
- Services Llm_gateway.py Test_llm_gateway.py
- Test_layout_parser.py Reportlab Pdf
- detect_overspending
- Features Advisor_chat Widgets
- Api Routes Risk_profile.py
- pytest
- build_payee_profile
- Test_spending_chat_integration.py Spending Response
- Windows Runner Utils.cpp
- dashboard_theme_tokens.dart
- package:flutter_riverpod/flutter_riverpod.dart
- Test_layout_parser.py Detection Test_statement_parser.py
- Test_transfer_resolution.py Recurring.py Transfer_resolution.py
- Test_chat_service.py Chat Response
- Windows Runner Win32_window.cpp
- Profile Features Providers
- pytest
- Features Advisor_chat Widgets
- aggregate_monthly
- Core Network Api_client.dart
- Test_loan_affordability.py Loan Foir
- metric_card.dart
- security.py
- Income Income_detection.py Monthly
- Services Llm_gateway.py Tokens
- seeded_txns
- Features Advisor_chat Providers
- Features Monthly_report Models
- Test_statement_parser.py Balance Reconciliation
- RiskContext
- Auth Features Providers
- dashboard_models.dart
- test_risk_profiler.py
- Windows Runner Flutter_window.h
- Main.py Mongo.py __init__.py
- get_database
- Rows Test_layout_parser.py Parsing
- build_financial_summary
- ../../../core/constants/app_colors.dart
- Api Routes Chat.py
- ColumnMap
- get_known_categories
- compute_monthly_summary
- Docker-compose.yml Ports Volumes
- Test_intent_router.py Month Latest
- month_detail_card.dart
- Test_statement_parser.py Amount Parser
- _validate_response
- Parsing Layout_parser.py Pages
- get_fallback_chain
- Core Constants Api_endpoints.dart
- Core Theme Category_colors.dart
- json
- bucket_for_transaction
- widget_shell.dart
- Test_statement_parser.py Date Parser
- frontend
- Test_spending_analysis_api.py Transactions Spending
- Test_statements_api.py Upload Returns
- Api Routes Transactions.py
- LaunchImage.imageset/README.md
- dashboard_provider.dart
- subscriptions.py
- test_sankey_api.py
- chat_message.dart
- Storage Core Secure_storage.dart
- dashboard_widgets_test.dart
- compute_monthly_summary
- Pattern Summary Test_llm_fallback.py
- Test_statement_parser.py Extraction Payee
- Parser Table_extractor.py Tables
- drop_zone.dart
- savings/config.py
- Test_layout_parser.py Cells Empty
- TestSpendingHistoryEndpoint
- Test_spending_analysis_api.py Cap Budget
- package:flutter/material.dart
- _make_rate_limit_error
- Test_statement_parser.py Amount Indicator
- TestWithData
- os
- Test_statements_auth.py User Auth
- Web Manifest.json Color
- Windows Runner Win32_window.h
- TestScannedPDF
- parser/exceptions.py
- .test_primary_400_tool_validation_secondary_succeeds
- Test_layout_parser.py Page Continuation
- TestRealDataRegression
- Deterministic Financial Logic Principle
- Windows Runner Win32_window.h
- _build_messages
- TestRegressionStatementParser
- Parsing Layout_parser.py Tables
- Test_layout_parser.py Match Headers
- Test_risk_framing.py Loan Exact
- Core Network Api_exceptions.dart
- CustomPainter
- Features Statement_upload Providers
- TestNewUserFlow
- Models User.py Objectid
- TestMayJulyRecurringObligationRegression
- Header Test_layout_parser.py Row
- TestMayJulySavingsRateRegression
- Windows Flutter Plugin
- Analysis_options.yaml Analysis Options
- currency_formatter.dart
- TestInsufficientData
- ExplainedSavingsResult
- Mongo Collection Schema.md
- LLMFallbackProvider
- TestFramingTableCompleteness
- Point
- create_raw_mock_response
- detect_repeat_anomalies
- Mainactivity Android Kotlin
- Risk Agent Agents
- Parser Parser.c Statement
- Financial Planning Bucket
- Chat Conversations Mongo
- User Payee Profiles
- User Risk Profiles

## God Nodes (most connected - your core abstractions)
1. `get_database()` - 49 edges
2. `detect_header()` - 45 edges
3. `parse_document()` - 40 edges
4. `UserOut` - 39 edges
5. `handle_chat_message()` - 38 edges
6. `extract_slots()` - 34 edges
7. `normalize_merchant()` - 34 edges
8. `call_llm_with_fallback()` - 34 edges
9. `match_rule()` - 33 edges
10. `aggregate_monthly()` - 31 edges

## Surprising Connections (you probably didn't know these)
- `_ocr_page()` --references--> `image`  [EXTRACTED]
  backend/app/parsing/layout_parser.py → docker-compose.yml
- `lifespan()` --indirect_call--> `validate_models_on_startup()`  [INFERRED]
  backend/app/main.py → backend/app/services/llm_gateway.py
- `assess_risk_profile()` --uses--> `RiskToleranceValidationError`  [INFERRED]
  backend/app/api/routes/risk_profile.py → backend/app/ml/risk_profiler.py
- `GroqFallbackProvider` --uses--> `LLMGatewayError`  [INFERRED]
  backend/app/ml/llm_fallback.py → backend/app/services/llm_gateway.py
- `TestGroqFallbackCategorize` --uses--> `LLMGatewayError`  [INFERRED]
  backend/tests/test_llm_fallback.py → backend/app/services/llm_gateway.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Financial Intelligence Processing Pipeline** — readme_statement_parsing_pipeline, readme_expense_categorization_pipeline, readme_financial_planning_engine, readme_loan_affordability_system, readme_risk_assessment_system [EXTRACTED 1.00]

## Communities (241 total, 121 thin omitted)

### Community 0 - "Test_rules.py Matches Merchant"
Cohesion: 0.05
Nodes (18): match_rule(), test_existing_rules_regression(), test_new_merchant_keywords(), test_p2a_overrides_nothing_if_no_merchant(), test_regression_wdl_tfr_does_not_swallow_merchant(), test_wdl_tfr_rule(), TestAPYPension, TestATMRuleSplitNonRegression (+10 more)

### Community 1 - "Test_chat_tools.py Get Month"
Cohesion: 0.05
Nodes (28): get_category_transactions(), get_monthly_summary(), get_risk_profile(), get_spending_analysis(), _resolve_month(), strip_user_id_from_schema(), _make_txn(), test_all_registered_tools_exclude_user_id() (+20 more)

### Community 3 - "Features Widgets Statement_upload"
Cohesion: 0.07
Nodes (20): StatementResult, StatementTransaction, build, _FailureBody, _IdleBody, message, onRetry, amount (+12 more)

### Community 4 - "Api Routes Analytics.py"
Cohesion: 0.11
Nodes (22): BudgetCapDeleteRequest, BudgetCapOut, BudgetCapRequest, BudgetCapsResponse, _build_monthly_history(), CategoryAnalysis, get_budget_caps(), get_sankey() (+14 more)

### Community 5 - "typing"
Cohesion: 0.09
Nodes (7): SavingsConfig, detect_fees(), detect_idle_cash(), detect_leakage(), detect_overspend(), Category, format_inr()

### Community 6 - "Features Statement_upload Providers"
Cohesion: 0.04
Nodes (49): amount, build, _cancelPolling, category, CategoryTotal, categoryTotals, date, description (+41 more)

### Community 7 - "Api Routes Statements.py"
Cohesion: 0.07
Nodes (23): _build_result(), CategoryTotalOut, _create_job(), _fail_job(), get_history(), _get_job(), get_result(), get_status() (+15 more)

### Community 8 - "run_categorization.py"
Cohesion: 0.30
Nodes (5): _categorize(), PayeeLLMCache, dry_run(), test_cache_fallback_to_text(), test_cache_hit_with_payee_id()

### Community 9 - "Parsing Layout_parser.py Page"
Cohesion: 0.08
Nodes (18): _classify_text_blocks(), _flush_paragraph(), _cluster_words_into_rows(), _compute_body_font_size(), _extract_images(), _extract_page_number(), _extract_text_spans(), HeadingBlock (+10 more)

### Community 10 - "test_loan_recommendation_api.py"
Cohesion: 0.10
Nodes (5): TestAuthRequired, TestSchemesEndpoint, TestWithRiskProfile, user_with_data(), user_with_data_and_profile()

### Community 11 - "Macos Runner Ios"
Cohesion: 0.06
Nodes (16): Cocoa, desktop_drop, Flutter, flutter_secure_storage_darwin, FlutterMacOS, Foundation, AppDelegate, SceneDelegate (+8 more)

### Community 12 - "Features Risk_profile Models"
Cohesion: 0.05
Nodes (39): bindingConstraint, capacityCategory, capacityScore, computedAt, confidence, dataSource, debtBurden, debtRatio (+31 more)

### Community 13 - "Core Constants App_colors.dart"
Cohesion: 0.05
Nodes (38): accent, AppColors, background, backgroundDark, backgroundLight, border, borderDark, borderLight (+30 more)

### Community 14 - "List"
Cohesion: 0.06
Nodes (27): format, formatINR, formatINRCompact, formatter, availableMonths, build, _formatMonthDisplay, _generateRecentMonths (+19 more)

### Community 16 - "Test_layout_parser.py Table Document"
Cohesion: 0.08
Nodes (7): parse_document(), TestDocumentSummary, TestErrorHandling, TestImageClassification, TestMixedDocumentPDF, TestPageNumberExtraction, TestPureTablePDF

### Community 17 - "Features Risk_profile Screens"
Cohesion: 0.08
Nodes (32): _buildFramingHint, RiskProfile, riskProfileProvider, build, _buildComparisonSide, _buildDetailedFactorBreakdown, _buildDiscrepancyCallout, _buildFactorBar (+24 more)

### Community 18 - "Features Risk_profile Screens"
Cohesion: 0.05
Nodes (39): ref, response, riskQuestionnaireProvider, submitAssessment, url, _ageController, build, _buildBottomBar (+31 more)

### Community 19 - "Agents Loan_based_recommendation_agent Loan_recommendation.py"
Cohesion: 0.11
Nodes (21): compute_emi(), max_safe_loan_amount(), assess_loan(), CapacityScenario, EvidenceOut, _extract_user_financials(), FramingOut, get_all_loan_schemes() (+13 more)

### Community 20 - "dashboard_screen.dart"
Cohesion: 0.08
Nodes (19): _buildContent, colorMap, context, data, paint, _SankeyChart, shouldRepaint, _buildAlertsFeed (+11 more)

### Community 21 - "Conftest.py Table Style"
Cohesion: 0.08
Nodes (16): amount_samples(), auth_headers(), client(), date_samples(), hdfc_expected_columns(), hdfc_table_rows(), icici_expected_columns(), icici_table_rows() (+8 more)

### Community 22 - "Features Risk_profile Models"
Cohesion: 0.06
Nodes (34): age, dependents, effectiveCategory, employmentType, employmentTypes, essentialExpenses, existingInvestments, fields (+26 more)

### Community 23 - "Features Screens Dart"
Cohesion: 0.07
Nodes (29): _handleSignOut, authProvider, build, createState, dispose, _emailController, _formKey, LoginScreen (+21 more)

### Community 24 - "Test_spending_analyzer.py Months History"
Cohesion: 0.09
Nodes (3): _agg_entry(), TestComputeBaseline, TestGenerateSummaryPayload

### Community 25 - "get_latest_data_month"
Cohesion: 0.14
Nodes (7): compare_months_spending(), get_top_category_transactions(), format_month_label(), get_available_months(), get_latest_data_month(), TestDataMonthHelpers, TestFormatMonthLabel

### Community 26 - "Test_risk_framing.py Framing Category"
Cohesion: 0.08
Nodes (4): get_loan_verdict_framing(), TestInsufficientDataFraming, TestLoanVerdictFramingAllCombinations, TestLoanVerdictFramingNoneFallback

### Community 27 - "Features Providers Loan_based_recommendation_agent"
Cohesion: 0.10
Nodes (19): authState, disclaimer, emi, fromJson, institution, interestRate, productName, reasonForRecommendation (+11 more)

### Community 28 - "Linux Runner My_application.cc"
Cohesion: 0.08
Nodes (14): fl_register_plugins(), main(), first_frame_cb(), my_application_activate(), my_application_class_init(), my_application_dispose(), my_application_init(), my_application_local_command_line() (+6 more)

### Community 29 - "extract_slots"
Cohesion: 0.09
Nodes (18): average_monthly_spending(), classify_intent(), extract_slots(), ExtractedSlots, format_month_name(), generate_suggestion_chips(), Intent, IntentResult (+10 more)

### Community 30 - "test_savings_recommender_regression.py"
Cohesion: 0.18
Nodes (4): _make_transfer(), _make_txn(), TestMayJulyIncomeStability, TestTransferLabelPreComputation

### Community 31 - "dashboard_service.py"
Cohesion: 0.06
Nodes (49): get_dashboard_cashflow(), get_dashboard_summary(), AlertItem, AlertsFeedWidget, CashflowLink, CashflowNode, CategoryComparison, CategoryVsAverageWidget (+41 more)

### Community 32 - "loans_screen.dart"
Cohesion: 0.09
Nodes (19): build, _buildDetailRow, _launchUrl, LoanSchemeCard, scheme, allSchemesProvider, build, _buildFilters (+11 more)

### Community 33 - "Dart Features Screens"
Cohesion: 0.07
Nodes (7): build, FinancialAdvisorApp, build, navigationShell, _onGoBranch, authState, routerProvider

### Community 34 - "loan_assessment_screen.dart"
Cohesion: 0.11
Nodes (19): loanAssessmentProvider, _amountController, build, _buildAssessmentResult, _buildEvidenceExpansion, _buildInfoCard, _buildInputForm, _buildInputIcon (+11 more)

### Community 35 - "Features Loan_based_recommendation_agent Models"
Cohesion: 0.06
Nodes (28): annualInterestRate, CapacityScenario, disclaimer, disposableIncomeAfterLoan, emi, essentialExpense, evidence, EvidenceOut (+20 more)

### Community 37 - "Test_statement_parser.py Mapped Header"
Cohesion: 0.10
Nodes (5): detect_header(), TestColumnMappingHDFC, TestColumnMappingICICI, TestColumnMappingSBI, TestContentShapeFallback

### Community 38 - "test_llm_gateway.py"
Cohesion: 0.13
Nodes (7): reset_client(), _make_api_status_error(), _make_internal_server_error(), mock_groq_client(), _reset_health_tracker(), TestFallbackOn413, TestFallbackOnServerError

### Community 39 - "llm_fallback.py"
Cohesion: 0.24
Nodes (6): GroqFallbackProvider, RateLimiter, get_chat_rate_limiter(), known_categories(), mock_env(), provider()

### Community 40 - "Pubspec.yaml Flutter Sdk"
Cohesion: 0.07
Nodes (29): dependencies, desktop_drop, dio, file_picker, fl_chart, flutter, flutter_riverpod, flutter_secure_storage (+21 more)

### Community 41 - "Features Advisor_chat Screens"
Cohesion: 0.08
Nodes (21): chatProvider, _anim, build, _buildAppBar, _buildBody, _buildPromptSuggestions, _buildScrollToBottomButton, _buildTypingIndicator (+13 more)

### Community 42 - "Api Routes Auth.py"
Cohesion: 0.09
Nodes (12): login(), LoginRequest, LoginResponse, register(), update_me(), UserUpdate, hash_password(), verify_password() (+4 more)

### Community 43 - "Response Chat_response_schema.py Chat"
Cohesion: 0.16
Nodes (12): build_clarification_response(), build_no_data_response(), ChatResponseStructure, get_minimal_safe_structure(), KeyFigure, validate_chat_response(), test_get_minimal_safe_structure(), test_validate_chat_response_defaults() (+4 more)

### Community 44 - "Parser Bank Bank_detector.py"
Cohesion: 0.13
Nodes (5): get_fallback_table_settings(), get_table_settings(), _normalize_header(), _score_header_row(), _join_text()

### Community 45 - "call_llm_with_fallback"
Cohesion: 0.11
Nodes (8): llm_health_status(), get_health_tracker(), _make_fake_response(), TestCooldownLogic, TestNearLimitSkipping, TestPrimarySuccess, TestSuccessResetsState, TestToolSupportGating

### Community 46 - "Test_statement_parser.py Transaction Parser"
Cohesion: 0.10
Nodes (6): _get_cell(), _is_skip_row(), parse_rows(), TestEndToEndParsing, TestMultiLineMerge, TestNonTransactionFiltering

### Community 47 - "Test_loan_affordability.py Foir Caution"
Cohesion: 0.10
Nodes (3): assess_loan_affordability(), FOIR Loan Recommendation Subsystem, TestAssessLoanAffordability

### Community 48 - "os"
Cohesion: 0.13
Nodes (8): ExpenseCategorizer, get_llm_fallback_provider(), main(), categorize_dataframe(), load_and_validate(), main(), print_summary(), test_groq()

### Community 50 - "Test_layout_parser.py Reportlab Pdf"
Cohesion: 0.11
Nodes (6): image_test_pdf(), mixed_document_pdf(), page_number_pdf(), pure_table_pdf(), scanned_pdf(), tmp_dir()

### Community 51 - "detect_overspending"
Cohesion: 0.08
Nodes (7): analyze_spending(), _classify_severity(), compute_baseline(), detect_overspending(), generate_summary_payload(), SpendingAnalyzerConfig, TestDetectOverspending

### Community 52 - "Features Advisor_chat Widgets"
Cohesion: 0.08
Nodes (23): build, _buildContextPill, _buildInputCapsule, _buildLeadingIcon, _buildSendButton, _buildTextField, _controller, createState (+15 more)

### Community 53 - "Api Routes Risk_profile.py"
Cohesion: 0.09
Nodes (22): assess_risk_profile(), _extract_financial_inputs(), FactorBreakdownOut, FactorScoresOut, FinancialDeclarationIn, get_my_risk_profile(), get_questionnaire(), GoalIn (+14 more)

### Community 54 - "pytest"
Cohesion: 0.10
Nodes (14): upsert_transactions(), enrich_categorized_transactions(), detect_transfer_type(), get_financial_role(), get_spend_type(), get_trust_tier(), compute_transaction_id(), run_backfill() (+6 more)

### Community 55 - "build_payee_profile"
Cohesion: 0.05
Nodes (14): build_pattern_summary_string(), build_payee_profile(), _format_day_pattern(), match_deterministic_pattern(), _parse_date(), PayeeProfile, _make_monthly_transactions(), _make_transactions() (+6 more)

### Community 56 - "Test_spending_chat_integration.py Spending Response"
Cohesion: 0.16
Nodes (9): _make_text_response(), _make_tool_call_response(), _make_txn(), mock_chat_deps(), test_category_specific_query(), test_drilldown_triggers_category_transactions(), test_insufficient_history_acknowledged(), test_no_flags_positive_confirmation() (+1 more)

### Community 57 - "Windows Runner Utils.cpp"
Cohesion: 0.21
Nodes (4): wWinMain(), CreateAndAttachConsole(), GetCommandLineArguments(), Utf8FromUtf16()

### Community 58 - "dashboard_theme_tokens.dart"
Cohesion: 0.05
Nodes (36): accentYellow, background, bodyMedium, bodySmall, border, cardRadius, copyWith, dark (+28 more)

### Community 59 - "package:flutter_riverpod/flutter_riverpod.dart"
Cohesion: 0.05
Nodes (29): completeMonthsProvider, financialSummaryProvider, monthlySummariesProvider, null, ref, uploadState, watch, badgeText (+21 more)

### Community 61 - "Test_transfer_resolution.py Recurring.py Transfer_resolution.py"
Cohesion: 0.17
Nodes (6): detect_recurring(), is_generic_transfer_code(), resolve_unmatched_transactions(), test_integration_categorization_pipeline(), test_is_generic_transfer_code(), test_resolve_unmatched_transactions()

### Community 62 - "Test_chat_service.py Chat Response"
Cohesion: 0.10
Nodes (16): get_user_transactions(), _estimate_tokens(), _fallback_reply(), _get_recommendation_evidence(), handle_chat_message(), LLMGatewayError, mock_chat_deps(), test_context_injection() (+8 more)

### Community 63 - "Windows Runner Win32_window.cpp"
Cohesion: 0.14
Nodes (8): EnableNonClientDpiScaling, Scale(), Win32Window::Win32Window(), WindowClassRegistrar, class_registered_, WindowClassRegistrar::GetWindowClass(), instance_, WindowClassRegistrar::UnregisterWindowClass()

### Community 64 - "Profile Features Providers"
Cohesion: 0.10
Nodes (20): _aggregateResults, _apiClient, copyWith, createdAt, cumulativeMonthly, error, errorMessage, filename (+12 more)

### Community 65 - "pytest"
Cohesion: 0.08
Nodes (6): anyio_backend(), test_dashboard_summary_with_mocked_data(), TestAuthRequired, TestQuestionnaireEndpoint, TestUserWithFinancialHistory, TestValidation

### Community 66 - "Features Advisor_chat Widgets"
Cohesion: 0.06
Nodes (34): _SkeletonBox, _SkeletonBoxState, _TypingDot, _TypingDotState, actionLabel, body, build, _buildAssistantBubble (+26 more)

### Community 67 - "aggregate_monthly"
Cohesion: 0.08
Nodes (5): aggregate_monthly(), _build_history(), TestAggregateMonthly, TestAnalyzeSpending, _txn()

### Community 68 - "Core Network Api_client.dart"
Cohesion: 0.11
Nodes (11): _AuthInterceptor, _dio, _extractDetail, instance, _LoggingInterceptor, _mapError, onError, onRequest (+3 more)

### Community 70 - "metric_card.dart"
Cohesion: 0.03
Nodes (51): action, BottomSheetPanel, build, child, subtitle, title, backgroundColor, build (+43 more)

### Community 71 - "security.py"
Cohesion: 0.07
Nodes (14): InvalidTokenError, TokenExpiredError, create_access_token(), decode_access_token(), get_current_user(), _get_expire_minutes(), _get_secret(), test_login_success() (+6 more)

### Community 72 - "Income Income_detection.py Monthly"
Cohesion: 0.18
Nodes (10): get_category_trend(), build_monthly_report(), classify_income(), compute_monthly_income_expenditure(), detect_recurring_income_sources(), test_get_category_trend_insufficient_data(), test_build_monthly_report(), test_classify_income() (+2 more)

### Community 73 - "Services Llm_gateway.py Tokens"
Cohesion: 0.13
Nodes (7): call_llm_with_fallback(), _estimate_tokens(), _get_groq_client(), recover_failed_generation(), _trim_messages_for_context(), validate_models_on_startup(), TestTokenEstimation

### Community 75 - "Features Advisor_chat Providers"
Cohesion: 0.11
Nodes (17): activeRecommendationId, activeRecommendationTitle, _apiClient, _appendErrorMessage, ChatNotifier, ChatState, clearRecommendationContext, conversationId (+9 more)

### Community 76 - "Features Monthly_report Models"
Cohesion: 0.11
Nodes (18): avgAmount, confidence, dayOfMonthSpread, expenditureByCategory, fromJson, isPartialMonth, month, monthly (+10 more)

### Community 77 - "Test_statement_parser.py Balance Reconciliation"
Cohesion: 0.16
Nodes (3): ReconciliationWarning, reconcile(), TestReconciliation

### Community 78 - "RiskContext"
Cohesion: 0.13
Nodes (4): get_surplus_allocation_framing(), RiskContext, TestSurplusAllocationFraming, TestLegacyMigrationAndRiskContext

### Community 79 - "Auth Features Providers"
Cohesion: 0.11
Nodes (17): ApiClient, _apiClient, AuthAuthenticated, AuthAuthenticating, AuthError, AuthNotifier, AuthState, AuthUnauthenticated (+9 more)

### Community 80 - "dashboard_models.dart"
Cohesion: 0.02
Nodes (96): action, activeDebtCount, AlertItemData, alerts, AlertsFeedData, amount, avgAmount3m, basis (+88 more)

### Community 81 - "test_risk_profiler.py"
Cohesion: 0.07
Nodes (17): blend_risk_scores(), _build_fallback_explanation(), build_risk_profile(), compute_goal_effective_category(), compute_risk_capacity(), generate_risk_explanation(), _normalize_factor_direct(), _normalize_factor_inverse() (+9 more)

### Community 82 - "Windows Runner Flutter_window.h"
Cohesion: 0.12
Nodes (4): FlutterWindow, flutter_controller_, FlutterWindow::FlutterWindow(), project_

### Community 83 - "Main.py Mongo.py __init__.py"
Cohesion: 0.14
Nodes (5): setup_chat_indexes(), close_mongo_connection(), connect_to_mongo(), health_check(), lifespan()

### Community 84 - "get_database"
Cohesion: 0.11
Nodes (10): get_database(), get_payee_profiles(), recompute_payee_profiles(), delete_user_budget_cap(), get_spending_analysis(), get_spending_analysis_history(), set_user_budget_cap(), upsert_spending_analysis() (+2 more)

### Community 85 - "Rows Test_layout_parser.py Parsing"
Cohesion: 0.14
Nodes (5): generate_rows(), _rows_to_csv(), _rows_to_markdown(), _try_ocr_table_reconstruction(), TestTableSerialization

### Community 86 - "build_financial_summary"
Cohesion: 0.18
Nodes (4): FinancialSummaryResponse, build_financial_summary(), _make_transfer_txn(), TestBuildFinancialSummary

### Community 87 - "../../../core/constants/app_colors.dart"
Cohesion: 0.08
Nodes (16): AppNavigationShell, loanCapacityProvider, build, _buildCard, LoanCapacitySummary, profileProvider, build, _buildFailureBody (+8 more)

### Community 88 - "Api Routes Chat.py"
Cohesion: 0.13
Nodes (12): ChatMessageContext, ChatMessageItem, ChatMessageRequest, ChatMessageResponse, ConversationResponse, get_conversation_history(), post_chat_message(), append_messages() (+4 more)

### Community 89 - "ColumnMap"
Cohesion: 0.11
Nodes (4): ColumnMap, _infer_columns_from_content(), parse_statement(), StatementParser

### Community 92 - "Docker-compose.yml Ports Volumes"
Cohesion: 0.12
Nodes (15): build, depends_on, environment, ports, context, dockerfile, image, ports (+7 more)

### Community 94 - "month_detail_card.dart"
Cohesion: 0.05
Nodes (39): WidgetShell, _FinancialInsightCard, _RichAssistantText, amount, _BucketEntry, build, _buildBucketRows, color (+31 more)

### Community 95 - "Test_statement_parser.py Amount Parser"
Cohesion: 0.21
Nodes (3): normalize_amount(), _has_valid_amount(), TestAmountNormalization

### Community 98 - "get_fallback_chain"
Cohesion: 0.18
Nodes (3): get_fallback_chain(), get_model_spec(), TestModelFallbackConfig

### Community 99 - "Core Constants Api_endpoints.dart"
Cohesion: 0.12
Nodes (15): ApiEndpoints, baseUrl, chatConversation, chatMessages, dashboardCashflow, dashboardSummary, loanAssess, loanCapacity (+7 more)

### Community 100 - "Core Theme Category_colors.dart"
Cohesion: 0.13
Nodes (12): allBuckets, allCategories, allPriorities, _bucketPalette, CategoryColors, forBucket, forCategory, forPriority (+4 more)

### Community 101 - "json"
Cohesion: 0.46
Nodes (4): build_scheme_list_block(), _call_llm_synthesis(), SynthesisOutput, synthesize_loan_schemes()

### Community 103 - "widget_shell.dart"
Cohesion: 0.08
Nodes (25): backgroundColor, build, _buildBody, _buildError, _buildInsufficientData, _buildSkeleton, child, color (+17 more)

### Community 104 - "Test_statement_parser.py Date Parser"
Cohesion: 0.22
Nodes (3): parse_date(), _has_valid_date(), TestDateParsing

### Community 106 - "Test_spending_analysis_api.py Transactions Spending"
Cohesion: 0.14
Nodes (3): _seed_transactions(), TestSpendingSummaryEndpoint, _txn()

### Community 107 - "Test_statements_api.py Upload Returns"
Cohesion: 0.13
Nodes (10): _inject_processing_job(), mock_categorizer(), mock_llm_provider(), test_result_while_processing_returns_409(), test_upload_csv_result_has_correct_shape(), test_upload_invalid_extension_rejected(), test_upload_missing_columns_csv_sets_failed_status(), test_upload_too_large_rejected() (+2 more)

### Community 108 - "Api Routes Transactions.py"
Cohesion: 0.26
Nodes (5): categorize_transaction(), CategorizeRequest, CategorizeResponse, CorrectionRequest, submit_correction()

### Community 110 - "dashboard_provider.dart"
Cohesion: 0.12
Nodes (16): DashboardCashflowData, DashboardSummaryData, SankeyData, dashboardCashflowProvider, dashboardMonthProvider, dashboardSummaryProvider, endpoint, fromJson (+8 more)

### Community 111 - "subscriptions.py"
Cohesion: 0.15
Nodes (8): _best_canonical_interval(), detect_subscriptions(), _find_overlapping_services(), _group_key(), _median_interval(), _normalize_to_monthly(), _parse_date(), Opportunity

### Community 113 - "chat_message.dart"
Cohesion: 0.14
Nodes (11): ChatMessage, content, followUpQuestions, fromJson, isAssistant, isSystem, isUser, role (+3 more)

### Community 114 - "Storage Core Secure_storage.dart"
Cohesion: 0.15
Nodes (10): _conversationIdKey, deleteConversationId, deleteToken, getConversationId, getToken, saveConversationId, saveToken, SecureStorage (+2 more)

### Community 115 - "dashboard_widgets_test.dart"
Cohesion: 0.10
Nodes (5): main, wrapWithTheme, main, main, main

### Community 116 - "compute_monthly_summary"
Cohesion: 0.14
Nodes (3): compute_monthly_summary(), TestComputeMonthlySummary, _build_may_july_transactions()

### Community 119 - "Parser Table_extractor.py Tables"
Cohesion: 0.12
Nodes (7): _group_ocr_into_rows(), is_scanned_page(), ocr_page(), extract_page_tables(), extract_tables_camelot(), extract_tables_pdfplumber(), _is_table_malformed()

### Community 120 - "drop_zone.dart"
Cohesion: 0.11
Nodes (13): createState, DropZone, _DropZoneState, file, _FormatPill, _formatSize, _isDragging, label (+5 more)

### Community 121 - "savings/config.py"
Cohesion: 0.12
Nodes (7): FeesConfig, IdleCashConfig, LeakageConfig, OverspendConfig, RankerConfig, RepeatAnomalyConfig, SubscriptionConfig

### Community 125 - "package:flutter/material.dart"
Cohesion: 0.12
Nodes (8): AppTheme, dark, light, _textTheme, build, compact, baseProfile, main

### Community 126 - "_make_rate_limit_error"
Cohesion: 0.15
Nodes (4): _make_rate_limit_error(), TestAllModelsFail, TestFallbackCap, TestFallbackOn429

### Community 129 - "os"
Cohesion: 0.10
Nodes (5): normalize_merchant(), build_pattern_summaries(), main(), debug_categorize(), TestGooglePaySubPatterns

### Community 130 - "Test_statements_auth.py User Auth"
Cohesion: 0.19
Nodes (9): mock_categorizer(), mock_llm_provider(), _register_and_login(), test_history_pagination(), test_history_returns_only_own_uploads(), test_upload_without_token_returns_401(), test_user_cannot_see_other_users_result(), test_user_cannot_see_other_users_status() (+1 more)

### Community 131 - "Web Manifest.json Color"
Cohesion: 0.18
Nodes (10): background_color, description, display, icons, name, orientation, prefer_related_applications, short_name (+2 more)

### Community 132 - "Windows Runner Win32_window.h"
Cohesion: 0.24
Nodes (4): Win32Window, child_content_, quit_on_close_, window_handle_

### Community 134 - "parser/exceptions.py"
Cohesion: 0.21
Nodes (3): decrypt_pdf(), DecryptionError, ExtractionError

### Community 136 - "Test_layout_parser.py Page Continuation"
Cohesion: 0.21
Nodes (4): _merge_continuation_tables(), _replace_tables_with_merged(), TableBlock, TestMultiPageTableMerging

### Community 138 - "Deterministic Financial Logic Principle"
Cohesion: 0.40
Nodes (3): Three-Tier Expense Categorization, Conversational Tool-Calling Chatbot, Deterministic Loan Affordability System

### Community 142 - "Parsing Layout_parser.py Tables"
Cohesion: 0.28
Nodes (4): _extract_page_tables(), _extract_tables_camelot(), _extract_tables_pdfplumber(), _is_table_malformed()

### Community 145 - "Core Network Api_exceptions.dart"
Cohesion: 0.31
Nodes (7): ApiException, message, NetworkException, RequestTimeoutException, ServerException, statusCode, toString

### Community 147 - "Features Statement_upload Providers"
Cohesion: 0.22
Nodes (8): Failure, FileSelected, Idle, Processing, StatementUploadNotifier, StatementUploadState, Success, Uploading

### Community 155 - "Analysis_options.yaml Analysis Options"
Cohesion: 0.33
Nodes (5): analyzer, exclude, include, linter, rules

### Community 157 - "currency_formatter.dart"
Cohesion: 0.20
Nodes (8): CurrencyFormatter, formatCompact, formatPaise, formatRupees, formatSigned, formatSignedPaise, _inrFormatDecimals, _inrFormatNoDecimals

### Community 162 - "Mongo Collection Schema.md"
Cohesion: 0.40
Nodes (4): Monthly Summaries Mongo Collection, Statements Mongo Collection, Transactions Mongo Collection, Users Mongo Collection

### Community 165 - "Point"
Cohesion: 0.21
Nodes (6): Point, x, y, Size, height, width

## Knowledge Gaps
- **852 isolated node(s):** `ApiEndpoints`, `baseUrl`, `statementsUpload`, `transactionsCategorize`, `loanAssess` (+847 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1980 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **121 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `compute_monthly_summary()` connect `compute_monthly_summary` to `Test_financial_planning.py Payee Should`, `bucket_for_transaction`, `Api Routes Statements.py`, `TestRealDataRegression`, `get_database`, `build_financial_summary`, `compute_monthly_summary`, `test_savings_recommender_regression.py`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **What connects `ApiEndpoints`, `baseUrl`, `statementsUpload` to the rest of the system?**
  _852 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Test_rules.py Matches Merchant` be split into smaller, more focused modules?**
  _Cohesion score 0.05380852550663871 - nodes in this community are weakly interconnected._
- **Why does `RiskContext` connect `RiskContext` to `Test_chat_tools.py Get Month`, `Income Income_detection.py Monthly`, `test_risk_profiler.py`, `Agents Loan_based_recommendation_agent Loan_recommendation.py`, `Test_risk_framing.py Framing Category`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Should `Test_chat_tools.py Get Month` be split into smaller, more focused modules?**
  _Cohesion score 0.05388471177944862 - nodes in this community are weakly interconnected._
- **Why does `PyObjectId` connect `Models User.py Objectid` to `Api Routes Auth.py`, `Api Routes Risk_profile.py`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Should `compute_emi` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._