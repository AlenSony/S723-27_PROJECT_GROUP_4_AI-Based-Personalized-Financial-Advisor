// Direct Growth plan pages keyed by AMFI code. Some canonical URLs use former names.
const _slugs = <int, String>{
  118955: 'hdfc-equity-fund-direct-growth',
  119063: 'hdfc-nifty-50-index-fund-direct-growth',
  119091: 'hdfc-liquid-fund-direct-growth',
  119092: 'hdfc-money-market-fund-direct-growth',
  119110: 'hdfc-overnight-fund-direct-growth',
  119118: 'hdfc-conservative-hybrid-fund-direct-growth',
  120197: 'icici-prudential-liquid-fund-direct-plan-growth',
  120211: 'icici-prudential-money-market-fund-direct-growth',
  120364: 'icici-prudential-arbitrage-direct-growth',
  120389: 'axis-liquid-direct-fund-growth',
  120480: 'axis-conservative-hybrid-fund-direct-growth',
  120716: 'uti-nifty-fund-direct-growth',
  120779: 'uti-mis-advantage-fund-direct-growth',
  129052: 'hdfc-arbitrage-fund-direct-growth',
  130773: 'axis-enhanced-arbitrage-fund-direct-growth',
  141925: 'axis-flexi-cap-fund-direct-growth',
  145536: 'icici-prudential-overnight-fund-direct-growth',
  147567: 'axis-money-market-fund-direct-growth',
  148990: 'icici-prudential-flexi-cap-fund-direct-growth',
  149373: 'axis-nifty-50-index-fund-direct-growth',
};

Uri? growwFundUrl(int code) {
  final slug = _slugs[code];
  return slug == null ? null : Uri.https('groww.in', '/mutual-funds/$slug');
}
