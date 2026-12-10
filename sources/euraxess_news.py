"""
Source: EURAXESS news — MSCA Doctoral Network PhD recruitment calls.

Individual MSCA Doctoral Network (DN) PhD vacancies are *not* posted on the
EURAXESS jobs portal: the consortia recruit through their own websites and only
announce the call as a EURAXESS **news** item (e.g. "Europe: 14 Fully Funded PhD
Positions ... under the dIscOverNET MSCA Doctoral Network"). The jobs scraper
therefore never sees them. This module scrapes the EURAXESS site-wide *news*
search for those announcements, keeps the ones that are life-science, still
accepting applications, and have a host node in our countries, and returns them
in the common record schema.

Search endpoint (server-rendered GET): /search?keys=<q>&type=news
Each result is an `.ecl-content-item` card with a /news/ link and a
"Last update:" date. The application deadline lives in the article body, so we
fetch each candidate's page to decide whether it is still open.
"""
from __future__ import annotations

import calendar
import datetime
import re
import time

from bs4 import BeautifulSoup

import config
from sources import euraxess

SEARCH_URL = f"{config.SITE_ROOT}/search"

# Keyword phrases that surface DN *recruitment* announcements (not the funding
# call that opens the programme to consortia). Several phrasings are used.
KEYWORDS = [
    "fully funded PhD positions doctoral network",
    "PhD positions MSCA doctoral network",
    "doctoral candidate positions MSCA network",
]

_MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)}
for _k, _v in list(_MONTHS.items()):
    _MONTHS[_k[:3]] = _v  # jan, feb, ...


def _safe_date(y: int, mo: int, d: int):
    """Build a date, clamping an overlong day (e.g. 31 Feb) to the month's last
    day instead of shifting every late-month deadline to the 28th."""
    try:
        last = calendar.monthrange(y, mo)[1]
        return datetime.date(y, mo, max(1, min(d, last)))
    except ValueError:
        return None


def _parse_date(text: str):
    """'17 January 2027' / '17/01/2027' -> datetime.date, else None."""
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text or "")
    if m and m.group(2).lower() in _MONTHS:
        return _safe_date(int(m.group(3)), _MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.search(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", text or "")
    if m:
        return _safe_date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def _network_name(title: str) -> str:
    """Pull the network acronym out of the headline, else a generic label."""
    for pat in (r"(?:under the|in the|in|through the|the)\s+([A-Za-z0-9][\w\-]{2,})\s+MSCA\s+Doctoral\s+Network",
                r"MSCA\s+Doctoral\s+Network\s+([A-Za-z0-9][\w\-]{2,})",
                r"MSCA\s+([A-Za-z0-9][\w\-]{2,})\s+Doctoral\s+Network"):
        m = re.search(pat, title, re.I)
        if m and m.group(1).lower() not in ("the", "msca"):
            return m.group(1)
    return "MSCA Doctoral Network"


def _search(session, keys: str, max_pages: int, verbose: bool) -> dict:
    """Return {slug: card} across up to max_pages of the news search."""
    out: dict[str, dict] = {}
    for page in range(max_pages):
        params = {"keys": keys, "type": "news"}
        if page:
            params["page"] = page
        try:
            r = session.get(SEARCH_URL, params=params, timeout=config.REQUEST_TIMEOUT)
        except Exception:
            break
        if r.status_code != 200:
            break
        soup = BeautifulSoup(r.text, "html.parser")
        items = soup.select(".ecl-content-item")
        if not items:
            break
        for it in items:
            a = it.select_one('a[href*="/news/"]')
            if not a:
                continue
            href = a.get("href", "")
            slug = href.split("/news/")[-1]           # identical across regional hubs
            url = href if href.startswith("http") else config.SITE_ROOT + href
            txt = it.get_text(" ", strip=True)
            dm = re.search(r"Last update:\s*(\d{1,2} [A-Za-z]+ \d{4})", txt)
            out.setdefault(slug, {"title": a.get_text(" ", strip=True), "url": url,
                                  "updated": dm.group(1) if dm else ""})
        time.sleep(config.REQUEST_DELAY_SECONDS)
    return out


def _get_ok(session, url):
    """GET that retries on throttling (429) and 5xx, honouring Retry-After.
    Returns a 200 response, or None if it could not be read (so the caller can
    tell 'throttled/failed' apart from 'article has no deadline')."""
    for attempt in range(1, config.MAX_RETRIES + 2):
        try:
            r = session.get(url, timeout=config.REQUEST_TIMEOUT)
        except Exception:
            time.sleep(min(2 ** attempt, 10))
            continue
        if r.status_code == 200:
            return r
        if r.status_code in (429, 503):
            ra = r.headers.get("Retry-After")
            wait = int(ra) if (ra or "").isdigit() else min(5 * attempt, 30)
            time.sleep(min(wait, 30))
            continue
        return None          # 4xx/other: a real miss, no point retrying
    return None


def _enrich(session, card: dict, countries) -> dict:
    """Fetch the article; add deadline, host countries, apply URL, life-sci flag.
    Returns {'error': True} if the page could not be read (throttled/failed),
    which is NOT the same as an article with no deadline."""
    r = _get_ok(session, card["url"])
    if r is None:
        return {"error": True}
    soup = BeautifulSoup(r.content, "html.parser")
    body = soup.get_text("\n", strip=True)

    deadline = None
    for pat in (r"(?:application\s+)?deadline[^\n:]*[:\s]+([^\n]{3,40})",
                r"deadline for (?:candidacies|applications)[^\n:]*[:\s]+([^\n]{3,40})",
                r"close[sd]?\s+on\s+([^\n]{3,40})",
                r"apply\s+by\s+([^\n]{3,40})"):
        m = re.search(pat, body, re.I)
        if m:
            d = _parse_date(m.group(1))
            if d:
                deadline = d
                break

    hosts = [c for c in countries if c in body]
    low = body.lower()
    life = any(kw in low for kw in config.LIFE_SCIENCE_KEYWORDS)

    apply_url = ""
    for a in soup.select('a[href^="http"]'):
        href = a.get("href", "")
        if "euraxess" in href or "europa.eu" in href:
            continue
        if re.search(r"appl|phd|project|career|recruit|doctoral|network", href, re.I):
            apply_url = href.split("?")[0]            # drop tracking query params
            break

    return {"deadline": deadline, "hosts": hosts, "life": life, "apply_url": apply_url}


def scrape(verbose: bool = True, months_back: int = 4, countries=None,
           max_pages: int = 6, max_articles: int = 45):
    """
    Open, life-science MSCA Doctoral Network PhD calls with a host node in
    `countries`. Returns records (common schema), or None if the search itself
    looks degraded (so run.py can keep last-good data).
    """
    countries = countries or config.NEWS_COUNTRIES
    session = euraxess._session()
    today = datetime.date.today()
    cutoff = today - datetime.timedelta(days=round(months_back * 30.4))

    cards: dict[str, dict] = {}
    for i, kw in enumerate(KEYWORDS):
        found = _search(session, kw, max_pages, verbose)
        if i == 0 and not found:
            if verbose:
                print("  EURAXESS news search returned nothing (degraded?)")
            return None                               # signal degraded -> keep last-good
        cards.update(found)
    if verbose:
        print(f"  EURAXESS news: {len(cards)} unique DN announcements")

    # Enrich newest-first and cap the number of article fetches, to stay polite
    # and avoid the throttling that silently dropped calls before.
    candidates = []
    for card in cards.values():
        title = card["title"]
        if "doctoral network" not in title.lower():
            continue
        if not re.search(r"phd|doctoral candidate|positions", title, re.I):
            continue
        upd = _parse_date(card["updated"])
        if upd and upd < cutoff:                 # skip stale announcements
            continue
        card["_upd"] = upd or datetime.date.min
        candidates.append(card)
    candidates.sort(key=lambda c: c["_upd"], reverse=True)
    candidates = candidates[:max_articles]

    records, seen_apply = [], set()
    attempted = errors = 0
    for card in candidates:
        title = card["title"]
        upd = card["_upd"] if card["_upd"] != datetime.date.min else None
        attempted += 1
        e = _enrich(session, card, countries)
        time.sleep(config.REQUEST_DELAY_SECONDS)
        if e.get("error"):                       # throttled/failed fetch, not a real miss
            errors += 1
            continue
        if config.LIFE_SCIENCES_ONLY and not e["life"]:
            continue
        if not e["hosts"]:                            # no node in our countries
            continue
        if not (e["deadline"] and e["deadline"] >= today):   # still accepting?
            continue
        # One network can be announced twice; collapse on the apply URL.
        if e["apply_url"]:
            if e["apply_url"] in seen_apply:
                continue
            seen_apply.add(e["apply_url"])
        net = _network_name(title)
        records.append({
            "source": "MSCA Network",
            "id": "dn-" + card["url"].split("/news/")[-1][:60],
            "title": title,
            "organisation": net,
            "host_institution": "",
            "country": ", ".join(e["hosts"]),
            "number_of_offers": "",
            "research_field": "Life sciences (MSCA Doctoral Network)",
            "researcher_profile": "First Stage Researcher (R1)",
            "funding_programme": "Horizon Europe - MSCA",
            "programme_type": "MSCA",
            "open_date": (upd.isoformat() if upd else ""),
            "deadline": e["deadline"].isoformat(),
            "deadline_display": e["deadline"].strftime("%d %b %Y"),
            "start_date": "", "employment_type": "", "hours_per_week": "",
            "education_level": "", "grant_agreement_number": "",
            "url": card["url"],
            "apply_url": e["apply_url"],
            "detail_available": "yes",
        })

    # If the feed throttled a large share of article reads, the result is
    # incomplete — keep last-good rather than writing a shrunken list.
    if attempted >= 5 and errors > 0.3 * attempted:
        if verbose:
            print(f"  MSCA Networks: {errors}/{attempted} article reads throttled/failed "
                  f"— degraded, keeping last-good")
        return None

    records.sort(key=lambda r: r["deadline"])
    if verbose:
        print(f"  MSCA Networks: {len(records)} open life-science DN call(s) "
              f"({attempted} articles read, {errors} failed)")
        for r in records:
            print(f"     [{r['deadline']}] {r['organisation']}: {r['title'][:60]}")
    return records


if __name__ == "__main__":
    scrape(verbose=True)
