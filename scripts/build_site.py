#!/usr/bin/env python3
"""Build index.html and og-card.png from data/site.json + data/metrics.json."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))
METRICS_PATH = ROOT / "data" / "metrics.json"
METRICS = json.loads(METRICS_PATH.read_text(encoding="utf-8")) if METRICS_PATH.exists() else {}


def e(val: object) -> str:
    return html.escape(str(val), quote=True)


def generate_og_card() -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return

    out = ROOT / "assets" / "img" / "og-card.png"
    img = Image.new("RGB", (1200, 630), "#fafaf8")
    draw = ImageDraw.Draw(img)

    draw.rectangle([40, 40, 1160, 590], outline="#d4d4cd", width=2)
    draw.rectangle([40, 40, 52, 590], fill="#141619")

    try:
        font_lg = ImageFont.truetype("C:/Windows/Fonts/georgia.ttf", 62)
        font_md = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 30)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 22)
    except OSError:
        font_lg = font_md = font_sm = ImageFont.load_default()

    p = SITE["profile"]
    draw.text((96, 130), p["name"], fill="#141619", font=font_lg)
    draw.text((96, 220), f"{p['role']} · {p['affiliationShort']}", fill="#141619", font=font_md)
    draw.text((96, 290), "AI Governance · Human-AI Decision Analytics · Applied NLP", fill="#4b525c", font=font_md)
    draw.text((96, 480), "regiusherder.github.io  |  ORCID 0009-0009-6293-0805", fill="#5c6470", font=font_sm)
    img.save(out)


def fmt_authors_html(authors: list[str]) -> str:
    parts = [f"<strong>{e(a)}</strong>" if a == "Yadav, A." else e(a) for a in authors]
    if len(parts) <= 1:
        return "".join(parts)
    if len(parts) == 2:
        return f"{parts[0]} &amp; {parts[1]}"
    return ", ".join(parts[:-1]) + f", &amp; {parts[-1]}"


def fmt_venue(pub: dict) -> str:
    v = e(pub["journal"])
    vol = pub.get("volume")
    iss = pub.get("issue")
    pg = pub.get("pages")
    if vol and iss:
        v += f", {e(vol)}({e(iss)})"
    elif vol:
        v += f", {e(vol)}"
    if pg:
        v += f", {e(pg)}"
    return v


def paper_metrics(doi: str) -> dict:
    papers = METRICS.get("papers") or {}
    return papers.get(doi) or papers.get(doi.lower()) or {}


def merged_publications() -> list[dict]:
    pubs = list(SITE["publications"])
    seen = {p["doi"].strip().lower() for p in pubs}
    for dw in METRICS.get("discovered_works") or []:
        d = (dw.get("doi") or "").strip().lower()
        if not d or d in seen:
            continue
        seen.add(d)
        pubs.insert(
            0,
            {
                "id": dw.get("id") or d.replace("/", "-"),
                "featured": False,
                "role": dw.get("role") or "coauthor",
                "year": dw.get("year") or 2026,
                "type": dw.get("type") or "article",
                "title": dw.get("title") or d,
                "authors": dw.get("authors") if isinstance(dw.get("authors"), list) else ["Yadav, A."],
                "journal": dw.get("journal") or dw.get("venue") or "Peer-Reviewed Publication",
                "volume": dw.get("volume"),
                "issue": dw.get("issue"),
                "pages": dw.get("pages"),
                "doi": dw["doi"],
                "abdc": dw.get("abdc") or paper_metrics(dw["doi"]).get("abdc_2025"),
                "note": dw.get("note") or ("DOAJ" if paper_metrics(dw["doi"]).get("is_in_doaj") else None),
            },
        )
    return pubs


def clean_abstract(text: str | None) -> str:
    if not text:
        return ""
    s = text.strip()
    if s.upper().startswith("ABSTRACT "):
        s = s[9:].strip()
    return s


def render_abstract_block(doi: str) -> str:
    pm = paper_metrics(doi)
    abs_text = clean_abstract(pm.get("abstract"))
    if not abs_text:
        return ""
    return f'<details class="pub-abstract"><summary>Abstract</summary><p>{e(abs_text)}</p></details>'


def render_featured_card(pub: dict) -> str:
    pm = paper_metrics(pub["doi"])
    cites = int(pm.get("citations") or 0)
    badges = []
    if pub.get("abdc"):
        badges.append(f'<span class="badge">ABDC 2025: {e(pub["abdc"])}</span>')
    if pm.get("is_in_doaj"):
        badges.append('<span class="badge">DOAJ</span>')
    if pm.get("journal_2yr_citedness"):
        badges.append(f'<span class="badge">2-Yr Citedness: {pm["journal_2yr_citedness"]}</span>')
    if pm.get("journal_h_index"):
        badges.append(f'<span class="badge">Journal h: {pm["journal_h_index"]}</span>')
    if "Thesis" in str(pub.get("note") or ""):
        badges.append('<span class="badge">Master\'s Thesis</span>')
    if cites >= 1:
        badges.append(f'<span class="badge" data-cite-doi="{e(pub["doi"])}">Citations: {cites}</span>')
    if pm.get("is_oa") and pm.get("oa_url"):
        badges.append(f'<a class="badge" href="{e(pm["oa_url"])}" target="_blank" rel="noopener">Open Access ↗</a>')
    badge_html = "".join(badges)
    abs_text = clean_abstract(pm.get("abstract"))
    lead_sentence = abs_text.split(". ")[0].strip() + "." if abs_text and ". " in abs_text else ""
    finding_html = f'<p class="pub-finding">{e(lead_sentence)}</p>' if lead_sentence else ""

    return f"""          <article class="card">
            <h4 class="pub-title"><a href="https://doi.org/{e(pub['doi'])}" target="_blank" rel="noopener">{e(pub['title'])}</a></h4>
            <p class="pub-authors">{fmt_authors_html(pub['authors'])} ({pub['year']})</p>
            <p class="pub-meta-line">{fmt_venue(pub)} · <span class="pub-doi">{e(pub['doi'])}</span></p>
            {finding_html}
            <div class="pub-footer">
              <div class="badge-row">{badge_html}</div>
              <button class="cite-link" data-bib="{e(pub['id'])}">Cite</button>
            </div>
            {render_abstract_block(pub['doi'])}
          </article>"""


def render_pub_row(pub: dict) -> str:
    pm = paper_metrics(pub["doi"])
    cites = int(pm.get("citations") or 0)
    notes = []
    abdc = pub.get("abdc")
    pub_note = str(pub.get("note") or "")
    # Show ABDC rating (only once — skip if note already encodes it verbatim)
    if abdc:
        notes.append(f"ABDC {e(abdc)}")
    # Show note only if it carries information beyond a bare "ABDC X" label
    if pub_note and pub_note.strip() != f"ABDC {abdc}":
        # Strip redundant "ABDC X ·" prefix if present
        clean_note = pub_note
        if abdc and clean_note.startswith(f"ABDC {abdc}"):
            clean_note = clean_note[len(f"ABDC {abdc}"):].lstrip(" ·").strip()
        if clean_note:
            notes.append(e(clean_note))
    if pm.get("is_in_doaj"):
        notes.append("DOAJ")
    if pm.get("journal_2yr_citedness"):
        notes.append(f"2-Yr: {pm['journal_2yr_citedness']}")
    if pm.get("journal_h_index"):
        notes.append(f"J-h: {pm['journal_h_index']}")
    if cites >= 1:
        notes.append(f"Cited by {cites}")
    oa_link = (
        f' · <a class="pub-note" href="{e(pm["oa_url"])}" target="_blank" rel="noopener">OA ↗</a>'
        if pm.get("is_oa") and pm.get("oa_url")
        else ""
    )
    note_str = f' · <span class="pub-note">{" · ".join(notes)}</span>' if notes else ""

    return f"""          <article class="pub-row pub-item" data-role="{e(pub['role'])}" data-year="{pub['year']}">
            <div class="pub-year-gutter">{pub['year']}</div>
            <div>
              <h4 class="pub-title"><a href="https://doi.org/{e(pub['doi'])}" target="_blank" rel="noopener">{e(pub['title'])}</a></h4>
              <p class="pub-authors">{fmt_authors_html(pub['authors'])}</p>
              <p class="pub-meta-line">{fmt_venue(pub)}</p>
              <p class="pub-sub-line"><span class="pub-doi">{e(pub['doi'])}</span>{note_str}{oa_link}</p>
              {render_abstract_block(pub['doi'])}
            </div>
            <div class="pub-row-actions">
              <button class="cite-link" data-bib="{e(pub['id'])}">Cite</button>
            </div>
          </article>"""


def head_common(title: str, desc: str, canonical: str, css_href: str) -> str:
    return f"""  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}" />
  <meta name="color-scheme" content="light dark" />
  <meta name="theme-color" content="#fafaf8" media="(prefers-color-scheme: light)" />
  <meta name="theme-color" content="#0e1014" media="(prefers-color-scheme: dark)" />
  <link rel="canonical" href="{e(canonical)}" />
  <meta property="og:title" content="{e(title)}" />
  <meta property="og:description" content="{e(desc)}" />
  <meta property="og:type" content="website" />
  <meta property="og:url" content="{e(canonical)}" />
  <meta property="og:image" content="https://regiusherder.github.io/assets/img/og-card.png" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{e(title)}" />
  <meta name="twitter:description" content="{e(desc)}" />
  <meta name="twitter:image" content="https://regiusherder.github.io/assets/img/og-card.png" />
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='4' fill='%23141619'/%3E%3Ctext x='16' y='22' text-anchor='middle' font-family='Georgia,serif' font-size='16' font-weight='bold' fill='%23ffffff'%3EAY%3C/text%3E%3C/svg%3E" />
  <script>
    (function () {{
      try {{
        var saved = localStorage.getItem("theme");
        var theme = saved || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
        document.documentElement.setAttribute("data-theme", theme);
      }} catch (e) {{
        var dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
      }}
    }})();
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="{e(css_href)}" />"""


def build_index() -> None:
    p = SITE["profile"]
    pubs = merged_publications()
    first_count = sum(1 for pub in pubs if pub["role"] == "first")
    total_cites = int(METRICS.get("total_citations") or 47)
    h_index = int(METRICS.get("h_index") or 5)
    i10_index = int(METRICS.get("i10_index") or 2)
    yearly = METRICS.get("yearly_citations") or {"2024": 3, "2025": 10, "2026": 34}
    max_yr = max([1, *yearly.values()])
    chart_bars = "\n".join(
        f"""            <div class="bar-col" title="{e(yr)}: {cnt} citations">
              <span class="bar-num">{cnt}</span>
              <div class="bar-fill" style="height:{max(10, round((cnt / max_yr) * 100))}%"></div>
              <span class="bar-yr">{e(yr)}</span>
            </div>"""
        for yr, cnt in sorted(yearly.items())
    )
    updated_dt = METRICS.get("updated_at")
    if updated_dt:
        dt = datetime.fromisoformat(updated_dt.replace("Z", "+00:00"))
    else:
        dt = datetime.now(timezone.utc)
    updated_label = dt.strftime("%b %Y")

    rows_html = "\n".join(render_pub_row(pub) for pub in pubs)

    confs_html = "\n".join(
        f"""          <article class="card">
            <h4 class="pub-title">{e(c['title'])}</h4>
            <p class="pub-meta-line">{e(c['venue'])} · {e(c['date'])}</p>
            <div class="pub-footer">
              <span class="badge">{e(c['location'])}</span>
              {f'<a class="btn btn-xs" href="https://doi.org/{e(c["doi"])}" target="_blank" rel="noopener">Paper DOI ↗</a>' if c.get("doi") else ""}
            </div>
          </article>"""
        for c in SITE["conferences"]
    )

    projects_html = "\n".join(
        f"""          <article class="card card-flex">
            <div>
              <div class="project-kicker">{e(proj['kicker'])}</div>
              <h3 class="project-title">{e(proj['title'])}</h3>
              <p class="project-desc">{e(proj['desc'])}</p>
            </div>
            <div>
              <a class="btn btn-xs" href="{e(proj['url'])}" target="_blank" rel="noopener">GitHub ↗</a>
            </div>
          </article>"""
        for proj in SITE["projects"]
    )

    exp_html = "\n".join(
        f"""          <article class="card">
            <div class="exp-head">
              <h4 class="exp-org">{e(ex['org'])}</h4>
              <span class="exp-date">{e(ex['period'])} · {e(ex['location'])}</span>
            </div>
            <p class="exp-role">{e(ex['role'])}</p>
            <ul class="exp-bullets">{"".join(f"<li>{e(b)}</li>" for b in ex['bullets'])}</ul>
          </article>"""
        for ex in SITE["experience"]
    )

    edu = SITE["education"]
    skills_html = "\n".join(
        f"""            <div class="skill-row">
              <div class="skill-label">{e(s['group'])}</div>
              <div class="skill-items">{e(s['items'])}</div>
            </div>"""
        for s in SITE["skills"]
    )

    creds_html = "\n".join(
        f"""          <article class="card">
            <div class="exp-head">
              <h4 class="exp-org">{e(c['title'])}</h4>
              <span class="exp-date">{e(c['meta'])}</span>
            </div>
            <p class="cred-detail">{e(c['detail'])}</p>
          </article>"""
        for c in SITE["credentials"]
    )

    cite_payload = json.dumps(
        {
            "emailUser": p["emailUser"],
            "emailDomain": p["emailDomain"],
            "publications": pubs,
        },
        ensure_ascii=False,
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
{head_common("Abhishek Yadav — Information Systems Researcher, IIM Ahmedabad", "Abhishek Yadav — Information Systems Researcher at IIM Ahmedabad (Centre for Digital Transformation). Research in AI governance, decision science, applied NLP, and econometrics.", "https://regiusherder.github.io/", "assets/css/styles.css?v=14")}
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "Person",
    "name": "Abhishek Yadav",
    "jobTitle": "Information Systems Researcher",
    "affiliation": {{
      "@type": "Organization",
      "name": "Indian Institute of Management Ahmedabad — Centre for Digital Transformation"
    }},
    "alumniOf": {{
      "@type": "CollegeOrUniversity",
      "name": "Amrita Vishwa Vidyapeetham"
    }},
    "url": "https://regiusherder.github.io/",
    "sameAs": [
      "https://scholar.google.com/citations?user=JKWwouQAAAAJ&hl=en",
      "https://orcid.org/0009-0009-6293-0805",
      "https://www.researchgate.net/profile/Abhishek-Yadav-142/",
      "https://www.webofscience.com/wos/author/record/MAI-2298-2025",
      "https://www.scopus.com/authid/detail.uri?authorId=59406070400",
      "https://www.linkedin.com/in/abhishekyadavds/",
      "https://github.com/regiusherder"
    ]
  }}
  </script>
</head>
<body>
  <nav class="mobile-nav" aria-label="Mobile section navigation">
    <div class="mobile-nav-scroll">
      <a href="#about" class="active" data-spy="about">§1 About</a>
      <a href="#publications" data-spy="publications">§2 Publications</a>
      <a href="#projects" data-spy="projects">§3 Projects &amp; Code</a>
      <a href="#cv" data-spy="cv">§4 CV</a>
    </div>
  </nav>

  <div class="shell">
    <aside class="sidebar">
      <div>
        <div class="identity-top">
          <div class="avatar-frame">
            <img src="assets/img/profile2.jpg" alt="Abhishek Yadav" />
          </div>
          <div>
            <div class="eyebrow">{e(p['affiliationShort'])}</div>
            <h1 class="hero-name">{e(p['name'])}</h1>
          </div>
        </div>

        <p class="hero-role">{e(p['role'])}</p>
        <p class="hero-bio">{e(p['railBio'])}</p>

        <nav class="rail-nav" aria-label="Section navigation">
          <a href="#about" class="rail-link active" data-spy="about"><span class="marker">§1</span> About</a>
          <a href="#publications" class="rail-link" data-spy="publications"><span class="marker">§2</span> Publications</a>
          <a href="#projects" class="rail-link" data-spy="projects"><span class="marker">§3</span> Projects &amp; Code</a>
          <a href="#cv" class="rail-link" data-spy="cv"><span class="marker">§4</span> CV</a>
        </nav>
      </div>

      <div>
        <div class="rail-actions">
          <a class="btn btn-primary" href="assets/Abhishek_Yadav_CV.pdf" target="_blank" rel="noopener">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M12 18v-6M9 15l3 3 3-3"/></svg>
            CV (PDF)
          </a>
          <button id="theme-toggle" class="btn">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3v18a9 9 0 0 0 0-18z" fill="currentColor"/></svg>
            Dark mode
          </button>
          <button id="cmd-open-btn" class="btn" title="Quick search (Ctrl+K)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
            Search
          </button>
        </div>

        <div class="icon-dock" aria-label="Academic and contact profiles">
          <a class="icon-key js-email-link" href="#about" title="Email: abhishek.alagarasu@gmail.com">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="1"/><path d="m3 7 9 6 9-6"/></svg>
            <span>Email</span>
          </a>
          <a class="icon-key" href="{e(p['scholarUrl'])}" target="_blank" rel="noopener" title="Google Scholar">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M12 3 2 9l10 6 10-6-10-6z"/><path d="M6 12v5c0 2 3 4 6 4s6-2 6-4v-5"/></svg>
            <span>Scholar</span>
          </a>
          <a class="icon-key" href="https://orcid.org/{e(p['orcid'])}" target="_blank" rel="noopener" title="ORCID: {e(p['orcid'])}">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9 10v6M13 10h2.5a2.5 2.5 0 0 1 0 5H13v-5z"/></svg>
            <span>ORCID</span>
          </a>
          <a class="icon-key" href="{e(p['researchGateUrl'])}" target="_blank" rel="noopener" title="ResearchGate">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M5 19V5h6a4 4 0 0 1 0 8H5m6 0 4 6m2-11a3 3 0 1 1 0 6"/></svg>
            <span>ResearchGate</span>
          </a>
          <a class="icon-key" href="{e(p['wosUrl'])}" target="_blank" rel="noopener" title="Web of Science">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>
            <span>WoS</span>
          </a>
          <a class="icon-key" href="{e(p['scopusUrl'])}" target="_blank" rel="noopener" title="Scopus Author ID 59406070400">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4M8 11h6M11 8v6"/></svg>
            <span>Scopus</span>
          </a>
          <a class="icon-key" href="{e(p['linkedinUrl'])}" target="_blank" rel="noopener" title="LinkedIn">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 11v5M8 8v.01M12 16v-5m0 2a2.5 2.5 0 0 1 5 0v3"/></svg>
            <span>LinkedIn</span>
          </a>
          <a class="icon-key" href="{e(p['githubUrl'])}" target="_blank" rel="noopener" title="GitHub (@regiusherder)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/></svg>
            <span>GitHub</span>
          </a>
        </div>
      </div>
    </aside>

    <main class="content">
      <section id="about">
        <div class="sec-head">
          <h2 class="sec-title"><span class="marker">§1</span>About</h2>
          <span class="sec-meta">{e(p['location'])}</span>
        </div>
        <div class="about-prose">
          <p>
            I am a Research Assistant at the Centre for Digital Transformation, IIM Ahmedabad, where I work on
            econometric analysis and Python text pipelines over large secondary datasets.
          </p>
          <p>
            Before IIMA, I spent a year as an Actuarial Analyst at Onsurity in Bengaluru, working on group health
            pricing, GLM modeling on Akur8, underwriting systems, cross-functional automation across sales, marketing,
            and operations, and a partner-embeddable B2B2C purchase platform. I hold an M.Sc. in Data Science from
            Amrita Vishwa Vidyapeetham, where my thesis work led to two peer-reviewed papers: an <em>IJCCC</em> (2025)
            study comparing generative AI and human experts on prioritizing strategies for girls' education access, and
            a <em>Sustainable Development</em> (2026) causal analysis of barriers to gender equality under SDG 5.
          </p>
        </div>

        <div class="currently-line">
          <div style="margin-bottom:6px;"><strong>Currently:</strong> Research Assistant at the Centre for Digital Transformation, IIM Ahmedabad.</div>
          <div><strong>Open to:</strong> {e(p['openTo'])}</div>
        </div>

        <h3 class="sub-heading">Research Focus</h3>
        <div class="about-prose">
          <p>
            My published work focuses on two areas: evaluating multi-criteria policy decisions under uncertainty
            (combining hyperbolic fuzzy sets with generative AI judgments), and applying NLP and machine learning to
            empirical datasets in management, security, and public health.
          </p>
        </div>

        <div class="photo-duo">
          <figure class="photo-thumb" tabindex="0" role="button" aria-label="View larger photo at Vikram Sarabhai Library, IIM Ahmedabad" data-lightbox="assets/img/iima.jpg" data-caption="Vikram Sarabhai Library, IIM Ahmedabad (2026–Present)">
            <img src="assets/img/iima_crop.jpg" alt="Abhishek Yadav at Vikram Sarabhai Library, IIM Ahmedabad" loading="lazy" />
            <figcaption><span>IIM Ahmedabad · CDT</span><span>2026–Present</span></figcaption>
          </figure>
          <figure class="photo-thumb" tabindex="0" role="button" aria-label="View larger photo at Onsurity" data-lightbox="assets/img/onsurity.jpg" data-caption="Onsurity — Actuarial Analyst, Bengaluru (2025–2026)">
            <img src="assets/img/onsurity_crop.jpg" alt="Abhishek Yadav at Onsurity" loading="lazy" />
            <figcaption><span>Onsurity · Bengaluru</span><span>2025–2026</span></figcaption>
          </figure>
        </div>
      </section>

      <section id="publications">
        <div class="sec-head">
          <h2 class="sec-title"><span class="marker">§2</span>Publications</h2>
          <span id="pub-summary" class="sec-meta">{len(pubs)} peer-reviewed works · {total_cites} citations (as of {e(updated_label)})</span>
        </div>

        <div class="card pub-telemetry" aria-label="Citation summary and yearly chart">
          <div class="t-kpis">
            <div><div class="t-kpi-val">{len(pubs)}</div><div class="t-kpi-lbl">Works</div></div>
            <div><div class="t-kpi-val">{total_cites}</div><div class="t-kpi-lbl">Citations</div></div>
            <div><div class="t-kpi-val">{h_index}</div><div class="t-kpi-lbl">h-index</div></div>
            <div><div class="t-kpi-val">{i10_index}</div><div class="t-kpi-lbl">i10-index</div></div>
          </div>
          <div class="t-chart-wrap">
            <div class="t-chart-cap">Citations by year</div>
            <div class="bar-chart">
{chart_bars}
            </div>
          </div>
        </div>

        <div class="pub-controls">
          <div class="filter-tabs" role="group" aria-label="Filter publications by authorship">
            <button class="tab-btn" data-role-filter="all" aria-pressed="true">All ({len(pubs)})</button>
            <button class="tab-btn" data-role-filter="first" aria-pressed="false">First author ({first_count})</button>
          </div>
          <input id="pub-search" class="search-input" type="search" placeholder="Search papers, DOI…" aria-label="Search publications" />
        </div>
        <div id="pub-filter-status" class="pub-filter-status">Showing {len(pubs)} of {len(pubs)} works</div>

        <div id="pub-catalog" class="pub-rows">
{rows_html}
        </div>
        <div id="pub-empty" class="card" hidden>No publications match your current filter.</div>

        <h3 class="sub-heading">Conference Presentations</h3>
        <div class="featured-grid">
{confs_html}
        </div>
      </section>

      <section id="projects">
        <div class="sec-head">
          <h2 class="sec-title"><span class="marker">§3</span>Projects &amp; Code</h2>
          <span class="sec-meta">Public Research Repositories</span>
        </div>
        <div class="projects-grid">
{projects_html}
        </div>
      </section>

      <section id="cv">
        <div class="sec-head">
          <h2 class="sec-title"><span class="marker">§4</span>CV</h2>
          <span class="sec-meta">Experience, Education &amp; Credentials</span>
        </div>

        <h3 class="sub-heading">Experience</h3>
        <div class="exp-list">
{exp_html}
        </div>

        <h3 class="sub-heading">Education</h3>
        <article class="card">
          <div class="exp-head">
            <h4 class="exp-org">{e(edu['school'])}</h4>
            <span class="exp-date">{e(edu['period'])}</span>
          </div>
          <p class="exp-role">{e(edu['degree'])}</p>
          <p class="edu-line"><strong>Thesis:</strong> {e(edu['thesis'])}</p>
          <p class="edu-line"><strong>Advisors:</strong> {e(edu['advisors'])}</p>
          <p class="edu-meta">{e(edu['societies'])}</p>
        </article>

        <h3 class="sub-heading">Technical Skills &amp; Credentials</h3>
        <div class="card card-stack-gap">
          <div class="skills-table">
{skills_html}
          </div>
        </div>
        <div class="exp-list">
{creds_html}
        </div>

        <h3 class="sub-heading">References</h3>
        <p class="ref-note">
          Academic references (Dr. K. S. Ravichandran, UTS / VILNIUS TECH / Amrita; Dr. Raghunathan Krishankumar, IIM Bodh Gaya) are available on request and listed in the <a href="assets/Abhishek_Yadav_CV.pdf" target="_blank" rel="noopener">PDF CV</a>.
        </p>
      </section>

      <footer class="site-footer">
        <span>Last updated {e(updated_label)} · <a class="js-email-text" href="#about">abhishek&#46;alagarasu&#64;gmail&#46;com</a></span>
        <span>{e(p['location'])}</span>
      </footer>
    </main>
  </div>

  <div id="bib-modal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="bib-title">
    <div class="modal">
      <div class="modal-head">
        <h3 id="bib-title" class="modal-title">Export Citation</h3>
        <button class="btn btn-xs" data-close-modal>Close ×</button>
      </div>
      <div class="cite-tabs">
        <button class="tab-btn" data-cite-fmt="bibtex" aria-pressed="true">BibTeX</button>
        <button class="tab-btn" data-cite-fmt="apa" aria-pressed="false">APA 7</button>
        <button class="tab-btn" data-cite-fmt="ris" aria-pressed="false">RIS</button>
      </div>
      <pre id="bib-content"></pre>
      <div class="modal-actions">
        <button id="copy-bib-btn" class="btn btn-primary btn-xs">Copy Citation</button>
      </div>
    </div>
  </div>

  <div id="lightbox-modal" class="modal-backdrop" role="dialog" aria-modal="true" aria-label="Image preview">
    <div class="lightbox-wrap">
      <button class="btn btn-xs lightbox-close" data-close-modal>Close ×</button>
      <img id="lightbox-img" class="lightbox-img" src="" alt="" />
      <p id="lightbox-cap" class="lightbox-cap"></p>
    </div>
  </div>

  <div id="cmd-modal" class="modal-backdrop" role="dialog" aria-modal="true" aria-label="Quick search">
    <div class="modal">
      <div class="modal-head">
        <strong class="modal-title">Quick Jump &amp; Search</strong>
        <button class="btn btn-xs" data-close-modal>Close ×</button>
      </div>
      <input id="cmd-input" class="search-input cmd-input" type="search" placeholder="Type section or paper title…" />
      <div id="cmd-list" class="cmd-list"></div>
    </div>
  </div>

  <script id="cite-data" type="application/json">{cite_payload}</script>
  <script src="assets/js/app.js?v=11"></script>
</body>
</html>
"""
    (ROOT / "index.html").write_text(page, encoding="utf-8")


def main() -> None:
    generate_og_card()
    build_index()
    print("Built index.html and assets/img/og-card.png")


if __name__ == "__main__":
    main()
