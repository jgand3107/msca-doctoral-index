"""
Spain tracker — ALL biotech/life-science PhD vacancies in Spain.

Sources: EURAXESS Spain (R1, life-science) + VHIO (Barcelona oncology, its own
board) + la Caixa INPhINIT tracked calls. `build()` takes pre-fetched data so
run.py can scrape EURAXESS/VHIO once and share.
"""
from __future__ import annotations

from sources import euraxess, lacaixa


def build(eur_records, vhio_records=None, verbose=True):
    """With config.FR_ES_CANCER_ONLY, only cancer-related positions are kept
    (la Caixa tracked calls are always kept: standing rule)."""
    cancer_only = getattr(euraxess.config, "FR_ES_CANCER_ONLY", False)
    out, dropped = [], 0
    for r in (eur_records or []):
        if euraxess.is_life_science(r.get("research_field", "")):
            if cancer_only and not euraxess.is_cancer(euraxess.record_text(r)):
                dropped += 1
                continue
            r["source"] = "EURAXESS"
            out.append(r)
    n_eur = len(out)

    v = list(vhio_records or [])
    if cancer_only:   # VHIO records carry research_field "Cancer / oncology"
        v = [r for r in v if euraxess.is_cancer(euraxess.record_text(r))]
    for r in v:
        r.setdefault("city", "Barcelona")
    out += v

    lc = lacaixa.scrape(verbose=False)
    out += lc

    if verbose:
        label = "cancer-related life-science" if cancer_only else "life-science"
        print(f"  Spain: {len(out)} {label} PhD "
              f"(EURAXESS {n_eur} + VHIO {len(v)} + la Caixa {len(lc)})"
              + (f"; {dropped} non-cancer dropped" if cancer_only else ""))
    return out
