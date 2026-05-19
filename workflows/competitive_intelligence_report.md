# Competitive Intelligence PDF Report

## Objective
Research competitors for a given business, analyze gaps and opportunities using Claude, and produce a branded PDF report. Re-run monthly (or on demand) to track how the competitive landscape shifts over time.

## Inputs

**Required:**
- `business_name` — the company's name (e.g., "Pawsome Organics")
- `business_description` — 1-3 sentences: what the business does, who it serves, what makes it different

**Optional:**
- `known_competitors` — comma-separated list of competitors to deep-dive (e.g., "The Farmer's Dog, Ollie, Nom Nom"). Tool will also discover others.
- `brand_config` — path to brand config JSON (default: `brand_config.json`)
- `output_pdf` — path for the output PDF (default: `.tmp/competitive_report_YYYY-MM-DD.pdf`)

## Steps

### Step 1: Research Competitors
```
python tools/research_competitors.py \
  --business-name "<business_name>" \
  --business-description "<business_description>" \
  --competitors "<known_competitors>" \
  --output .tmp/competitor_raw.json
```

**Verify:** Output file exists at `.tmp/competitor_raw.json` and `discovery_results` contains at least 2 items.

**If fewer than 2 results:** The business description may be too niche. Broaden it by removing industry-specific jargon and retrying with a more general category (e.g., "organic pet food" instead of "USDA-certified freeze-dried raw dog food"). If Tavily quota is exhausted, the error will say "429" — wait or upgrade the plan.

### Step 2: Analyze Competitive Gap
```
python tools/analyze_competitive_gap.py \
  --research-file .tmp/competitor_raw.json \
  --business-name "<business_name>" \
  --business-description "<business_description>" \
  --output .tmp/analysis.json
```

**Verify:** Output file exists at `.tmp/analysis.json` and contains `competitors`, `gaps_and_opportunities`, and `priority_recommendations` fields.

**If invalid JSON after 2 retries:** The raw response is saved to `.tmp/analysis_raw.txt`. Review it, then paste it into the analysis prompt manually and ask Claude to reformat it as valid JSON matching the schema in `tools/analyze_competitive_gap.py`.

### Step 3: Generate PDF Report
```
python tools/generate_pdf_report.py \
  --analysis-file .tmp/analysis.json \
  --brand-config brand_config.json \
  --output .tmp/competitive_report_<YYYY-MM-DD>.pdf
```

**Verify:** Output PDF exists and is larger than 10 KB. Open it to confirm logo, colors, and all sections appear.

**If logo is missing:** Drop your logo file into `assets/logo.png` (PNG or SVG) and confirm `brand_config.json` has the correct `logo_path`. The report generates without it but looks less professional.

**If fonts look generic:** Google Fonts load during rendering (requires internet). If running offline, download Montserrat and Open Sans `.woff2` files into `assets/fonts/` and add `@font-face` declarations to `templates/report_template.html` pointing to them.

### Step 4: Save to Google Sheets (optional — skip if GOOGLE_SHEETS_ID not set)
```
python tools/save_to_sheets.py \
  --analysis-file .tmp/analysis.json \
  --pdf-filename competitive_report_<YYYY-MM-DD>.pdf
```

**Verify:** A new row appears in the "Competitive Analysis Log" tab of your Google Sheet.

**First run only:** A browser window will open for OAuth authorization. Sign in with the Google account that owns the Sheet and click Allow. This creates `token.json` in the project root.

**If auth fails:** Delete `token.json` and re-run to trigger re-authorization.

## Outputs
- **Branded PDF** at `.tmp/competitive_report_YYYY-MM-DD.pdf` — ready to share or present
- **Google Sheet row** in the "Competitive Analysis Log" tab — one row per run for trend tracking

## Brand Setup (one-time)
1. Edit `brand_config.json` in the project root:
   - Set `company_name` to your business name
   - Set `primary_color`, `secondary_color`, `accent_color` to your brand hex codes
   - Set `heading_font` and `body_font` to Google Fonts names (see fonts.google.com)
2. Drop your logo into `assets/logo.png` (PNG recommended; SVG also works)

## API Key Setup (one-time)
See `.env` for where to paste keys:
1. **Anthropic** — console.anthropic.com → API Keys
2. **Tavily** — tavily.com → Sign Up (free tier: 1,000 searches/month ≈ 100 report runs)
3. **Google Sheets** — console.cloud.google.com → New Project → Enable Sheets API → OAuth Desktop App → Download `credentials.json`

## Edge Cases
| Situation | Resolution |
|-----------|-----------|
| Tavily returns < 2 competitors | Broaden the business description; remove niche qualifiers |
| Claude returns malformed JSON | Script retries once automatically; on second failure, raw output saved to `.tmp/analysis_raw.txt` |
| Logo file missing | Report generates without logo; add `assets/logo.png` and rerun Step 3 |
| Google Sheets auth expired | Delete `token.json` and rerun Step 4 (re-auth browser popup) |
| Google Sheets tab missing | Script creates "Competitive Analysis Log" tab automatically on first run |
| Tavily quota exhausted (429 error) | ~100 runs/month on free tier; upgrade at tavily.com or wait for monthly reset |
| No internet during PDF generation | Fonts fall back to generic sans-serif; pre-download fonts into `assets/fonts/` to fix |

## Re-running for Market Monitoring
Run this workflow monthly (or whenever a major market event occurs). Each run:
- Produces a dated PDF you can archive
- Appends a row to the Google Sheet for trend comparison

Compare rows in the Sheet to spot when competitor strengths/weaknesses shift or new gaps emerge.
