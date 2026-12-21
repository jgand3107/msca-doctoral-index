"""
Cancer-centres radar — track *every* PhD coming out of a curated list of top
cancer research institutes in Spain & France.

Sources (chosen for comprehensiveness without hammering one site too hard):
  * doctorat.gouv.fr — the French national doctoral portal (one JSON call);
    matches the French institutes. All disciplines (a PhD at a cancer centre
    counts, whatever the field).
  * EURAXESS Spain (R1) — matches the Spanish institutes.
  * VHIO (Teamtailor) — Barcelona, #2 on the list, its own board.

Matching is by institute name/alias (accent-insensitive) against each offer's
organisation / lab / city / title. Add or edit institutes in CENTRES.
"""
from __future__ import annotations

import collections
import re
import unicodedata

from sources import euraxess, vhio, france

# Each centre: canonical name, country, city, and aliases to match on.
# Short aliases (<=5 chars) are matched on word boundaries to avoid false hits.
# Optional "exclude": if any of these terms appears, the centre is NOT matched
# (e.g. IRBLleida shares IRB Barcelona's Catalan name).
# Optional "domains": supervisor e-mail domains on doctorat.gouv.fr offers. Many
# offers name only the lab (e.g. "Biologie du Cancer et Métabolisme", Villejuif)
# and never the institute, but the supervisor's address gives it away. Matching
# the city instead would be wrong: Villejuif also hosts Paul-Brousse hospital labs.
CENTRES = [
    # --- France ---
    {"name": "Gustave Roussy", "country": "France", "city": "Villejuif (Paris)",
     "aliases": ["gustave roussy", "igr"], "domains": ["gustaveroussy.fr"]},
    {"name": "Institut Curie", "country": "France", "city": "Paris",
     "aliases": ["institut curie"], "domains": ["curie.fr"]},
    {"name": "Centre Léon Bérard / CRCL", "country": "France", "city": "Lyon",
     "aliases": ["leon berard", "crcl", "cancer research cent", "cancerologie de lyon"]},
    {"name": "Centre de Recherche des Cordeliers", "country": "France", "city": "Paris",
     "aliases": ["cordeliers"]},
    {"name": "Institut Paoli-Calmettes / CRCM", "country": "France", "city": "Marseille",
     "aliases": ["paoli-calmettes", "paoli calmettes", "crcm", "cancerologie de marseille"]},
    {"name": "Centre d'Immunologie de Marseille-Luminy (CIML)", "country": "France", "city": "Marseille",
     "aliases": ["immunologie de marseille", "marseille-luminy", "ciml"]},
    {"name": "IUCT-Oncopole / CRCT", "country": "France", "city": "Toulouse",
     "aliases": ["oncopole", "crct", "cancerologie de toulouse", "iuct"]},
    {"name": "Institut Cochin", "country": "France", "city": "Paris",
     "aliases": ["institut cochin"]},
    {"name": "IGBMC", "country": "France", "city": "Strasbourg",
     "aliases": ["igbmc", "genetique et de biologie moleculaire"], "domains": ["igbmc.fr"]},
    {"name": "Institut Bergonié", "country": "France", "city": "Bordeaux",
     "aliases": ["bergonie"]},
    {"name": "Institut Pasteur", "country": "France", "city": "Paris",
     "aliases": ["institut pasteur"], "domains": ["pasteur.fr"]},
    {"name": "Institut Imagine / Necker", "country": "France", "city": "Paris",
     "aliases": ["institut imagine", "imagine", "necker"], "domains": ["institutimagine.org"]},
    {"name": "Institut de Génétique Humaine (IGH)", "country": "France", "city": "Montpellier",
     "aliases": ["genetique humaine", "igh"], "domains": ["igh.cnrs.fr"]},
    # --- Spain ---
    {"name": "Vall d'Hebron Institute of Oncology (VHIO)", "country": "Spain", "city": "Barcelona",
     # Not the bare "vall d'hebron": that also hits VHIR (the hospital's general
     # research institute), whose groups are not oncology.
     "aliases": ["vhio", "vall d'hebron institute of oncology", "vall d hebron institute of oncology"],
     "exclude": ["vhir"]},
    {"name": "IRB Barcelona", "country": "Spain", "city": "Barcelona",
     "aliases": ["irb barcelona", "institute for research in biomedicine", "institut de recerca biomedica"],
     "exclude": ["lleida", "irblleida"]},
    {"name": "CNIO", "country": "Spain", "city": "Madrid",
     "aliases": ["cnio", "centro nacional de investigaciones oncologicas", "spanish national cancer"]},
    {"name": "IDIBAPS / Hospital Clínic", "country": "Spain", "city": "Barcelona",
     "aliases": ["idibaps", "hospital clinic"]},
    {"name": "Josep Carreras Leukaemia Research Institute", "country": "Spain", "city": "Barcelona",
     "aliases": ["josep carreras", "carreras leukaemia", "carreras leukemia"]},
    {"name": "Catalan Institute of Oncology / IDIBELL", "country": "Spain", "city": "Barcelona",
     "aliases": ["idibell", "catalan institute of oncology", "institut catala d'oncologia"]},
    {"name": "CIC-IBMCC", "country": "Spain", "city": "Salamanca",
     "aliases": ["cic-ibmcc", "ibmcc", "investigacion del cancer", "cancer research center salamanca"]},
    {"name": "Hospital 12 de Octubre / imas12", "country": "Spain", "city": "Madrid",
     "aliases": ["12 de octubre", "imas12", "doce de octubre"]},
    {"name": "IMIM / Hospital del Mar", "country": "Spain", "city": "Barcelona",
     "aliases": ["hospital del mar", "imim"]},
    {"name": "INCLIVA", "country": "Spain", "city": "Valencia",
     "aliases": ["incliva"]},
    {"name": "IBiS (Institute of Biomedicine of Seville)", "country": "Spain", "city": "Seville",
     "aliases": ["biomedicine of seville", "biomedicina de sevilla", "ibis"]},
    {"name": "CABIMER", "country": "Spain", "city": "Seville",
     "aliases": ["cabimer"]},
]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def match_centre(text: str, country: str | None = None):
    t = _norm(text)
    for c in CENTRES:
        if country and c["country"] != country:
            continue
        if any(_norm(x) in t for x in c.get("exclude", [])):
            continue
        for a in c["aliases"]:
            an = _norm(a)
            hit = (re.search(r"\b" + re.escape(an) + r"\b", t) if len(an) <= 5 else an in t)
            if hit:
                return c
    return None


_EMAIL_FIELDS = ("directionTheseEmail", "codirectionTheseEmail", "deposantEmail")


def match_domain(emails: str, country: str | None = None):
    """Match a centre by supervisor e-mail domain (exact domain or subdomain)."""
    doms = {d.lower() for d in re.findall(r"@([\w.-]+)", emails or "")}
    for c in CENTRES:
        if country and c["country"] != country:
            continue
        for want in c.get("domains", []):
            if any(d == want or d.endswith("." + want) for d in doms):
                return c
    return None


def _from_doctorat(items):
    out = []
    for it in (items or []):
        blob = " ".join(str(it.get(k) or "") for k in (
            "uniteRechercheLibelle", "etablissementLibelle",
            "uniteRechercheVille", "etablissementVille", "theseTitre"))
        c = match_centre(blob, country="France") or match_domain(
            " ".join(str(it.get(k) or "") for k in _EMAIL_FIELDS), country="France")
        if not c:
            continue
        rec = france.doctorat_record(it, c["city"])
        if not rec["title"]:          # untitled offers are useless in the report
            continue
        rec["centre"] = c["name"]
        out.append(rec)
    return out


def _from_euraxess_spain(spain_records):
    out = []
    for r in dict((id(x), x) for x in (spain_records or [])).values():
        blob = " ".join(str(r.get(k) or "") for k in
                        ("organisation", "host_institution", "locations", "title"))
        c = match_centre(blob, country="Spain")
        if not c:
            continue
        rec = dict(r)  # copy so we don't clobber the Spain tab's records
        rec["source"] = "EURAXESS"
        rec["centre"] = c["name"]
        rec["city"] = c["city"]
        out.append(rec)
    return out


def _from_vhio(vhio_records):
    out = []
    for r in (vhio_records or []):
        rec = dict(r)
        rec["centre"] = "Vall d'Hebron Institute of Oncology (VHIO)"
        rec["city"] = "Barcelona"
        out.append(rec)
    return out


def build(doctorat_items, spain_records, vhio_records, verbose: bool = True) -> list[dict]:
    out = (_from_doctorat(doctorat_items) + _from_euraxess_spain(spain_records)
           + _from_vhio(vhio_records))
    seen = {}
    for r in out:
        seen.setdefault(r.get("url") or r.get("id"), r)
    recs = list(seen.values())
    for r in recs:  # show the centre as the org, keep the raw lab in host_institution
        if r.get("centre"):
            r["organisation"] = r["centre"]
    if verbose:
        by = collections.Counter(r.get("centre") for r in recs)
        print(f"  cancer radar: {len(recs)} PhD across {len(by)} centres")
        for name, n in by.most_common():
            print(f"      {n:2}  {name}")
    return recs


def scrape(verbose: bool = True) -> list[dict]:
    """Standalone: fetch the data sources, then build (for --radar-only runs)."""
    try:
        spain, _ = euraxess.scrape_validated(
            facets=["job_research_profile:447", "job_country:788"],
            require_funding=False, verbose=False)
    except euraxess.ScrapeValidationError:
        spain = []
    try:
        vhio_recs = vhio.scrape(scholarships_only=True, verbose=False)
    except Exception:
        vhio_recs = []
    return build(france.fetch_doctorat_all(), spain, vhio_recs, verbose=verbose)
