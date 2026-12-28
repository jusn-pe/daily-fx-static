#!/usr/bin/env python3
"""Static site generator for DailyFX Rates.

Fetches latest USD reference exchange rates from the public Frankfurter API
(European Central Bank data) using only the Python standard library, with a
graceful fallback if the API is unreachable, and generates a complete static
site inside `dist/`.
"""

from __future__ import annotations

import datetime
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# Configuration (override via environment variables or edit directly)
# ---------------------------------------------------------------------------

SITE_NAME = os.environ.get("SITE_NAME", "DailyFX Rates")
SITE_URL = os.environ.get("SITE_URL", "https://dailyfx-rates.pages.dev").rstrip("/")
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "contact@dailyfx-rates.example")
BASE_CURRENCY = "USD"
API_URL = f"https://api.frankfurter.dev/v1/latest?base={BASE_CURRENCY}"
REQUEST_TIMEOUT_SECONDS = 15

TOP_CURRENCIES = ["EUR", "GBP", "CAD", "AUD", "JPY", "MXN"]

ROOT_DIR = Path(__file__).resolve().parent
DIST_DIR = ROOT_DIR / "dist"

CURRENCY_NAMES: Dict[str, str] = {
    "AUD": "Australian Dollar",
    "BGN": "Bulgarian Lev",
    "BRL": "Brazilian Real",
    "CAD": "Canadian Dollar",
    "CHF": "Swiss Franc",
    "CNY": "Chinese Yuan",
    "CZK": "Czech Koruna",
    "DKK": "Danish Krone",
    "EUR": "Euro",
    "GBP": "British Pound",
    "HKD": "Hong Kong Dollar",
    "HUF": "Hungarian Forint",
    "IDR": "Indonesian Rupiah",
    "ILS": "Israeli New Shekel",
    "INR": "Indian Rupee",
    "ISK": "Icelandic Krona",
    "JPY": "Japanese Yen",
    "KRW": "South Korean Won",
    "MXN": "Mexican Peso",
    "MYR": "Malaysian Ringgit",
    "NOK": "Norwegian Krone",
    "NZD": "New Zealand Dollar",
    "PHP": "Philippine Peso",
    "PLN": "Polish Zloty",
    "RON": "Romanian Leu",
    "SEK": "Swedish Krona",
    "SGD": "Singapore Dollar",
    "THB": "Thai Baht",
    "TRY": "Turkish Lira",
    "USD": "US Dollar",
    "ZAR": "South African Rand",
}

# Used only when the live Frankfurter API request cannot be completed.
FALLBACK_DATA: Dict[str, object] = {
    "amount": 1.0,
    "base": "USD",
    "date": "2026-01-01",
    "rates": {
        "AUD": 1.5420,
        "BGN": 1.8021,
        "BRL": 5.8450,
        "CAD": 1.3895,
        "CHF": 0.8812,
        "CNY": 7.2410,
        "CZK": 23.380,
        "DKK": 6.8745,
        "EUR": 0.9214,
        "GBP": 0.7891,
        "HKD": 7.7820,
        "HUF": 374.60,
        "IDR": 15920.0,
        "ILS": 3.6850,
        "INR": 84.420,
        "ISK": 138.40,
        "JPY": 153.85,
        "KRW": 1394.5,
        "MXN": 19.920,
        "MYR": 4.4350,
        "NOK": 10.985,
        "NZD": 1.6780,
        "PHP": 58.350,
        "PLN": 4.0120,
        "RON": 4.5840,
        "SEK": 10.740,
        "SGD": 1.3390,
        "THB": 34.480,
        "TRY": 34.620,
        "ZAR": 18.040,
    },
}


# ---------------------------------------------------------------------------
# Data Fetching & Formatting
# ---------------------------------------------------------------------------


def fetch_rates() -> Tuple[Dict[str, float], str, bool, str]:
    """Fetch USD exchange rates from Frankfurter with graceful fallback.

    Returns:
        (rates_dict, rate_date, is_live, status_message)
    """
    request = urllib.request.Request(
        API_URL,
        headers={
            "User-Agent": "DailyFX-Rates-Generator/1.0 (+https://dailyfx-rates.pages.dev)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            if resp.status != 200:
                raise urllib.error.HTTPError(
                    API_URL, resp.status, f"Unexpected HTTP status {resp.status}", resp.headers, None
                )
            payload = json.loads(resp.read().decode("utf-8"))

        raw_rates = payload.get("rates")
        rate_date = str(payload.get("date", "")).strip()
        if not isinstance(raw_rates, dict) or not raw_rates:
            raise ValueError("API response did not contain a valid rates dictionary")

        rates: Dict[str, float] = {}
        for code, value in raw_rates.items():
            numeric = float(value)
            if numeric > 0:
                rates[str(code).upper()] = numeric

        if not rates:
            raise ValueError("No positive exchange rates returned by API")

        return rates, rate_date or "Unknown", True, "Live ECB data via Frankfurter"
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Warning: Frankfurter API unavailable ({exc}). Using built-in fallback rates.", file=sys.stderr)
        fallback_rates = {str(k).upper(): float(v) for k, v in FALLBACK_DATA["rates"].items()}  # type: ignore[union-attr]
        fallback_date = str(FALLBACK_DATA["date"])
        return fallback_rates, fallback_date, False, "Cached fallback snapshot (API unreachable)"


def format_rate(value: float) -> str:
    """Format an exchange rate cleanly for tabular alignment."""
    if value >= 100:
        return f"{value:,.2f}"
    if value >= 0.01:
        return f"{value:,.4f}"
    return f"{value:,.6f}"


def currency_name(code: str) -> str:
    """Return human-readable currency name for an ISO 4217 code."""
    return CURRENCY_NAMES.get(code, code)


# ---------------------------------------------------------------------------
# Shared HTML Templates
# ---------------------------------------------------------------------------


def render_page(
    *,
    title: str,
    description: str,
    canonical_path: str,
    active_nav: str,
    body_html: str,
    updated_utc: str,
) -> str:
    """Wrap page content in the shared semantic HTML5 document shell."""
    safe_site = html.escape(SITE_NAME)
    safe_title = html.escape(title)
    safe_desc = html.escape(description)
    canonical_url = html.escape(f"{SITE_URL}{canonical_path}")

    nav_items = [
        ("index", "index.html", "Rates"),
        ("about", "about.html", "About"),
        ("privacy", "privacy.html", "Privacy"),
        ("contact", "contact.html", "Contact"),
    ]
    nav_link_lines: List[str] = []
    for key, href, label in nav_items:
        if key == active_nav:
            attrs = ' aria-current="page" class="nav-link is-active"'
        else:
            attrs = ' class="nav-link"'
        nav_link_lines.append(f'          <a href="{href}"{attrs}>{label}</a>')
    nav_links = "\n".join(nav_link_lines)

    year = updated_utc[:4]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_title}</title>
  <meta name="description" content="{safe_desc}">
  <link rel="canonical" href="{canonical_url}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{safe_title}">
  <meta property="og:description" content="{safe_desc}">
  <meta property="og:url" content="{canonical_url}">
  <meta name="theme-color" content="#0F6A4A">
  <link rel="stylesheet" href="styles.css">
  <!-- AdSense Head Script: Replace with your publisher script once approved
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-XXXXXXXXXXXXXXXX"
          crossorigin="anonymous"></script>
  -->
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to content</a>

  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="index.html">
        <span class="brand-mark" aria-hidden="true">FX</span>
        <span class="brand-name">{safe_site}</span>
      </a>
      <nav class="site-nav" aria-label="Primary">
{nav_links}
      </nav>
    </div>
  </header>

  <main id="main-content" class="site-main">
{body_html}
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <div class="footer-note">
        <p class="footer-brand">{safe_site}</p>
        <p>Reference exchange rates published by the European Central Bank via the <a href="https://frankfurter.dev/" rel="noopener noreferrer">Frankfurter API</a>. Informational use only; not financial advice.</p>
      </div>
      <div class="footer-meta">
        <nav class="footer-nav" aria-label="Footer">
          <a href="index.html">Rates</a>
          <a href="about.html">About</a>
          <a href="privacy.html">Privacy</a>
          <a href="contact.html">Contact</a>
        </nav>
        <p class="footer-copy">&copy; {year} {safe_site}. Last build: {html.escape(updated_utc)}.</p>
      </div>
    </div>
  </footer>
</body>
</html>
"""


def render_ad_slot(slot_label: str, variant: str = "leaderboard") -> str:
    """Return a clean, CLS-safe AdSense placeholder container."""
    return f"""    <section class="ad-wrapper" aria-label="Advertisement">
      <!-- AdSense Slot: {html.escape(slot_label)} -->
      <div class="ad-slot ad-slot--{variant}">
        <span class="ad-slot-label">Advertisement</span>
      </div>
    </section>"""


# ---------------------------------------------------------------------------
# Page Builders
# ---------------------------------------------------------------------------


def build_index(
    rates: Dict[str, float],
    rate_date: str,
    is_live: bool,
    status_message: str,
    updated_utc: str,
) -> str:
    """Generate the home page with hero summary, major cards, and full table."""
    top_cards_html: List[str] = []
    for code in TOP_CURRENCIES:
        rate = rates.get(code)
        if rate is None:
            continue
        inverse = 1.0 / rate
        top_cards_html.append(
            f"""        <article class="rate-card">
          <div class="rate-card-head">
            <span class="currency-code">{html.escape(code)}</span>
            <span class="currency-name">{html.escape(currency_name(code))}</span>
          </div>
          <p class="rate-value">{format_rate(rate)}</p>
          <p class="rate-inverse">1 {html.escape(code)} = {format_rate(inverse)} USD</p>
        </article>"""
        )

    table_rows_html: List[str] = []
    for code in sorted(rates.keys()):
        rate = rates[code]
        inverse = 1.0 / rate
        table_rows_html.append(
            f"""            <tr>
              <td class="col-name">{html.escape(currency_name(code))}</td>
              <td class="col-code"><span class="code-pill">{html.escape(code)}</span></td>
              <td class="col-num">{format_rate(rate)}</td>
              <td class="col-num">{format_rate(inverse)}</td>
            </tr>"""
        )

    status_class = "status-badge is-live" if is_live else "status-badge is-fallback"
    currency_count = len(rates)

    body = f"""    <section class="hero">
      <div class="container hero-grid">
        <div class="hero-copy">
          <h1>US Dollar reference exchange rates</h1>
          <p class="hero-lead">Daily mid-market USD conversion rates across {currency_count} global currencies, sourced from European Central Bank reference data and updated automatically every day.</p>
        </div>
        <aside class="snapshot-panel" aria-label="Rate metadata">
          <dl class="snapshot-list">
            <div class="snapshot-row">
              <dt>Base currency</dt>
              <dd class="tabular">1.00 USD</dd>
            </div>
            <div class="snapshot-row">
              <dt>ECB rate date</dt>
              <dd class="tabular">{html.escape(rate_date)}</dd>
            </div>
            <div class="snapshot-row">
              <dt>Last updated (UTC)</dt>
              <dd class="tabular">{html.escape(updated_utc)}</dd>
            </div>
            <div class="snapshot-row">
              <dt>Feed status</dt>
              <dd><span class="{status_class}">{html.escape(status_message)}</span></dd>
            </div>
          </dl>
        </aside>
      </div>
    </section>

    <div class="container">
{render_ad_slot("Top Leaderboard", "leaderboard")}

      <section class="section" aria-labelledby="major-rates-heading">
        <div class="section-header">
          <h2 id="major-rates-heading">Major USD currency pairs</h2>
          <p class="section-note">Value of 1 US Dollar and inverse rate per unit.</p>
        </div>
        <div class="cards-grid">
{chr(10).join(top_cards_html)}
        </div>
      </section>

      <section class="section" aria-labelledby="all-rates-heading">
        <div class="section-header">
          <h2 id="all-rates-heading">All USD exchange rates</h2>
          <p class="section-note">Showing {currency_count} currencies sorted alphabetically by ISO code.</p>
        </div>
        <div class="table-wrap" role="region" aria-labelledby="all-rates-heading" tabindex="0">
          <table class="rates-table">
            <thead>
              <tr>
                <th scope="col">Currency</th>
                <th scope="col">Code</th>
                <th scope="col" class="col-num">1 USD equals</th>
                <th scope="col" class="col-num">1 unit in USD</th>
              </tr>
            </thead>
            <tbody>
{chr(10).join(table_rows_html)}
            </tbody>
          </table>
        </div>
      </section>

{render_ad_slot("Bottom Responsive", "rectangle")}

      <section class="section explainer" aria-labelledby="reference-guide-heading">
        <h2 id="reference-guide-heading">How to read reference exchange rates</h2>
        <div class="explainer-grid">
          <div class="explainer-item">
            <h3>Mid-market benchmark</h3>
            <p>Rates on {html.escape(SITE_NAME)} reflect European Central Bank reference figures calculated around 16:00 CET on working days. They represent a neutral midpoint rather than a retail buy or sell quote.</p>
          </div>
          <div class="explainer-item">
            <h3>Bank and card spreads</h3>
            <p>When exchanging money through a bank, wire service, or payment card, providers usually add a spread or fee above the reference rate. Use this table to benchmark the markup you are quoted.</p>
          </div>
        </div>
      </section>
    </div>"""

    return render_page(
        title=f"{SITE_NAME} — Daily USD Exchange Rates",
        description=f"Fast, minimalist daily US Dollar (USD) reference exchange rates across {currency_count} global currencies powered by ECB data.",
        canonical_path="/",
        active_nav="index",
        body_html=body,
        updated_utc=updated_utc,
    )


def build_about(updated_utc: str) -> str:
    """Generate the About page."""
    safe_site = html.escape(SITE_NAME)
    body = f"""    <div class="container prose-page">
      <header class="page-header">
        <h1>About {safe_site}</h1>
        <p class="page-lead">A fast, distraction-free reference for daily US Dollar exchange rates.</p>
      </header>

      <section class="prose-section">
        <h2>What this site does</h2>
        <p>{safe_site} publishes a clean daily snapshot of US Dollar (USD) exchange rates against major and international currencies. Every page is pre-generated as lightweight static HTML and CSS so it loads quickly on mobile networks and older devices without heavy scripts or clutter.</p>
      </section>

      <section class="prose-section">
        <h2>Data source and schedule</h2>
        <p>Exchange rate figures are retrieved from the public <a href="https://frankfurter.dev/" rel="noopener noreferrer">Frankfurter API</a>, which distributes official reference rates published by the European Central Bank (ECB). Our automated workflow rebuilds the site daily at 06:00 UTC.</p>
        <p>Because the European Central Bank publishes reference rates on European banking days (Monday through Friday, excluding ECB holidays), weekend and holiday builds reflect the most recent published ECB rate date.</p>
      </section>

      <section class="prose-section">
        <h2>Methodology</h2>
        <ul>
          <li><strong>Direct USD rate:</strong> Displayed as the number of foreign currency units equal to 1.00 USD.</li>
          <li><strong>Inverse rate:</strong> Calculated as <code>1 / rate</code> so you can immediately check the USD value of a single foreign unit.</li>
          <li><strong>Precision:</strong> Rates below 100 are rounded to four decimal places; higher-denomination currencies such as JPY, KRW, and IDR are displayed to two decimal places for readability.</li>
        </ul>
      </section>

      <section class="prose-section">
        <h2>Disclaimer</h2>
        <p>All rates published on {safe_site} are provided strictly for informational and reference purposes. They do not constitute financial, investment, tax, or trading advice, and should not be relied upon as guaranteed execution prices for currency transactions.</p>
      </section>
    </div>"""

    return render_page(
        title=f"About — {SITE_NAME}",
        description=f"Learn how {SITE_NAME} sources and updates daily USD reference exchange rates.",
        canonical_path="/about.html",
        active_nav="about",
        body_html=body,
        updated_utc=updated_utc,
    )


def build_privacy(updated_utc: str) -> str:
    """Generate the AdSense-ready Privacy Policy page."""
    safe_site = html.escape(SITE_NAME)
    safe_email = html.escape(CONTACT_EMAIL)
    policy_date = updated_utc[:10]

    body = f"""    <div class="container prose-page">
      <header class="page-header">
        <h1>Privacy Policy</h1>
        <p class="page-lead">Effective date: {html.escape(policy_date)}. How {safe_site} handles data, cookies, and advertising.</p>
      </header>

      <section class="prose-section">
        <h2>Information we collect</h2>
        <p>{safe_site} is a static informational website. We do not require user registration, do not operate user accounts, and do not directly collect personal information such as names, addresses, or payment details through this website.</p>
        <p>If you choose to contact us directly by email, we receive the email address and message contents you send solely to respond to your inquiry.</p>
      </section>

      <section class="prose-section">
        <h2>Hosting and server logs</h2>
        <p>This website is hosted on Cloudflare Pages. Like most web infrastructure providers, Cloudflare may process standard technical request metadata (such as IP address, browser type, requested URL, and timestamp) to deliver pages reliably and protect the site against abuse.</p>
      </section>

      <section class="prose-section">
        <h2>Advertising and cookies (Google AdSense)</h2>
        <p>We may display advertisements served by Google AdSense and third-party ad networks. Third-party vendors, including Google, use cookies to serve ads based on a visitor's prior visits to this website or other websites on the internet.</p>
        <ul>
          <li>Google's use of advertising cookies enables it and its partners to serve ads to visitors based on their visits to this site and other sites across the web.</li>
          <li>Visitors can opt out of personalized advertising at any time by visiting <a href="https://www.google.com/settings/ads" rel="noopener noreferrer">Google Ads Settings</a>.</li>
          <li>Visitors can also opt out of third-party vendor cookies for personalized advertising by visiting <a href="https://www.aboutads.info/choices/" rel="noopener noreferrer">aboutads.info</a>.</li>
        </ul>
      </section>

      <section class="prose-section">
        <h2>External links</h2>
        <p>Pages on {safe_site} may include links to external resources such as the Frankfurter API documentation or Google privacy controls. We are not responsible for the privacy practices or content of third-party websites.</p>
      </section>

      <section class="prose-section">
        <h2>Children's privacy</h2>
        <p>{safe_site} is a general-audience reference resource and is not directed at children under the age of 13. We do not knowingly collect personal information from children.</p>
      </section>

      <section class="prose-section">
        <h2>Changes and contact</h2>
        <p>We may update this Privacy Policy periodically to reflect operational, legal, or regulatory changes. Questions regarding this policy can be sent to <a href="mailto:{safe_email}">{safe_email}</a>.</p>
      </section>
    </div>"""

    return render_page(
        title=f"Privacy Policy — {SITE_NAME}",
        description=f"Privacy policy, cookie disclosure, and Google AdSense information for {SITE_NAME}.",
        canonical_path="/privacy.html",
        active_nav="privacy",
        body_html=body,
        updated_utc=updated_utc,
    )


def build_contact(updated_utc: str) -> str:
    """Generate the Contact page."""
    safe_site = html.escape(SITE_NAME)
    safe_email = html.escape(CONTACT_EMAIL)

    body = f"""    <div class="container prose-page">
      <header class="page-header">
        <h1>Contact</h1>
        <p class="page-lead">Reach the {safe_site} team for technical questions, feedback, or privacy inquiries.</p>
      </header>

      <section class="contact-card" aria-label="Direct contact">
        <h2>Email</h2>
        <p class="contact-address"><a href="mailto:{safe_email}">{safe_email}</a></p>
        <p>We typically review messages within two business days.</p>
      </section>

      <section class="prose-section">
        <h2>How we can help</h2>
        <ul>
          <li>Reporting broken links, layout issues, or accessibility problems.</li>
          <li>Questions about our daily ECB / Frankfurter data pipeline or update schedule.</li>
          <li>Privacy, cookie, or advertising compliance inquiries.</li>
          <li>Suggestions for additional currency tools or reference guides.</li>
        </ul>
      </section>

      <section class="prose-section">
        <h2>Please note</h2>
        <p>{safe_site} is an independent informational reference site. We do not process currency transfers, manage bank or brokerage accounts, or provide personalized financial advice.</p>
      </section>
    </div>"""

    return render_page(
        title=f"Contact — {SITE_NAME}",
        description=f"Contact {SITE_NAME} regarding data updates, technical feedback, or privacy requests.",
        canonical_path="/contact.html",
        active_nav="contact",
        body_html=body,
        updated_utc=updated_utc,
    )


# ---------------------------------------------------------------------------
# Stylesheet, robots.txt, and sitemap.xml
# ---------------------------------------------------------------------------


def build_styles() -> str:
    """Generate clean, mobile-first CSS with high contrast and tabular figures."""
    return """/* DailyFX Rates — Swiss Ledger Stylesheet (Zero JS, Mobile-First) */

:root {
  --bg-page: #F6F8F7;
  --bg-surface: #FFFFFF;
  --bg-subtle: #EDF2EF;
  --ink-primary: #10211B;
  --ink-secondary: #485C54;
  --accent: #0F6A4A;
  --accent-strong: #0A4F37;
  --accent-soft: #E3F1EB;
  --border: #D8E1DC;
  --border-strong: #BCC9C2;
  --warn-bg: #FEF6E7;
  --warn-ink: #7A4B00;
  --radius-sm: 4px;
  --radius-md: 6px;
  --container-max: 1040px;
  --prose-max: 68ch;
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

html {
  font-size: 16px;
  -webkit-text-size-adjust: 100%;
}

body {
  margin: 0;
  font-family: var(--font-sans);
  line-height: 1.6;
  color: var(--ink-primary);
  background-color: var(--bg-page);
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

a {
  color: var(--accent);
  text-decoration-thickness: 1px;
  text-underline-offset: 2px;
}

a:hover {
  color: var(--accent-strong);
}

:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  border-radius: 2px;
}

.skip-link {
  position: absolute;
  left: -9999px;
  top: 0;
  background: var(--ink-primary);
  color: var(--bg-surface);
  padding: 0.65rem 1rem;
  z-index: 100;
  text-decoration: none;
}

.skip-link:focus {
  left: 0.75rem;
  top: 0.75rem;
}

.container {
  width: 100%;
  max-width: var(--container-max);
  margin-inline: auto;
  padding-inline: 1rem;
}

.tabular {
  font-variant-numeric: tabular-nums lining-nums;
}

/* Header & Navigation */

.site-header {
  background-color: var(--bg-surface);
  border-bottom: 1px solid var(--border);
}

.header-inner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem 1.5rem;
  padding-block: 0.9rem;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
  text-decoration: none;
  color: var(--ink-primary);
  font-weight: 700;
  font-size: 1.05rem;
  letter-spacing: -0.02em;
}

.brand-mark {
  display: inline-grid;
  place-items: center;
  width: 1.85rem;
  height: 1.85rem;
  background-color: var(--accent);
  color: var(--bg-surface);
  border-radius: var(--radius-sm);
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.site-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 1.25rem;
}

.nav-link {
  color: var(--ink-secondary);
  text-decoration: none;
  font-size: 0.95rem;
  font-weight: 500;
  padding-block: 0.25rem;
  border-bottom: 2px solid transparent;
}

.nav-link:hover {
  color: var(--ink-primary);
}

.nav-link.is-active {
  color: var(--ink-primary);
  border-bottom-color: var(--accent);
}

/* Main & Hero */

.site-main {
  flex: 1 0 auto;
  padding-bottom: 3rem;
}

.hero {
  background-color: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  padding-block: 2rem 2.25rem;
  margin-bottom: 1.5rem;
}

.hero-grid {
  display: grid;
  gap: 1.5rem;
}

.hero h1 {
  margin: 0 0 0.75rem;
  font-size: clamp(1.75rem, 3.8vw, 2.45rem);
  line-height: 1.15;
  letter-spacing: -0.03em;
  color: var(--ink-primary);
}

.hero-lead {
  margin: 0;
  max-width: 58ch;
  color: var(--ink-secondary);
  font-size: 1.02rem;
}

.snapshot-panel {
  background-color: var(--bg-page);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1rem 1.15rem;
}

.snapshot-list {
  margin: 0;
  display: grid;
  gap: 0.6rem;
}

.snapshot-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  padding-bottom: 0.55rem;
  border-bottom: 1px solid var(--border);
  font-size: 0.9rem;
}

.snapshot-row:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.snapshot-row dt {
  color: var(--ink-secondary);
  font-weight: 500;
}

.snapshot-row dd {
  margin: 0;
  font-weight: 600;
  color: var(--ink-primary);
  text-align: right;
}

.status-badge {
  display: inline-block;
  padding: 0.15rem 0.5rem;
  border-radius: var(--radius-sm);
  font-size: 0.82rem;
  font-weight: 600;
}

.status-badge.is-live {
  background-color: var(--accent-soft);
  color: var(--accent-strong);
}

.status-badge.is-fallback {
  background-color: var(--warn-bg);
  color: var(--warn-ink);
}

/* Sections */

.section {
  margin-block: 2rem;
}

.section-header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.35rem 1rem;
  margin-bottom: 1rem;
}

.section-header h2 {
  margin: 0;
  font-size: 1.35rem;
  letter-spacing: -0.02em;
}

.section-note {
  margin: 0;
  color: var(--ink-secondary);
  font-size: 0.92rem;
}

/* Major Currency Cards */

.cards-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 0.9rem;
}

.rate-card {
  background-color: var(--bg-surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: var(--radius-md);
  padding: 1.05rem 1.15rem;
}

.rate-card-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 0.55rem;
}

.currency-code {
  font-weight: 700;
  font-size: 1rem;
  letter-spacing: 0.02em;
  color: var(--ink-primary);
}

.currency-name {
  font-size: 0.88rem;
  color: var(--ink-secondary);
  text-align: right;
}

.rate-value {
  margin: 0 0 0.35rem;
  font-size: 1.85rem;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.025em;
  font-variant-numeric: tabular-nums lining-nums;
  color: var(--ink-primary);
}

.rate-inverse {
  margin: 0;
  font-size: 0.86rem;
  color: var(--ink-secondary);
  font-variant-numeric: tabular-nums lining-nums;
}

/* Full Rates Table */

.table-wrap {
  background-color: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow-x: auto;
}

.rates-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.rates-table thead th {
  background-color: var(--bg-subtle);
  color: var(--ink-secondary);
  font-weight: 600;
  font-size: 0.8rem;
  text-align: left;
  padding: 0.7rem 0.55rem;
  border-bottom: 1px solid var(--border-strong);
  white-space: nowrap;
}

.rates-table tbody td {
  padding: 0.65rem 0.55rem;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}

.rates-table tbody tr:last-child td {
  border-bottom: 0;
}

.rates-table tbody tr:hover {
  background-color: var(--bg-page);
}

.rates-table .col-num {
  text-align: right;
  font-variant-numeric: tabular-nums lining-nums;
  white-space: nowrap;
}

.rates-table tbody .col-num {
  font-weight: 600;
}

.code-pill {
  display: inline-block;
  padding: 0.12rem 0.45rem;
  border-radius: var(--radius-sm);
  background-color: var(--bg-subtle);
  color: var(--ink-primary);
  font-family: var(--font-mono);
  font-size: 0.82rem;
  font-weight: 600;
}

/* AdSense Containers (CLS-Safe Reserved Spacing) */

.ad-wrapper {
  margin-block: 1.75rem;
}

.ad-slot {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  background-color: var(--bg-subtle);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-md);
  color: var(--ink-secondary);
}

.ad-slot--leaderboard {
  min-height: 90px;
}

.ad-slot--rectangle {
  min-height: 250px;
}

.ad-slot-label {
  font-size: 0.8rem;
  letter-spacing: 0.03em;
}

/* Reference Guide Section */

.explainer {
  background-color: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.5rem;
}

.explainer h2 {
  margin: 0 0 1rem;
  font-size: 1.2rem;
  letter-spacing: -0.02em;
}

.explainer-grid {
  display: grid;
  gap: 1.25rem;
}

.explainer-item h3 {
  margin: 0 0 0.35rem;
  font-size: 1rem;
}

.explainer-item p {
  margin: 0;
  color: var(--ink-secondary);
  font-size: 0.94rem;
}

/* Static Content Pages (About, Privacy, Contact) */

.prose-page {
  padding-top: 2rem;
}

.page-header {
  max-width: var(--prose-max);
  margin-bottom: 1.75rem;
  padding-bottom: 1.25rem;
  border-bottom: 1px solid var(--border);
}

.page-header h1 {
  margin: 0 0 0.5rem;
  font-size: clamp(1.7rem, 3.4vw, 2.2rem);
  line-height: 1.2;
  letter-spacing: -0.025em;
}

.page-lead {
  margin: 0;
  color: var(--ink-secondary);
  font-size: 1.02rem;
}

.prose-section {
  max-width: var(--prose-max);
  margin-bottom: 1.75rem;
}

.prose-section h2 {
  margin: 0 0 0.55rem;
  font-size: 1.2rem;
  letter-spacing: -0.015em;
}

.prose-section p,
.prose-section li {
  color: var(--ink-primary);
  font-size: 0.98rem;
}

.prose-section ul {
  padding-left: 1.25rem;
  margin: 0.5rem 0 0;
}

.prose-section li {
  margin-bottom: 0.45rem;
}

.prose-section code {
  font-family: var(--font-mono);
  font-size: 0.9em;
  background-color: var(--bg-subtle);
  padding: 0.1rem 0.35rem;
  border-radius: var(--radius-sm);
}

.contact-card {
  max-width: var(--prose-max);
  background-color: var(--bg-surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: var(--radius-md);
  padding: 1.25rem 1.4rem;
  margin-bottom: 1.75rem;
}

.contact-card h2 {
  margin: 0 0 0.35rem;
  font-size: 1.05rem;
}

.contact-address {
  margin: 0 0 0.4rem;
  font-size: 1.2rem;
  font-weight: 600;
}

.contact-card p:last-child {
  margin: 0;
  color: var(--ink-secondary);
  font-size: 0.92rem;
}

/* Footer */

.site-footer {
  background-color: var(--bg-surface);
  border-top: 1px solid var(--border);
  padding-block: 1.75rem;
  font-size: 0.88rem;
  color: var(--ink-secondary);
}

.footer-inner {
  display: grid;
  gap: 1.25rem;
}

.footer-brand {
  margin: 0 0 0.35rem;
  font-weight: 700;
  color: var(--ink-primary);
}

.footer-note p:last-child {
  margin: 0;
  max-width: 56ch;
}

.footer-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.15rem;
  margin-bottom: 0.5rem;
}

.footer-nav a {
  color: var(--ink-secondary);
  text-decoration: none;
}

.footer-nav a:hover {
  color: var(--ink-primary);
  text-decoration: underline;
}

.footer-copy {
  margin: 0;
}

/* Responsive Breakpoints */

@media (min-width: 600px) {
  .container {
    padding-inline: 1.5rem;
  }

  .cards-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .explainer-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .rates-table {
    font-size: 0.95rem;
  }

  .rates-table thead th {
    font-size: 0.85rem;
    padding: 0.8rem 1rem;
  }

  .rates-table tbody td {
    padding: 0.72rem 1rem;
  }
}

@media (min-width: 860px) {
  .hero {
    padding-block: 2.5rem 2.75rem;
  }

  .hero-grid {
    grid-template-columns: minmax(0, 1.35fr) minmax(290px, 0.95fr);
    align-items: center;
    gap: 2.25rem;
  }

  .cards-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .footer-inner {
    grid-template-columns: minmax(0, 1.3fr) auto;
    align-items: start;
  }

  .footer-meta {
    text-align: right;
  }

  .footer-nav {
    justify-content: flex-end;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
"""


def build_robots() -> str:
    """Generate robots.txt pointing to the XML sitemap."""
    return f"""User-agent: *
Allow: /

Sitemap: {SITE_URL}/sitemap.xml
"""


def build_sitemap(updated_date: str) -> str:
    """Generate sitemap.xml for all public pages."""
    pages = [
        ("/", "daily", "1.0"),
        ("/about.html", "monthly", "0.6"),
        ("/privacy.html", "monthly", "0.5"),
        ("/contact.html", "monthly", "0.5"),
    ]
    urls = "\n".join(
        f"""  <url>
    <loc>{html.escape(SITE_URL + path)}</loc>
    <lastmod>{html.escape(updated_date)}</lastmod>
    <changefreq>{freq}</changefreq>
    <priority>{priority}</priority>
  </url>"""
        for path, freq, priority in pages
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{urls}
</urlset>
"""


# ---------------------------------------------------------------------------
# Build Entrypoint
# ---------------------------------------------------------------------------


def main() -> int:
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    updated_utc = now_utc.strftime("%Y-%m-%d %H:%M UTC")
    updated_date = now_utc.strftime("%Y-%m-%d")

    rates, rate_date, is_live, status_message = fetch_rates()

    DIST_DIR.mkdir(parents=True, exist_ok=True)

    outputs = {
        "index.html": build_index(rates, rate_date, is_live, status_message, updated_utc),
        "about.html": build_about(updated_utc),
        "privacy.html": build_privacy(updated_utc),
        "contact.html": build_contact(updated_utc),
        "styles.css": build_styles(),
        "robots.txt": build_robots(),
        "sitemap.xml": build_sitemap(updated_date),
    }

    for filename, content in outputs.items():
        (DIST_DIR / filename).write_text(content, encoding="utf-8")

    mode = "LIVE" if is_live else "FALLBACK"
    print(
        f"Built {len(outputs)} files in {DIST_DIR} "
        f"({len(rates)} currencies, ECB date: {rate_date}, mode: {mode}, updated: {updated_utc})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
