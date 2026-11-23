# Graph Report - financial-advisor  (2026-11-17)

## Corpus Check
- 305 files · ~162,966 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 62 file(s) not represented in the graph (top: (none) 10, .xcconfig 8, .xml 7)

## Summary
- 4042 nodes · 7373 edges · 258 communities (140 shown, 118 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 159 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f853de84`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Test_rules.py Matches Merchant
- Test_chat_tools.py Get Month
- pytest
- category_breakdown_view.dart
- Api Routes Analytics.py
- typing
- Features Statement_upload Providers
- Api Routes Statements.py
- run_categorization.py
- Parsing Layout_parser.py Page
- test_chat_acceptance.py
- Macos Runner Ios
- Features Risk_profile Models
- Core Constants App_colors.dart
- month_detail_card.dart
- .categorize
- Test_layout_parser.py Table Document
- Features Risk_profile Screens
- Features Risk_profile Screens
- chat_tools.py
- dashboard_screen.dart
- Conftest.py Table Style
- Features Risk_profile Models
- signup_screen.dart
- Test_spending_analyzer.py Months History
- monthly_report_screen.dart
- Test_risk_framing.py Framing Category
- Features Providers Loan_based_recommendation_agent
- Linux Runner My_application.cc
- aggregate_monthly
- test_savings_recommender_regression.py
- routes/dashboard.py
- extract_slots
- package:flutter/material.dart
- ../../../core/constants/app_colors.dart
- Features Loan_based_recommendation_agent Models
- _make_txn
- detect_header
- compute_monthly_summary
- security.py
- Pubspec.yaml Flutter Sdk
- Features Advisor_chat Screens
- llm_fallback.py
- Response Chat_response_schema.py Chat
- logging
- test_llm_gateway.py
- widget_shell.dart
- Test_loan_affordability.py Foir Caution
- resolve_unmatched_transactions
- Services Llm_gateway.py Test_llm_gateway.py
- _rows_to_markdown
- List
- Features Advisor_chat Widgets
- parse_rows
- bucket_for_transaction
- build_payee_profile
- Test_spending_chat_integration.py Spending Response
- Windows Runner Utils.cpp
- dashboard_theme_tokens.dart
- financial_summary_screen.dart
- compute_emi
- dashed_border_painter.dart
- Test_chat_service.py Chat Response
- Windows Runner Win32_window.cpp
- Profile Features Providers
- DateTime
- chat_bubble.dart
- chat.py
- Core Network Api_client.dart
- get_database
- test_scheme_affordability.py
- UserOut
- Income Income_detection.py Monthly
- json
- drop_zone.dart
- auth_provider.dart
- Features Monthly_report Models
- test_layout_parser.py
- asyncio
- chat_provider.dart
- dashboard_models.dart
- savings/config.py
- Windows Runner Flutter_window.h
- main.py
- test_financial_planning.py
- extract_payee_id
- loans_screen.dart
- risk_profile.py
- TestClassifyTransferPayees
- reconcile
- parse_date
- get_user_transactions
- Docker-compose.yml Ports Volumes
- TableBlock
- typing
- Test_statement_parser.py Amount Parser
- LLMGatewayError
- Parsing Layout_parser.py Pages
- get_fallback_chain
- Core Constants Api_endpoints.dart
- Core Theme Category_colors.dart
- os
- chat_message.dart
- build_pattern_summary_string
- match_deterministic_pattern
- frontend
- test_spending_analysis_api.py
- test_statements_api.py
- Api Routes Transactions.py
- LaunchImage.imageset/README.md
- dashboard_provider.dart
- subscriptions.py
- llm_gateway.py
- loan_assessment_screen.dart
- risk_profiler.py
- profile_screen_test.dart
- intent_router.py
- Pattern Summary Test_llm_fallback.py
- detect_bank
- Parser Table_extractor.py Tables
- get_current_risk_profile
- app_theme.dart
- Test_layout_parser.py Cells Empty
- test_chat_api.py
- test_risk_profiler.py
- TestSpendingHistoryEndpoint
- TestMaxSafeLoanAmount
- Test_statement_parser.py Amount Indicator
- test_loan_recommendation_api.py
- TestContentShapeFallback
- TestBudgetCapEndpoints
- Web Manifest.json Color
- Windows Runner Win32_window.h
- _extract_page_tables
- processing_indicator.dart
- resolve_month_name
- TestCallSiteIntegration
- Deterministic Financial Logic Principle
- Windows Runner Win32_window.h
- _headers_match
- TestRealDataRegression
- storage/secure_storage.dart
- json
- ocr_handler.py
- Core Network Api_exceptions.dart
- risk_questionnaire_test.dart
- Features Statement_upload Providers
- core.py
- test_async_execution.py
- build_risk_profile
- Header Test_layout_parser.py Row
- test_llm_gateway.py
- TestRegressionStatementParser
- test_chat_multiturn.dart
- Analysis_options.yaml Analysis Options
- PyObjectId
- TestMayJulySavingsRateRegression
- TestScannedPDF
- score_risk_tolerance
- TestMayJulyRecurringObligationRegression
- Mongo Collection Schema.md
- test_risk_framing.py
- Point
- Mainactivity Android Kotlin
- Risk Agent Agents
- Parser Parser.c Statement
- Financial Planning Bucket
- Chat Conversations Mongo
- User Payee Profiles
- User Risk Profiles
- ColumnMap
- compute_risk_capacity
- TestLoanMathRegression
- currency_formatter.dart
- Map
- windows/flutter/generated_plugin_registrant.cc
- dashboard_widgets_test.dart
- test_risk_profile_widget.dart
- Size
- test_payee_temporal_profile.py
- _parse_date

## God Nodes (most connected - your core abstractions)
1. `get_database()` - 50 edges
2. `UserOut` - 45 edges
3. `detect_header()` - 45 edges
4. `parse_document()` - 40 edges
5. `handle_chat_message()` - 36 edges
6. `extract_slots()` - 35 edges
7. `call_llm_with_fallback()` - 34 edges
8. `normalize_merchant()` - 34 edges
9. `get_user_transactions()` - 33 edges
10. `aggregate_monthly()` - 33 edges

## Surprising Connections (you probably didn't know these)
- `_ocr_page()` --references--> `image`  [EXTRACTED]
  backend/app/parsing/layout_parser.py → docker-compose.yml
- `get_loan_schemes()` --indirect_call--> `synthesize_loan_schemes()`  [INFERRED]
  backend/app/agents/loan_based_recommendation_agent/loan_recommendation.py → backend/app/agents/loan_based_recommendation_agent/scheme_synthesis.py
- `recompute_profile_from_statements()` --indirect_call--> `generate_risk_explanation()`  [INFERRED]
  backend/app/api/routes/risk_profile.py → backend/app/ml/risk_profiler.py
- `test_recomputation_keeps_attitude_answers_and_reassessment_date()` --calls--> `recompute_profile_from_statements()`  [EXTRACTED]
  backend/tests/test_risk_profile_api.py → backend/app/api/routes/risk_profile.py
- `assess_risk_profile()` --indirect_call--> `generate_risk_explanation()`  [INFERRED]
  backend/app/api/routes/risk_profile.py → backend/app/ml/risk_profiler.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Financial Intelligence Processing Pipeline** — readme_statement_parsing_pipeline, readme_expense_categorization_pipeline, readme_financial_planning_engine, readme_loan_affordability_system, readme_risk_assessment_system [EXTRACTED 1.00]

## Communities (258 total, 118 thin omitted)

### Community 0 - "Test_rules.py Matches Merchant"
Cohesion: 0.06
Nodes (20): normalize_merchant(), match_rule(), test_existing_rules_regression(), test_new_merchant_keywords(), test_p2a_overrides_nothing_if_no_merchant(), test_regression_wdl_tfr_does_not_swallow_merchant(), test_wdl_tfr_rule(), TestAPYPension (+12 more)

### Community 1 - "Test_chat_tools.py Get Month"
Cohesion: 0.05
Nodes (30): get_category_transactions(), get_category_trend(), get_monthly_summary(), get_risk_profile(), get_spending_analysis(), _resolve_month(), strip_user_id_from_schema(), _make_txn() (+22 more)

### Community 2 - "pytest"
Cohesion: 0.05
Nodes (30): migrate_transaction_ids(), enrich_categorized_transactions(), get_financial_role(), get_trust_tier(), assign_transaction_ids(), compute_transaction_id(), anyio_backend(), test_dashboard_consumes_persisted_amount_and_direction() (+22 more)

### Community 3 - "category_breakdown_view.dart"
Cohesion: 0.05
Nodes (28): WidgetShell, _FinancialInsightCard, _RichAssistantText, _SavingsRateChip, build, history, UploadHistoryList, StatementResult (+20 more)

### Community 4 - "Api Routes Analytics.py"
Cohesion: 0.12
Nodes (20): BudgetCapDeleteRequest, BudgetCapOut, BudgetCapRequest, BudgetCapsResponse, CategoryAnalysis, get_budget_caps(), get_sankey(), get_spending_history() (+12 more)

### Community 5 - "typing"
Cohesion: 0.13
Nodes (7): SavingsConfig, detect_fees(), detect_idle_cash(), detect_leakage(), detect_overspend(), Opportunity, format_inr()

### Community 6 - "Features Statement_upload Providers"
Cohesion: 0.04
Nodes (49): amount, build, _cancelPolling, category, CategoryTotal, categoryTotals, date, description (+41 more)

### Community 7 - "Api Routes Statements.py"
Cohesion: 0.06
Nodes (23): _build_result(), CategoryTotalOut, _create_job(), _fail_job(), get_cumulative_summary(), get_history(), _get_job(), get_result() (+15 more)

### Community 8 - "run_categorization.py"
Cohesion: 0.19
Nodes (8): _categorize(), ExpenseCategorizer, PayeeLLMCache, dry_run(), categorize_dataframe(), test_groq(), test_cache_fallback_to_text(), test_cache_hit_with_payee_id()

### Community 9 - "Parsing Layout_parser.py Page"
Cohesion: 0.08
Nodes (19): _classify_text_blocks(), _flush_paragraph(), _cluster_words_into_rows(), _compute_body_font_size(), _extract_images(), _extract_page_number(), _extract_text_spans(), HeadingBlock (+11 more)

### Community 10 - "test_chat_acceptance.py"
Cohesion: 0.12
Nodes (14): average_monthly_spending(), compare_months_spending(), get_top_category_transactions(), get_latest_data_month(), group_transactions_by_month(), _make_txn(), seeded_txns(), test_analyze_spending_pattern_in_june() (+6 more)

### Community 11 - "Macos Runner Ios"
Cohesion: 0.06
Nodes (16): Cocoa, desktop_drop, Flutter, flutter_secure_storage_darwin, FlutterMacOS, Foundation, AppDelegate, SceneDelegate (+8 more)

### Community 12 - "Features Risk_profile Models"
Cohesion: 0.05
Nodes (39): bindingConstraint, capacityCategory, capacityScore, computedAt, confidence, dataSource, debtBurden, debtRatio (+31 more)

### Community 13 - "Core Constants App_colors.dart"
Cohesion: 0.05
Nodes (38): accent, AppColors, background, backgroundDark, backgroundLight, border, borderDark, borderLight (+30 more)

### Community 14 - "month_detail_card.dart"
Cohesion: 0.05
Nodes (37): amount, _BucketEntry, build, _buildBucketRows, color, _formatMonthLabel, _friendlyBucketName, label (+29 more)

### Community 15 - ".categorize"
Cohesion: 0.06
Nodes (8): _build_messages(), RateLimiter, _validate_response(), create_mock_response(), create_raw_mock_response(), TestBuildMessages, TestGroqFallbackCategorize, TestValidateResponse

### Community 16 - "Test_layout_parser.py Table Document"
Cohesion: 0.08
Nodes (7): parse_document(), TestDocumentSummary, TestErrorHandling, TestImageClassification, TestMixedDocumentPDF, TestPageNumberExtraction, TestPureTablePDF

### Community 17 - "Features Risk_profile Screens"
Cohesion: 0.06
Nodes (36): _buildFramingHint, RiskProfile, ref, response, riskProfileProvider, submitAssessment, url, build (+28 more)

### Community 18 - "Features Risk_profile Screens"
Cohesion: 0.06
Nodes (37): riskQuestionnaireProvider, _ageController, _answers, build, _buildBottomBar, _buildCurrentStepContent, _buildDependentsDropdown, _buildEmploymentTypeDropdown (+29 more)

### Community 19 - "chat_tools.py"
Cohesion: 0.11
Nodes (21): assess_loan(), CapacityScenario, EvidenceOut, _extract_user_financials(), FramingOut, _get_affordable_scheme_result(), get_all_loan_schemes(), get_loan_capacity() (+13 more)

### Community 20 - "dashboard_screen.dart"
Cohesion: 0.08
Nodes (19): _buildContent, colorMap, context, data, paint, _SankeyChart, shouldRepaint, _buildAlertsFeed (+11 more)

### Community 21 - "Conftest.py Table Style"
Cohesion: 0.08
Nodes (16): amount_samples(), auth_headers(), client(), date_samples(), hdfc_expected_columns(), hdfc_table_rows(), icici_expected_columns(), icici_table_rows() (+8 more)

### Community 22 - "Features Risk_profile Models"
Cohesion: 0.06
Nodes (34): age, dependents, effectiveCategory, employmentType, employmentTypes, essentialExpenses, existingInvestments, fields (+26 more)

### Community 23 - "signup_screen.dart"
Cohesion: 0.07
Nodes (20): AppNavigationShell, build, _handleSignOut, navigationShell, _onGoBranch, authProvider, build, _submit (+12 more)

### Community 24 - "Test_spending_analyzer.py Months History"
Cohesion: 0.09
Nodes (3): _agg_entry(), TestComputeBaseline, TestGenerateSummaryPayload

### Community 25 - "monthly_report_screen.dart"
Cohesion: 0.11
Nodes (13): monthlyReportJobProvider, monthlyReportProvider, null, result, uploadState, build, _buildReport, _buildStatColumn (+5 more)

### Community 26 - "Test_risk_framing.py Framing Category"
Cohesion: 0.08
Nodes (4): get_loan_verdict_framing(), TestInsufficientDataFraming, TestLoanVerdictFramingAllCombinations, TestLoanVerdictFramingNoneFallback

### Community 27 - "Features Providers Loan_based_recommendation_agent"
Cohesion: 0.09
Nodes (20): authState, disclaimer, emi, fromJson, institution, interestRate, productName, reasonForRecommendation (+12 more)

### Community 28 - "Linux Runner My_application.cc"
Cohesion: 0.08
Nodes (14): fl_register_plugins(), main(), first_frame_cb(), my_application_activate(), my_application_class_init(), my_application_dispose(), my_application_init(), my_application_local_command_line() (+6 more)

### Community 29 - "aggregate_monthly"
Cohesion: 0.04
Nodes (13): detect_repeat_anomalies(), aggregate_monthly(), analyze_spending(), _classify_severity(), compute_baseline(), detect_overspending(), generate_summary_payload(), SpendingAnalyzerConfig (+5 more)

### Community 30 - "test_savings_recommender_regression.py"
Cohesion: 0.15
Nodes (4): _make_transfer(), _make_txn(), TestMayJulyIncomeStability, TestTransferLabelPreComputation

### Community 31 - "routes/dashboard.py"
Cohesion: 0.07
Nodes (54): get_dashboard_cashflow(), get_dashboard_summary(), _get_dashboard_summary(), AlertItem, AlertsFeedWidget, CashflowLink, CashflowNode, CategoryComparison (+46 more)

### Community 32 - "extract_slots"
Cohesion: 0.17
Nodes (4): classify_intent(), extract_slots(), TestClassifyIntent, TestExtractSlots

### Community 33 - "package:flutter/material.dart"
Cohesion: 0.06
Nodes (10): build, FinancialAdvisorApp, build, compact, PartialMonthBadge, main, authState, routerProvider (+2 more)

### Community 34 - "../../../core/constants/app_colors.dart"
Cohesion: 0.08
Nodes (22): createState, dispose, _emailController, _formKey, LoginScreen, _LoginScreenState, _obscurePassword, _passwordController (+14 more)

### Community 35 - "Features Loan_based_recommendation_agent Models"
Cohesion: 0.06
Nodes (28): annualInterestRate, CapacityScenario, disclaimer, disposableIncomeAfterLoan, emi, essentialExpense, evidence, EvidenceOut (+20 more)

### Community 36 - "_make_txn"
Cohesion: 0.13
Nodes (3): compute_monthly_summary(), TestDirectionAwareBuckets, _build_may_july_transactions()

### Community 37 - "detect_header"
Cohesion: 0.13
Nodes (4): detect_header(), TestColumnMappingHDFC, TestColumnMappingICICI, TestColumnMappingSBI

### Community 39 - "security.py"
Cohesion: 0.09
Nodes (9): InvalidTokenError, TokenExpiredError, create_access_token(), decode_access_token(), get_current_user(), _get_expire_minutes(), _get_secret(), test_login_success() (+1 more)

### Community 40 - "Pubspec.yaml Flutter Sdk"
Cohesion: 0.07
Nodes (29): dependencies, desktop_drop, dio, file_picker, fl_chart, flutter, flutter_riverpod, flutter_secure_storage (+21 more)

### Community 41 - "Features Advisor_chat Screens"
Cohesion: 0.08
Nodes (21): chatProvider, _anim, build, _buildAppBar, _buildBody, _buildPromptSuggestions, _buildScrollToBottomButton, _buildTypingIndicator (+13 more)

### Community 42 - "llm_fallback.py"
Cohesion: 0.14
Nodes (9): get_known_categories(), get_llm_fallback_provider(), GroqFallbackProvider, LLMFallbackProvider, LLMGatewayError, known_categories(), mock_env(), provider() (+1 more)

### Community 43 - "Response Chat_response_schema.py Chat"
Cohesion: 0.16
Nodes (12): build_clarification_response(), build_no_data_response(), ChatResponseStructure, get_minimal_safe_structure(), KeyFigure, validate_chat_response(), test_get_minimal_safe_structure(), test_validate_chat_response_defaults() (+4 more)

### Community 44 - "logging"
Cohesion: 0.20
Nodes (3): _normalize_header(), _score_header_row(), _join_text()

### Community 45 - "test_llm_gateway.py"
Cohesion: 0.11
Nodes (10): llm_health_status(), call_llm_with_fallback(), get_health_tracker(), _make_fake_response(), TestCooldownLogic, TestFallbackOn429, TestNearLimitSkipping, TestPrimarySuccess (+2 more)

### Community 46 - "widget_shell.dart"
Cohesion: 0.03
Nodes (64): action, BottomSheetPanel, build, child, subtitle, title, backgroundColor, build (+56 more)

### Community 48 - "resolve_unmatched_transactions"
Cohesion: 0.13
Nodes (7): build_pattern_summaries(), detect_recurring(), is_generic_transfer_code(), resolve_unmatched_transactions(), test_integration_categorization_pipeline(), test_is_generic_transfer_code(), test_resolve_unmatched_transactions()

### Community 49 - "Services Llm_gateway.py Test_llm_gateway.py"
Cohesion: 0.16
Nodes (3): _locked_health(), ModelHealthTracker, TestModelHealthTracker

### Community 50 - "_rows_to_markdown"
Cohesion: 0.15
Nodes (4): generate_rows(), _rows_to_csv(), _rows_to_markdown(), TestTableSerialization

### Community 51 - "List"
Cohesion: 0.06
Nodes (26): format, formatINR, formatINRCompact, formatter, availableMonths, build, _formatMonthDisplay, _generateRecentMonths (+18 more)

### Community 52 - "Features Advisor_chat Widgets"
Cohesion: 0.08
Nodes (23): build, _buildContextPill, _buildInputCapsule, _buildLeadingIcon, _buildSendButton, _buildTextField, _controller, createState (+15 more)

### Community 53 - "parse_rows"
Cohesion: 0.10
Nodes (6): _get_cell(), _is_skip_row(), parse_rows(), TestEndToEndParsing, TestMultiLineMerge, TestNonTransactionFiltering

### Community 55 - "build_payee_profile"
Cohesion: 0.19
Nodes (3): build_payee_profile(), _make_transactions(), TestBuildPayeeProfile

### Community 56 - "Test_spending_chat_integration.py Spending Response"
Cohesion: 0.17
Nodes (9): _make_text_response(), _make_tool_call_response(), _make_txn(), mock_chat_deps(), test_category_specific_query(), test_drilldown_triggers_category_transactions(), test_insufficient_history_acknowledged(), test_no_flags_positive_confirmation() (+1 more)

### Community 57 - "Windows Runner Utils.cpp"
Cohesion: 0.14
Nodes (4): wWinMain(), CreateAndAttachConsole(), GetCommandLineArguments(), Utf8FromUtf16()

### Community 58 - "dashboard_theme_tokens.dart"
Cohesion: 0.05
Nodes (36): accentYellow, background, bodyMedium, bodySmall, border, cardRadius, copyWith, dark (+28 more)

### Community 59 - "financial_summary_screen.dart"
Cohesion: 0.11
Nodes (15): completeMonthsProvider, financialSummaryProvider, monthlySummariesProvider, null, ref, uploadState, watch, badgeText (+7 more)

### Community 61 - "dashed_border_painter.dart"
Cohesion: 0.07
Nodes (21): borderRadius, build, child, color, DashedBorderContainer, _DashedBorderPainter, dashSpace, dashWidth (+13 more)

### Community 62 - "Test_chat_service.py Chat Response"
Cohesion: 0.20
Nodes (12): handle_chat_message(), test_context_injection(), test_direct_reply(), test_handle_chat_message_drops_hallucinated_figures(), test_loop_cap(), test_multi_turn_history_persistence(), test_rate_limit_error_handling(), test_routing_and_multiple_real_tools_share_one_history_read_per_turn() (+4 more)

### Community 63 - "Windows Runner Win32_window.cpp"
Cohesion: 0.14
Nodes (8): EnableNonClientDpiScaling, Scale(), Win32Window::Win32Window(), WindowClassRegistrar, class_registered_, WindowClassRegistrar::GetWindowClass(), instance_, WindowClassRegistrar::UnregisterWindowClass()

### Community 64 - "Profile Features Providers"
Cohesion: 0.11
Nodes (17): copyWith, createdAt, cumulativeMonthly, error, errorMessage, filename, fromJson, hasFetched (+9 more)

### Community 65 - "DateTime"
Cohesion: 0.10
Nodes (13): recompute_payee_profiles(), shared_transaction_read(), transaction_read_scope(), get_month_transactions(), anyio_backend(), test_cashflow_query_is_month_bounded_and_owner_scoped(), test_dashboard_cache_miss_and_hit_each_read_history_once(), test_dashboard_does_not_publish_snapshot_invalidated_during_load() (+5 more)

### Community 66 - "chat_bubble.dart"
Cohesion: 0.10
Nodes (17): actionLabel, body, build, _buildAssistantBubble, _buildAvatar, _buildFollowUpQuestions, _buildSystemBubble, _buildUserBubble (+9 more)

### Community 67 - "chat.py"
Cohesion: 0.10
Nodes (17): ChatMessageContext, ChatMessageItem, ChatMessageRequest, ChatMessageResponse, ConversationResponse, get_conversation_history(), post_chat_message(), append_messages() (+9 more)

### Community 68 - "Core Network Api_client.dart"
Cohesion: 0.11
Nodes (11): _AuthInterceptor, _dio, _extractDetail, instance, _LoggingInterceptor, _mapError, onError, onRequest (+3 more)

### Community 69 - "get_database"
Cohesion: 0.11
Nodes (21): get_database(), _cache_filter(), delete_user_budget_cap(), get_spending_analysis(), get_spending_analysis_history(), get_spending_analysis_revision(), get_user_budget_caps(), invalidate_spending_analysis() (+13 more)

### Community 70 - "test_scheme_affordability.py"
Cohesion: 0.17
Nodes (10): affordable_schemes(), get_loan_schemes_tool(), anyio_backend(), financials(), scheme(), test_api_catalog_and_direct_chat_tool_share_affordability_gate(), test_insufficient_history_and_catalog_missing_terms_do_not_recommend(), test_missing_rates_and_missing_inputs_are_not_invented() (+2 more)

### Community 71 - "UserOut"
Cohesion: 0.08
Nodes (14): financial_overview(), login(), LoginRequest, LoginResponse, register(), update_me(), UserUpdate, hash_password() (+6 more)

### Community 72 - "Income Income_detection.py Monthly"
Cohesion: 0.28
Nodes (8): build_monthly_report(), classify_income(), compute_monthly_income_expenditure(), detect_recurring_income_sources(), test_build_monthly_report(), test_classify_income(), test_compute_monthly_income_expenditure(), test_detect_recurring_income_sources()

### Community 73 - "json"
Cohesion: 0.52
Nodes (4): build_scheme_list_block(), _call_llm_synthesis(), SynthesisOutput, synthesize_loan_schemes()

### Community 74 - "drop_zone.dart"
Cohesion: 0.11
Nodes (12): createState, _DropTarget, DropZone, _DropZoneState, file, _formatSize, _isDragging, label (+4 more)

### Community 75 - "auth_provider.dart"
Cohesion: 0.13
Nodes (17): ApiClient, _apiClient, AuthAuthenticated, AuthAuthenticating, AuthError, AuthNotifier, AuthState, AuthUnauthenticated (+9 more)

### Community 76 - "Features Monthly_report Models"
Cohesion: 0.11
Nodes (18): avgAmount, confidence, dayOfMonthSpread, expenditureByCategory, fromJson, isPartialMonth, month, monthly (+10 more)

### Community 77 - "test_layout_parser.py"
Cohesion: 0.11
Nodes (6): image_test_pdf(), mixed_document_pdf(), page_number_pdf(), pure_table_pdf(), scanned_pdf(), tmp_dir()

### Community 78 - "asyncio"
Cohesion: 0.06
Nodes (10): mock_risk_explanation(), test_declared_liquidity_uses_statement_essentials_and_obligations(), test_investment_contributions_are_not_emergency_reserves(), test_recomputation_keeps_attitude_answers_and_reassessment_date(), TestAuthRequired, TestNewUserFlow, TestQuestionnaireEndpoint, TestUserWithFinancialHistory (+2 more)

### Community 79 - "chat_provider.dart"
Cohesion: 0.11
Nodes (17): activeRecommendationId, activeRecommendationTitle, _apiClient, _appendErrorMessage, ChatNotifier, ChatState, clearRecommendationContext, conversationId (+9 more)

### Community 80 - "dashboard_models.dart"
Cohesion: 0.02
Nodes (101): action, activeDebtCount, AlertItemData, alerts, AlertsFeedData, amount, avgAmount3m, basis (+93 more)

### Community 81 - "savings/config.py"
Cohesion: 0.12
Nodes (7): FeesConfig, IdleCashConfig, LeakageConfig, OverspendConfig, RankerConfig, RepeatAnomalyConfig, SubscriptionConfig

### Community 82 - "Windows Runner Flutter_window.h"
Cohesion: 0.12
Nodes (4): FlutterWindow, flutter_controller_, FlutterWindow::FlutterWindow(), project_

### Community 83 - "main.py"
Cohesion: 0.14
Nodes (5): setup_chat_indexes(), close_mongo_connection(), connect_to_mongo(), health_check(), lifespan()

### Community 84 - "test_financial_planning.py"
Cohesion: 0.17
Nodes (5): FinancialSummaryResponse, build_financial_summary(), _make_transfer_txn(), _make_txn(), TestBuildFinancialSummary

### Community 86 - "loans_screen.dart"
Cohesion: 0.13
Nodes (14): allSchemesProvider, build, _buildFilters, _buildLoansList, _buildSchemeCard, _buildSortControl, createState, _launchURL (+6 more)

### Community 87 - "risk_profile.py"
Cohesion: 0.14
Nodes (16): assess_risk_profile(), FactorBreakdownOut, FactorScoresOut, FinancialDeclarationIn, get_my_risk_profile(), get_questionnaire(), GoalIn, GoalOut (+8 more)

### Community 88 - "TestClassifyTransferPayees"
Cohesion: 0.12
Nodes (3): recompute_monthly_summaries(), classify_transfer_payees(), TestClassifyTransferPayees

### Community 89 - "reconcile"
Cohesion: 0.16
Nodes (3): ReconciliationWarning, reconcile(), TestReconciliation

### Community 90 - "parse_date"
Cohesion: 0.22
Nodes (3): parse_date(), _has_valid_date(), TestDateParsing

### Community 91 - "get_user_transactions"
Cohesion: 0.20
Nodes (11): analysis_and_transactions(), get_transactions_by_job_id(), get_user_transactions(), _load_user_transactions(), anyio_backend(), test_account_alias_and_narration_are_stored_as_literals(), test_direction_account_and_reference_survive_storage(), test_legacy_record_cannot_be_claimed_by_another_user() (+3 more)

### Community 92 - "Docker-compose.yml Ports Volumes"
Cohesion: 0.12
Nodes (15): build, depends_on, environment, ports, context, dockerfile, image, ports (+7 more)

### Community 93 - "TableBlock"
Cohesion: 0.21
Nodes (4): _merge_continuation_tables(), _replace_tables_with_merged(), TableBlock, TestMultiPageTableMerging

### Community 94 - "typing"
Cohesion: 0.15
Nodes (3): ExplainedSavingsResult, SavingsResult, Category

### Community 95 - "Test_statement_parser.py Amount Parser"
Cohesion: 0.21
Nodes (3): normalize_amount(), _has_valid_amount(), TestAmountNormalization

### Community 96 - "LLMGatewayError"
Cohesion: 0.22
Nodes (3): _make_rate_limit_error(), TestAllModelsFail, TestFallbackCap

### Community 98 - "get_fallback_chain"
Cohesion: 0.21
Nodes (3): get_fallback_chain(), get_model_spec(), TestModelFallbackConfig

### Community 99 - "Core Constants Api_endpoints.dart"
Cohesion: 0.12
Nodes (15): ApiEndpoints, baseUrl, chatConversation, chatMessages, dashboardCashflow, dashboardSummary, loanAssess, loanCapacity (+7 more)

### Community 100 - "Core Theme Category_colors.dart"
Cohesion: 0.13
Nodes (12): allBuckets, allCategories, allPriorities, _bucketPalette, CategoryColors, forBucket, forCategory, forPriority (+4 more)

### Community 101 - "os"
Cohesion: 0.10
Nodes (8): detect_transfer_type(), get_spend_type(), main(), debug_categorize(), run_backfill(), load_and_validate(), main(), print_summary()

### Community 102 - "chat_message.dart"
Cohesion: 0.15
Nodes (11): ChatMessage, content, followUpQuestions, fromJson, isAssistant, isSystem, isUser, role (+3 more)

### Community 103 - "build_pattern_summary_string"
Cohesion: 0.25
Nodes (4): build_pattern_summary_string(), _format_day_pattern(), PayeeProfile, TestBuildPatternSummaryString

### Community 106 - "test_spending_analysis_api.py"
Cohesion: 0.14
Nodes (3): _seed_transactions(), TestSpendingSummaryEndpoint, _txn()

### Community 107 - "test_statements_api.py"
Cohesion: 0.07
Nodes (21): _inject_processing_job(), mock_categorizer(), mock_llm_provider(), test_cumulative_summary_deduplicates_overlapping_uploads(), test_cumulative_summary_uses_all_history_and_only_current_user(), test_result_while_processing_returns_409(), test_upload_csv_result_has_correct_shape(), test_upload_invalid_extension_rejected() (+13 more)

### Community 108 - "Api Routes Transactions.py"
Cohesion: 0.23
Nodes (5): categorize_transaction(), CategorizeRequest, CategorizeResponse, CorrectionRequest, submit_correction()

### Community 110 - "dashboard_provider.dart"
Cohesion: 0.12
Nodes (16): DashboardCashflowData, DashboardSummaryData, SankeyData, dashboardCashflowProvider, dashboardMonthProvider, dashboardSummaryProvider, endpoint, fromJson (+8 more)

### Community 111 - "subscriptions.py"
Cohesion: 0.17
Nodes (7): _best_canonical_interval(), detect_subscriptions(), _find_overlapping_services(), _group_key(), _median_interval(), _normalize_to_monthly(), _parse_date()

### Community 112 - "llm_gateway.py"
Cohesion: 0.12
Nodes (6): _estimate_tokens(), _get_groq_client(), recover_failed_generation(), _trim_messages_for_context(), validate_models_on_startup(), TestTokenEstimation

### Community 113 - "loan_assessment_screen.dart"
Cohesion: 0.11
Nodes (19): loanAssessmentProvider, _amountController, build, _buildAssessmentResult, _buildEvidenceExpansion, _buildInfoCard, _buildInputForm, _buildInputIcon (+11 more)

### Community 114 - "risk_profiler.py"
Cohesion: 0.17
Nodes (6): emergency_fund_months(), _build_fallback_explanation(), generate_risk_explanation(), score_to_category(), test_emergency_coverage_requires_liquidity_and_valid_burn(), test_missing_both_scores_has_an_explicit_insufficient_data_explanation()

### Community 115 - "profile_screen_test.dart"
Cohesion: 0.15
Nodes (4): main, report, main, main

### Community 116 - "intent_router.py"
Cohesion: 0.10
Nodes (11): ExtractedSlots, format_month_label(), format_month_name(), generate_suggestion_chips(), get_available_months(), Intent, IntentResult, _prev_month() (+3 more)

### Community 117 - "Pattern Summary Test_llm_fallback.py"
Cohesion: 0.23
Nodes (3): build_temporal_pattern_block(), TestBuildTemporalPatternBlock, TestSummaryIntegration

### Community 119 - "Parser Table_extractor.py Tables"
Cohesion: 0.24
Nodes (4): extract_page_tables(), extract_tables_camelot(), extract_tables_pdfplumber(), _is_table_malformed()

### Community 120 - "get_current_risk_profile"
Cohesion: 0.24
Nodes (5): _extract_financial_inputs(), recompute_profile_from_statements(), _ensure_object_id(), get_current_risk_profile(), upsert_risk_profile()

### Community 121 - "app_theme.dart"
Cohesion: 0.25
Nodes (4): AppTheme, dark, light, _textTheme

### Community 123 - "test_chat_api.py"
Cohesion: 0.24
Nodes (5): auth_headers(), mock_current_user(), test_get_conversation_excludes_internal_roles(), test_get_conversation_not_found(), test_post_messages_structured_response()

### Community 124 - "test_risk_profiler.py"
Cohesion: 0.18
Nodes (4): normalize_legacy_profile_doc(), compute_goal_effective_category(), test_legacy_capacity_only_profiles_require_reassessment_and_zero_is_not_missing(), TestLegacyMigrationAndRiskContext

### Community 126 - "TestMaxSafeLoanAmount"
Cohesion: 0.14
Nodes (3): max_safe_loan_amount(), FOIR Loan Recommendation Subsystem, TestMaxSafeLoanAmount

### Community 128 - "test_loan_recommendation_api.py"
Cohesion: 0.05
Nodes (7): TestAuthRequired, TestInsufficientData, TestSchemesEndpoint, TestWithData, TestWithRiskProfile, user_with_data(), user_with_data_and_profile()

### Community 131 - "Web Manifest.json Color"
Cohesion: 0.18
Nodes (10): background_color, description, display, icons, name, orientation, prefer_related_applications, short_name (+2 more)

### Community 132 - "Windows Runner Win32_window.h"
Cohesion: 0.24
Nodes (4): Win32Window, child_content_, quit_on_close_, window_handle_

### Community 133 - "_extract_page_tables"
Cohesion: 0.28
Nodes (4): _extract_page_tables(), _extract_tables_camelot(), _extract_tables_pdfplumber(), _is_table_malformed()

### Community 135 - "processing_indicator.dart"
Cohesion: 0.23
Nodes (10): _SkeletonBox, _SkeletonBoxState, _TypingDot, _TypingDotState, ChatBubble, _ChatBubbleState, ChatInputBar, _ChatInputBarState (+2 more)

### Community 138 - "Deterministic Financial Logic Principle"
Cohesion: 0.40
Nodes (3): Three-Tier Expense Categorization, Conversational Tool-Calling Chatbot, Deterministic Loan Affordability System

### Community 142 - "storage/secure_storage.dart"
Cohesion: 0.17
Nodes (10): _conversationIdKey, deleteConversationId, deleteToken, getConversationId, getToken, saveConversationId, saveToken, SecureStorage (+2 more)

### Community 143 - "json"
Cohesion: 0.22
Nodes (3): main(), parse_val(), main()

### Community 144 - "ocr_handler.py"
Cohesion: 0.24
Nodes (3): _group_ocr_into_rows(), is_scanned_page(), ocr_page()

### Community 145 - "Core Network Api_exceptions.dart"
Cohesion: 0.31
Nodes (7): ApiException, message, NetworkException, RequestTimeoutException, ServerException, statusCode, toString

### Community 146 - "risk_questionnaire_test.dart"
Cohesion: 0.17
Nodes (7): RiskProfileNotifier, declaration, loadProfile, main, RecordingRiskProfile, submitAssessment, submitted

### Community 147 - "Features Statement_upload Providers"
Cohesion: 0.22
Nodes (8): Failure, FileSelected, Idle, Processing, StatementUploadNotifier, StatementUploadState, Success, Uploading

### Community 148 - "core.py"
Cohesion: 0.09
Nodes (8): get_fallback_table_settings(), get_table_settings(), main(), parse_statement(), StatementParser, decrypt_pdf(), DecryptionError, ExtractionError

### Community 149 - "test_async_execution.py"
Cohesion: 0.24
Nodes (7): anyio_backend(), assert_responsive(), slow(), test_chat_llm_does_not_block_event_loop(), test_risk_narration_does_not_block_event_loop(), test_scheme_narration_does_not_block_event_loop(), mock_chat_deps()

### Community 150 - "build_risk_profile"
Cohesion: 0.21
Nodes (5): blend_risk_scores(), build_risk_profile(), test_build_profile_uses_real_attitude_answers_and_keeps_zero_score(), TestBuildRiskProfilePure, TestRiskBlendingAndMismatch

### Community 152 - "test_llm_gateway.py"
Cohesion: 0.10
Nodes (9): reset_client(), _make_api_status_error(), _make_internal_server_error(), _make_tool_validation_error(), mock_groq_client(), _reset_health_tracker(), TestFallbackOn413, TestFallbackOnServerError (+1 more)

### Community 155 - "Analysis_options.yaml Analysis Options"
Cohesion: 0.33
Nodes (5): analyzer, exclude, include, linter, rules

### Community 160 - "score_risk_tolerance"
Cohesion: 0.20
Nodes (4): _normalize_tolerance_score(), RiskToleranceValidationError, score_risk_tolerance(), TestRiskToleranceScoring

### Community 162 - "Mongo Collection Schema.md"
Cohesion: 0.40
Nodes (4): Monthly Summaries Mongo Collection, Statements Mongo Collection, Transactions Mongo Collection, Users Mongo Collection

### Community 164 - "test_risk_framing.py"
Cohesion: 0.10
Nodes (4): get_surplus_allocation_framing(), RiskContext, TestFramingTableCompleteness, TestSurplusAllocationFraming

### Community 165 - "Point"
Cohesion: 0.50
Nodes (3): Point, x, y

### Community 243 - "compute_risk_capacity"
Cohesion: 0.16
Nodes (5): compute_risk_capacity(), _normalize_factor_direct(), _normalize_factor_inverse(), TestNormalizersAndBoundaries, TestRiskCapacityScoring

### Community 245 - "currency_formatter.dart"
Cohesion: 0.20
Nodes (8): CurrencyFormatter, formatCompact, formatPaise, formatRupees, formatSigned, formatSignedPaise, _inrFormatDecimals, _inrFormatNoDecimals

### Community 247 - "Map"
Cohesion: 0.25
Nodes (5): build, _buildDetailRow, _launchUrl, LoanSchemeCard, scheme

### Community 251 - "Size"
Cohesion: 0.50
Nodes (3): Size, height, width

## Knowledge Gaps
- **866 isolated node(s):** `allBuckets`, `allCategories`, `allPriorities`, `_bucketPalette`, `CategoryColors` (+861 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2048 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **118 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `compute_monthly_summary()` connect `_make_txn` to `DateTime`, `compute_monthly_summary`, `TestRealDataRegression`, `test_financial_planning.py`, `bucket_for_transaction`, `TestClassifyTransferPayees`, `test_savings_recommender_regression.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `UserOut` (e.g. with `financial_overview()` and `LoginResponse`) actually correct?**
  _`UserOut` has 8 INFERRED edges - model-reasoned connections that need verification._
- **What connects `allBuckets`, `allCategories`, `allPriorities` to the rest of the system?**
  _866 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Test_rules.py Matches Merchant` be split into smaller, more focused modules?**
  _Cohesion score 0.05555555555555555 - nodes in this community are weakly interconnected._
- **Why does `call_llm_with_fallback()` connect `test_llm_gateway.py` to `LLMGatewayError`, `get_fallback_chain`, `chat.py`, `json`, `llm_fallback.py`, `.categorize`, `llm_gateway.py`, `risk_profiler.py`, `test_llm_gateway.py`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Should `Test_chat_tools.py Get Month` be split into smaller, more focused modules?**
  _Cohesion score 0.04972677595628415 - nodes in this community are weakly interconnected._
- **Why does `parse_document()` connect `Test_layout_parser.py Table Document` to `Parsing Layout_parser.py Pages`, `os`, `Parsing Layout_parser.py Page`, `test_statements_api.py`, `test_layout_parser.py`, `core.py`, `TableBlock`, `TestScannedPDF`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._