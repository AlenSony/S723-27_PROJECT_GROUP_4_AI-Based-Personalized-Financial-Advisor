# Bank Loan Data Sources Decision Doc

This document outlines the selected Indian banks and NBFCs for the loan recommendation RAG layer. For each bank, we identify the exact public URLs for their personal loan rates and eligibility, their `robots.txt` policy regarding these pages, and a fallback plan if scraping is blocked or pages are too dynamic.

## Selected Banks

### 1. State Bank of India (SBI)
- **URL**: [https://sbi.co.in/web/personal-banking/loans/personal-loans](https://sbi.co.in/web/personal-banking/loans/personal-loans)
- **Robots.txt Policy**: Permissive (`User-Agent: * Disallow: `)
- **Fallback Plan**: If layout changes frequently or JS breaks parsing, we will download the official SBI Interest Rates PDF (linked on their main rates page) and extract rates using PyPDF or mark as "Data Unavailable".

### 2. HDFC Bank
- **URL**: [https://www.hdfcbank.com/personal/borrow/popular-loans/personal-loan](https://www.hdfcbank.com/personal/borrow/popular-loans/personal-loan)
- **Robots.txt Policy**: Strict (Returns `403 Forbidden` for automated fetching).
- **Fallback Plan**: Since HDFC explicitly blocks automated scraping at the WAF level, we will mark live scraping as "Data Unavailable" for them and instead periodically ingest their published PDF schedules or rely on a manually updated static JSON configuration for HDFC until a partner API is available. 

### 3. ICICI Bank
- **URL**: [https://www.icicibank.com/personal-banking/loans/personal-loan](https://www.icicibank.com/personal-banking/loans/personal-loan)
- **Robots.txt Policy**: Mostly permissive for product pages. Disallows `/lite/*`, `/ajax/*`, and `.pdf` files.
- **Fallback Plan**: If HTML scraping fails, ICICI provides well-structured rate tables on their site. If they start blocking requests or heavily rely on React/JS rendering, we will use a headless browser approach (e.g., Playwright) or exclude and mark "Data Unavailable".

### 4. Axis Bank
- **URL**: [https://www.axisbank.com/retail-banking/loans/personal-loan](https://www.axisbank.com/retail-banking/loans/personal-loan)
- **Robots.txt Policy**: Permissive (`User-agent: * Allow: /`). Disallows `/Sitefinity/` and bot-specific paths.
- **Fallback Plan**: Axis Bank often publishes a direct PDF for interest rates. Our fallback will be fetching `https://www.axisbank.com/docs/default-source/interest-rate/personal-loan.pdf` if HTML parsing yields poor results.

### 5. Kotak Mahindra Bank
- **URL**: [https://www.kotak.com/en/personal-banking/loans/personal-loan/personal-loan-interest-rate.html](https://www.kotak.com/en/personal-banking/loans/personal-loan/personal-loan-interest-rate.html)
- **Robots.txt Policy**: Permissive (`User-agent: * Allow: /`). Disallows internal paths and campaign links.
- **Fallback Plan**: The rate page is fairly static HTML. If blocked, we will mark "Data Unavailable" rather than hallucinate values.

### 6. Bank of Baroda (BoB)
- **URL**: [https://www.bankofbaroda.in/personal-banking/loans/personal-loan](https://www.bankofbaroda.in/personal-banking/loans/personal-loan)
- **Robots.txt Policy**: Permissive.
- **Fallback Plan**: BoB is a PSU bank with straightforward HTML pages. If blocked, fallback to downloading their centrally updated interest rate PDF/announcements.

### 7. Bajaj Finserv (NBFC)
- **URL**: [https://www.bajajfinserv.in/personal-loan-interest-rates](https://www.bajajfinserv.in/personal-loan-interest-rates)
- **Robots.txt Policy**: Permissive for main pages.
- **Fallback Plan**: If the site relies heavily on client-side rendering (React/Next.js) and the raw HTML lacks the rates, we will parse the `__NEXT_DATA__` JSON block within the HTML or fallback to "Data Unavailable".

### 8. Punjab National Bank (PNB)
- **URL**: [https://www.pnbindia.in/personal-loan.html](https://www.pnbindia.in/personal-loan.html)
- **Robots.txt Policy**: Permissive.
- **Fallback Plan**: PNB typically has a dedicated "Interest Rates" link pointing to a PDF or a static table. We will target the static table, failing which we mark "Data Unavailable".

---

## Technical Constraints & Safety
- **No Guessing**: The ingestion layer will rely strictly on parsed text. Missing data fields will be stored as `None`.
- **Rate Limiting**: We will implement a `time.sleep()` delay of 2-5 seconds between requests to respect bank servers.
- **Error Handling**: Each scraper method will run in an isolated `try/except` block to prevent a single bank's failure from crashing the batch job.
