import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

Uri? growwStockUrl(String symbol) {
  final path = _growwPaths[symbol.trim().toUpperCase()];
  return path == null ? null : Uri.https('groww.in', path);
}

Future<bool> openGrowwStock(Uri url) async {
  if (!kIsWeb &&
      (defaultTargetPlatform == TargetPlatform.android ||
          defaultTargetPlatform == TargetPlatform.iOS)) {
    if (await _launch(url, LaunchMode.externalNonBrowserApplication)) {
      return true;
    }
  }

  return _launch(url, LaunchMode.externalApplication);
}

Future<bool> _launch(Uri url, LaunchMode mode) async {
  try {
    return await launchUrl(url, mode: mode);
  } on PlatformException {
    return false;
  }
}

// Groww's canonical paths for the default NSE investment universe.
const _growwPaths = {
  'RELIANCE.NS': '/stocks/reliance-industries-ltd',
  'TCS.NS': '/stocks/tata-consultancy-services-ltd',
  'HDFCBANK.NS': '/stocks/hdfc-bank-ltd',
  'ICICIBANK.NS': '/stocks/icici-bank-ltd',
  'BHARTIARTL.NS': '/stocks/bharti-airtel-ltd',
  'INFY.NS': '/stocks/infosys-ltd',
  'SBIN.NS': '/stocks/state-bank-of-india',
  'ITC.NS': '/stocks/itc-ltd',
  'HINDUNILVR.NS': '/stocks/hindustan-unilever-ltd',
  'LT.NS': '/stocks/larsen-toubro-ltd',
  'BAJFINANCE.NS': '/stocks/bajaj-finance-ltd',
  'HCLTECH.NS': '/stocks/hcl-technologies-ltd',
  'MARUTI.NS': '/stocks/maruti-suzuki-india-ltd',
  'SUNPHARMA.NS': '/stocks/sun-pharmaceutical-industries-ltd',
  'ADANIENT.NS': '/stocks/adani-enterprises-ltd',
  'KOTAKBANK.NS': '/stocks/kotak-mahindra-bank-ltd',
  'TITAN.NS': '/stocks/titan-company-ltd',
  'ONGC.NS': '/stocks/oil-natural-gas-corporation-ltd',
  'TMPV.NS': '/stocks/tata-motors-ltd',
  'NTPC.NS': '/stocks/ntpc-ltd',
  'AXISBANK.NS': '/stocks/axis-bank-ltd',
  'ULTRACEMCO.NS': '/stocks/ultratech-cement-ltd',
  'ASIANPAINT.NS': '/stocks/asian-paints-ltd',
  'POWERGRID.NS': '/stocks/power-grid-corporation-of-india-ltd',
  'M&M.NS': '/stocks/mahindra-mahindra-ltd',
  'BAJAJFINSV.NS': '/stocks/bajaj-finserv-ltd',
  'BAJAJ-AUTO.NS': '/stocks/bajaj-auto-ltd',
  'COALINDIA.NS': '/stocks/coal-india-ltd',
  'NESTLEIND.NS': '/stocks/nestle-india-ltd',
  'JSWSTEEL.NS': '/stocks/jsw-steel-ltd',
  'TATASTEEL.NS': '/stocks/tata-steel-ltd',
  'GRASIM.NS': '/stocks/grasim-industries-ltd',
  'TECHM.NS': '/stocks/tech-mahindra-ltd',
  'HINDALCO.NS': '/stocks/hindalco-industries-ltd',
  'ADANIPORTS.NS': '/stocks/adani-ports-and-special-economic-zone-ltd',
  'WIPRO.NS': '/stocks/wipro-ltd',
  'CIPLA.NS': '/stocks/cipla-ltd',
  'SBILIFE.NS': '/stocks/sbi-life-insurance-company-ltd',
  'DRREDDY.NS': '/stocks/dr-reddys-laboratories-ltd',
  'HDFCLIFE.NS': '/stocks/hdfc-standard-life-insurance-co-ltd',
  'INDUSINDBK.NS': '/stocks/indusind-bank-ltd',
  'EICHERMOT.NS': '/stocks/eicher-motors-ltd',
  'APOLLOHOSP.NS': '/stocks/apollo-hospitals-enterprise-ltd',
  'TATACONSUM.NS': '/stocks/tata-global-beverages-ltd',
  'HEROMOTOCO.NS': '/stocks/hero-motocorp-ltd',
  'BPCL.NS': '/stocks/bharat-petroleum-corporation-ltd',
  'SHRIRAMFIN.NS': '/stocks/shriram-transport-finance-company-ltd',
  'BRITANNIA.NS': '/stocks/britannia-industries-ltd',
  'BEL.NS': '/stocks/bharat-electronics-ltd',
  'TRENT.NS': '/stocks/trent-ltd',
  'GOLDBEES.NS': '/etfs/reliance-etf-gold-bees',
  'LIQUIDBEES.NS': '/etfs/reliance-etf-liquid-bees',
  'JUNIORBEES.NS': '/etfs/reliance-etf-junior-bees',
  'MID150BEES.NS': '/etfs/reliance-nippon-life-asset-management-ltd-retfmid',
};
