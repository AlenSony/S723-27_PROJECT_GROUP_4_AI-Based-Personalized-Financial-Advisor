# Graph Report - financial-advisor  (2026-11-18)

## Corpus Check
- 313 files · ~167,482 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 62 file(s) not represented in the graph (top: (none) 10, .xcconfig 8, .xml 7)

## Summary
- 4114 nodes · 7585 edges · 259 communities (139 shown, 120 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 160 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `bcb8007d`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Test_rules.py Matches Merchant
- Test_chat_tools.py Get Month
- pytest
- StatelessWidget
- Api Routes Analytics.py
- typing
- Features Statement_upload Providers
- statements.py
- run_categorization.py
- Parsing Layout_parser.py Page
- extract_slots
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
- app_router.dart
- Test_spending_analyzer.py Months History
- TestDetectOverspending
- Test_risk_framing.py Framing Category
- loan_recommendation_provider.dart
- Linux Runner My_application.cc
- aggregate_monthly
- test_savings_recommender_regression.py
- routes/dashboard.py
- profile_screen.dart
- package:flutter_test/flutter_test.dart
- ../../../core/constants/app_colors.dart
- Features Loan_based_recommendation_agent Models
- _make_txn
- detect_header
- compute_monthly_summary
- security.py
- Pubspec.yaml Flutter Sdk
- Features Advisor_chat Screens
- test_llm_fallback.py
- auth.py
- logging
- call_llm_with_fallback
- metric_card.dart
- Test_loan_affordability.py Foir Caution
- resolve_unmatched_transactions
- Services Llm_gateway.py Test_llm_gateway.py
- _rows_to_markdown
- ../../../core/constants/app_colors.dart
- Features Advisor_chat Widgets
- parse_rows
- bucket_for_transaction
- build_payee_profile
- Test_spending_chat_integration.py Spending Response
- Windows Runner Utils.cpp
- dashboard_theme_tokens.dart
- financial_summary_provider.dart
- compute_emi
- dashed_border_painter.dart
- Test_chat_service.py Chat Response
- Windows Runner Win32_window.cpp
- Profile Features Providers
- DateTime
- chat_bubble.dart
- chat_service.py
- Core Network Api_client.dart
- get_database
- test_scheme_affordability.py
- widget_shell.dart
- Income Income_detection.py Monthly
- risk_profile_repository.py
- test_llm_gateway.py
- auth_provider.dart
- Features Monthly_report Models
- test_layout_parser.py
- asyncio
- chat_provider.dart
- dashboard_models.dart
- _validate_response
- Windows Runner Flutter_window.h
- main.py
- loans_screen.dart
- extract_payee_id
- chat_response_schema.py
- risk_profile.py
- TestClassifyTransferPayees
- reconcile
- parse_date
- get_user_transactions
- Docker-compose.yml Ports Volumes
- TableBlock
- test_risk_framing.py
- Test_statement_parser.py Amount Parser
- TableBlock
- Parsing Layout_parser.py Pages
- package:flutter_riverpod/flutter_riverpod.dart
- Core Constants Api_endpoints.dart
- Core Theme Category_colors.dart
- os
- build_pattern_summary_string
- score_risk_tolerance
- processing_indicator.dart
- frontend
- test_spending_analysis_api.py
- test_statements_api.py
- llm_gateway.py
- LaunchImage.imageset/README.md
- dashboard_provider.dart
- _build_messages
- llm_gateway.py
- loan_assessment_screen.dart
- compute_risk_capacity
- detect_subscriptions
- _make_rate_limit_error
- match_deterministic_pattern
- detect_bank
- Parser Table_extractor.py Tables
- month_picker_chip.dart
- enrichment.py
- Test_layout_parser.py Cells Empty
- test_dashboard_api.py
- pandas
- parser/exceptions.py
- TestMaxSafeLoanAmount
- Test_statement_parser.py Amount Indicator
- test_loan_recommendation_api.py
- build_temporal_pattern_block
- _trim_messages_for_context
- Web Manifest.json Color
- Windows Runner Win32_window.h
- _extract_page_tables
- transaction_review_screen.dart
- resolve_month_name
- json
- chat.py
- Windows Runner Win32_window.h
- _headers_match
- TestRealDataRegression
- storage/secure_storage.dart
- TestCallSiteIntegration
- ocr_handler.py
- Core Network Api_exceptions.dart
- .test_primary_400_tool_validation_secondary_succeeds
- test_statements_auth.py
- State
- test_async_execution.py
- financial_summary_screen.dart
- TestMayJulyRecurringObligationRegression
- TestMayJulySavingsRateRegression
- profile_screen_test.dart
- monthly_summaries_repository.py
- Analysis_options.yaml Analysis Options
- PyObjectId
- unittest_mock
- TestScannedPDF
- RiskContext
- StatementUploadState
- Mongo Collection Schema.md
- app_theme.dart
- app_navigation_shell.dart
- Point
- _detect_table_header_row
- Mainactivity Android Kotlin
- Risk Agent Agents
- Parser Parser.c Statement
- Financial Planning Bucket
- Chat Conversations Mongo
- User Payee Profiles
- User Risk Profiles
- ColumnMap
- test_risk_profiler.py
- TestLoanMathRegression
- Deterministic Financial Logic Principle
- test_payee_temporal_profile.py
- windows/flutter/generated_plugin_registrant.cc
- _inject_processing_job
- mock_categorizer
- mock_categorizer
- BuildContext
- DashboardThemeTokens
- _parse_date
- DashboardCashflowData

## God Nodes (most connected - your core abstractions)
1. `get_database()` - 54 edges
2. `UserOut` - 49 edges
3. `detect_header()` - 45 edges
4. `parse_document()` - 40 edges
5. `get_user_transactions()` - 40 edges
6. `handle_chat_message()` - 36 edges
7. `extract_slots()` - 35 edges
8. `aggregate_monthly()` - 35 edges
9. `normalize_merchant()` - 34 edges
10. `call_llm_with_fallback()` - 34 edges

## Surprising Connections (you probably didn't know these)
- `_ocr_page()` --references--> `image`  [EXTRACTED]
  backend/app/parsing/layout_parser.py → docker-compose.yml
- `get_loan_schemes()` --indirect_call--> `synthesize_loan_schemes()`  [INFERRED]
  backend/app/agents/loan_based_recommendation_agent/loan_recommendation.py → backend/app/agents/loan_based_recommendation_agent/scheme_synthesis.py
- `recompute_profile_from_statements()` --indirect_call--> `generate_risk_explanation()`  [INFERRED]
  backend/app/api/routes/risk_profile.py → backend/app/ml/risk_profiler.py
- `recompute_profile_from_statements()` --uses--> `RiskToleranceValidationError`  [INFERRED]
  backend/app/api/routes/risk_profile.py → backend/app/ml/risk_profiler.py
- `test_recomputation_keeps_attitude_answers_and_reassessment_date()` --calls--> `recompute_profile_from_statements()`  [EXTRACTED]
  backend/tests/test_risk_profile_api.py → backend/app/api/routes/risk_profile.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Financial Intelligence Processing Pipeline** — readme_statement_parsing_pipeline, readme_expense_categorization_pipeline, readme_financial_planning_engine, readme_loan_affordability_system, readme_risk_assessment_system [EXTRACTED 1.00]

## Communities (259 total, 120 thin omitted)

### Community 0 - "Test_rules.py Matches Merchant"
Cohesion: 0.05
Nodes (21): normalize_merchant(), build_pattern_summaries(), match_rule(), test_existing_rules_regression(), test_new_merchant_keywords(), test_p2a_overrides_nothing_if_no_merchant(), test_regression_wdl_tfr_does_not_swallow_merchant(), test_wdl_tfr_rule() (+13 more)

### Community 1 - "Test_chat_tools.py Get Month"
Cohesion: 0.05
Nodes (32): get_category_transactions(), get_category_trend(), get_monthly_summary(), get_risk_profile(), get_spending_analysis(), _resolve_month(), strip_user_id_from_schema(), group_transactions_by_month() (+24 more)

### Community 2 - "pytest"
Cohesion: 0.11
Nodes (19): migrate_transaction_ids(), assign_transaction_ids(), compute_transaction_id(), compute_transaction_id(), test_compute_transaction_id_amount_formatting(), test_compute_transaction_id_collision(), test_compute_transaction_id_determinism(), test_compute_transaction_id_fallback_to_normalized_text() (+11 more)

### Community 3 - "StatelessWidget"
Cohesion: 0.04
Nodes (36): WidgetShell, _FinancialInsightCard, _RichAssistantText, StatementResult, StatementTransaction, _FailureBody, _IdleBody, message (+28 more)

### Community 4 - "Api Routes Analytics.py"
Cohesion: 0.13
Nodes (18): BudgetCapDeleteRequest, BudgetCapOut, BudgetCapRequest, BudgetCapsResponse, CategoryAnalysis, get_budget_caps(), get_sankey(), get_spending_history() (+10 more)

### Community 5 - "typing"
Cohesion: 0.05
Nodes (20): FeesConfig, IdleCashConfig, LeakageConfig, OverspendConfig, RankerConfig, RepeatAnomalyConfig, SavingsConfig, SubscriptionConfig (+12 more)

### Community 6 - "Features Statement_upload Providers"
Cohesion: 0.04
Nodes (50): accountLabel, amount, build, _cancelPolling, category, CategoryTotal, categoryTotals, date (+42 more)

### Community 7 - "statements.py"
Cohesion: 0.07
Nodes (23): _build_result(), CategoryTotalOut, _create_job(), _fail_job(), get_cumulative_summary(), get_history(), _get_job(), get_result() (+15 more)

### Community 8 - "run_categorization.py"
Cohesion: 0.19
Nodes (8): _categorize(), ExpenseCategorizer, PayeeLLMCache, dry_run(), categorize_dataframe(), test_groq(), test_cache_fallback_to_text(), test_cache_hit_with_payee_id()

### Community 9 - "Parsing Layout_parser.py Page"
Cohesion: 0.08
Nodes (19): _classify_text_blocks(), _flush_paragraph(), _cluster_words_into_rows(), _compute_body_font_size(), _extract_images(), _extract_page_number(), _extract_text_spans(), HeadingBlock (+11 more)

### Community 10 - "extract_slots"
Cohesion: 0.06
Nodes (29): build_no_data_response(), average_monthly_spending(), compare_months_spending(), get_top_category_transactions(), classify_intent(), extract_slots(), ExtractedSlots, format_month_label() (+21 more)

### Community 11 - "Macos Runner Ios"
Cohesion: 0.06
Nodes (16): Cocoa, desktop_drop, Flutter, flutter_secure_storage_darwin, FlutterMacOS, Foundation, AppDelegate, SceneDelegate (+8 more)

### Community 12 - "Features Risk_profile Models"
Cohesion: 0.05
Nodes (40): bindingConstraint, capacityCategory, capacityScore, computedAt, confidence, dataSource, debtBurden, debtRatio (+32 more)

### Community 13 - "Core Constants App_colors.dart"
Cohesion: 0.05
Nodes (38): accent, AppColors, background, backgroundDark, backgroundLight, border, borderDark, borderLight (+30 more)

### Community 14 - "month_detail_card.dart"
Cohesion: 0.12
Nodes (15): amount, _BucketEntry, build, _buildBucketRows, color, _formatMonthLabel, _friendlyBucketName, label (+7 more)

### Community 15 - ".categorize"
Cohesion: 0.15
Nodes (3): create_mock_response(), create_raw_mock_response(), TestGroqFallbackCategorize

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
Cohesion: 0.13
Nodes (24): max_safe_loan_amount(), assess_loan(), CapacityScenario, CatalogueScheme, EvidenceOut, _extract_user_financials(), FramingOut, _get_affordable_scheme_result() (+16 more)

### Community 20 - "dashboard_screen.dart"
Cohesion: 0.08
Nodes (19): _buildContent, colorMap, context, data, paint, _SankeyChart, shouldRepaint, _buildAlertsFeed (+11 more)

### Community 21 - "Conftest.py Table Style"
Cohesion: 0.08
Nodes (17): amount_samples(), auth_headers(), client(), date_samples(), hdfc_expected_columns(), hdfc_table_rows(), icici_expected_columns(), icici_table_rows() (+9 more)

### Community 22 - "Features Risk_profile Models"
Cohesion: 0.06
Nodes (34): age, dependents, effectiveCategory, employmentType, employmentTypes, essentialExpenses, existingInvestments, fields (+26 more)

### Community 23 - "app_router.dart"
Cohesion: 0.09
Nodes (4): build, FinancialAdvisorApp, authState, routerProvider

### Community 26 - "Test_risk_framing.py Framing Category"
Cohesion: 0.08
Nodes (4): get_loan_verdict_framing(), TestInsufficientDataFraming, TestLoanVerdictFramingAllCombinations, TestLoanVerdictFramingNoneFallback

### Community 27 - "loan_recommendation_provider.dart"
Cohesion: 0.09
Nodes (20): authState, disclaimer, emi, fromJson, institution, interestRate, productName, reasonForRecommendation (+12 more)

### Community 28 - "Linux Runner My_application.cc"
Cohesion: 0.08
Nodes (14): fl_register_plugins(), main(), first_frame_cb(), my_application_activate(), my_application_class_init(), my_application_dispose(), my_application_init(), my_application_local_command_line() (+6 more)

### Community 29 - "aggregate_monthly"
Cohesion: 0.06
Nodes (9): aggregate_monthly(), analyze_spending(), generate_summary_payload(), SpendingAnalyzerConfig, _build_history(), TestAggregateMonthly, TestAnalyzeSpending, TestGenerateSummaryPayload (+1 more)

### Community 30 - "test_savings_recommender_regression.py"
Cohesion: 0.18
Nodes (4): _make_transfer(), _make_txn(), TestMayJulyIncomeStability, TestTransferLabelPreComputation

### Community 31 - "routes/dashboard.py"
Cohesion: 0.06
Nodes (56): get_dashboard_cashflow(), get_dashboard_summary(), _get_dashboard_summary(), emergency_fund_months(), AlertItem, AlertsFeedWidget, CashflowLink, CashflowNode (+48 more)

### Community 32 - "profile_screen.dart"
Cohesion: 0.11
Nodes (8): profileProvider, build, _buildFailureBody, _buildIdleUpload, ProfileScreen, statementUploadProvider, build, build

### Community 33 - "package:flutter_test/flutter_test.dart"
Cohesion: 0.07
Nodes (8): main, main, wrapWithTheme, main, main, main, main, main

### Community 34 - "../../../core/constants/app_colors.dart"
Cohesion: 0.05
Nodes (38): authProvider, build, createState, dispose, _emailController, _formKey, LoginScreen, _LoginScreenState (+30 more)

### Community 35 - "Features Loan_based_recommendation_agent Models"
Cohesion: 0.06
Nodes (28): annualInterestRate, CapacityScenario, disclaimer, disposableIncomeAfterLoan, emi, essentialExpense, evidence, EvidenceOut (+20 more)

### Community 36 - "_make_txn"
Cohesion: 0.09
Nodes (6): FinancialSummaryResponse, build_financial_summary(), _make_transfer_txn(), _make_txn(), TestBuildFinancialSummary, TestDirectionAwareBuckets

### Community 37 - "detect_header"
Cohesion: 0.10
Nodes (5): detect_header(), TestColumnMappingHDFC, TestColumnMappingICICI, TestColumnMappingSBI, TestContentShapeFallback

### Community 38 - "compute_monthly_summary"
Cohesion: 0.14
Nodes (3): compute_monthly_summary(), TestComputeMonthlySummary, _build_may_july_transactions()

### Community 39 - "security.py"
Cohesion: 0.07
Nodes (13): InvalidTokenError, TokenExpiredError, create_access_token(), decode_access_token(), _get_expire_minutes(), _get_secret(), test_login_success(), test_me_expired_token() (+5 more)

### Community 40 - "Pubspec.yaml Flutter Sdk"
Cohesion: 0.07
Nodes (29): dependencies, desktop_drop, dio, file_picker, fl_chart, flutter, flutter_riverpod, flutter_secure_storage (+21 more)

### Community 41 - "Features Advisor_chat Screens"
Cohesion: 0.08
Nodes (21): chatProvider, _anim, build, _buildAppBar, _buildBody, _buildPromptSuggestions, _buildScrollToBottomButton, _buildTypingIndicator (+13 more)

### Community 42 - "test_llm_fallback.py"
Cohesion: 0.14
Nodes (9): get_known_categories(), get_llm_fallback_provider(), GroqFallbackProvider, LLMFallbackProvider, RateLimiter, known_categories(), mock_env(), provider() (+1 more)

### Community 43 - "auth.py"
Cohesion: 0.07
Nodes (17): financial_overview(), login(), LoginRequest, LoginResponse, me(), register(), update_me(), UserUpdate (+9 more)

### Community 44 - "logging"
Cohesion: 0.13
Nodes (5): get_fallback_table_settings(), get_table_settings(), _normalize_header(), _score_header_row(), _join_text()

### Community 45 - "call_llm_with_fallback"
Cohesion: 0.12
Nodes (9): call_llm_with_fallback(), get_health_tracker(), _make_fake_response(), TestCooldownLogic, TestFallbackOn429, TestNearLimitSkipping, TestPrimarySuccess, TestSuccessResetsState (+1 more)

### Community 46 - "metric_card.dart"
Cohesion: 0.05
Nodes (33): action, BottomSheetPanel, build, child, subtitle, title, backgroundColor, build (+25 more)

### Community 48 - "resolve_unmatched_transactions"
Cohesion: 0.17
Nodes (6): detect_recurring(), is_generic_transfer_code(), resolve_unmatched_transactions(), test_integration_categorization_pipeline(), test_is_generic_transfer_code(), test_resolve_unmatched_transactions()

### Community 49 - "Services Llm_gateway.py Test_llm_gateway.py"
Cohesion: 0.18
Nodes (3): _locked_health(), ModelHealthTracker, TestModelHealthTracker

### Community 50 - "_rows_to_markdown"
Cohesion: 0.15
Nodes (4): generate_rows(), _rows_to_csv(), _rows_to_markdown(), TestTableSerialization

### Community 51 - "../../../core/constants/app_colors.dart"
Cohesion: 0.05
Nodes (36): build, _buildBarGroups, color, _formatCompact, label, _LegendDot, MonthlyBarChart, months (+28 more)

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
Cohesion: 0.13
Nodes (4): wWinMain(), CreateAndAttachConsole(), GetCommandLineArguments(), Utf8FromUtf16()

### Community 58 - "dashboard_theme_tokens.dart"
Cohesion: 0.05
Nodes (34): accentYellow, background, bodyMedium, bodySmall, border, cardRadius, copyWith, dark (+26 more)

### Community 59 - "financial_summary_provider.dart"
Cohesion: 0.15
Nodes (12): completeMonthsProvider, financialSummaryProvider, monthlySummariesProvider, null, ref, uploadState, watch, build (+4 more)

### Community 60 - "compute_emi"
Cohesion: 0.13
Nodes (3): compute_emi(), FOIR Loan Recommendation Subsystem, TestComputeEmi

### Community 61 - "dashed_border_painter.dart"
Cohesion: 0.10
Nodes (18): action, build, padding, SectionHeader, subtitle, title, borderRadius, build (+10 more)

### Community 62 - "Test_chat_service.py Chat Response"
Cohesion: 0.20
Nodes (12): handle_chat_message(), test_context_injection(), test_direct_reply(), test_handle_chat_message_drops_hallucinated_figures(), test_loop_cap(), test_multi_turn_history_persistence(), test_rate_limit_error_handling(), test_routing_and_multiple_real_tools_share_one_history_read_per_turn() (+4 more)

### Community 63 - "Windows Runner Win32_window.cpp"
Cohesion: 0.15
Nodes (8): EnableNonClientDpiScaling, Scale(), Win32Window::Win32Window(), WindowClassRegistrar, class_registered_, WindowClassRegistrar::GetWindowClass(), instance_, WindowClassRegistrar::UnregisterWindowClass()

### Community 64 - "Profile Features Providers"
Cohesion: 0.12
Nodes (17): copyWith, createdAt, cumulativeMonthly, error, errorMessage, filename, fromJson, hasFetched (+9 more)

### Community 65 - "DateTime"
Cohesion: 0.16
Nodes (10): transaction_read_scope(), anyio_backend(), test_cashflow_query_is_month_bounded_and_owner_scoped(), test_dashboard_cache_miss_and_hit_each_read_history_once(), test_dashboard_does_not_publish_snapshot_invalidated_during_load(), racing_load(), test_failed_read_can_retry_and_scope_is_reset_on_exception(), test_scoped_reads_share_inflight_query_and_keep_results_independent() (+2 more)

### Community 66 - "chat_bubble.dart"
Cohesion: 0.06
Nodes (28): ChatMessage, content, followUpQuestions, fromJson, isAssistant, isSystem, isUser, role (+20 more)

### Community 67 - "chat_service.py"
Cohesion: 0.17
Nodes (8): append_messages(), create_conversation(), get_conversation(), _estimate_tokens(), _fallback_reply(), get_chat_rate_limiter(), _get_recommendation_evidence(), _handle_chat_message()

### Community 68 - "Core Network Api_client.dart"
Cohesion: 0.11
Nodes (12): ApiClient, _AuthInterceptor, _dio, _extractDetail, instance, _LoggingInterceptor, _mapError, onError (+4 more)

### Community 69 - "get_database"
Cohesion: 0.11
Nodes (20): get_database(), _cache_filter(), delete_user_budget_cap(), get_spending_analysis(), get_spending_analysis_history(), get_spending_analysis_revision(), get_user_budget_caps(), invalidate_spending_analysis() (+12 more)

### Community 70 - "test_scheme_affordability.py"
Cohesion: 0.14
Nodes (11): affordable_schemes(), scheme_disclaimer(), get_loan_schemes_tool(), anyio_backend(), financials(), scheme(), test_api_catalog_and_direct_chat_tool_share_affordability_gate(), test_insufficient_history_and_catalog_missing_terms_do_not_recommend() (+3 more)

### Community 71 - "widget_shell.dart"
Cohesion: 0.08
Nodes (25): backgroundColor, build, _buildBody, _buildError, _buildInsufficientData, _buildSkeleton, child, color (+17 more)

### Community 72 - "Income Income_detection.py Monthly"
Cohesion: 0.28
Nodes (8): build_monthly_report(), classify_income(), compute_monthly_income_expenditure(), detect_recurring_income_sources(), test_build_monthly_report(), test_classify_income(), test_compute_monthly_income_expenditure(), test_detect_recurring_income_sources()

### Community 73 - "risk_profile_repository.py"
Cohesion: 0.11
Nodes (16): _extract_financial_inputs(), recompute_profile_from_statements(), _ensure_object_id(), get_current_risk_profile(), normalize_legacy_profile_doc(), upsert_risk_profile(), month_index(), planning_guidance() (+8 more)

### Community 74 - "test_llm_gateway.py"
Cohesion: 0.14
Nodes (7): reset_client(), _make_api_status_error(), _make_internal_server_error(), mock_groq_client(), _reset_health_tracker(), TestFallbackOn413, TestFallbackOnServerError

### Community 75 - "auth_provider.dart"
Cohesion: 0.13
Nodes (16): _apiClient, AuthAuthenticated, AuthAuthenticating, AuthError, AuthNotifier, AuthState, AuthUnauthenticated, _initialize (+8 more)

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
Cohesion: 0.09
Nodes (19): activeRecommendationId, activeRecommendationTitle, _apiClient, _appendErrorMessage, ChatNotifier, ChatState, clearRecommendationContext, conversationId (+11 more)

### Community 80 - "dashboard_models.dart"
Cohesion: 0.02
Nodes (101): action, activeDebtCount, AlertItemData, alerts, AlertsFeedData, amount, avgAmount3m, basis (+93 more)

### Community 82 - "Windows Runner Flutter_window.h"
Cohesion: 0.12
Nodes (4): FlutterWindow, flutter_controller_, FlutterWindow::FlutterWindow(), project_

### Community 83 - "main.py"
Cohesion: 0.08
Nodes (14): categorize_transaction(), CategorizeRequest, CategorizeResponse, CorrectionRequest, review_transactions(), submit_correction(), setup_chat_indexes(), close_mongo_connection() (+6 more)

### Community 84 - "loans_screen.dart"
Cohesion: 0.12
Nodes (16): allSchemesProvider, schemeCatalogueProvider, build, _buildFilters, _buildLoansList, _buildSchemeCard, _buildSortControl, createState (+8 more)

### Community 86 - "chat_response_schema.py"
Cohesion: 0.20
Nodes (10): build_clarification_response(), ChatResponseStructure, get_minimal_safe_structure(), KeyFigure, validate_chat_response(), test_get_minimal_safe_structure(), test_validate_chat_response_defaults(), test_validate_chat_response_drops_hallucinated_figures() (+2 more)

### Community 87 - "risk_profile.py"
Cohesion: 0.16
Nodes (15): FactorBreakdownOut, FactorScoresOut, FinancialDeclarationIn, get_my_risk_profile(), get_questionnaire(), GoalIn, GoalOut, QuestionnaireResponse (+7 more)

### Community 89 - "reconcile"
Cohesion: 0.16
Nodes (3): ReconciliationWarning, reconcile(), TestReconciliation

### Community 90 - "parse_date"
Cohesion: 0.22
Nodes (3): parse_date(), _has_valid_date(), TestDateParsing

### Community 91 - "get_user_transactions"
Cohesion: 0.11
Nodes (24): analysis_and_transactions(), shared_transaction_read(), get_month_transactions(), get_transactions_by_job_id(), get_user_transactions(), _load_user_transactions(), upsert_transactions(), apply_review_fields() (+16 more)

### Community 92 - "Docker-compose.yml Ports Volumes"
Cohesion: 0.12
Nodes (15): build, depends_on, environment, ports, context, dockerfile, image, ports (+7 more)

### Community 94 - "test_risk_framing.py"
Cohesion: 0.15
Nodes (3): get_surplus_allocation_framing(), TestFramingTableCompleteness, TestSurplusAllocationFraming

### Community 95 - "Test_statement_parser.py Amount Parser"
Cohesion: 0.21
Nodes (3): normalize_amount(), _has_valid_amount(), TestAmountNormalization

### Community 96 - "TableBlock"
Cohesion: 0.17
Nodes (3): parse_statement(), StatementParser, TableBlock

### Community 98 - "package:flutter_riverpod/flutter_riverpod.dart"
Cohesion: 0.12
Nodes (8): main, declaration, loadProfile, main, submitAssessment, submitted, baseProfile, main

### Community 99 - "Core Constants Api_endpoints.dart"
Cohesion: 0.12
Nodes (15): ApiEndpoints, baseUrl, chatConversation, chatMessages, dashboardCashflow, dashboardSummary, loanAssess, loanCapacity (+7 more)

### Community 100 - "Core Theme Category_colors.dart"
Cohesion: 0.13
Nodes (12): allBuckets, allCategories, allPriorities, _bucketPalette, CategoryColors, forBucket, forCategory, forPriority (+4 more)

### Community 101 - "os"
Cohesion: 0.13
Nodes (8): main(), detect_transfer_type(), get_spend_type(), run_backfill(), main(), load_and_validate(), main(), print_summary()

### Community 102 - "build_pattern_summary_string"
Cohesion: 0.25
Nodes (4): build_pattern_summary_string(), _format_day_pattern(), PayeeProfile, TestBuildPatternSummaryString

### Community 103 - "score_risk_tolerance"
Cohesion: 0.19
Nodes (4): assess_risk_profile(), RiskToleranceValidationError, score_risk_tolerance(), TestRiskToleranceScoring

### Community 104 - "processing_indicator.dart"
Cohesion: 0.18
Nodes (9): build, createState, dispose, initState, ProcessingIndicator, _ProcessingIndicatorState, _stageIndex, _stages (+1 more)

### Community 106 - "test_spending_analysis_api.py"
Cohesion: 0.06
Nodes (5): _seed_transactions(), TestBudgetCapEndpoints, TestSpendingHistoryEndpoint, TestSpendingSummaryEndpoint, _txn()

### Community 107 - "test_statements_api.py"
Cohesion: 0.18
Nodes (8): test_cumulative_summary_deduplicates_overlapping_uploads(), test_upload_csv_result_has_correct_shape(), test_upload_invalid_extension_rejected(), test_upload_missing_columns_csv_sets_failed_status(), test_upload_too_large_rejected(), test_upload_valid_csv_returns_202_and_job_id(), _upload_csv(), test_upload_without_token_returns_401()

### Community 108 - "llm_gateway.py"
Cohesion: 0.13
Nodes (4): _get_groq_client(), validate_models_on_startup(), anyio_backend(), test_sankey_api()

### Community 110 - "dashboard_provider.dart"
Cohesion: 0.12
Nodes (16): AppNavigationShell, DashboardSummaryData, dashboardCashflowProvider, dashboardMonthProvider, dashboardSummaryProvider, endpoint, fromJson, month (+8 more)

### Community 112 - "llm_gateway.py"
Cohesion: 0.17
Nodes (4): get_fallback_chain(), get_model_spec(), llm_health_status(), TestModelFallbackConfig

### Community 113 - "loan_assessment_screen.dart"
Cohesion: 0.06
Nodes (31): build, _buildDetailRow, _launchUrl, LoanSchemeCard, scheme, loanAssessmentProvider, loanCapacityProvider, _amountController (+23 more)

### Community 114 - "compute_risk_capacity"
Cohesion: 0.16
Nodes (5): compute_risk_capacity(), _normalize_factor_direct(), _normalize_factor_inverse(), TestNormalizersAndBoundaries, TestRiskCapacityScoring

### Community 115 - "detect_subscriptions"
Cohesion: 0.15
Nodes (7): _best_canonical_interval(), detect_subscriptions(), _find_overlapping_services(), _group_key(), _median_interval(), _normalize_to_monthly(), _parse_date()

### Community 116 - "_make_rate_limit_error"
Cohesion: 0.18
Nodes (4): LLMGatewayError, _make_rate_limit_error(), TestAllModelsFail, TestFallbackCap

### Community 118 - "detect_bank"
Cohesion: 0.12
Nodes (3): detect_bank(), TestRegressionStatementParser, TestBankDetection

### Community 119 - "Parser Table_extractor.py Tables"
Cohesion: 0.24
Nodes (4): extract_page_tables(), extract_tables_camelot(), extract_tables_pdfplumber(), _is_table_malformed()

### Community 120 - "month_picker_chip.dart"
Cohesion: 0.08
Nodes (20): format, formatINR, formatINRCompact, formatter, CurrencyFormatter, formatCompact, formatPaise, formatRupees (+12 more)

### Community 121 - "enrichment.py"
Cohesion: 0.21
Nodes (5): enrich_categorized_transactions(), get_financial_role(), get_trust_tier(), test_enrich_categorized_transactions(), TestRuleMetadata

### Community 123 - "test_dashboard_api.py"
Cohesion: 0.16
Nodes (4): anyio_backend(), test_dashboard_consumes_persisted_amount_and_direction(), test_dashboard_summary_with_mocked_data(), test_emergency_reserves_use_owned_statement_or_declared_liquidity()

### Community 125 - "parser/exceptions.py"
Cohesion: 0.21
Nodes (3): decrypt_pdf(), DecryptionError, ExtractionError

### Community 128 - "test_loan_recommendation_api.py"
Cohesion: 0.05
Nodes (7): TestAuthRequired, TestInsufficientData, TestSchemesEndpoint, TestWithData, TestWithRiskProfile, user_with_data(), user_with_data_and_profile()

### Community 129 - "build_temporal_pattern_block"
Cohesion: 0.23
Nodes (3): build_temporal_pattern_block(), TestBuildTemporalPatternBlock, TestSummaryIntegration

### Community 130 - "_trim_messages_for_context"
Cohesion: 0.20
Nodes (4): _estimate_tokens(), recover_failed_generation(), _trim_messages_for_context(), TestTokenEstimation

### Community 131 - "Web Manifest.json Color"
Cohesion: 0.18
Nodes (10): background_color, description, display, icons, name, orientation, prefer_related_applications, short_name (+2 more)

### Community 132 - "Windows Runner Win32_window.h"
Cohesion: 0.16
Nodes (7): Size, height, width, Win32Window, child_content_, quit_on_close_, window_handle_

### Community 133 - "_extract_page_tables"
Cohesion: 0.28
Nodes (4): _extract_page_tables(), _extract_tables_camelot(), _extract_tables_pdfplumber(), _is_table_malformed()

### Community 135 - "transaction_review_screen.dart"
Cohesion: 0.18
Nodes (11): build, _busy, _correct, createState, _data, _error, initState, _load (+3 more)

### Community 137 - "json"
Cohesion: 0.15
Nodes (6): build_scheme_list_block(), _call_llm_synthesis(), SynthesisOutput, synthesize_loan_schemes(), main(), parse_val()

### Community 138 - "chat.py"
Cohesion: 0.22
Nodes (9): ChatMessageContext, ChatMessageItem, ChatMessageRequest, ChatMessageResponse, ConversationResponse, get_conversation_history(), post_chat_message(), KeyFigureModel (+1 more)

### Community 142 - "storage/secure_storage.dart"
Cohesion: 0.17
Nodes (10): _conversationIdKey, deleteConversationId, deleteToken, getConversationId, getToken, saveConversationId, saveToken, SecureStorage (+2 more)

### Community 144 - "ocr_handler.py"
Cohesion: 0.24
Nodes (3): _group_ocr_into_rows(), is_scanned_page(), ocr_page()

### Community 145 - "Core Network Api_exceptions.dart"
Cohesion: 0.31
Nodes (7): ApiException, message, NetworkException, RequestTimeoutException, ServerException, statusCode, toString

### Community 147 - "test_statements_auth.py"
Cohesion: 0.35
Nodes (6): _register_and_login(), test_history_pagination(), test_history_returns_only_own_uploads(), test_user_cannot_see_other_users_result(), test_user_cannot_see_other_users_status(), _upload_csv()

### Community 148 - "State"
Cohesion: 0.27
Nodes (8): _SkeletonBox, _SkeletonBoxState, _TypingDot, _TypingDotState, ChatBubble, _ChatBubbleState, ChatInputBar, _ChatInputBarState

### Community 149 - "test_async_execution.py"
Cohesion: 0.24
Nodes (7): anyio_backend(), assert_responsive(), slow(), test_chat_llm_does_not_block_event_loop(), test_risk_narration_does_not_block_event_loop(), test_scheme_narration_does_not_block_event_loop(), mock_chat_deps()

### Community 150 - "financial_summary_screen.dart"
Cohesion: 0.18
Nodes (6): badgeText, baseColor, color, _HeadlineStat, label, value

### Community 153 - "profile_screen_test.dart"
Cohesion: 0.20
Nodes (3): main, report, main

### Community 155 - "Analysis_options.yaml Analysis Options"
Cohesion: 0.33
Nodes (5): analyzer, exclude, include, linter, rules

### Community 157 - "unittest_mock"
Cohesion: 0.25
Nodes (3): anyio_backend(), test_catalogue_loads_database_products_without_terms_or_history(), test_catalogue_type_filter_reads_all_matching_records()

### Community 161 - "StatementUploadState"
Cohesion: 0.22
Nodes (8): Failure, FileSelected, Idle, Processing, StatementUploadNotifier, StatementUploadState, Success, Uploading

### Community 162 - "Mongo Collection Schema.md"
Cohesion: 0.40
Nodes (4): Monthly Summaries Mongo Collection, Statements Mongo Collection, Transactions Mongo Collection, Users Mongo Collection

### Community 163 - "app_theme.dart"
Cohesion: 0.25
Nodes (4): AppTheme, dark, light, _textTheme

### Community 164 - "app_navigation_shell.dart"
Cohesion: 0.25
Nodes (4): build, _handleSignOut, navigationShell, _onGoBranch

### Community 165 - "Point"
Cohesion: 0.50
Nodes (3): Point, x, y

### Community 243 - "test_risk_profiler.py"
Cohesion: 0.10
Nodes (13): blend_risk_scores(), _build_fallback_explanation(), build_risk_profile(), compute_goal_effective_category(), generate_risk_explanation(), _normalize_tolerance_score(), score_to_category(), test_build_profile_uses_real_attitude_answers_and_keeps_zero_score() (+5 more)

### Community 245 - "Deterministic Financial Logic Principle"
Cohesion: 0.40
Nodes (3): Three-Tier Expense Categorization, Conversational Tool-Calling Chatbot, Deterministic Loan Affordability System

### Community 249 - "_inject_processing_job"
Cohesion: 0.40
Nodes (3): _inject_processing_job(), test_cumulative_summary_uses_all_history_and_only_current_user(), test_result_while_processing_returns_409()

### Community 252 - "BuildContext"
Cohesion: 0.30
Nodes (3): DashboardThemeTokensExtension, _DashedBorderPainter, _SankeyPainter

## Knowledge Gaps
- **878 isolated node(s):** `FactorBreakdown`, `RiskProfileMeResponse`, `incomeStability`, `debtRatio`, `savingsBuffer` (+873 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2073 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **120 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `assess_loan_affordability()` connect `Test_loan_affordability.py Foir Caution` to `Test_chat_tools.py Get Month`, `pytest`, `test_scheme_affordability.py`, `chat_tools.py`, `compute_emi`, `test_risk_framing.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `UserOut` (e.g. with `financial_overview()` and `LoginResponse`) actually correct?**
  _`UserOut` has 8 INFERRED edges - model-reasoned connections that need verification._
- **What connects `FactorBreakdown`, `RiskProfileMeResponse`, `incomeStability` to the rest of the system?**
  _878 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Test_rules.py Matches Merchant` be split into smaller, more focused modules?**
  _Cohesion score 0.05029838022165388 - nodes in this community are weakly interconnected._
- **Why does `detect_header()` connect `detect_header` to `TableBlock`, `logging`, `test_layout_parser.py`, `ColumnMap`, `parse_rows`, `detect_bank`, `parser/exceptions.py`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Should `Test_chat_tools.py Get Month` be split into smaller, more focused modules?**
  _Cohesion score 0.04603580562659847 - nodes in this community are weakly interconnected._
- **Why does `call_llm_with_fallback()` connect `call_llm_with_fallback` to `_trim_messages_for_context`, `chat_service.py`, `json`, `test_llm_fallback.py`, `test_llm_gateway.py`, `llm_gateway.py`, `.categorize`, `llm_gateway.py`, `.test_primary_400_tool_validation_secondary_succeeds`, `test_risk_profiler.py`, `_make_rate_limit_error`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._