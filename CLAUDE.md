# PhD Scholarship Tracker

Weekly scraper that collects **doctoral (PhD) positions in life sciences / biotech** across Europe
and renders them into one tabbed HTML report. Owner: Juan Gandioli (biologist). **PhD only — never postdoc.**

## What it produces
A single combined report, `scholarships_report.html`, with 7 tabs (all life-science/biotech only):

| Tab | Scope | Data file |
|-----|-------|-----------|
| 1. MSCA | MSCA + COFUND funding, countries FR/ES/IT/UK | `data/msca_doctoral_positions.{csv,json}` |
| 2. France | **Cancer-related** PhD in France (EURAXESS FR + doctorat.gouv.fr) | `data/france_phd.{csv,json}` |
| 3. Spain | **Cancer-related** PhD in Spain (EURAXESS ES + VHIO) + **la Caixa** calls | `data/spain_phd.{csv,json}` |
| 4. Industry | Industry/enterprise PhD in FR/ES | `data/industry_phd.{csv,json}` |
| 5. Cancer centres | Radar over 25+5 curated institutes (ES & FR) | `data/cancer_centres_radar.{csv,json}` |
| 6. MSCA Networks | Open MSCA Doctoral Network calls (EURAXESS *news*), FR/ES/IT/UK host node | `data/msca_networks.{csv,json}` |
| 7. Annual deadlines | Recurring schemes w/ estimated open/closed status | `data/annual_deadlines*.{csv,json}` |

CSV + JSON are the machine-readable outputs (R reads them via raw GitHub URLs). The weekly
GitHub Action (`.github/workflows/weekly.yml`) runs the whole thing and commits the refreshed data.

## Standing rules (do not violate without the user asking)
- **PhD / doctoral / predoctoral only** — exclude postdoc (EURAXESS researcher profile = 447 / R1).
- **Life-sciences/biotech only** (`config.LIFE_SCIENCES_ONLY = True`, keyword list in `config.py`).
- **Netherlands is dropped everywhere** — do not re-add NL.
- **Never drop la Caixa** — it lives in the Spain tab (exempt from the cancer filter).
- **France & Spain tabs are cancer-only** (`config.FR_ES_CANCER_ONLY = True`, `CANCER_KEYWORDS = ["cancer"]`,
  accent-insensitive). EURAXESS is matched on the listing card; doctorat.gouv on title + full project description.
- **Auto-hide closed positions**: once a deadline reaches 0 days left it is removed from data *and*
  report (`config.HIDE_CLOSED = True`, `MIN_DAYS_LEFT = 1`). Also hidden client-side in the report.
- All *what-to-scrape* knobs live in `config.py` (EURAXESS taxonomy term IDs). Edit there, not in scrapers.

## How to run
```bash
python run.py        # scrape all tabs -> writes data/*.csv + data/*.json
python report.py     # render data/*.json -> scholarships_report.html (+ standalone reports)
```
Per-tab debug flags: `--msca-only --france-only --spain-only --industry-only --radar-only --networks-only`,
plus `--no-details` (skip EURAXESS detail enrichment) and `--limit N`.

**Run preference:** run the build in the **foreground** and report results ASAP — never silent-background.
Caveat: a full `run.py` takes ~15 min but a single foreground call caps at 10 min and then auto-detaches;
when that happens, say so plainly and report the result the instant it finishes. (See memory `run-builds-foreground`.)

## Architecture notes / gotchas
- `sources/euraxess.py` is the core scraper (stdlib `html.parser`, no lxml). It **validates** every
  scrape and retries: EURAXESS serves degraded/unfiltered pages to cloud IPs, so a bad scrape is
  rejected and retried with a fresh session rather than overwriting good data. `SCRAPE_ATTEMPTS = 8`.
- `run.py` has a shared-scrape cache (`eur()`), so each EURAXESS facet set is scraped once per run and
  reused across tabs. A network error in one source skips that tab (keeps last-good data) — it never
  crashes the whole build.
- `sources/`: `euraxess.py`, `france.py` (EURAXESS FR + doctorat.gouv.fr), `spain.py` (EURAXESS ES +
  `vhio.py` + `lacaixa.py`), `cancer_radar.py` (curated CENTRES list, with per-centre `exclude`
  terms against look-alikes and `domains`: supervisor e-mail domains that catch doctorat.gouv offers
  naming only the lab, e.g. Gustave Roussy units in Villejuif), `euraxess_news.py` (MSCA Doctoral Networks), `deadlines.py`.
- doctorat.gouv.fr API: `https://app.doctorat.gouv.fr/api/propositions-these?...` (domain `"5"` =
  Biologie/médecine/santé). VHIO = Teamtailor board, title-only PhD matching to avoid staff jobs.

## Git / publishing
- All generated data files (`data/*.csv`, `data/*.json`, except the hand-curated
  `annual_deadlines.csv`) use `.gitattributes merge=ours`; before any merge run `git config merge.ours.driver true`
  so generated files never get conflict-marker corruption.
- `run_and_push.ps1` + the GitHub Action commit & push with a merge.ours retry. Push uses cached
  Git Credential Manager (gh CLI is **not** installed here).
- Commit trailer: `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.

## Do NOT
- Handle the user's LinkedIn (or any) username/password — credential entry is prohibited; LinkedIn
  coverage is best-effort via its public guest API only.
- Send the user's email (`jgandioli@guska.bio`) to any unrelated service.
