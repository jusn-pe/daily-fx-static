# DailyFX Rates

A lightweight, zero-dependency Python static site generator for **DailyFX Rates** — a minimalist USD exchange rate reference site powered by the free [Frankfurter API](https://frankfurter.dev/) (European Central Bank data), auto-updated daily via GitHub Actions and deployed on Cloudflare Pages.

## Folder Structure

```text
.
├── build.py                       # Stdlib-only generator (fetches API + builds dist/)
├── .github/workflows/update.yml   # Daily 06:00 UTC + manual rebuild & commit workflow
├── dist/                          # Generated static site deployed by Cloudflare Pages
│   ├── index.html                 # Hero, UTC timestamp, top 6 pairs, full table, AdSense slots
│   ├── about.html                 # Data source, methodology, disclaimer
│   ├── privacy.html               # AdSense-compliant privacy & cookie policy
│   ├── contact.html               # Contact details & inquiry scope
│   ├── styles.css                 # Mobile-first, high-contrast CSS (zero JS frameworks)
│   ├── robots.txt                 # Crawler rules + sitemap pointer
│   └── sitemap.xml                # Auto-dated XML sitemap
└── README.md
```

## Run Locally

Requires Python 3.9+ (standard library only — no `pip install` needed):

```bash
python3 build.py
python3 -m http.server 8000 --directory dist
```

Open `http://localhost:8000` in your browser. If the Frankfurter API is offline or unreachable, `build.py` automatically falls back to built-in snapshot rates so builds never break.

Optional environment overrides:

```bash
SITE_URL="https://yourdomain.com" CONTACT_EMAIL="hello@yourdomain.com" python3 build.py
```

## Deploy on Cloudflare Pages

1. Push this repository to GitHub (make sure `dist/` is committed).
2. In **Cloudflare Dashboard → Workers & Pages → Create → Pages → Connect to Git**, select your repo.
3. Configure the build settings:
   - **Framework preset:** None
   - **Build command:** *(leave empty)* — GitHub Actions already builds and commits `dist/`, or set `python3 build.py` if you also want Cloudflare to run the generator.
   - **Build output directory:** `dist`
4. *(Optional)* In GitHub **Settings → Secrets and variables → Actions → Variables**, set `SITE_URL` and `CONTACT_EMAIL` so daily automated builds use your custom domain and contact email.
5. Every day at **06:00 UTC** (or whenever you trigger **Actions → Update DailyFX Rates → Run workflow**), GitHub Actions runs `python3 build.py` and pushes changes in `dist/`, which triggers an automatic Cloudflare Pages redeploy.

## Adding Google AdSense

1. Once approved, paste your AdSense `<script>` tag into `render_page()` in `build.py` (look for `<!-- AdSense Head Script -->`).
2. Replace the placeholder `<div class="ad-slot ...">` markup inside `render_ad_slot()` with your `<ins class="adsbygoogle">` unit code.
3. Add your `ads.txt` file inside `build.py` outputs (writing `dist/ads.txt`) so it persists across builds.

## Customizing or Cloning with Claude Code

Open this repo in Claude Code and use focused prompts like:

- **Rebrand & configure domain:**
  > Update `build.py` for my domain `https://usdtracker.com` and email `hello@usdtracker.com`, change the primary accent color in `styles.css` to navy `#1B3B6F`, and rebuild `dist/`.
- **Change featured currencies or base currency:**
  > Change `BASE_CURRENCY` to `EUR` and `TOP_CURRENCIES` to `USD, GBP, CHF, JPY, CAD, AUD` in `build.py`, update the copy accordingly, and run `python3 build.py` to verify.
- **Add per-currency landing pages for SEO:**
  > Extend `build.py` to generate dedicated pages like `dist/usd-to-eur.html` with conversion tables ($1, $10, $50, $100, $500, $1,000) and automatically include them in `dist/sitemap.xml`.
- **Clone into a new daily microsite:**
  > Use this repo's stdlib generator + `.github/workflows/update.yml` architecture to create a new static reference site pulling daily public JSON data from `<API_URL>`, keeping the same mobile-first CSS and AdSense pages.

**Tip:** Because all templates, CSS, and data logic live cleanly inside `build.py`, always ask Claude Code to edit `build.py` (never edit `dist/` manually) and finish every change by running `python3 build.py`.
