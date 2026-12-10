#!/usr/bin/env python3
"""Auto-discover publications and sync citation + journal metrics from ORCID, OpenAlex, and Crossref.

Uses only the Python standard library so it runs in GitHub Actions with zero setup.
"""

from __future__ import annotations

import html
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ORCID = "0009-0009-6293-0805"
MAILTO = "abhishek.alagarasu@gmail.com"
USER_AGENT = f"AbhishekYadavProfileBot/1.2 (mailto:{MAILTO})"

CURATED_DOIS = [
    # First-author (8)
    "10.3846/ntcs.2026.26251",
    "10.3846/jcem.2026.26849",
    "10.1002/sd.70356",
    "10.15837/ijccc.2025.6.7240",
    "10.1002/slct.202502867",
    "10.1007/s43069-025-00486-1",
    "10.22105/masi.v2i2.71",
    "10.1007/s43069-024-00395-9",
    # Co-authored (6)
    "10.15388/26-INFOR641",
    "10.1142/S0219622026500768",
    "10.3846/ijspm.2026.26871",
    "10.32604/cmc.2025.069951",
    "10.1016/j.asoc.2025.114216",
    "10.1007/978-3-031-73494-6_27",
]

# DOIs from OpenAlex author disambiguation that belong to other authors
EXCLUDED_DOIS = {
    "10.1088/1755-1315/1032/1/012038",
}


def fetch_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> dict | None:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        return None


def norm_doi(raw: str | None) -> str:
    if not raw:
        return ""
    return raw.strip().replace("https://doi.org/", "").replace("http://doi.org/", "").lower()


def discover_from_orcid() -> set[str]:
    found: set[str] = set()
    data = fetch_json(
        f"https://pub.orcid.org/v3.0/{ORCID}/works",
        headers={"Accept": "application/json"},
    )
    if not data:
        return found
    for group in data.get("group") or []:
        for ext in (group.get("external-ids") or {}).get("external-id") or []:
            if ext.get("external-id-type") == "doi":
                d = norm_doi(ext.get("external-id-value"))
                if d:
                    found.add(d)
    return found


def discover_from_openalex() -> set[str]:
    found: set[str] = set()
    data = fetch_json(
        f"https://api.openalex.org/works?filter=author.orcid:{ORCID}&per-page=100&mailto={MAILTO}"
    )
    if not data:
        return found
    for work in data.get("results") or []:
        d = norm_doi(work.get("doi"))
        if d:
            found.add(d)
    return found


def discover_from_crossref() -> set[str]:
    found: set[str] = set()
    data = fetch_json(
        f"https://api.crossref.org/works?filter=orcid:{ORCID}&rows=100&mailto={MAILTO}"
    )
    if not data:
        return found
    for item in (data.get("message") or {}).get("items") or []:
        d = norm_doi(item.get("DOI"))
        if d:
            found.add(d)
    return found


def compute_h_index(counts: list[int]) -> int:
    sorted_counts = sorted(counts, reverse=True)
    h = 0
    for i, c in enumerate(sorted_counts, start=1):
        if c >= i:
            h = i
        else:
            break
    return h


def fetch_source_metrics(source_id: str | None, cache: dict[str, dict]) -> dict:
    if not source_id:
        return {}
    if source_id in cache:
        return cache[source_id]
    short_id = source_id.rstrip("/").split("/")[-1]
    src = fetch_json(f"https://api.openalex.org/sources/{short_id}?mailto={MAILTO}")
    if not src:
        cache[source_id] = {}
        return {}
    stats = src.get("summary_stats") or {}
    info = {
        "journal_2yr_citedness": round(float(stats.get("2yr_mean_citedness") or 0), 2),
        "journal_h_index": stats.get("h_index"),
        "is_in_doaj": bool(src.get("is_in_doaj", False)),
        "is_core": bool(src.get("is_core", False)),
    }
    cache[source_id] = info
    return info


def load_abdc_lookup() -> tuple[dict[str, str], dict[str, str]]:
    path = Path(__file__).resolve().parent.parent / "data" / "abdc_2025.json"
    if not path.exists():
        return {}, {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("by_issn") or {}, data.get("by_title") or {}


def match_abdc(
    venue: str,
    issns: list[str],
    by_issn: dict[str, str],
    by_title: dict[str, str],
) -> str | None:
    for issn in issns:
        key = issn.strip().upper()
        if key in by_issn:
            return by_issn[key]
    norm_venue = " ".join(venue.strip().lower().split())
    return by_title.get(norm_venue)


def reconstruct_abstract(inv_idx: dict | None, cr_data: dict | None) -> str | None:
    if inv_idx:
        words: list[tuple[int, str]] = []
        for word, positions in inv_idx.items():
            for pos in positions:
                words.append((pos, word))
        words.sort(key=lambda x: x[0])
        text = " ".join(w for _, w in words).strip()
        if text:
            return text
    if cr_data:
        raw = (cr_data.get("message") or {}).get("abstract")
        if raw:
            import re
            clean = re.sub(r"<[^>]+>", " ", raw)
            clean = " ".join(clean.split()).strip()
            if clean:
                return clean
    return None


# Upstream records sometimes carry broken characters (e.g. "Y�ksel", "Din&ccedil;er").
AUTHOR_FIXES = {
    "Y�ksel": "Yüksel",
    "Dinçer": "Dinçer",
}


def fix_author(name: str) -> str:
    name = html.unescape(name)
    for bad, good in AUTHOR_FIXES.items():
        name = name.replace(bad, good)
    return name


def extract_metadata(doi: str, oa_data: dict | None, cr_data: dict | None) -> dict:
    title = ""
    year = None
    venue = ""
    volume = None
    issue = None
    pages = None
    authors: list[str] = []

    if oa_data:
        title = oa_data.get("title") or ""
        year = oa_data.get("publication_year")
        src = ((oa_data.get("primary_location") or {}).get("source") or {}).get("display_name")
        if src:
            venue = src
        bib = oa_data.get("biblio") or {}
        volume = bib.get("volume") or None
        issue = bib.get("issue") or None
        fp, lp = bib.get("first_page"), bib.get("last_page")
        if fp and lp:
            pages = f"{fp}–{lp}"
        elif fp:
            pages = str(fp)
        for a in oa_data.get("authorships") or []:
            name = (a.get("author") or {}).get("display_name", "").strip()
            if name:
                parts = name.split()
                if len(parts) > 1:
                    initials = " ".join(f"{p[0]}." for p in parts[:-1] if p)
                    authors.append(f"{parts[-1]}, {initials}")
                else:
                    authors.append(name)

    if cr_data:
        msg = cr_data.get("message") or {}
        if not title and msg.get("title"):
            title = msg["title"][0]
        if not venue and msg.get("container-title"):
            venue = msg["container-title"][0]
        if not volume and msg.get("volume"):
            volume = msg["volume"]
        if not issue and msg.get("issue"):
            issue = msg["issue"]
        if not pages and msg.get("page"):
            pages = str(msg["page"]).replace("-", "–")
        if not year:
            parts = ((msg.get("issued") or {}).get("date-parts") or [[]])[0]
            if parts:
                year = parts[0]
        cr_authors: list[str] = []
        for a in msg.get("author") or []:
            fam = html.unescape(a.get("family", ""))
            giv = html.unescape(a.get("given", ""))
            if fam and giv:
                initials = " ".join(f"{p[0]}." for p in giv.split() if p)
                cr_authors.append(f"{fam}, {initials}")
            elif fam:
                cr_authors.append(fam)
        # Crossref keeps diacritics/entities more faithfully than OpenAlex display names
        if cr_authors and len(cr_authors) >= len(authors):
            authors = cr_authors

    authors = [fix_author(a) for a in authors]
    return {
        "id": doi.replace("/", "-").replace(".", "-"),
        "role": "first" if authors and authors[0].startswith("Yadav") else "coauthor",
        "type": "article",
        "doi": doi,
        "title": title or doi,
        "year": year or 2026,
        "journal": venue or "Peer-Reviewed Publication",
        "volume": volume,
        "issue": issue,
        "pages": pages,
        "authors": authors or ["Yadav, A."],
    }


def main() -> None:
    by_issn, by_title = load_abdc_lookup()
    curated_map = {norm_doi(d): d for d in CURATED_DOIS}
    discovered_dois = (
        discover_from_orcid() | discover_from_openalex() | discover_from_crossref()
    ) - EXCLUDED_DOIS

    all_dois = list(CURATED_DOIS)
    for d in sorted(discovered_dois):
        if d not in curated_map:
            all_dois.append(d)

    papers: dict[str, dict] = {}
    discovered_works: list[dict] = []
    yearly_citations: dict[str, int] = {}
    source_cache: dict[str, dict] = {}

    for doi in all_dois:
        encoded = urllib.parse.quote(f"https://doi.org/{doi}", safe="")
        oa_data = fetch_json(
            f"https://api.openalex.org/works/{encoded}?mailto={MAILTO}"
        )
        cr_data = fetch_json(
            f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
        )

        oa_cites = int(oa_data.get("cited_by_count", 0)) if oa_data else 0
        cr_cites = (
            int(cr_data.get("message", {}).get("is-referenced-by-count", 0))
            if cr_data
            else 0
        )
        best_cites = max(oa_cites, cr_cites)

        is_oa = False
        oa_url = None
        src_metrics: dict = {}
        issns: list[str] = []
        venue_name = ""
        if oa_data:
            oa_info = oa_data.get("open_access") or {}
            is_oa = bool(oa_info.get("is_oa", False))
            oa_url = oa_info.get("oa_url")
            src = (oa_data.get("primary_location") or {}).get("source") or {}
            src_id = src.get("id")
            venue_name = src.get("display_name") or ""
            issns.extend(src.get("issn") or [])
            src_metrics = fetch_source_metrics(src_id, source_cache)
            for entry in oa_data.get("counts_by_year") or []:
                yr = str(entry.get("year"))
                yearly_citations[yr] = yearly_citations.get(yr, 0) + int(
                    entry.get("cited_by_count", 0)
                )
        if cr_data:
            msg = cr_data.get("message") or {}
            issns.extend(msg.get("ISSN") or [])
            if not venue_name and msg.get("container-title"):
                venue_name = msg["container-title"][0]

        abdc_rating = match_abdc(venue_name, issns, by_issn, by_title)
        abstract_text = reconstruct_abstract(
            oa_data.get("abstract_inverted_index") if oa_data else None,
            cr_data,
        )

        papers[doi] = {
            "citations": best_cites,
            "openalex_citations": oa_cites,
            "crossref_citations": cr_cites,
            "is_oa": is_oa,
            "oa_url": oa_url,
            "abdc_2025": abdc_rating,
            "abstract": abstract_text,
            **src_metrics,
        }

        if norm_doi(doi) not in curated_map:
            meta = extract_metadata(doi, oa_data, cr_data)
            meta["abdc"] = abdc_rating
            is_preprint = doi.lower().startswith("10.2139/ssrn.") or (
                ((cr_data or {}).get("message") or {}).get("subtype") == "preprint"
            )
            meta["note"] = (
                "Preprint" if is_preprint else ("DOAJ" if src_metrics.get("is_in_doaj") else None)
            )
            discovered_works.append(meta)

    counts = [p["citations"] for p in papers.values()]
    output = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "ORCID + OpenAlex + Crossref",
        "orcid": ORCID,
        "total_publications": len(all_dois),
        "discovered_count": len(discovered_works),
        "total_citations": sum(counts),
        "h_index": compute_h_index(counts),
        "i10_index": sum(1 for c in counts if c >= 10),
        "yearly_citations": dict(sorted(yearly_citations.items())),
        "discovered_works": discovered_works,
        "papers": papers,
    }

    out_path = Path(__file__).resolve().parent.parent / "data" / "metrics.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(
        f"Synced {len(all_dois)} papers ({len(discovered_works)} newly discovered): "
        f"{output['total_citations']} citations, h-index={output['h_index']}, i10-index={output['i10_index']}"
    )


if __name__ == "__main__":
    main()
