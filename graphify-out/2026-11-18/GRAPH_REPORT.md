# Graph Report - financial-advisor  (2026-11-18)

## Corpus Check
- 311 files · ~166,022 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 62 file(s) not represented in the graph (top: (none) 10, .xcconfig 8, .xml 7)

## Summary
- 4094 nodes · 7527 edges · 243 communities (128 shown, 115 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 159 edges (avg confidence: 0.89)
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
- app_router.dart
- Test_spending_analyzer.py Months History
- monthly_report_screen.dart
- Test_risk_framing.py Framing Category
- loan_recommendation_provider.dart
- Linux Runner My_application.cc
- logging
- compute_monthly_summary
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
- financial_summary_screen.dart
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
- get_current_risk_profile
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
- savings/config.py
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
- core.py
- Parsing Layout_parser.py Pages
- build_risk_profile
- Core Constants Api_endpoints.dart
- Core Theme Category_colors.dart
- os
- chat_message.dart
- score_risk_tolerance
- processing_indicator.dart
- frontend
- test_spending_analysis_api.py
- test_statements_api.py
- Api Routes Transactions.py
- LaunchImage.imageset/README.md
- dashboard_provider.dart
- _build_messages
- llm_gateway.py
- loan_assessment_screen.dart
- compute_risk_capacity
- TestRegressionStatementParser
- _make_rate_limit_error
- circle_action_button.dart
- detect_bank
- Parser Table_extractor.py Tables
- currency_formatter.dart
- delta_chip.dart
- Test_layout_parser.py Cells Empty
- test_chat_api.py
- bottom_sheet_panel.dart
- TestSpendingHistoryEndpoint
- TestMaxSafeLoanAmount
- Test_statement_parser.py Amount Indicator
- test_loan_recommendation_api.py
- _resolve_month
- TestBudgetCapEndpoints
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
- emergency_fund_months
- ocr_handler.py
- Core Network Api_exceptions.dart
- .test_primary_400_tool_validation_secondary_succeeds
- TestContentShapeFallback
- TestLoanVerdictFramingNoneFallback
- test_async_execution.py
- Analysis_options.yaml Analysis Options
- PyObjectId
- TestScannedPDF
- RiskContext
- Mongo Collection Schema.md
- TestFramingTableCompleteness
- Point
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
- windows/flutter/generated_plugin_registrant.cc
- Size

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
- `TestAllModelsFail` --uses--> `LLMGatewayError`  [INFERRED]
  backend/tests/test_llm_gateway.py → backend/app/services/llm_gateway.py
- `TestFallbackCap` --uses--> `LLMGatewayError`  [INFERRED]
  backend/tests/test_llm_gateway.py → backend/app/services/llm_gateway.py
- `provider()` --uses--> `RateLimiter`  [INFERRED]
  backend/tests/test_llm_fallback.py → backend/app/ml/llm_fallback.py
- `TestGroqFallbackCategorize` --uses--> `LLMGatewayError`  [INFERRED]
  backend/tests/test_llm_fallback.py → backend/app/services/llm_gateway.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Financial Intelligence Processing Pipeline** — readme_statement_parsing_pipeline, readme_expense_categorization_pipeline, readme_financial_planning_engine, readme_loan_affordability_system, readme_risk_assessment_system [EXTRACTED 1.00]

## Communities (243 total, 115 thin omitted)

### Community 0 - "Test_rules.py Matches Merchant"
Cohesion: 0.05
Nodes (22): normalize_merchant(), build_pattern_summaries(), match_rule(), debug_categorize(), test_existing_rules_regression(), test_new_merchant_keywords(), test_p2a_overrides_nothing_if_no_merchant(), test_regression_wdl_tfr_does_not_swallow_merchant() (+14 more)

### Community 1 - "Test_chat_tools.py Get Month"
Cohesion: 0.06
Nodes (27): _extract_user_financials(), get_monthly_summaries(), assess_loan_affordability_tool(), get_category_transactions(), get_category_trend(), get_max_safe_loan(), get_monthly_summary(), get_risk_profile() (+19 more)

### Community 2 - "pytest"
Cohesion: 0.05
Nodes (30): migrate_transaction_ids(), assign_transaction_ids(), compute_transaction_id(), anyio_backend(), test_dashboard_consumes_persisted_amount_and_direction(), test_dashboard_summary_with_mocked_data(), test_emergency_reserves_use_owned_statement_or_declared_liquidity(), image_test_pdf() (+22 more)

### Community 3 - "StatelessWidget"
Cohesion: 0.04
Nodes (38): WidgetShell, _FinancialInsightCard, _RichAssistantText, MonthDetailCard, build, compact, PartialMonthBadge, StatementResult (+30 more)

### Community 4 - "Api Routes Analytics.py"
Cohesion: 0.11
Nodes (22): BudgetCapDeleteRequest, BudgetCapOut, BudgetCapRequest, BudgetCapsResponse, CategoryAnalysis, get_budget_caps(), get_sankey(), get_spending_history() (+14 more)

### Community 5 - "typing"
Cohesion: 0.07
Nodes (14): SavingsConfig, detect_fees(), detect_idle_cash(), detect_leakage(), _best_canonical_interval(), detect_subscriptions(), _find_overlapping_services(), _group_key() (+6 more)

### Community 6 - "Features Statement_upload Providers"
Cohesion: 0.04
Nodes (58): accountLabel, amount, build, _cancelPolling, category, CategoryTotal, categoryTotals, date (+50 more)

### Community 7 - "statements.py"
Cohesion: 0.09
Nodes (18): _build_result(), CategoryTotalOut, _create_job(), get_cumulative_summary(), get_history(), _get_job(), get_result(), get_status() (+10 more)

### Community 8 - "run_categorization.py"
Cohesion: 0.20
Nodes (7): _categorize(), ExpenseCategorizer, PayeeLLMCache, dry_run(), categorize_dataframe(), test_cache_fallback_to_text(), test_cache_hit_with_payee_id()

### Community 9 - "Parsing Layout_parser.py Page"
Cohesion: 0.08
Nodes (19): _classify_text_blocks(), _flush_paragraph(), _cluster_words_into_rows(), _compute_body_font_size(), _extract_images(), _extract_page_number(), _extract_text_spans(), HeadingBlock (+11 more)

### Community 10 - "test_chat_acceptance.py"
Cohesion: 0.09
Nodes (16): build_no_data_response(), average_monthly_spending(), compare_months_spending(), get_top_category_transactions(), format_month_label(), get_latest_data_month(), _make_txn(), seeded_txns() (+8 more)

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
Cohesion: 0.06
Nodes (28): amount, _BucketEntry, build, _buildBucketRows, color, _formatMonthLabel, _friendlyBucketName, label (+20 more)

### Community 15 - ".categorize"
Cohesion: 0.12
Nodes (4): RateLimiter, create_mock_response(), create_raw_mock_response(), TestGroqFallbackCategorize

### Community 16 - "Test_layout_parser.py Table Document"
Cohesion: 0.08
Nodes (7): parse_document(), TestDocumentSummary, TestErrorHandling, TestImageClassification, TestMixedDocumentPDF, TestPageNumberExtraction, TestPureTablePDF

### Community 17 - "Features Risk_profile Screens"
Cohesion: 0.08
Nodes (32): _buildFramingHint, RiskProfile, riskProfileProvider, build, _buildComparisonSide, _buildDetailedFactorBreakdown, _buildDiscrepancyCallout, _buildFactorBar (+24 more)

### Community 18 - "Features Risk_profile Screens"
Cohesion: 0.06
Nodes (37): riskQuestionnaireProvider, _ageController, _answers, build, _buildBottomBar, _buildCurrentStepContent, _buildDependentsDropdown, _buildEmploymentTypeDropdown (+29 more)

### Community 19 - "chat_tools.py"
Cohesion: 0.13
Nodes (20): assess_loan(), CapacityScenario, CatalogueScheme, EvidenceOut, FramingOut, _get_affordable_scheme_result(), get_all_loan_schemes(), get_loan_capacity() (+12 more)

### Community 20 - "dashboard_screen.dart"
Cohesion: 0.08
Nodes (19): _buildContent, colorMap, context, data, paint, _SankeyChart, shouldRepaint, _buildAlertsFeed (+11 more)

### Community 21 - "Conftest.py Table Style"
Cohesion: 0.08
Nodes (16): amount_samples(), auth_headers(), client(), date_samples(), hdfc_expected_columns(), hdfc_table_rows(), icici_expected_columns(), icici_table_rows() (+8 more)

### Community 22 - "Features Risk_profile Models"
Cohesion: 0.06
Nodes (34): age, dependents, effectiveCategory, employmentType, employmentTypes, essentialExpenses, existingInvestments, fields (+26 more)

### Community 23 - "app_router.dart"
Cohesion: 0.08
Nodes (4): build, navigationShell, _onGoBranch, authState

### Community 24 - "Test_spending_analyzer.py Months History"
Cohesion: 0.09
Nodes (3): _agg_entry(), TestComputeBaseline, TestGenerateSummaryPayload

### Community 25 - "monthly_report_screen.dart"
Cohesion: 0.11
Nodes (13): monthlyReportJobProvider, monthlyReportProvider, null, result, uploadState, build, _buildReport, _buildStatColumn (+5 more)

### Community 26 - "Test_risk_framing.py Framing Category"
Cohesion: 0.10
Nodes (3): get_loan_verdict_framing(), TestInsufficientDataFraming, TestLoanVerdictFramingAllCombinations

### Community 27 - "loan_recommendation_provider.dart"
Cohesion: 0.04
Nodes (40): allSchemesProvider, authState, disclaimer, emi, fromJson, institution, interestRate, productName (+32 more)

### Community 28 - "Linux Runner My_application.cc"
Cohesion: 0.08
Nodes (14): fl_register_plugins(), main(), first_frame_cb(), my_application_activate(), my_application_class_init(), my_application_dispose(), my_application_init(), my_application_local_command_line() (+6 more)

### Community 29 - "logging"
Cohesion: 0.04
Nodes (15): detect_overspend(), detect_repeat_anomalies(), aggregate_monthly(), analyze_spending(), _classify_severity(), compute_baseline(), detect_overspending(), generate_summary_payload() (+7 more)

### Community 30 - "compute_monthly_summary"
Cohesion: 0.06
Nodes (8): compute_monthly_summary(), _build_may_july_transactions(), _make_transfer(), _make_txn(), TestMayJulyIncomeStability, TestMayJulyRecurringObligationRegression, TestMayJulySavingsRateRegression, TestTransferLabelPreComputation

### Community 31 - "routes/dashboard.py"
Cohesion: 0.07
Nodes (54): get_dashboard_cashflow(), get_dashboard_summary(), _get_dashboard_summary(), AlertItem, AlertsFeedWidget, CashflowLink, CashflowNode, CategoryComparison (+46 more)

### Community 32 - "extract_slots"
Cohesion: 0.15
Nodes (5): classify_intent(), extract_slots(), _prev_month(), TestClassifyIntent, TestExtractSlots

### Community 33 - "package:flutter/material.dart"
Cohesion: 0.03
Nodes (26): build, FinancialAdvisorApp, AppTheme, dark, light, _textTheme, main, routerProvider (+18 more)

### Community 34 - "../../../core/constants/app_colors.dart"
Cohesion: 0.04
Nodes (41): AppNavigationShell, _handleSignOut, authProvider, build, createState, dispose, _emailController, _formKey (+33 more)

### Community 35 - "Features Loan_based_recommendation_agent Models"
Cohesion: 0.06
Nodes (28): annualInterestRate, CapacityScenario, disclaimer, disposableIncomeAfterLoan, emi, essentialExpense, evidence, EvidenceOut (+20 more)

### Community 36 - "_make_txn"
Cohesion: 0.09
Nodes (6): FinancialSummaryResponse, build_financial_summary(), _make_transfer_txn(), _make_txn(), TestBuildFinancialSummary, TestDirectionAwareBuckets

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

### Community 42 - "test_llm_fallback.py"
Cohesion: 0.12
Nodes (9): build_temporal_pattern_block(), get_known_categories(), GroqFallbackProvider, LLMGatewayError, known_categories(), mock_env(), provider(), TestBuildTemporalPatternBlock (+1 more)

### Community 43 - "auth.py"
Cohesion: 0.09
Nodes (12): login(), LoginRequest, LoginResponse, register(), update_me(), UserUpdate, hash_password(), verify_password() (+4 more)

### Community 44 - "logging"
Cohesion: 0.18
Nodes (3): _normalize_header(), _score_header_row(), _join_text()

### Community 45 - "call_llm_with_fallback"
Cohesion: 0.10
Nodes (11): call_llm_with_fallback(), get_health_tracker(), recover_failed_generation(), _trim_messages_for_context(), _make_fake_response(), TestCooldownLogic, TestFallbackOn429, TestNearLimitSkipping (+3 more)

### Community 46 - "metric_card.dart"
Cohesion: 0.17
Nodes (11): backgroundColor, build, caption, delta, icon, isHero, label, MetricCard (+3 more)

### Community 48 - "resolve_unmatched_transactions"
Cohesion: 0.17
Nodes (6): detect_recurring(), is_generic_transfer_code(), resolve_unmatched_transactions(), test_integration_categorization_pipeline(), test_is_generic_transfer_code(), test_resolve_unmatched_transactions()

### Community 49 - "Services Llm_gateway.py Test_llm_gateway.py"
Cohesion: 0.16
Nodes (3): _locked_health(), ModelHealthTracker, TestModelHealthTracker

### Community 50 - "_rows_to_markdown"
Cohesion: 0.15
Nodes (4): generate_rows(), _rows_to_csv(), _rows_to_markdown(), TestTableSerialization

### Community 51 - "../../../core/constants/app_colors.dart"
Cohesion: 0.04
Nodes (38): format, formatINR, formatINRCompact, formatter, availableMonths, build, _formatMonthDisplay, _generateRecentMonths (+30 more)

### Community 52 - "Features Advisor_chat Widgets"
Cohesion: 0.08
Nodes (23): build, _buildContextPill, _buildInputCapsule, _buildLeadingIcon, _buildSendButton, _buildTextField, _controller, createState (+15 more)

### Community 53 - "parse_rows"
Cohesion: 0.10
Nodes (6): _get_cell(), _is_skip_row(), parse_rows(), TestEndToEndParsing, TestMultiLineMerge, TestNonTransactionFiltering

### Community 55 - "build_payee_profile"
Cohesion: 0.05
Nodes (14): build_pattern_summary_string(), build_payee_profile(), _format_day_pattern(), match_deterministic_pattern(), _parse_date(), PayeeProfile, _make_monthly_transactions(), _make_transactions() (+6 more)

### Community 56 - "Test_spending_chat_integration.py Spending Response"
Cohesion: 0.17
Nodes (9): _make_text_response(), _make_tool_call_response(), _make_txn(), mock_chat_deps(), test_category_specific_query(), test_drilldown_triggers_category_transactions(), test_insufficient_history_acknowledged(), test_no_flags_positive_confirmation() (+1 more)

### Community 57 - "Windows Runner Utils.cpp"
Cohesion: 0.13
Nodes (4): wWinMain(), CreateAndAttachConsole(), GetCommandLineArguments(), Utf8FromUtf16()

### Community 58 - "dashboard_theme_tokens.dart"
Cohesion: 0.05
Nodes (36): accentYellow, background, bodyMedium, bodySmall, border, cardRadius, copyWith, dark (+28 more)

### Community 59 - "financial_summary_screen.dart"
Cohesion: 0.11
Nodes (15): completeMonthsProvider, financialSummaryProvider, monthlySummariesProvider, null, ref, uploadState, watch, badgeText (+7 more)

### Community 61 - "dashed_border_painter.dart"
Cohesion: 0.12
Nodes (14): borderRadius, build, child, color, DashedBorderContainer, _DashedBorderPainter, dashSpace, dashWidth (+6 more)

### Community 62 - "Test_chat_service.py Chat Response"
Cohesion: 0.20
Nodes (12): handle_chat_message(), test_context_injection(), test_direct_reply(), test_handle_chat_message_drops_hallucinated_figures(), test_loop_cap(), test_multi_turn_history_persistence(), test_rate_limit_error_handling(), test_routing_and_multiple_real_tools_share_one_history_read_per_turn() (+4 more)

### Community 63 - "Windows Runner Win32_window.cpp"
Cohesion: 0.15
Nodes (8): EnableNonClientDpiScaling, Scale(), Win32Window::Win32Window(), WindowClassRegistrar, class_registered_, WindowClassRegistrar::GetWindowClass(), instance_, WindowClassRegistrar::UnregisterWindowClass()

### Community 64 - "Profile Features Providers"
Cohesion: 0.10
Nodes (19): copyWith, createdAt, cumulativeMonthly, error, errorMessage, filename, fromJson, hasFetched (+11 more)

### Community 65 - "DateTime"
Cohesion: 0.13
Nodes (13): shared_transaction_read(), transaction_read_scope(), group_transactions_by_month(), anyio_backend(), test_cashflow_query_is_month_bounded_and_owner_scoped(), test_dashboard_cache_miss_and_hit_each_read_history_once(), test_dashboard_does_not_publish_snapshot_invalidated_during_load(), racing_load() (+5 more)

### Community 66 - "chat_bubble.dart"
Cohesion: 0.10
Nodes (17): actionLabel, body, build, _buildAssistantBubble, _buildAvatar, _buildFollowUpQuestions, _buildSystemBubble, _buildUserBubble (+9 more)

### Community 67 - "chat_service.py"
Cohesion: 0.10
Nodes (14): append_messages(), create_conversation(), get_conversation(), ExtractedSlots, format_month_name(), generate_suggestion_chips(), get_available_months(), Intent (+6 more)

### Community 68 - "Core Network Api_client.dart"
Cohesion: 0.11
Nodes (11): _AuthInterceptor, _dio, _extractDetail, instance, _LoggingInterceptor, _mapError, onError, onRequest (+3 more)

### Community 69 - "get_database"
Cohesion: 0.08
Nodes (24): setup_chat_indexes(), get_database(), get_payee_profiles(), recompute_payee_profiles(), _cache_filter(), delete_user_budget_cap(), get_spending_analysis(), get_spending_analysis_history() (+16 more)

### Community 70 - "test_scheme_affordability.py"
Cohesion: 0.17
Nodes (10): affordable_schemes(), get_loan_schemes_tool(), anyio_backend(), financials(), scheme(), test_api_catalog_and_direct_chat_tool_share_affordability_gate(), test_insufficient_history_and_catalog_missing_terms_do_not_recommend(), test_missing_rates_and_missing_inputs_are_not_invented() (+2 more)

### Community 71 - "widget_shell.dart"
Cohesion: 0.07
Nodes (27): backgroundColor, build, _buildBody, _buildError, _buildInsufficientData, _buildSkeleton, child, color (+19 more)

### Community 72 - "Income Income_detection.py Monthly"
Cohesion: 0.28
Nodes (8): build_monthly_report(), classify_income(), compute_monthly_income_expenditure(), detect_recurring_income_sources(), test_build_monthly_report(), test_classify_income(), test_compute_monthly_income_expenditure(), test_detect_recurring_income_sources()

### Community 73 - "get_current_risk_profile"
Cohesion: 0.11
Nodes (13): recompute_profile_from_statements(), _fail_job(), _process_statement(), _run_async(), _update_job(), recompute_monthly_summaries(), _ensure_object_id(), get_current_risk_profile() (+5 more)

### Community 74 - "test_llm_gateway.py"
Cohesion: 0.10
Nodes (9): _estimate_tokens(), reset_client(), _make_api_status_error(), _make_internal_server_error(), mock_groq_client(), _reset_health_tracker(), TestFallbackOn413, TestFallbackOnServerError (+1 more)

### Community 75 - "auth_provider.dart"
Cohesion: 0.13
Nodes (17): ApiClient, _apiClient, AuthAuthenticated, AuthAuthenticating, AuthError, AuthNotifier, AuthState, AuthUnauthenticated (+9 more)

### Community 76 - "Features Monthly_report Models"
Cohesion: 0.11
Nodes (18): avgAmount, confidence, dayOfMonthSpread, expenditureByCategory, fromJson, isPartialMonth, month, monthly (+10 more)

### Community 78 - "asyncio"
Cohesion: 0.06
Nodes (10): mock_risk_explanation(), test_declared_liquidity_uses_statement_essentials_and_obligations(), test_investment_contributions_are_not_emergency_reserves(), test_recomputation_keeps_attitude_answers_and_reassessment_date(), TestAuthRequired, TestNewUserFlow, TestQuestionnaireEndpoint, TestUserWithFinancialHistory (+2 more)

### Community 79 - "chat_provider.dart"
Cohesion: 0.11
Nodes (17): activeRecommendationId, activeRecommendationTitle, _apiClient, _appendErrorMessage, ChatNotifier, ChatState, clearRecommendationContext, conversationId (+9 more)

### Community 80 - "dashboard_models.dart"
Cohesion: 0.02
Nodes (101): action, activeDebtCount, AlertItemData, alerts, AlertsFeedData, amount, avgAmount3m, basis (+93 more)

### Community 82 - "Windows Runner Flutter_window.h"
Cohesion: 0.12
Nodes (4): FlutterWindow, flutter_controller_, FlutterWindow::FlutterWindow(), project_

### Community 83 - "main.py"
Cohesion: 0.15
Nodes (4): close_mongo_connection(), connect_to_mongo(), health_check(), lifespan()

### Community 84 - "savings/config.py"
Cohesion: 0.12
Nodes (7): FeesConfig, IdleCashConfig, LeakageConfig, OverspendConfig, RankerConfig, RepeatAnomalyConfig, SubscriptionConfig

### Community 86 - "chat_response_schema.py"
Cohesion: 0.20
Nodes (10): build_clarification_response(), ChatResponseStructure, get_minimal_safe_structure(), KeyFigure, validate_chat_response(), test_get_minimal_safe_structure(), test_validate_chat_response_defaults(), test_validate_chat_response_drops_hallucinated_figures() (+2 more)

### Community 87 - "risk_profile.py"
Cohesion: 0.12
Nodes (17): assess_risk_profile(), _extract_financial_inputs(), FactorBreakdownOut, FactorScoresOut, FinancialDeclarationIn, get_my_risk_profile(), get_questionnaire(), GoalIn (+9 more)

### Community 88 - "TestClassifyTransferPayees"
Cohesion: 0.09
Nodes (7): enrich_categorized_transactions(), classify_transfer_payees(), get_financial_role(), get_trust_tier(), test_enrich_categorized_transactions(), TestClassifyTransferPayees, TestRuleMetadata

### Community 89 - "reconcile"
Cohesion: 0.16
Nodes (3): ReconciliationWarning, reconcile(), TestReconciliation

### Community 90 - "parse_date"
Cohesion: 0.22
Nodes (3): parse_date(), _has_valid_date(), TestDateParsing

### Community 91 - "get_user_transactions"
Cohesion: 0.12
Nodes (22): analysis_and_transactions(), get_transactions_by_job_id(), get_user_transactions(), _load_user_transactions(), upsert_transactions(), apply_review_fields(), detect_own_transfers(), anyio_backend() (+14 more)

### Community 92 - "Docker-compose.yml Ports Volumes"
Cohesion: 0.12
Nodes (15): build, depends_on, environment, ports, context, dockerfile, image, ports (+7 more)

### Community 93 - "TableBlock"
Cohesion: 0.21
Nodes (4): _merge_continuation_tables(), _replace_tables_with_merged(), TableBlock, TestMultiPageTableMerging

### Community 95 - "Test_statement_parser.py Amount Parser"
Cohesion: 0.21
Nodes (3): normalize_amount(), _has_valid_amount(), TestAmountNormalization

### Community 96 - "core.py"
Cohesion: 0.08
Nodes (8): _parse_file(), get_fallback_table_settings(), get_table_settings(), parse_statement(), StatementParser, decrypt_pdf(), DecryptionError, ExtractionError

### Community 98 - "build_risk_profile"
Cohesion: 0.21
Nodes (5): blend_risk_scores(), build_risk_profile(), test_build_profile_uses_real_attitude_answers_and_keeps_zero_score(), TestBuildRiskProfilePure, TestRiskBlendingAndMismatch

### Community 99 - "Core Constants Api_endpoints.dart"
Cohesion: 0.12
Nodes (15): ApiEndpoints, baseUrl, chatConversation, chatMessages, dashboardCashflow, dashboardSummary, loanAssess, loanCapacity (+7 more)

### Community 100 - "Core Theme Category_colors.dart"
Cohesion: 0.13
Nodes (12): allBuckets, allCategories, allPriorities, _bucketPalette, CategoryColors, forBucket, forCategory, forPriority (+4 more)

### Community 101 - "os"
Cohesion: 0.06
Nodes (14): get_llm_fallback_provider(), LLMFallbackProvider, main(), detect_transfer_type(), get_spend_type(), main(), run_backfill(), main() (+6 more)

### Community 102 - "chat_message.dart"
Cohesion: 0.10
Nodes (16): ChatMessage, content, followUpQuestions, fromJson, isAssistant, isSystem, isUser, role (+8 more)

### Community 103 - "score_risk_tolerance"
Cohesion: 0.24
Nodes (3): RiskToleranceValidationError, score_risk_tolerance(), TestRiskToleranceScoring

### Community 104 - "processing_indicator.dart"
Cohesion: 0.18
Nodes (9): build, createState, dispose, initState, ProcessingIndicator, _ProcessingIndicatorState, _stageIndex, _stages (+1 more)

### Community 106 - "test_spending_analysis_api.py"
Cohesion: 0.14
Nodes (3): _seed_transactions(), TestSpendingSummaryEndpoint, _txn()

### Community 107 - "test_statements_api.py"
Cohesion: 0.06
Nodes (24): anyio_backend(), test_catalogue_loads_database_products_without_terms_or_history(), test_catalogue_type_filter_reads_all_matching_records(), _inject_processing_job(), mock_categorizer(), mock_llm_provider(), test_cumulative_summary_deduplicates_overlapping_uploads(), test_cumulative_summary_uses_all_history_and_only_current_user() (+16 more)

### Community 108 - "Api Routes Transactions.py"
Cohesion: 0.21
Nodes (6): categorize_transaction(), CategorizeRequest, CategorizeResponse, CorrectionRequest, submit_correction(), Category

### Community 110 - "dashboard_provider.dart"
Cohesion: 0.12
Nodes (16): DashboardCashflowData, DashboardSummaryData, SankeyData, dashboardCashflowProvider, dashboardMonthProvider, dashboardSummaryProvider, endpoint, fromJson (+8 more)

### Community 112 - "llm_gateway.py"
Cohesion: 0.11
Nodes (6): get_fallback_chain(), get_model_spec(), llm_health_status(), _get_groq_client(), validate_models_on_startup(), TestModelFallbackConfig

### Community 113 - "loan_assessment_screen.dart"
Cohesion: 0.11
Nodes (19): loanAssessmentProvider, _amountController, build, _buildAssessmentResult, _buildEvidenceExpansion, _buildInfoCard, _buildInputForm, _buildInputIcon (+11 more)

### Community 116 - "_make_rate_limit_error"
Cohesion: 0.22
Nodes (3): _make_rate_limit_error(), TestAllModelsFail, TestFallbackCap

### Community 117 - "circle_action_button.dart"
Cohesion: 0.20
Nodes (8): backgroundColor, build, CircleActionButton, foregroundColor, icon, onTap, size, tooltip

### Community 119 - "Parser Table_extractor.py Tables"
Cohesion: 0.19
Nodes (5): extract_page_tables(), extract_tables_camelot(), extract_tables_pdfplumber(), _is_table_malformed(), tmp_dir()

### Community 120 - "currency_formatter.dart"
Cohesion: 0.20
Nodes (8): CurrencyFormatter, formatCompact, formatPaise, formatRupees, formatSigned, formatSignedPaise, _inrFormatDecimals, _inrFormatNoDecimals

### Community 121 - "delta_chip.dart"
Cohesion: 0.20
Nodes (8): build, customIcon, DeltaChip, DeltaSentiment, fromValue, label, sentiment, showIcon

### Community 123 - "test_chat_api.py"
Cohesion: 0.27
Nodes (5): auth_headers(), mock_current_user(), test_get_conversation_excludes_internal_roles(), test_get_conversation_not_found(), test_post_messages_structured_response()

### Community 124 - "bottom_sheet_panel.dart"
Cohesion: 0.12
Nodes (12): action, BottomSheetPanel, build, child, subtitle, title, action, build (+4 more)

### Community 126 - "TestMaxSafeLoanAmount"
Cohesion: 0.14
Nodes (3): max_safe_loan_amount(), FOIR Loan Recommendation Subsystem, TestMaxSafeLoanAmount

### Community 128 - "test_loan_recommendation_api.py"
Cohesion: 0.05
Nodes (7): TestAuthRequired, TestInsufficientData, TestSchemesEndpoint, TestWithData, TestWithRiskProfile, user_with_data(), user_with_data_and_profile()

### Community 129 - "_resolve_month"
Cohesion: 0.13
Nodes (8): _resolve_month(), test_overspending_right_now_resolves_to_latest_data_month(), test_resolve_month_last_month(), test_resolve_month_n_months_ago(), test_resolve_month_none(), test_resolve_month_this_month(), test_resolve_month_unrecognized_defaults(), test_resolve_month_yyyy_mm_passthrough()

### Community 131 - "Web Manifest.json Color"
Cohesion: 0.18
Nodes (10): background_color, description, display, icons, name, orientation, prefer_related_applications, short_name (+2 more)

### Community 132 - "Windows Runner Win32_window.h"
Cohesion: 0.24
Nodes (4): Win32Window, child_content_, quit_on_close_, window_handle_

### Community 133 - "_extract_page_tables"
Cohesion: 0.28
Nodes (4): _extract_page_tables(), _extract_tables_camelot(), _extract_tables_pdfplumber(), _is_table_malformed()

### Community 135 - "transaction_review_screen.dart"
Cohesion: 0.12
Nodes (17): _TypingDot, _TypingDotState, ChatBubble, _ChatBubbleState, ChatInputBar, _ChatInputBarState, build, _busy (+9 more)

### Community 136 - "resolve_month_name"
Cohesion: 0.18
Nodes (3): IntentResult, resolve_month_name(), TestResolveMonthName

### Community 137 - "json"
Cohesion: 0.46
Nodes (4): build_scheme_list_block(), _call_llm_synthesis(), SynthesisOutput, synthesize_loan_schemes()

### Community 138 - "chat.py"
Cohesion: 0.15
Nodes (12): ChatMessageContext, ChatMessageItem, ChatMessageRequest, ChatMessageResponse, ConversationResponse, get_conversation_history(), post_chat_message(), KeyFigureModel (+4 more)

### Community 142 - "storage/secure_storage.dart"
Cohesion: 0.17
Nodes (10): _conversationIdKey, deleteConversationId, deleteToken, getConversationId, getToken, saveConversationId, saveToken, SecureStorage (+2 more)

### Community 144 - "ocr_handler.py"
Cohesion: 0.24
Nodes (3): _group_ocr_into_rows(), is_scanned_page(), ocr_page()

### Community 145 - "Core Network Api_exceptions.dart"
Cohesion: 0.31
Nodes (7): ApiException, message, NetworkException, RequestTimeoutException, ServerException, statusCode, toString

### Community 149 - "test_async_execution.py"
Cohesion: 0.27
Nodes (7): anyio_backend(), assert_responsive(), slow(), test_chat_llm_does_not_block_event_loop(), test_risk_narration_does_not_block_event_loop(), test_scheme_narration_does_not_block_event_loop(), mock_chat_deps()

### Community 155 - "Analysis_options.yaml Analysis Options"
Cohesion: 0.33
Nodes (5): analyzer, exclude, include, linter, rules

### Community 162 - "Mongo Collection Schema.md"
Cohesion: 0.40
Nodes (4): Monthly Summaries Mongo Collection, Statements Mongo Collection, Transactions Mongo Collection, Users Mongo Collection

### Community 165 - "Point"
Cohesion: 0.50
Nodes (3): Point, x, y

### Community 243 - "test_risk_profiler.py"
Cohesion: 0.13
Nodes (9): _build_fallback_explanation(), compute_goal_effective_category(), generate_risk_explanation(), _normalize_factor_direct(), _normalize_factor_inverse(), _normalize_tolerance_score(), score_to_category(), test_missing_both_scores_has_an_explicit_insufficient_data_explanation() (+1 more)

### Community 251 - "Size"
Cohesion: 0.50
Nodes (3): Size, height, width

## Knowledge Gaps
- **877 isolated node(s):** `_data`, `_error`, `_busy`, `_offset`, `createState` (+872 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2068 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **115 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `normalize_merchant()` connect `Test_rules.py Matches Merchant` to `run_categorization.py`, `logging`, `os`, `routes/dashboard.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `UserOut` (e.g. with `financial_overview()` and `LoginResponse`) actually correct?**
  _`UserOut` has 8 INFERRED edges - model-reasoned connections that need verification._
- **What connects `_data`, `_error`, `_busy` to the rest of the system?**
  _877 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Test_rules.py Matches Merchant` be split into smaller, more focused modules?**
  _Cohesion score 0.047207207207207204 - nodes in this community are weakly interconnected._
- **Why does `compute_monthly_summary()` connect `compute_monthly_summary` to `_make_txn`, `get_database`, `compute_monthly_summary`, `get_current_risk_profile`, `TestRealDataRegression`, `bucket_for_transaction`, `TestClassifyTransferPayees`, `get_user_transactions`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Should `Test_chat_tools.py Get Month` be split into smaller, more focused modules?**
  _Cohesion score 0.05565638233514821 - nodes in this community are weakly interconnected._
- **Why does `TestLoanVerdictFramingAllCombinations` connect `Test_risk_framing.py Framing Category` to `test_risk_framing.py`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._