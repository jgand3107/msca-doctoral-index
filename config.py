"""
Configuration for the MSCA doctoral position scraper.

Edit this file to change *what* gets scraped. The values are EURAXESS
taxonomy term IDs, taken straight from the portal's own filter controls.
"""

# Base EURAXESS jobs search endpoint (server-rendered, GET-based facets).
BASE_URL = "https://euraxess.ec.europa.eu/jobs/search"
SITE_ROOT = "https://euraxess.ec.europa.eu"

# --- Researcher profile --------------------------------------------------
# 447 = First Stage Researcher (R1)  -> this is what excludes postdocs.
# (448 = R2 recognised / postdoc, 449 = R3, 450 = R4)
RESEARCHER_PROFILE = 447

# --- Funding programmes --------------------------------------------------
# Which EU funding programmes count as "MSCA doctoral".
# Field on the portal is (confusingly) named "job_is_eu_founded".
#   4348 = Horizon Europe - MSCA        (MSCA Doctoral Networks etc.)
#   4349 = Horizon Europe - COFUND      (co-funded doctoral programmes)
#   6051 = Horizon 2020                 (legacy; add if you want older MSCA)
FUNDING_PROGRAMMES = {
    4348: "Horizon Europe - MSCA",
    4349: "Horizon Europe - COFUND",
    # 6051: "Horizon 2020",   # uncomment to include legacy H2020 MSCA
}

# --- Politeness / robustness --------------------------------------------
REQUEST_DELAY_SECONDS = 1.0        # pause between page requests
REQUEST_TIMEOUT = 60               # per-request timeout (seconds)
MAX_RETRIES = 3                    # retries on transient network errors

# EURAXESS intermittently serves degraded pages to cloud IPs (e.g. GitHub
# Actions). A degraded scrape is rejected and the whole scrape is retried
# with a fresh session; these control how hard/long we try before giving up.
SCRAPE_ATTEMPTS = 8                # full-scrape attempts before aborting
RETRY_BACKOFF_SECONDS = 30         # base wait between attempts (grows per try)
# A realistic browser UA: EURAXESS sometimes serves degraded/unfiltered pages
# to obvious bots, so we present as a normal desktop browser.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# Safety cap so a portal change can never spin forever.
MAX_PAGES = 100

# --- Field filter (life sciences only) ----------------------------------
# EURAXESS tags each position with research fields. With this on, a position
# is kept only if ANY of its field tags matches one of the keywords below
# (case-insensitive substring). That keeps life-science posts — including
# interdisciplinary ones like biophysics, biomedical engineering, or
# computational biology — and drops social sciences, humanities, and non-life
# fields (pure engineering, physics, maths, computer science, chemistry, etc.).
# Set to False to keep every field. Edit the list to widen/narrow the net
# (e.g. add "environmental science", "chemistry", or "psycholog").
LIFE_SCIENCES_ONLY = True
LIFE_SCIENCE_KEYWORDS = [
    "biolog", "biochem", "biophys", "biotech", "biomedical",
    "biological engineering", "medical science", "medicine", "health science",
    "pharmacol", "pharmacy", "pharmaceutical", "neuroscience", "neurobiolog",
    "botany", "zoolog", "microbiolog", "genetic", "genomic", "proteomic",
    "immunolog", "virolog", "veterinary", "physiolog", "epidemiolog",
    "toxicolog", "agricultural science", "ecology", "cell biolog", "cancer",
    "molecular biolog", "bioinformatic", "life science",
]

# --- Country filters (per tab) -------------------------------------------
# Tab 1 (MSCA/COFUND) countries, and Tab 4 (industry) countries.
# Names as EURAXESS writes them (the UK is "United Kingdom").
MSCA_COUNTRIES = ["France", "Spain", "Italy", "United Kingdom"]
INDUSTRY_COUNTRIES = ["France", "Spain"]
# Back-compat alias (unused by the per-tab builds).
COUNTRIES_FILTER = MSCA_COUNTRIES

# --- Hide closed positions ----------------------------------------------
# Drop a position once its deadline is reached. MIN_DAYS_LEFT = 1 hides any
# position whose deadline is today (0 days left) or already past; a position
# with no deadline (e.g. "until filled", or a tracked call) is always kept.
# Set HIDE_CLOSED = False to keep everything.
HIDE_CLOSED = True
MIN_DAYS_LEFT = 1

# --- Detail-page enrichment ---------------------------------------------
# Each listing links to /jobs/<id>, whose detail page carries contract type,
# weekly hours, required education level, the Marie Curie grant number, and
# (rarely) an offer start date. Enabling this fetches one extra page per
# listing. Detail URLs occasionally redirect to the search page; the scraper
# probes a few first and skips the whole batch if the portal is redirecting
# everything, so a run never fails because of it.
# Set to False for a much faster run that keeps every listing column + dates.
ENRICH_DETAILS = True

# --- Output --------------------------------------------------------------
OUTPUT_DIR = "data"
# Tab 1 (MSCA): EURAXESS MSCA/COFUND (life-science, MSCA_COUNTRIES). Filename
# kept stable so existing raw-URL / R readers keep working.
CSV_FILE = "msca_doctoral_positions.csv"
JSON_FILE = "msca_doctoral_positions.json"
# Tab 4 (industry): EURAXESS R1 at industry organisations (life-science,
# INDUSTRY_COUNTRIES). 533 = Large Enterprise, 537 = SME & Start-up.
INDUSTRY_ORG_TYPES = [533, 537]
TIER3_CSV_FILE = "industry_phd.csv"
TIER3_JSON_FILE = "industry_phd.json"
# Tab 2 (everything France): all life-science PhD in France
# (EURAXESS France + doctorat.gouv.fr).
FRANCE_ENABLED = True
FRANCE_COUNTRY_CODE = 793           # EURAXESS country code for France
FRANCE_CSV_FILE = "france_phd.csv"
FRANCE_JSON_FILE = "france_phd.json"
# Cancer-only filter for Tab 2 (France) and Tab 3 (Spain): keep a position only
# if one of CANCER_KEYWORDS appears in it (case- and accent-insensitive
# substring, so "cancer" also catches cáncer, cancérologie, anticancéreux).
# Searched text: EURAXESS = title, research field, organisation, host, location
# (the listing card); doctorat.gouv.fr = title, lab, field, theme and the full
# project description. la Caixa tracked calls are always kept (standing rule).
FR_ES_CANCER_ONLY = True
CANCER_KEYWORDS = ["cancer"]
# Tab 3 (everything Spain): all life-science PhD in Spain
# (EURAXESS Spain + VHIO + la Caixa).
SPAIN_ENABLED = True
SPAIN_COUNTRY_CODE = 788            # EURAXESS country code for Spain
SPAIN_CSV_FILE = "spain_phd.csv"
SPAIN_JSON_FILE = "spain_phd.json"
# Cancer-centres radar: every PhD from the curated institutes (see
# sources/cancer_radar.py CENTRES). doctorat.gouv.fr + EURAXESS Spain + VHIO.
RADAR_ENABLED = True
RADAR_CSV_FILE = "cancer_centres_radar.csv"
RADAR_JSON_FILE = "cancer_centres_radar.json"
# MSCA Doctoral Networks: individual DN PhD vacancies are advertised as
# EURAXESS *news* (not jobs) and recruited on the consortium's own site, so the
# jobs scraper misses them. This tab scrapes EURAXESS news for open DN calls
# (life-science, still accepting, with a host node in NEWS_COUNTRIES).
NEWS_ENABLED = True
NEWS_CSV_FILE = "msca_networks.csv"
NEWS_JSON_FILE = "msca_networks.json"
NEWS_COUNTRIES = ["France", "Spain", "Italy", "United Kingdom"]
NEWS_MONTHS_BACK = 4                 # ignore announcements older than this
META_FILE = "last_run.json"
