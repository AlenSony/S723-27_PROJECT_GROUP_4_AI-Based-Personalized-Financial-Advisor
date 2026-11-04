# Graph Report - financial-advisor  (2026-11-04)

## Corpus Check
- 278 files · ~144,378 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 62 file(s) not represented in the graph (top: (none) 10, .xcconfig 8, .xml 7)

## Summary
- 3533 nodes · 6293 edges · 232 communities (126 shown, 106 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 166 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `a97e4231`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Test_rules.py Matches Merchant
- Test_chat_tools.py Get Month
- compute_emi
- Features Widgets Statement_upload
- Api Routes Analytics.py
- logging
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
- Features Widgets Dashboard
- Conftest.py Table Style
- Features Risk_profile Models
- Features Screens Dart
- Test_spending_analyzer.py Months History
- Intent_router.py Month Test_intent_router.py
- Test_risk_framing.py Framing Category
- Features Providers Loan_based_recommendation_agent
- Linux Runner My_application.cc
- Test_intent_router.py Months Average
- test_savings_recommender_regression.py
- monthly_report_screen.dart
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
- run_categorization.py
- Services Llm_gateway.py Test_llm_gateway.py
- Test_layout_parser.py Reportlab Pdf
- aggregate_monthly
- Features Advisor_chat Widgets
- Api Routes Risk_profile.py
- pytest
- build_payee_profile
- Test_spending_chat_integration.py Spending Response
- Windows Runner Utils.cpp
- Dashboard Features Widgets
- Features Financial_summary Providers
- Test_layout_parser.py Detection Test_statement_parser.py
- Test_transfer_resolution.py Recurring.py Transfer_resolution.py
- Test_chat_service.py Chat Response
- Windows Runner Win32_window.cpp
- Profile Features Providers
- test_risk_profile_api.py
- Features Advisor_chat Widgets
- _resolve_month
- Core Network Api_client.dart
- Test_loan_affordability.py Loan Foir
- dashed_border_painter.dart
- security.py
- Income Income_detection.py Monthly
- Services Llm_gateway.py Tokens
- test_chat_acceptance.py
- Features Advisor_chat Providers
- Features Monthly_report Models
- Test_statement_parser.py Balance Reconciliation
- Test_risk_framing.py Framing Surplus
- Auth Features Providers
- dashboard_models.dart
- compute_risk_capacity
- Windows Runner Flutter_window.h
- Main.py Mongo.py __init__.py
- build_risk_profile
- Rows Test_layout_parser.py Parsing
- build_financial_summary
- test_risk_profiler.py
- Api Routes Chat.py
- core.py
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
- compute_transaction_id
- Test_statement_parser.py Date Parser
- frontend
- Test_spending_analysis_api.py Transactions Spending
- Test_statements_api.py Upload Returns
- Api Routes Transactions.py
- LaunchImage.imageset/README.md
- dashboard_provider.dart
- risk_profile_repository.py
- Api Test_runway_api.py Anyio
- chat_message.dart
- Storage Core Secure_storage.dart
- Dart Chat Package
- score_risk_tolerance
- Pattern Summary Test_llm_fallback.py
- Test_statement_parser.py Extraction Payee
- Parser Table_extractor.py Tables
- LLMGatewayError
- ocr_handler.py
- Test_layout_parser.py Cells Empty
- TestSpendingHistoryEndpoint
- Test_spending_analysis_api.py Cap Budget
- Features Statement_upload Widgets
- _make_rate_limit_error
- Test_statement_parser.py Amount Indicator
- assess_risk_profile
- os
- Test_statements_auth.py User Auth
- Web Manifest.json Color
- Windows Runner Win32_window.h
- TestScannedPDF
- loan_scheme_card.dart
- .test_primary_400_tool_validation_secondary_succeeds
- Test_layout_parser.py Page Continuation
- TestContentShapeFallback
- Deterministic Financial Logic Principle
- Windows Runner Win32_window.h
- _build_messages
- Parser Column_mapper.py Infer
- Parsing Layout_parser.py Tables
- Test_layout_parser.py Match Headers
- Test_risk_framing.py Loan Exact
- Core Network Api_exceptions.dart
- CustomPainter
- Features Statement_upload Providers
- mock_categorizer
- Models User.py Objectid
- mock_categorizer
- Header Test_layout_parser.py Row
- _inject_processing_job
- Windows Flutter Plugin
- Analysis_options.yaml Analysis Options
- RiskContext
- Mongo Collection Schema.md
- Windows Runner Win32_window.h
- Windows Runner Win32_window.h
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
4. `UserOut` - 38 edges
5. `handle_chat_message()` - 38 edges
6. `extract_slots()` - 34 edges
7. `call_llm_with_fallback()` - 34 edges
8. `match_rule()` - 33 edges
9. `normalize_merchant()` - 32 edges
10. `aggregate_monthly()` - 31 edges

## Surprising Connections (you probably didn't know these)
- `_ocr_page()` --references--> `image`  [EXTRACTED]
  backend/app/parsing/layout_parser.py → docker-compose.yml
- `assess_risk_profile()` --uses--> `RiskToleranceValidationError`  [INFERRED]
  backend/app/api/routes/risk_profile.py → backend/app/ml/risk_profiler.py
- `TestLegacyMigrationAndRiskContext` --uses--> `RiskContext`  [INFERRED]
  backend/tests/test_risk_profiler.py → backend/app/ml/risk_framing.py
- `GroqFallbackProvider` --uses--> `LLMGatewayError`  [INFERRED]
  backend/app/ml/llm_fallback.py → backend/app/services/llm_gateway.py
- `handle_chat_message()` --uses--> `LLMGatewayError`  [INFERRED]
  backend/app/services/chat_service.py → backend/app/services/llm_gateway.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Financial Intelligence Processing Pipeline** — readme_statement_parsing_pipeline, readme_expense_categorization_pipeline, readme_financial_planning_engine, readme_loan_affordability_system, readme_risk_assessment_system [EXTRACTED 1.00]

## Communities (232 total, 106 thin omitted)

### Community 0 - "Test_rules.py Matches Merchant"
Cohesion: 0.06
Nodes (20): normalize_merchant(), match_rule(), test_existing_rules_regression(), test_new_merchant_keywords(), test_p2a_overrides_nothing_if_no_merchant(), test_regression_wdl_tfr_does_not_swallow_merchant(), test_wdl_tfr_rule(), TestAPYPension (+12 more)

### Community 1 - "Test_chat_tools.py Get Month"
Cohesion: 0.05
Nodes (27): get_monthly_summaries(), get_user_transactions(), get_category_transactions(), get_category_trend(), get_loan_schemes_tool(), get_max_safe_loan(), get_monthly_summary(), get_risk_profile() (+19 more)

### Community 3 - "Features Widgets Statement_upload"
Cohesion: 0.04
Nodes (38): _MiniStat, MonthDetailCard, build, compact, PartialMonthBadge, StatementResult, StatementTransaction, _FailureBody (+30 more)

### Community 4 - "Api Routes Analytics.py"
Cohesion: 0.07
Nodes (30): BudgetCapDeleteRequest, BudgetCapOut, BudgetCapRequest, BudgetCapsResponse, _build_monthly_history(), CategoryAnalysis, get_budget_caps(), get_runway() (+22 more)

### Community 5 - "logging"
Cohesion: 0.05
Nodes (23): FeesConfig, IdleCashConfig, LeakageConfig, OverspendConfig, RankerConfig, RepeatAnomalyConfig, SavingsConfig, SubscriptionConfig (+15 more)

### Community 6 - "Features Statement_upload Providers"
Cohesion: 0.04
Nodes (49): amount, build, _cancelPolling, category, CategoryTotal, categoryTotals, date, description (+41 more)

### Community 7 - "Api Routes Statements.py"
Cohesion: 0.06
Nodes (26): CategoryTotalOut, _create_job(), _fail_job(), FinancialSummaryResponse, get_history(), _get_job(), get_result(), get_status() (+18 more)

### Community 8 - "run_categorization.py"
Cohesion: 0.18
Nodes (9): _categorize(), ExpenseCategorizer, get_llm_fallback_provider(), PayeeLLMCache, dry_run(), categorize_dataframe(), test_groq(), test_cache_fallback_to_text() (+1 more)

### Community 9 - "Parsing Layout_parser.py Page"
Cohesion: 0.08
Nodes (19): _classify_text_blocks(), _flush_paragraph(), _cluster_words_into_rows(), _compute_body_font_size(), _extract_images(), _extract_page_number(), _extract_text_spans(), HeadingBlock (+11 more)

### Community 10 - "test_loan_recommendation_api.py"
Cohesion: 0.05
Nodes (7): TestAuthRequired, TestInsufficientData, TestSchemesEndpoint, TestWithData, TestWithRiskProfile, user_with_data(), user_with_data_and_profile()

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
Cohesion: 0.08
Nodes (17): format, formatINR, formatINRCompact, formatter, build, _buildLineSegments, _makeSegment, months (+9 more)

### Community 15 - "Test_llm_fallback.py Llm_fallback.py Fallback"
Cohesion: 0.16
Nodes (3): create_mock_response(), create_raw_mock_response(), TestGroqFallbackCategorize

### Community 16 - "Test_layout_parser.py Table Document"
Cohesion: 0.08
Nodes (7): parse_document(), TestDocumentSummary, TestErrorHandling, TestImageClassification, TestMixedDocumentPDF, TestPageNumberExtraction, TestPureTablePDF

### Community 17 - "Features Risk_profile Screens"
Cohesion: 0.08
Nodes (31): RiskProfile, riskProfileProvider, build, _buildComparisonSide, _buildDetailedFactorBreakdown, _buildDiscrepancyCallout, _buildFactorBar, _buildFinalScoreHero (+23 more)

### Community 18 - "Features Risk_profile Screens"
Cohesion: 0.06
Nodes (35): riskQuestionnaireProvider, _ageController, build, _buildBottomBar, _buildCurrentStepContent, _buildDependentsDropdown, _buildEmploymentTypeDropdown, _buildGoalCard (+27 more)

### Community 19 - "Agents Loan_based_recommendation_agent Loan_recommendation.py"
Cohesion: 0.16
Nodes (16): assess_loan(), CapacityScenario, EvidenceOut, _extract_user_financials(), FramingOut, get_all_loan_schemes(), get_loan_capacity(), get_loan_schemes() (+8 more)

### Community 20 - "Features Widgets Dashboard"
Cohesion: 0.08
Nodes (20): runwayDataProvider, spendTypeBreakdownProvider, amount, build, color, DiscretionarySpendDonutWidget, _LegendItem, text (+12 more)

### Community 21 - "Conftest.py Table Style"
Cohesion: 0.08
Nodes (16): amount_samples(), auth_headers(), client(), date_samples(), hdfc_expected_columns(), hdfc_table_rows(), icici_expected_columns(), icici_table_rows() (+8 more)

### Community 22 - "Features Risk_profile Models"
Cohesion: 0.06
Nodes (34): age, dependents, effectiveCategory, employmentType, employmentTypes, essentialExpenses, existingInvestments, fields (+26 more)

### Community 23 - "Features Screens Dart"
Cohesion: 0.05
Nodes (38): AppNavigationShell, _handleSignOut, authProvider, build, createState, dispose, _emailController, _formKey (+30 more)

### Community 24 - "Test_spending_analyzer.py Months History"
Cohesion: 0.09
Nodes (3): _agg_entry(), TestComputeBaseline, TestGenerateSummaryPayload

### Community 25 - "Intent_router.py Month Test_intent_router.py"
Cohesion: 0.12
Nodes (10): ExtractedSlots, format_month_name(), generate_suggestion_chips(), get_available_months(), get_latest_data_month(), Intent, IntentResult, _prev_month() (+2 more)

### Community 26 - "Test_risk_framing.py Framing Category"
Cohesion: 0.08
Nodes (4): get_loan_verdict_framing(), TestInsufficientDataFraming, TestLoanVerdictFramingAllCombinations, TestLoanVerdictFramingNoneFallback

### Community 27 - "Features Providers Loan_based_recommendation_agent"
Cohesion: 0.06
Nodes (23): authState, disclaimer, emi, fromJson, institution, interestRate, productName, reasonForRecommendation (+15 more)

### Community 28 - "Linux Runner My_application.cc"
Cohesion: 0.08
Nodes (14): fl_register_plugins(), main(), first_frame_cb(), my_application_activate(), my_application_class_init(), my_application_dispose(), my_application_init(), my_application_local_command_line() (+6 more)

### Community 29 - "Test_intent_router.py Months Average"
Cohesion: 0.17
Nodes (4): classify_intent(), extract_slots(), TestClassifyIntent, TestExtractSlots

### Community 30 - "test_savings_recommender_regression.py"
Cohesion: 0.06
Nodes (8): compute_monthly_summary(), _build_may_july_transactions(), _make_transfer(), _make_txn(), TestMayJulyIncomeStability, TestMayJulyRecurringObligationRegression, TestMayJulySavingsRateRegression, TestTransferLabelPreComputation

### Community 31 - "monthly_report_screen.dart"
Cohesion: 0.10
Nodes (16): ChatScreen, _ChatScreenState, monthlyReportJobProvider, monthlyReportProvider, null, result, uploadState, build (+8 more)

### Community 32 - "loans_screen.dart"
Cohesion: 0.12
Nodes (14): allSchemesProvider, build, _buildFilters, _buildLoansList, _buildSchemeCard, _buildSortControl, createState, _launchURL (+6 more)

### Community 33 - "Dart Features Screens"
Cohesion: 0.09
Nodes (4): build, navigationShell, _onGoBranch, authState

### Community 34 - "loan_assessment_screen.dart"
Cohesion: 0.10
Nodes (20): loanAssessmentProvider, _amountController, build, _buildAssessmentResult, _buildEvidenceExpansion, _buildFramingHint, _buildInfoCard, _buildInputForm (+12 more)

### Community 35 - "Features Loan_based_recommendation_agent Models"
Cohesion: 0.06
Nodes (28): annualInterestRate, CapacityScenario, disclaimer, disposableIncomeAfterLoan, emi, essentialExpense, evidence, EvidenceOut (+20 more)

### Community 36 - "Test_financial_planning.py Payee Should"
Cohesion: 0.11
Nodes (4): classify_transfer_payees(), _make_transfer_txn(), TestClassifyTransferPayees, TestRealDataRegression

### Community 37 - "Test_statement_parser.py Mapped Header"
Cohesion: 0.13
Nodes (4): detect_header(), TestColumnMappingHDFC, TestColumnMappingICICI, TestColumnMappingSBI

### Community 38 - "test_llm_gateway.py"
Cohesion: 0.13
Nodes (7): reset_client(), _make_api_status_error(), _make_internal_server_error(), mock_groq_client(), _reset_health_tracker(), TestFallbackOn413, TestFallbackOnServerError

### Community 39 - "llm_fallback.py"
Cohesion: 0.19
Nodes (6): GroqFallbackProvider, RateLimiter, get_chat_rate_limiter(), known_categories(), mock_env(), provider()

### Community 40 - "Pubspec.yaml Flutter Sdk"
Cohesion: 0.07
Nodes (28): dependencies, desktop_drop, dio, file_picker, fl_chart, flutter, flutter_riverpod, flutter_secure_storage (+20 more)

### Community 41 - "Features Advisor_chat Screens"
Cohesion: 0.08
Nodes (19): chatProvider, _anim, build, _buildAppBar, _buildBody, _buildPromptSuggestions, _buildScrollToBottomButton, _buildTypingIndicator (+11 more)

### Community 42 - "Api Routes Auth.py"
Cohesion: 0.07
Nodes (17): financial_overview(), login(), LoginRequest, LoginResponse, me(), register(), update_me(), UserUpdate (+9 more)

### Community 43 - "Response Chat_response_schema.py Chat"
Cohesion: 0.20
Nodes (10): build_clarification_response(), ChatResponseStructure, get_minimal_safe_structure(), KeyFigure, validate_chat_response(), test_get_minimal_safe_structure(), test_validate_chat_response_defaults(), test_validate_chat_response_drops_hallucinated_figures() (+2 more)

### Community 44 - "Parser Bank Bank_detector.py"
Cohesion: 0.18
Nodes (3): _normalize_header(), _score_header_row(), _join_text()

### Community 45 - "call_llm_with_fallback"
Cohesion: 0.11
Nodes (8): llm_health_status(), get_health_tracker(), _make_fake_response(), TestCooldownLogic, TestNearLimitSkipping, TestPrimarySuccess, TestSuccessResetsState, TestToolSupportGating

### Community 46 - "Test_statement_parser.py Transaction Parser"
Cohesion: 0.10
Nodes (6): _get_cell(), _is_skip_row(), parse_rows(), TestEndToEndParsing, TestMultiLineMerge, TestNonTransactionFiltering

### Community 48 - "run_categorization.py"
Cohesion: 0.20
Nodes (4): main(), load_and_validate(), main(), print_summary()

### Community 50 - "Test_layout_parser.py Reportlab Pdf"
Cohesion: 0.11
Nodes (6): image_test_pdf(), mixed_document_pdf(), page_number_pdf(), pure_table_pdf(), scanned_pdf(), tmp_dir()

### Community 51 - "aggregate_monthly"
Cohesion: 0.04
Nodes (13): detect_repeat_anomalies(), aggregate_monthly(), analyze_spending(), _classify_severity(), compute_baseline(), detect_overspending(), generate_summary_payload(), SpendingAnalyzerConfig (+5 more)

### Community 52 - "Features Advisor_chat Widgets"
Cohesion: 0.07
Nodes (29): _TypingDot, _TypingDotState, build, _buildContextPill, _buildInputCapsule, _buildLeadingIcon, _buildSendButton, _buildTextField (+21 more)

### Community 53 - "Api Routes Risk_profile.py"
Cohesion: 0.16
Nodes (15): FactorBreakdownOut, FactorScoresOut, FinancialDeclarationIn, get_my_risk_profile(), get_questionnaire(), GoalIn, GoalOut, QuestionnaireResponse (+7 more)

### Community 54 - "pytest"
Cohesion: 0.16
Nodes (6): enrich_categorized_transactions(), detect_transfer_type(), get_financial_role(), get_trust_tier(), test_enrich_categorized_transactions(), TestRuleMetadata

### Community 55 - "build_payee_profile"
Cohesion: 0.05
Nodes (14): build_pattern_summary_string(), build_payee_profile(), _format_day_pattern(), match_deterministic_pattern(), _parse_date(), PayeeProfile, _make_monthly_transactions(), _make_transactions() (+6 more)

### Community 56 - "Test_spending_chat_integration.py Spending Response"
Cohesion: 0.16
Nodes (9): _make_text_response(), _make_tool_call_response(), _make_txn(), mock_chat_deps(), test_category_specific_query(), test_drilldown_triggers_category_transactions(), test_insufficient_history_acknowledged(), test_no_flags_positive_confirmation() (+1 more)

### Community 57 - "Windows Runner Utils.cpp"
Cohesion: 0.13
Nodes (4): wWinMain(), CreateAndAttachConsole(), GetCommandLineArguments(), Utf8FromUtf16()

### Community 58 - "Dashboard Features Widgets"
Cohesion: 0.16
Nodes (11): dashboardMonthProvider, sankeyDataProvider, build, colorMap, context, data, _MonthSelector, paint (+3 more)

### Community 59 - "Features Financial_summary Providers"
Cohesion: 0.11
Nodes (15): completeMonthsProvider, financialSummaryProvider, monthlySummariesProvider, null, ref, uploadState, watch, badgeText (+7 more)

### Community 60 - "Test_layout_parser.py Detection Test_statement_parser.py"
Cohesion: 0.12
Nodes (3): detect_bank(), TestRegressionStatementParser, TestBankDetection

### Community 61 - "Test_transfer_resolution.py Recurring.py Transfer_resolution.py"
Cohesion: 0.13
Nodes (7): build_pattern_summaries(), detect_recurring(), is_generic_transfer_code(), resolve_unmatched_transactions(), test_integration_categorization_pipeline(), test_is_generic_transfer_code(), test_resolve_unmatched_transactions()

### Community 62 - "Test_chat_service.py Chat Response"
Cohesion: 0.17
Nodes (12): _get_recommendation_evidence(), handle_chat_message(), mock_chat_deps(), test_context_injection(), test_direct_reply(), test_handle_chat_message_drops_hallucinated_figures(), test_loop_cap(), test_multi_turn_history_persistence() (+4 more)

### Community 63 - "Windows Runner Win32_window.cpp"
Cohesion: 0.15
Nodes (8): EnableNonClientDpiScaling, Scale(), Win32Window::Win32Window(), WindowClassRegistrar, class_registered_, WindowClassRegistrar::GetWindowClass(), instance_, WindowClassRegistrar::UnregisterWindowClass()

### Community 64 - "Profile Features Providers"
Cohesion: 0.10
Nodes (20): _aggregateResults, _apiClient, copyWith, createdAt, cumulativeMonthly, error, errorMessage, filename (+12 more)

### Community 65 - "test_risk_profile_api.py"
Cohesion: 0.08
Nodes (6): TestAuthRequired, TestNewUserFlow, TestQuestionnaireEndpoint, TestUserWithFinancialHistory, TestValidation, user_with_financial_history()

### Community 66 - "Features Advisor_chat Widgets"
Cohesion: 0.09
Nodes (21): actionLabel, body, build, _buildAssistantBubble, _buildAvatar, _buildFollowUpQuestions, _buildSystemBubble, _buildUserBubble (+13 more)

### Community 67 - "_resolve_month"
Cohesion: 0.13
Nodes (8): _resolve_month(), test_overspending_right_now_resolves_to_latest_data_month(), test_resolve_month_last_month(), test_resolve_month_n_months_ago(), test_resolve_month_none(), test_resolve_month_this_month(), test_resolve_month_unrecognized_defaults(), test_resolve_month_yyyy_mm_passthrough()

### Community 68 - "Core Network Api_client.dart"
Cohesion: 0.11
Nodes (12): ApiClient, _AuthInterceptor, _dio, _extractDetail, instance, _LoggingInterceptor, _mapError, onError (+4 more)

### Community 69 - "Test_loan_affordability.py Loan Foir"
Cohesion: 0.14
Nodes (3): max_safe_loan_amount(), FOIR Loan Recommendation Subsystem, TestMaxSafeLoanAmount

### Community 70 - "dashed_border_painter.dart"
Cohesion: 0.13
Nodes (12): borderRadius, build, child, color, DashedBorderContainer, dashSpace, dashWidth, fillColor (+4 more)

### Community 71 - "security.py"
Cohesion: 0.07
Nodes (14): InvalidTokenError, TokenExpiredError, create_access_token(), decode_access_token(), get_current_user(), _get_expire_minutes(), _get_secret(), test_login_success() (+6 more)

### Community 72 - "Income Income_detection.py Monthly"
Cohesion: 0.23
Nodes (9): _build_result(), build_monthly_report(), classify_income(), compute_monthly_income_expenditure(), detect_recurring_income_sources(), test_build_monthly_report(), test_classify_income(), test_compute_monthly_income_expenditure() (+1 more)

### Community 73 - "Services Llm_gateway.py Tokens"
Cohesion: 0.16
Nodes (6): call_llm_with_fallback(), _estimate_tokens(), _get_groq_client(), recover_failed_generation(), _trim_messages_for_context(), TestTokenEstimation

### Community 74 - "test_chat_acceptance.py"
Cohesion: 0.11
Nodes (14): build_no_data_response(), average_monthly_spending(), compare_months_spending(), get_top_category_transactions(), format_month_label(), _make_txn(), seeded_txns(), test_analyze_spending_pattern_in_june() (+6 more)

### Community 75 - "Features Advisor_chat Providers"
Cohesion: 0.10
Nodes (17): activeRecommendationId, activeRecommendationTitle, _apiClient, _appendErrorMessage, ChatNotifier, ChatState, clearRecommendationContext, conversationId (+9 more)

### Community 76 - "Features Monthly_report Models"
Cohesion: 0.11
Nodes (18): avgAmount, confidence, dayOfMonthSpread, expenditureByCategory, fromJson, isPartialMonth, month, monthly (+10 more)

### Community 77 - "Test_statement_parser.py Balance Reconciliation"
Cohesion: 0.16
Nodes (3): ReconciliationWarning, reconcile(), TestReconciliation

### Community 78 - "Test_risk_framing.py Framing Surplus"
Cohesion: 0.13
Nodes (3): get_surplus_allocation_framing(), TestFramingTableCompleteness, TestSurplusAllocationFraming

### Community 79 - "Auth Features Providers"
Cohesion: 0.13
Nodes (16): _apiClient, AuthAuthenticated, AuthAuthenticating, AuthError, AuthNotifier, AuthState, AuthUnauthenticated, _initialize (+8 more)

### Community 80 - "dashboard_models.dart"
Cohesion: 0.12
Nodes (16): cashReserves, discretionary, fromJson, id, links, monthlyBurnRate, nodes, nonDiscretionary (+8 more)

### Community 81 - "compute_risk_capacity"
Cohesion: 0.16
Nodes (5): compute_risk_capacity(), _normalize_factor_direct(), _normalize_factor_inverse(), TestNormalizersAndBoundaries, TestRiskCapacityScoring

### Community 82 - "Windows Runner Flutter_window.h"
Cohesion: 0.12
Nodes (4): FlutterWindow, flutter_controller_, FlutterWindow::FlutterWindow(), project_

### Community 83 - "Main.py Mongo.py __init__.py"
Cohesion: 0.13
Nodes (6): setup_chat_indexes(), close_mongo_connection(), connect_to_mongo(), health_check(), lifespan(), validate_models_on_startup()

### Community 84 - "build_risk_profile"
Cohesion: 0.24
Nodes (4): blend_risk_scores(), build_risk_profile(), TestBuildRiskProfilePure, TestRiskBlendingAndMismatch

### Community 85 - "Rows Test_layout_parser.py Parsing"
Cohesion: 0.15
Nodes (4): generate_rows(), _rows_to_csv(), _rows_to_markdown(), TestTableSerialization

### Community 87 - "test_risk_profiler.py"
Cohesion: 0.18
Nodes (5): _build_fallback_explanation(), compute_goal_effective_category(), generate_risk_explanation(), _normalize_tolerance_score(), score_to_category()

### Community 88 - "Api Routes Chat.py"
Cohesion: 0.11
Nodes (14): ChatMessageContext, ChatMessageItem, ChatMessageRequest, ChatMessageResponse, ConversationResponse, get_conversation_history(), post_chat_message(), append_messages() (+6 more)

### Community 89 - "core.py"
Cohesion: 0.09
Nodes (7): get_fallback_table_settings(), get_table_settings(), parse_statement(), StatementParser, decrypt_pdf(), DecryptionError, ExtractionError

### Community 91 - "compute_monthly_summary"
Cohesion: 0.08
Nodes (3): _make_txn(), TestComputeMonthlySummary, TestDirectionAwareBuckets

### Community 92 - "Docker-compose.yml Ports Volumes"
Cohesion: 0.12
Nodes (15): build, depends_on, environment, ports, context, dockerfile, image, ports (+7 more)

### Community 94 - "month_detail_card.dart"
Cohesion: 0.05
Nodes (36): amount, _BucketEntry, build, _buildBucketRows, color, _formatMonthLabel, _friendlyBucketName, label (+28 more)

### Community 95 - "Test_statement_parser.py Amount Parser"
Cohesion: 0.21
Nodes (3): normalize_amount(), _has_valid_amount(), TestAmountNormalization

### Community 96 - "_validate_response"
Cohesion: 0.18
Nodes (3): LLMFallbackProvider, _validate_response(), TestValidateResponse

### Community 98 - "get_fallback_chain"
Cohesion: 0.21
Nodes (3): get_fallback_chain(), get_model_spec(), TestModelFallbackConfig

### Community 99 - "Core Constants Api_endpoints.dart"
Cohesion: 0.13
Nodes (13): ApiEndpoints, baseUrl, chatConversation, chatMessages, loanAssess, loanCapacity, riskAssess, riskMe (+5 more)

### Community 100 - "Core Theme Category_colors.dart"
Cohesion: 0.13
Nodes (12): allBuckets, allCategories, allPriorities, _bucketPalette, CategoryColors, forBucket, forCategory, forPriority (+4 more)

### Community 101 - "json"
Cohesion: 0.46
Nodes (4): build_scheme_list_block(), _call_llm_synthesis(), SynthesisOutput, synthesize_loan_schemes()

### Community 103 - "compute_transaction_id"
Cohesion: 0.39
Nodes (5): compute_transaction_id(), test_compute_transaction_id_amount_formatting(), test_compute_transaction_id_collision(), test_compute_transaction_id_determinism(), test_compute_transaction_id_fallback_to_normalized_text()

### Community 104 - "Test_statement_parser.py Date Parser"
Cohesion: 0.22
Nodes (3): parse_date(), _has_valid_date(), TestDateParsing

### Community 106 - "Test_spending_analysis_api.py Transactions Spending"
Cohesion: 0.14
Nodes (3): _seed_transactions(), TestSpendingSummaryEndpoint, _txn()

### Community 107 - "Test_statements_api.py Upload Returns"
Cohesion: 0.21
Nodes (7): test_upload_csv_result_has_correct_shape(), test_upload_invalid_extension_rejected(), test_upload_missing_columns_csv_sets_failed_status(), test_upload_too_large_rejected(), test_upload_valid_csv_returns_202_and_job_id(), _upload_csv(), test_upload_without_token_returns_401()

### Community 108 - "Api Routes Transactions.py"
Cohesion: 0.26
Nodes (5): categorize_transaction(), CategorizeRequest, CategorizeResponse, CorrectionRequest, submit_correction()

### Community 110 - "dashboard_provider.dart"
Cohesion: 0.25
Nodes (6): RunwayData, SankeyData, fromJson, month, now, result

### Community 111 - "risk_profile_repository.py"
Cohesion: 0.24
Nodes (4): _ensure_object_id(), normalize_legacy_profile_doc(), upsert_risk_profile(), TestLegacyMigrationAndRiskContext

### Community 112 - "Api Test_runway_api.py Anyio"
Cohesion: 0.18
Nodes (5): anyio_backend(), test_runway_api_burn(), test_runway_api_stable(), anyio_backend(), test_sankey_api()

### Community 113 - "chat_message.dart"
Cohesion: 0.15
Nodes (11): ChatMessage, content, followUpQuestions, fromJson, isAssistant, isSystem, isUser, role (+3 more)

### Community 114 - "Storage Core Secure_storage.dart"
Cohesion: 0.15
Nodes (10): _conversationIdKey, deleteConversationId, deleteToken, getConversationId, getToken, saveConversationId, saveToken, SecureStorage (+2 more)

### Community 115 - "Dart Chat Package"
Cohesion: 0.06
Nodes (15): build, FinancialAdvisorApp, AppTheme, dark, light, _textTheme, build, DashboardScreen (+7 more)

### Community 116 - "score_risk_tolerance"
Cohesion: 0.24
Nodes (3): RiskToleranceValidationError, score_risk_tolerance(), TestRiskToleranceScoring

### Community 119 - "Parser Table_extractor.py Tables"
Cohesion: 0.24
Nodes (4): extract_page_tables(), extract_tables_camelot(), extract_tables_pdfplumber(), _is_table_malformed()

### Community 121 - "ocr_handler.py"
Cohesion: 0.24
Nodes (3): _group_ocr_into_rows(), is_scanned_page(), ocr_page()

### Community 125 - "Features Statement_upload Widgets"
Cohesion: 0.20
Nodes (7): build, createState, dispose, initState, _stageIndex, _stages, _timer

### Community 126 - "_make_rate_limit_error"
Cohesion: 0.15
Nodes (4): _make_rate_limit_error(), TestAllModelsFail, TestFallbackCap, TestFallbackOn429

### Community 128 - "assess_risk_profile"
Cohesion: 0.29
Nodes (3): assess_risk_profile(), _extract_financial_inputs(), recompute_profile_from_statements()

### Community 129 - "os"
Cohesion: 0.10
Nodes (6): get_spend_type(), main(), debug_categorize(), run_backfill(), main(), parse_val()

### Community 130 - "Test_statements_auth.py User Auth"
Cohesion: 0.35
Nodes (6): _register_and_login(), test_history_pagination(), test_history_returns_only_own_uploads(), test_user_cannot_see_other_users_result(), test_user_cannot_see_other_users_status(), _upload_csv()

### Community 131 - "Web Manifest.json Color"
Cohesion: 0.18
Nodes (10): background_color, description, display, icons, name, orientation, prefer_related_applications, short_name (+2 more)

### Community 132 - "Windows Runner Win32_window.h"
Cohesion: 0.19
Nodes (4): Win32Window, child_content_, quit_on_close_, window_handle_

### Community 134 - "loan_scheme_card.dart"
Cohesion: 0.25
Nodes (5): build, _buildDetailRow, _launchUrl, LoanSchemeCard, scheme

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

### Community 162 - "Mongo Collection Schema.md"
Cohesion: 0.40
Nodes (4): Monthly Summaries Mongo Collection, Statements Mongo Collection, Transactions Mongo Collection, Users Mongo Collection

### Community 165 - "Windows Runner Win32_window.h"
Cohesion: 0.50
Nodes (3): Point, x, y

### Community 166 - "Windows Runner Win32_window.h"
Cohesion: 0.50
Nodes (3): Size, height, width

## Knowledge Gaps
- **653 isolated node(s):** `allBuckets`, `allCategories`, `allPriorities`, `_bucketPalette`, `CategoryColors` (+648 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1746 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **106 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `parse_document()` connect `Test_layout_parser.py Table Document` to `Parsing Layout_parser.py Pages`, `os`, `TestScannedPDF`, `Test_layout_parser.py Page Continuation`, `Parsing Layout_parser.py Page`, `Test_statements_api.py Upload Returns`, `Test_layout_parser.py Reportlab Pdf`, `core.py`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **What connects `allBuckets`, `allCategories`, `allPriorities` to the rest of the system?**
  _653 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Test_rules.py Matches Merchant` be split into smaller, more focused modules?**
  _Cohesion score 0.05555555555555555 - nodes in this community are weakly interconnected._
- **Why does `call_llm_with_fallback()` connect `Services Llm_gateway.py Tokens` to `get_fallback_chain`, `json`, `test_llm_gateway.py`, `llm_fallback.py`, `.test_primary_400_tool_validation_secondary_succeeds`, `call_llm_with_fallback`, `Test_llm_fallback.py Llm_fallback.py Fallback`, `test_risk_profiler.py`, `Api Routes Chat.py`, `_make_rate_limit_error`, `LLMGatewayError`, `Test_chat_service.py Chat Response`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Should `Test_chat_tools.py Get Month` be split into smaller, more focused modules?**
  _Cohesion score 0.053939714436805924 - nodes in this community are weakly interconnected._
- **Why does `detect_header()` connect `Test_statement_parser.py Mapped Header` to `TestContentShapeFallback`, `Parser Bank Bank_detector.py`, `Parser Column_mapper.py Infer`, `Test_statement_parser.py Transaction Parser`, `Test_layout_parser.py Reportlab Pdf`, `core.py`, `Test_layout_parser.py Detection Test_statement_parser.py`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Should `Features Widgets Statement_upload` be split into smaller, more focused modules?**
  _Cohesion score 0.041353383458646614 - nodes in this community are weakly interconnected._