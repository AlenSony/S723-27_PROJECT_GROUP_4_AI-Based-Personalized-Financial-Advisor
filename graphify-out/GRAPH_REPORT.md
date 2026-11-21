# Graph Report - financial-advisor  (2026-11-20)

## Corpus Check
- 377 files · ~226,651 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 65 file(s) not represented in the graph (top: (none) 10, .xcconfig 8, .xml 7)

## Summary
- 5500 nodes · 10325 edges · 292 communities (142 shown, 150 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 210 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `6a01cea1`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- normalize_merchant
- Test_chat_tools.py Get Month
- month_detail_card.dart
- detect_header
- UserOut
- handle_chat_message
- Features Statement_upload Providers
- DateTime?
- layout_parser.py
- investment_analysis_service.py
- Macos Runner Ios
- Features Risk_profile Models
- Core Constants App_colors.dart
- market_analysis.dart
- .categorize
- Test_layout_parser.py Table Document
- aggregate_monthly
- risk_questionnaire_screen.dart
- loan_recommendation.py
- cashflow_detail_screen.dart
- Conftest.py Table Style
- Features Risk_profile Models
- package:flutter/material.dart
- compute_allocation
- TestMayJulyRecurringObligationRegression
- Test_risk_framing.py Framing Category
- loan_recommendation_provider.dart
- Linux Runner My_application.cc
- typing
- pandas
- dashboard_service.py
- market_data_service.py
- recommendations.py
- signup_screen.dart
- Features Loan_based_recommendation_agent Models
- risk_profile_provider.dart
- extract_slots
- widget_shell.dart
- test_statements_auth.py
- Pubspec.yaml Flutter Sdk
- metric_card.dart
- get_database
- risk_profile_repository.py
- test_llm_gateway.py
- session_refresh_test.dart
- Test_loan_affordability.py Foir Caution
- TestDetectOverspending
- Services Llm_gateway.py Test_llm_gateway.py
- compute_investable_surplus
- List
- handle_chat_message
- chat_bubble.dart
- risk_profile_screen.dart
- build_payee_profile
- category_breakdown_view.dart
- analyze_spending
- dashboard_theme_tokens.dart
- core.py
- chat_input_bar.dart
- analysis_screen.dart
- _reset_health_tracker
- Windows Runner Win32_window.cpp
- drop_zone.dart
- compute_emi
- account_details_screen.dart
- compute_monthly_summary
- Core Network Api_client.dart
- test_rules.py
- test_scheme_affordability.py
- test_dashboard_api.py
- test_chat_acceptance.py
- combined_monthly_history_screen.dart
- auth_provider.dart
- Features Monthly_report Models
- pytest
- asyncio
- chat_provider.dart
- dashboard_models.dart
- TestNewUserFlow
- Windows Runner Flutter_window.h
- generate_recommendations
- upsert_transactions
- extract_payee_id
- get_risk_profile
- dashboard_screen.dart
- compute_emi
- ExplainedSavingsResult
- category.py
- Docker-compose.yml Ports Volumes
- recommendations.dart
- compute_opportunity_score
- re
- Parsing Layout_parser.py Pages
- chat.py
- Core Constants Api_endpoints.dart
- category_colors.dart
- re
- build_monthly_report
- transaction_review_screen.dart
- market_analysis_provider.dart
- frontend
- TestSpendingSummaryEndpoint
- main.py
- LaunchImage.imageset/README.md
- dashboard_provider.dart
- test_transaction_id.py
- chat_message.dart
- assess_suitability
- risk_profile.py
- compute_monthly_summary
- os
- loan_assessment_screen.dart
- Test_layout_parser.py Cells Empty
- run_categorization.py
- test_market_analysis.py
- test_investment_chat.py
- test_loan_recommendation_api.py
- Web Manifest.json Color
- Win32Window
- test_risk_profiler.py
- category_transactions_screen.dart
- resolve_month_name
- split_debit_credit
- risk_framing.py
- ocr_handler.py
- compute_risk_capacity
- loans_screen.dart
- YFinanceProvider
- Core Network Api_exceptions.dart
- recommendation_engine.py
- TestBudgetCapEndpoints
- security.py
- llm_fallback.py
- ticker_detail_screen.dart
- score_risk_tolerance
- risk_recommendation_refresh_test.dart
- _ScanCache
- Analysis_options.yaml Analysis Options
- PyObjectId
- apiClientProvider
- get_fallback_chain
- _validate_response
- _build_messages
- Mongo Collection Schema.md
- currency_formatter.dart
- Mainactivity Android Kotlin
- _rank_candidates
- Risk Agent Agents
- Parser Parser.c Statement
- asyncio
- StatelessWidget
- Financial Planning Bucket
- Chat Conversations Mongo
- User Payee Profiles
- User Risk Profiles
- TestMarketAnalysisAPI
- TestLoanMathRegression
- chat_service.py
- package:flutter_riverpod/flutter_riverpod.dart
- test_statement_parser.py
- package:flutter/material.dart
- pytest
- statements.py
- Point
- test_statements_api.py
- _trim_messages_for_context
- emergency_fund_months
- windows/flutter/generated_plugin_registrant.cc
- TestRecommendationsAPI
- smoke_test_investment_chat.py
- .MessageHandler
- classify_market_regime
- TestInterestCreditSuffixFix
- Market Regime (v2) & Opportunity Score (v1.1) Backtest Report
- TestSpendingHistoryEndpoint
- TestFramingTableCompleteness
- Size
- _load_universe_file

## God Nodes (most connected - your core abstractions)
1. `get_database()` - 64 edges
2. `UserOut` - 61 edges
3. `normalize_merchant()` - 48 edges
4. `match_rule()` - 47 edges
5. `detect_header()` - 46 edges
6. `handle_chat_message()` - 43 edges
7. `get_user_transactions()` - 42 edges
8. `parse_document()` - 39 edges
9. `extract_slots()` - 38 edges
10. `call_llm_with_fallback()` - 36 edges

## Surprising Connections (you probably didn't know these)
- `TestPhase1Correctness` --uses--> `DataQuality`  [INFERRED]
  backend/tests/test_market_analysis.py → backend/app/models/market_analysis.py
- `_ScanCache` --uses--> `ScanStatus`  [INFERRED]
  backend/app/services/investment_analysis_service.py → backend/app/models/market_analysis.py
- `_analyse_single_ticker()` --uses--> `ProviderUnavailableError`  [INFERRED]
  backend/app/services/investment_analysis_service.py → backend/app/services/market_data_service.py
- `get_price_history()` --uses--> `ProviderUnavailableError`  [INFERRED]
  backend/app/services/investment_analysis_service.py → backend/app/services/market_data_service.py
- `TestPhase1Correctness` --uses--> `YFinanceProvider`  [INFERRED]
  backend/tests/test_market_analysis.py → backend/app/services/market_data_service.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Financial Intelligence Processing Pipeline** — readme_statement_parsing_pipeline, readme_expense_categorization_pipeline, readme_financial_planning_engine, readme_loan_affordability_system, readme_risk_assessment_system [EXTRACTED 1.00]

## Communities (292 total, 150 thin omitted)

### Community 0 - "normalize_merchant"
Cohesion: 0.11
Nodes (19): normalize_merchant(), match_rule(), test_atm_maintenance_charge_is_a_bank_fee(), test_atm_withdrawal_remains_a_cash_withdrawal(), test_cash_deposit_narrations(), test_dining_reference_in_transfer_memo_does_not_classify_the_payee(), test_education_institutions_take_precedence_over_transfer(), test_explicit_credit_labels_and_upi_debit_categories_still_match() (+11 more)

### Community 1 - "Test_chat_tools.py Get Month"
Cohesion: 0.06
Nodes (27): get_category_transactions(), get_monthly_summary(), get_spending_analysis(), _resolve_month(), strip_user_id_from_schema(), test_overspending_right_now_resolves_to_latest_data_month(), _make_txn(), test_all_registered_tools_exclude_user_id() (+19 more)

### Community 2 - "month_detail_card.dart"
Cohesion: 0.04
Nodes (43): build, _buildDetailRow, _launchUrl, LoanSchemeCard, scheme, amount, _BucketEntry, build (+35 more)

### Community 3 - "detect_header"
Cohesion: 0.05
Nodes (11): detect_header(), _get_cell(), _is_skip_row(), parse_rows(), TestRegressionStatementParser, TestColumnMappingHDFC, TestColumnMappingICICI, TestColumnMappingSBI (+3 more)

### Community 4 - "UserOut"
Cohesion: 0.04
Nodes (50): BudgetCapDeleteRequest, BudgetCapOut, BudgetCapRequest, BudgetCapsResponse, CategoryAnalysis, get_budget_caps(), get_sankey(), get_spending_history() (+42 more)

### Community 5 - "handle_chat_message"
Cohesion: 0.17
Nodes (9): _make_text_response(), _make_tool_call_response(), _make_txn(), mock_chat_deps(), test_category_specific_query(), test_drilldown_triggers_category_transactions(), test_insufficient_history_acknowledged(), test_no_flags_positive_confirmation() (+1 more)

### Community 6 - "Features Statement_upload Providers"
Cohesion: 0.04
Nodes (55): accountLabel, amount, _cancelPolling, category, CategoryTotal, categoryTotals, date, description (+47 more)

### Community 8 - "DateTime?"
Cohesion: 0.07
Nodes (34): get_dashboard_cashflow(), get_dashboard_summary(), _get_dashboard_summary(), analysis_and_transactions(), get_monthly_summaries(), recompute_monthly_summaries(), shared_transaction_read(), transaction_read_scope() (+26 more)

### Community 9 - "layout_parser.py"
Cohesion: 0.04
Nodes (31): _classify_text_blocks(), _flush_paragraph(), _cluster_words_into_rows(), _compute_body_font_size(), _extract_images(), _extract_page_number(), _extract_page_tables(), _extract_tables_camelot() (+23 more)

### Community 10 - "investment_analysis_service.py"
Cohesion: 0.04
Nodes (53): compare_candidates(), get_market_overview(), get_ticker_analysis(), list_candidates(), _require_scan_data_async(), scan_status(), trigger_scan(), load_latest_scan_snapshot() (+45 more)

### Community 11 - "Macos Runner Ios"
Cohesion: 0.06
Nodes (16): Cocoa, desktop_drop, Flutter, flutter_secure_storage_darwin, FlutterMacOS, Foundation, AppDelegate, SceneDelegate (+8 more)

### Community 12 - "Features Risk_profile Models"
Cohesion: 0.05
Nodes (40): bindingConstraint, capacityCategory, capacityScore, computedAt, confidence, dataSource, debtBurden, debtRatio (+32 more)

### Community 13 - "Core Constants App_colors.dart"
Cohesion: 0.05
Nodes (38): accent, AppColors, background, backgroundDark, backgroundLight, border, borderDark, borderLight (+30 more)

### Community 14 - "market_analysis.dart"
Cohesion: 0.02
Nodes (113): aboveSma20, aboveSma200, aboveSma50, adjustedClose, analysisTimestamp, benchmark, BenchmarkInfo, CandidateListResponse (+105 more)

### Community 15 - ".categorize"
Cohesion: 0.13
Nodes (4): create_mock_response(), create_raw_mock_response(), test_upi_fallback_requires_memo_evidence(), TestGroqFallbackCategorize

### Community 16 - "Test_layout_parser.py Table Document"
Cohesion: 0.07
Nodes (7): parse_document(), TestDocumentSummary, TestErrorHandling, TestImageClassification, TestMixedDocumentPDF, TestPageNumberExtraction, TestPureTablePDF

### Community 17 - "aggregate_monthly"
Cohesion: 0.08
Nodes (9): aggregate_monthly(), analyze_spending(), _classify_severity(), generate_summary_payload(), SpendingAnalyzerConfig, _build_history(), TestAggregateMonthly, TestAnalyzeSpending (+1 more)

### Community 18 - "risk_questionnaire_screen.dart"
Cohesion: 0.05
Nodes (38): riskQuestionnaireProvider, _ageController, _answers, build, _buildBottomBar, _buildCurrentStepContent, _buildDependentsDropdown, _buildEmploymentTypeDropdown (+30 more)

### Community 19 - "loan_recommendation.py"
Cohesion: 0.12
Nodes (25): assess_loan(), CapacityScenario, CatalogueScheme, EvidenceOut, _extract_user_financials(), FramingOut, _get_affordable_scheme_result(), get_all_loan_schemes() (+17 more)

### Community 20 - "cashflow_detail_screen.dart"
Cohesion: 0.12
Nodes (9): DashboardCashflowData, SankeyData, _buildContent, colorMap, context, data, paint, _SankeyChart (+1 more)

### Community 21 - "Conftest.py Table Style"
Cohesion: 0.08
Nodes (17): amount_samples(), auth_headers(), client(), date_samples(), hdfc_expected_columns(), hdfc_table_rows(), icici_expected_columns(), icici_table_rows() (+9 more)

### Community 22 - "Features Risk_profile Models"
Cohesion: 0.06
Nodes (34): age, dependents, effectiveCategory, employmentType, employmentTypes, essentialExpenses, existingInvestments, fields (+26 more)

### Community 23 - "package:flutter/material.dart"
Cohesion: 0.06
Nodes (7): build, FinancialAdvisorApp, refresh, refreshNotifier, router, routerProvider, _RouterRefreshNotifier

### Community 24 - "compute_allocation"
Cohesion: 0.16
Nodes (4): _apply_regime_modifier(), compute_allocation(), _normalize_to_100(), TestPortfolioEngine

### Community 26 - "Test_risk_framing.py Framing Category"
Cohesion: 0.08
Nodes (4): get_loan_verdict_framing(), TestInsufficientDataFraming, TestLoanVerdictFramingAllCombinations, TestLoanVerdictFramingNoneFallback

### Community 27 - "loan_recommendation_provider.dart"
Cohesion: 0.08
Nodes (23): authState, disclaimer, emi, fromJson, institution, interestRate, processingFeeAmount, processingFeeMissing (+15 more)

### Community 28 - "Linux Runner My_application.cc"
Cohesion: 0.09
Nodes (14): fl_register_plugins(), main(), first_frame_cb(), my_application_activate(), my_application_class_init(), my_application_dispose(), my_application_init(), my_application_local_command_line() (+6 more)

### Community 29 - "typing"
Cohesion: 0.05
Nodes (21): FeesConfig, IdleCashConfig, LeakageConfig, OverspendConfig, RankerConfig, RepeatAnomalyConfig, SavingsConfig, SubscriptionConfig (+13 more)

### Community 31 - "dashboard_service.py"
Cohesion: 0.07
Nodes (50): AlertItem, AlertsFeedWidget, CashflowLink, CashflowNode, CategoryComparison, CategoryVsAverageWidget, DebtLoadWidget, EmergencyFundWidget (+42 more)

### Community 32 - "market_data_service.py"
Cohesion: 0.05
Nodes (17): DemoMarketDataProvider, _get_demo_history(), get_last_nse_close(), get_next_nse_close(), get_nse_holidays(), get_supported_demo_symbols(), is_data_stale(), is_nse_market_open() (+9 more)

### Community 33 - "recommendations.py"
Cohesion: 0.13
Nodes (9): get_personalized_recommendations(), AllocationBucket, AllocationInfo, FramingInfo, NonEquityGuidance, PersonalizedRecommendationResponse, RecommendationCandidate, RegimeInfo (+1 more)

### Community 34 - "signup_screen.dart"
Cohesion: 0.08
Nodes (25): _handleSignOut, authProvider, build, createState, dispose, _emailController, _formKey, LoginScreen (+17 more)

### Community 35 - "Features Loan_based_recommendation_agent Models"
Cohesion: 0.06
Nodes (29): annualInterestRate, CapacityScenario, disclaimer, disposableIncomeAfterLoan, emi, essentialExpense, evidence, EvidenceOut (+21 more)

### Community 36 - "risk_profile_provider.dart"
Cohesion: 0.12
Nodes (11): client, loadProfile, _loadRequest, ref, response, riskProfileHttpClientProvider, RiskProfileNotifier, submitAssessment (+3 more)

### Community 37 - "extract_slots"
Cohesion: 0.17
Nodes (4): classify_intent(), extract_slots(), TestClassifyIntent, TestExtractSlots

### Community 38 - "widget_shell.dart"
Cohesion: 0.04
Nodes (51): action, build, padding, SectionHeader, subtitle, title, backgroundColor, build (+43 more)

### Community 39 - "test_statements_auth.py"
Cohesion: 0.19
Nodes (9): mock_categorizer(), mock_llm_provider(), _register_and_login(), test_history_pagination(), test_history_returns_only_own_uploads(), test_upload_without_token_returns_401(), test_user_cannot_see_other_users_result(), test_user_cannot_see_other_users_status() (+1 more)

### Community 40 - "Pubspec.yaml Flutter Sdk"
Cohesion: 0.07
Nodes (29): dependencies, desktop_drop, dio, file_picker, fl_chart, flutter, flutter_riverpod, flutter_secure_storage (+21 more)

### Community 42 - "metric_card.dart"
Cohesion: 0.04
Nodes (37): action, BottomSheetPanel, build, child, subtitle, title, backgroundColor, build (+29 more)

### Community 43 - "get_database"
Cohesion: 0.10
Nodes (23): get_database(), _cache_filter(), delete_user_budget_cap(), get_spending_analysis(), get_spending_analysis_history(), get_spending_analysis_revision(), get_user_budget_caps(), invalidate_spending_analysis() (+15 more)

### Community 44 - "risk_profile_repository.py"
Cohesion: 0.15
Nodes (11): normalize_legacy_profile_doc(), month_index(), planning_guidance(), recent_statement_months(), anyio_backend(), summary(), test_evidence_window_skips_partial_future_duplicate_and_invalid_months(), test_guidance_reflects_cash_flow_goals_and_confidence() (+3 more)

### Community 45 - "test_llm_gateway.py"
Cohesion: 0.06
Nodes (19): call_llm_with_fallback(), get_health_tracker(), LLMGatewayError, _make_api_status_error(), _make_fake_response(), _make_internal_server_error(), _make_rate_limit_error(), _make_tool_validation_error() (+11 more)

### Community 46 - "session_refresh_test.dart"
Cohesion: 0.05
Nodes (23): api, calls, container, correctedCredit, email, login, main, noSuchMethod (+15 more)

### Community 47 - "Test_loan_affordability.py Foir Caution"
Cohesion: 0.10
Nodes (3): assess_loan_affordability(), FOIR Loan Recommendation Subsystem, TestAssessLoanAffordability

### Community 49 - "Services Llm_gateway.py Test_llm_gateway.py"
Cohesion: 0.16
Nodes (3): _locked_health(), ModelHealthTracker, TestModelHealthTracker

### Community 50 - "compute_investable_surplus"
Cohesion: 0.19
Nodes (5): _average_complete_months(), _compute_emergency_coverage(), compute_investable_surplus(), _make_summary(), TestSurplusCalculator

### Community 51 - "List"
Cohesion: 0.04
Nodes (46): absVal, format, formatINR, formatINRCompact, formatPriceAxis, formatter, prefix, sign (+38 more)

### Community 52 - "handle_chat_message"
Cohesion: 0.20
Nodes (12): handle_chat_message(), test_context_injection(), test_direct_reply(), test_handle_chat_message_drops_hallucinated_figures(), test_loop_cap(), test_multi_turn_history_persistence(), test_rate_limit_error_handling(), test_routing_and_multiple_real_tools_share_one_history_read_per_turn() (+4 more)

### Community 53 - "chat_bubble.dart"
Cohesion: 0.07
Nodes (25): actionLabel, body, build, _buildAssistantMessage, _buildMessageLabel, _buildUserMessage, ChatAdvisorMark, ChatBubble (+17 more)

### Community 54 - "risk_profile_screen.dart"
Cohesion: 0.08
Nodes (32): _buildFramingHint, RiskProfile, riskProfileProvider, build, _buildComparisonSide, _buildDetailedFactorBreakdown, _buildDiscrepancyCallout, _buildFactorBar (+24 more)

### Community 55 - "build_payee_profile"
Cohesion: 0.05
Nodes (14): build_pattern_summary_string(), build_payee_profile(), _format_day_pattern(), match_deterministic_pattern(), _parse_date(), PayeeProfile, _make_monthly_transactions(), _make_transactions() (+6 more)

### Community 56 - "category_breakdown_view.dart"
Cohesion: 0.04
Nodes (32): AppNavigationShell, build, navigationShell, _onGoBranch, _TickerDetailBody, profileProvider, build, _buildFailureBody (+24 more)

### Community 57 - "analyze_spending"
Cohesion: 0.09
Nodes (5): detect_repeat_anomalies(), compute_baseline(), _agg_entry(), TestComputeBaseline, TestGenerateSummaryPayload

### Community 58 - "dashboard_theme_tokens.dart"
Cohesion: 0.05
Nodes (36): accentYellow, background, bodyMedium, bodySmall, border, cardRadius, copyWith, dark (+28 more)

### Community 59 - "core.py"
Cohesion: 0.06
Nodes (10): detect_bank(), get_fallback_table_settings(), get_table_settings(), main(), parse_statement(), StatementParser, decrypt_pdf(), DecryptionError (+2 more)

### Community 60 - "chat_input_bar.dart"
Cohesion: 0.05
Nodes (43): _SkeletonBox, _SkeletonBoxState, build, _buildContextRow, _buildTextField, ChatInputBar, _ChatInputBarState, _controller (+35 more)

### Community 61 - "analysis_screen.dart"
Cohesion: 0.03
Nodes (57): candidateFiltersProvider, candidatesProvider, comparisonProvider, marketOverviewProvider, marketRefreshProvider, recommendationsProvider, active, AnalysisScreen (+49 more)

### Community 62 - "_reset_health_tracker"
Cohesion: 0.29
Nodes (3): reset_client(), mock_groq_client(), _reset_health_tracker()

### Community 63 - "Windows Runner Win32_window.cpp"
Cohesion: 0.14
Nodes (8): EnableNonClientDpiScaling, Scale(), Win32Window::Win32Window(), WindowClassRegistrar, class_registered_, WindowClassRegistrar::GetWindowClass(), instance_, WindowClassRegistrar::UnregisterWindowClass()

### Community 64 - "drop_zone.dart"
Cohesion: 0.11
Nodes (12): createState, _DropTarget, file, _FormatPill, _formatSize, _isDragging, label, onCategorize (+4 more)

### Community 66 - "account_details_screen.dart"
Cohesion: 0.12
Nodes (15): AccountDetailsScreen, _AccountDetailsState, build, _busy, _confirmRemoval, createState, dispose, _email (+7 more)

### Community 67 - "compute_monthly_summary"
Cohesion: 0.04
Nodes (18): FinancialSummaryResponse, _process_statement(), get_payee_profiles(), recompute_payee_profiles(), enrich_categorized_transactions(), bucket_for_transaction(), build_financial_summary(), classify_transfer_payees() (+10 more)

### Community 68 - "Core Network Api_client.dart"
Cohesion: 0.10
Nodes (14): ApiClient, _AuthInterceptor, delete, _dio, _extractDetail, instance, _LoggingInterceptor, _mapError (+6 more)

### Community 69 - "test_rules.py"
Cohesion: 0.07
Nodes (13): test_existing_rules_regression(), test_new_merchant_keywords(), test_p2a_overrides_nothing_if_no_merchant(), test_wdl_tfr_rule(), TestAPYPension, TestATMRuleSplitNonRegression, TestBHIMRecharge, TestGooglePlaySubscriptions (+5 more)

### Community 70 - "test_scheme_affordability.py"
Cohesion: 0.17
Nodes (13): affordable_schemes(), _nonnegative_number(), _processing_fee_amount(), anyio_backend(), financials(), scheme(), test_api_catalog_and_direct_chat_tool_share_affordability_gate(), test_fee_changes_ranking_and_missing_fee_goes_last() (+5 more)

### Community 71 - "test_dashboard_api.py"
Cohesion: 0.15
Nodes (4): anyio_backend(), test_dashboard_consumes_persisted_amount_and_direction(), test_dashboard_summary_with_mocked_data(), test_emergency_reserves_use_owned_statement_or_declared_liquidity()

### Community 73 - "test_chat_acceptance.py"
Cohesion: 0.07
Nodes (21): average_monthly_spending(), compare_months_spending(), get_top_category_transactions(), ExtractedSlots, format_month_label(), format_month_name(), generate_suggestion_chips(), get_latest_data_month() (+13 more)

### Community 74 - "combined_monthly_history_screen.dart"
Cohesion: 0.06
Nodes (27): amount, _AmountLine, build, createState, date, label, monthLabel, result (+19 more)

### Community 75 - "auth_provider.dart"
Cohesion: 0.10
Nodes (21): _apiClient, AuthAuthenticated, AuthAuthenticating, AuthError, AuthNotifier, AuthState, AuthUnauthenticated, deleteAccount (+13 more)

### Community 76 - "Features Monthly_report Models"
Cohesion: 0.11
Nodes (18): avgAmount, confidence, dayOfMonthSpread, expenditureByCategory, fromJson, isPartialMonth, month, monthly (+10 more)

### Community 77 - "pytest"
Cohesion: 0.07
Nodes (10): _detect_table_header_row(), _headers_match(), image_test_pdf(), mixed_document_pdf(), page_number_pdf(), pure_table_pdf(), scanned_pdf(), TestHeaderMatching (+2 more)

### Community 78 - "asyncio"
Cohesion: 0.08
Nodes (11): _extract_financial_inputs(), recompute_profile_from_statements(), mock_risk_explanation(), test_declared_liquidity_uses_statement_essentials_and_obligations(), test_investment_contributions_are_not_emergency_reserves(), test_recomputation_keeps_attitude_answers_and_reassessment_date(), TestAuthRequired, TestQuestionnaireEndpoint (+3 more)

### Community 79 - "chat_provider.dart"
Cohesion: 0.04
Nodes (43): _conversationIdKey, deleteConversationId, deleteToken, getConversationId, getToken, saveConversationId, saveToken, SecureStorage (+35 more)

### Community 80 - "dashboard_models.dart"
Cohesion: 0.02
Nodes (101): action, activeDebtCount, AlertItemData, alerts, AlertsFeedData, amount, avgAmount3m, basis (+93 more)

### Community 82 - "Windows Runner Flutter_window.h"
Cohesion: 0.11
Nodes (4): FlutterWindow, flutter_controller_, FlutterWindow::FlutterWindow(), project_

### Community 83 - "generate_recommendations"
Cohesion: 0.25
Nodes (5): generate_recommendations(), _profile_constraints(), _make_candidate(), _make_sample_summary(), TestRecommendationEngine

### Community 84 - "upsert_transactions"
Cohesion: 0.10
Nodes (18): migrate_transaction_ids(), get_transactions_by_job_id(), upsert_transactions(), assign_transaction_ids(), main(), anyio_backend(), legacy_record(), test_dry_run_does_not_change_records() (+10 more)

### Community 86 - "get_risk_profile"
Cohesion: 0.33
Nodes (3): get_risk_profile(), test_get_risk_profile_insufficient_data(), test_get_risk_profile_with_data()

### Community 87 - "dashboard_screen.dart"
Cohesion: 0.08
Nodes (23): cumulativeReportProvider, amount, build, count, createState, _CumulativeOverview, _CumulativeOverviewState, DashboardScreen (+15 more)

### Community 92 - "Docker-compose.yml Ports Volumes"
Cohesion: 0.12
Nodes (15): build, depends_on, environment, ports, context, dockerfile, image, ports (+7 more)

### Community 93 - "recommendations.dart"
Cohesion: 0.04
Nodes (55): allocation, AllocationBucket, allocationForBucketPct, AllocationInfo, allocations, assetClass, assetClassBucket, confidence (+47 more)

### Community 94 - "compute_opportunity_score"
Cohesion: 0.09
Nodes (17): _clamp(), classify_risk_level(), compute_opportunity_score(), _is_financial_sector(), _normalise_dividend_yield(), _normalise_drawdown(), _normalise_growth(), _normalise_pe() (+9 more)

### Community 95 - "re"
Cohesion: 0.07
Nodes (9): normalize_amount(), parse_date(), ColumnMap, _infer_columns_from_content(), _normalize_header(), _has_valid_amount(), _join_text(), TestAmountNormalization (+1 more)

### Community 98 - "chat.py"
Cohesion: 0.11
Nodes (13): ChatMessageContext, ChatMessageItem, ChatMessageRequest, ChatMessageResponse, ConversationResponse, get_conversation_history(), post_chat_message(), append_messages() (+5 more)

### Community 99 - "Core Constants Api_endpoints.dart"
Cohesion: 0.08
Nodes (23): ApiEndpoints, baseUrl, chatConversation, chatMessages, dashboardCashflow, dashboardSummary, loanAssess, loanCapacity (+15 more)

### Community 100 - "category_colors.dart"
Cohesion: 0.13
Nodes (12): allBuckets, allCategories, allPriorities, _bucketPalette, CategoryColors, forBucket, forCategory, forPriority (+4 more)

### Community 101 - "re"
Cohesion: 0.13
Nodes (7): build_pattern_summaries(), detect_recurring(), is_generic_transfer_code(), resolve_unmatched_transactions(), test_integration_categorization_pipeline(), test_is_generic_transfer_code(), test_resolve_unmatched_transactions()

### Community 102 - "build_monthly_report"
Cohesion: 0.23
Nodes (9): get_category_trend(), build_monthly_report(), classify_income(), compute_monthly_income_expenditure(), detect_recurring_income_sources(), test_build_monthly_report(), test_classify_income(), test_compute_monthly_income_expenditure() (+1 more)

### Community 103 - "transaction_review_screen.dart"
Cohesion: 0.07
Nodes (26): build, _busy, createState, _currentCategory, _data, _drafts, _fetchPage, initState (+18 more)

### Community 104 - "market_analysis_provider.dart"
Cohesion: 0.04
Nodes (50): canAdd, canCompare, CandidateFilters, clearComparison, comparison, ComparisonNotifier, ComparisonState, ComparisonStateX (+42 more)

### Community 106 - "TestSpendingSummaryEndpoint"
Cohesion: 0.14
Nodes (3): _seed_transactions(), TestSpendingSummaryEndpoint, _txn()

### Community 108 - "main.py"
Cohesion: 0.09
Nodes (8): setup_chat_indexes(), close_mongo_connection(), connect_to_mongo(), health_check(), lifespan(), llm_health_status(), stop_background_scan_loop(), validate_models_on_startup()

### Community 110 - "dashboard_provider.dart"
Cohesion: 0.13
Nodes (15): DashboardSummaryData, dashboardCashflowProvider, dashboardMonthProvider, dashboardSummaryProvider, data, endpoint, fromJson, month (+7 more)

### Community 111 - "test_transaction_id.py"
Cohesion: 0.28
Nodes (11): compute_transaction_id(), compute_transaction_id(), test_compute_transaction_id_amount_formatting(), test_compute_transaction_id_collision(), test_compute_transaction_id_determinism(), test_compute_transaction_id_fallback_to_normalized_text(), test_delimiter_characters_cannot_shift_field_boundaries(), test_distinct_references_to_same_payee_do_not_collapse() (+3 more)

### Community 112 - "chat_message.dart"
Cohesion: 0.11
Nodes (15): ChatMessage, content, followUpQuestions, fromJson, isAssistant, isSystem, isUser, role (+7 more)

### Community 116 - "assess_suitability"
Cohesion: 0.16
Nodes (4): assess_suitability(), batch_assess_suitability(), _generate_notes(), TestSuitabilityEngine

### Community 117 - "risk_profile.py"
Cohesion: 0.14
Nodes (16): assess_risk_profile(), FactorBreakdownOut, FactorScoresOut, FinancialDeclarationIn, get_my_risk_profile(), get_questionnaire(), GoalIn, GoalOut (+8 more)

### Community 118 - "compute_monthly_summary"
Cohesion: 0.06
Nodes (9): compute_monthly_summary(), _make_txn(), TestComputeMonthlySummary, TestDirectionAwareBuckets, _build_may_july_transactions(), _make_transfer(), _make_txn(), TestMayJulyIncomeStability (+1 more)

### Community 119 - "os"
Cohesion: 0.11
Nodes (7): generate_rows(), extract_page_tables(), extract_tables_camelot(), extract_tables_pdfplumber(), _is_table_malformed(), main(), parse_val()

### Community 120 - "loan_assessment_screen.dart"
Cohesion: 0.11
Nodes (19): loanAssessmentProvider, _amountController, build, _buildAssessmentResult, _buildEvidenceExpansion, _buildInfoCard, _buildInputForm, _buildInputIcon (+11 more)

### Community 124 - "run_categorization.py"
Cohesion: 0.12
Nodes (12): _categorize(), ExpenseCategorizer, get_llm_fallback_provider(), PayeeLLMCache, dry_run(), categorize_dataframe(), load_and_validate(), main() (+4 more)

### Community 125 - "test_market_analysis.py"
Cohesion: 0.06
Nodes (16): compute_all_indicators(), compute_annualised_volatility(), compute_period_return(), compute_rsi(), compute_sma(), _is_likely_split(), _is_valid_price(), validate_price_bars() (+8 more)

### Community 127 - "test_investment_chat.py"
Cohesion: 0.11
Nodes (23): run_investment_agent(), get_investment_recommendations(), build_investment_chat_response(), build_investment_tool_result(), InvestmentFilters, _sector(), test_get_conversation_excludes_internal_roles(), test_get_conversation_not_found() (+15 more)

### Community 128 - "test_loan_recommendation_api.py"
Cohesion: 0.05
Nodes (8): test_legacy_months_use_confirmed_income_and_count_emis_once(), TestAuthRequired, TestInsufficientData, TestSchemesEndpoint, TestWithData, TestWithRiskProfile, user_with_data(), user_with_data_and_profile()

### Community 131 - "Web Manifest.json Color"
Cohesion: 0.18
Nodes (10): background_color, description, display, icons, name, orientation, prefer_related_applications, short_name (+2 more)

### Community 132 - "Win32Window"
Cohesion: 0.24
Nodes (4): Win32Window, child_content_, quit_on_close_, window_handle_

### Community 133 - "test_risk_profiler.py"
Cohesion: 0.11
Nodes (12): blend_risk_scores(), _build_fallback_explanation(), build_risk_profile(), compute_goal_effective_category(), generate_risk_explanation(), score_to_category(), test_build_profile_uses_real_attitude_answers_and_keeps_zero_score(), test_legacy_capacity_only_profiles_require_reassessment_and_zero_is_not_missing() (+4 more)

### Community 135 - "category_transactions_screen.dart"
Cohesion: 0.06
Nodes (26): ChatScreen, monthlyReportProvider, build, _buildReport, _buildStatColumn, _buildTrendColumn, createState, jobId (+18 more)

### Community 140 - "risk_framing.py"
Cohesion: 0.14
Nodes (3): get_surplus_allocation_framing(), RiskContext, TestSurplusAllocationFraming

### Community 141 - "ocr_handler.py"
Cohesion: 0.24
Nodes (3): _group_ocr_into_rows(), is_scanned_page(), ocr_page()

### Community 142 - "compute_risk_capacity"
Cohesion: 0.16
Nodes (5): compute_risk_capacity(), _normalize_factor_direct(), _normalize_factor_inverse(), TestNormalizersAndBoundaries, TestRiskCapacityScoring

### Community 143 - "loans_screen.dart"
Cohesion: 0.12
Nodes (16): allSchemesProvider, schemeCatalogueProvider, build, _buildFilters, _buildLoansList, _buildSchemeCard, _buildSortControl, createState (+8 more)

### Community 144 - "YFinanceProvider"
Cohesion: 0.08
Nodes (13): empty(), _extract_bars_from_df(), _normalise_dividend_yield_unit(), ProviderUnavailableError, _resolve_exchange(), _safe_float(), _safe_int(), YFinanceProvider (+5 more)

### Community 145 - "Core Network Api_exceptions.dart"
Cohesion: 0.31
Nodes (7): ApiException, message, NetworkException, RequestTimeoutException, ServerException, statusCode, toString

### Community 146 - "recommendation_engine.py"
Cohesion: 0.14
Nodes (10): _compute_narrative_hash(), _compute_personalized_score(), _generate_narrative(), _generate_narrative_fallback(), response(), result(), test_gateway_failure_does_not_cache_fallback_and_can_recover(), test_invalid_model_narrative_uses_uncached_safe_fallback() (+2 more)

### Community 148 - "security.py"
Cohesion: 0.06
Nodes (16): InvalidTokenError, TokenExpiredError, create_access_token(), decode_access_token(), _get_expire_minutes(), _get_secret(), test_account_details_update_and_removal(), test_login_success() (+8 more)

### Community 149 - "llm_fallback.py"
Cohesion: 0.11
Nodes (9): build_temporal_pattern_block(), get_known_categories(), GroqFallbackProvider, RateLimiter, known_categories(), mock_env(), provider(), TestBuildTemporalPatternBlock (+1 more)

### Community 150 - "ticker_detail_screen.dart"
Cohesion: 0.08
Nodes (27): priceHistoryProvider, selectedPeriodProvider, tickerDetailProvider, analysis, build, child, component, createState (+19 more)

### Community 151 - "score_risk_tolerance"
Cohesion: 0.20
Nodes (4): _normalize_tolerance_score(), RiskToleranceValidationError, score_risk_tolerance(), TestRiskToleranceScoring

### Community 153 - "risk_recommendation_refresh_test.dart"
Cohesion: 0.03
Nodes (35): financialDataVersionProvider, main, sampleReport, loadProfile, report, calls, completedAt, fetchCandidates (+27 more)

### Community 155 - "Analysis_options.yaml Analysis Options"
Cohesion: 0.33
Nodes (5): analyzer, exclude, include, linter, rules

### Community 158 - "apiClientProvider"
Cohesion: 0.18
Nodes (13): apiClientProvider, financialDataRevisionProvider, authSessionTokenProvider, _saveChanges, TransactionReviewScreen, _TransactionReviewScreenState, build, _fetchResult (+5 more)

### Community 159 - "get_fallback_chain"
Cohesion: 0.24
Nodes (3): get_fallback_chain(), get_model_spec(), TestModelFallbackConfig

### Community 160 - "_validate_response"
Cohesion: 0.13
Nodes (7): build_scheme_list_block(), _call_llm_synthesis(), SynthesisOutput, synthesize_loan_schemes(), LLMFallbackProvider, _validate_response(), TestValidateResponse

### Community 162 - "Mongo Collection Schema.md"
Cohesion: 0.40
Nodes (4): Monthly Summaries Mongo Collection, Statements Mongo Collection, Transactions Mongo Collection, Users Mongo Collection

### Community 167 - "currency_formatter.dart"
Cohesion: 0.20
Nodes (8): CurrencyFormatter, formatCompact, formatPaise, formatRupees, formatSigned, formatSignedPaise, _inrFormatDecimals, _inrFormatNoDecimals

### Community 169 - "_rank_candidates"
Cohesion: 0.19
Nodes (5): _apply_sector_cap(), _build_non_equity_guidance(), _compute_allocation_affinity(), _map_candidate_to_asset_class(), _rank_candidates()

### Community 176 - "asyncio"
Cohesion: 0.09
Nodes (18): get_ticker_history(), cache_recommendations(), _ensure_object_id(), get_cached_recommendations(), invalidate_cache(), risk_profile_cache_key(), _ensure_object_id(), get_current_risk_profile() (+10 more)

### Community 224 - "StatelessWidget"
Cohesion: 0.03
Nodes (74): allocation, _AllocationSection, _assetIcon, _bucketColors, color, data, error, _ErrorView (+66 more)

### Community 245 - "chat_service.py"
Cohesion: 0.09
Nodes (22): build_clarification_response(), build_no_data_response(), ChatResponseStructure, get_minimal_safe_structure(), KeyFigure, KeyFigureModel, StructuredResponseModel, validate_chat_response() (+14 more)

### Community 249 - "package:flutter_riverpod/flutter_riverpod.dart"
Cohesion: 0.05
Nodes (35): monthlySummariesProvider, response, build, _buildSummary, FinancialSummaryScreen, fromJson, monthlyReportJobProvider, null (+27 more)

### Community 250 - "test_statement_parser.py"
Cohesion: 0.11
Nodes (5): _score_header_row(), ReconciliationWarning, reconcile(), TestContentShapeFallback, TestReconciliation

### Community 251 - "package:flutter/material.dart"
Cohesion: 0.05
Nodes (18): AppTheme, dark, light, _textTheme, build, caption, CashFlowOverview, label (+10 more)

### Community 255 - "pytest"
Cohesion: 0.13
Nodes (10): anyio_backend(), assert_responsive(), slow(), test_chat_llm_does_not_block_event_loop(), test_risk_narration_does_not_block_event_loop(), test_scheme_narration_does_not_block_event_loop(), mock_chat_deps(), anyio_backend() (+2 more)

### Community 256 - "statements.py"
Cohesion: 0.06
Nodes (26): _build_result(), CategoryTotalOut, _create_job(), CumulativeReportResponse, _fail_job(), get_history(), _get_job(), get_result() (+18 more)

### Community 257 - "Point"
Cohesion: 0.50
Nodes (3): Point, x, y

### Community 259 - "test_statements_api.py"
Cohesion: 0.09
Nodes (12): _inject_processing_job(), mock_categorizer(), mock_llm_provider(), test_cumulative_summary_counts_only_pending_reviews(), test_cumulative_summary_deduplicates_overlapping_uploads(), test_non_income_credits_stay_visible_without_inflating_income(), test_only_upi_debit_with_purpose_memo_reaches_fallback(), test_result_while_processing_returns_409() (+4 more)

### Community 260 - "_trim_messages_for_context"
Cohesion: 0.10
Nodes (7): _estimate_tokens(), _get_groq_client(), recover_failed_generation(), _trim_messages_for_context(), TestTokenEstimation, anyio_backend(), test_sankey_api()

### Community 264 - "smoke_test_investment_chat.py"
Cohesion: 0.33
Nodes (6): emit(), main(), ask(), assess(), last_tool(), observed_gateway()

### Community 267 - "classify_market_regime"
Cohesion: 0.13
Nodes (4): classify_market_regime(), get_regime_investment_modifier(), TestPhase3Accuracy, TestMarketRegime

### Community 277 - "Market Regime (v2) & Opportunity Score (v1.1) Backtest Report"
Cohesion: 0.33
Nodes (5): 1. Regime Overlay vs Fixed Allocation (Moderate Profile), 2. Opportunity Score (v1.1) Cross-Sectional Quintile Spread (Price-Only Historical Signals), 3. Limitations & Honest Interpretation Notes, Market Regime (v2) & Opportunity Score (v1.1) Backtest Report, Regime Distribution Across 68 Rebalance Evaluations

### Community 320 - "Size"
Cohesion: 0.50
Nodes (3): Size, height, width

## Knowledge Gaps
- **1335 isolated node(s):** `CandidateFilters`, `_HistoryParams`, `_kProviderCacheTtl`, `link`, `timer` (+1330 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2863 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **150 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `compute_emi()` connect `compute_emi` to `compute_emi`, `test_scheme_affordability.py`, `Test_loan_affordability.py Foir Caution`, `loan_recommendation.py`, `TestLoanMathRegression`, `Test_risk_framing.py Framing Category`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `UserOut` (e.g. with `get_conversation_history()` and `post_chat_message()`) actually correct?**
  _`UserOut` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `CandidateFilters`, `_HistoryParams`, `_kProviderCacheTtl` to the rest of the system?**
  _1335 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `normalize_merchant` be split into smaller, more focused modules?**
  _Cohesion score 0.10676532769556026 - nodes in this community are weakly interconnected._
- **Why does `detect_header()` connect `detect_header` to `test_statement_parser.py`, `core.py`, `pytest`, `re`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Should `Test_chat_tools.py Get Month` be split into smaller, more focused modules?**
  _Cohesion score 0.05660377358490566 - nodes in this community are weakly interconnected._
- **Why does `parse_document()` connect `Test_layout_parser.py Table Document` to `Parsing Layout_parser.py Pages`, `layout_parser.py`, `pytest`, `os`, `core.py`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._