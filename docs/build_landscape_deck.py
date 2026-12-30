"""Build a pixel-exact landscape presentation PDF matching the official CampusCode OpenVerse '26 sample template.

Reflects Sai Dheeraj's edits from OpenVerse26-CASCADE-Round2-Report (1).docx:
- Team Name: ysaidheeraj1111
- Leader Name: Sai Dheeraj
- College Name: SRM INSTITUTE OF SCIENCE AND TECHNOLOGY
- No yellow draft box
- Embeds all 4 real 2x Retina app screenshots + architecture diagram + benchmark chart.
"""

from __future__ import annotations

import base64
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
ROOT = Path(r"c:\Users\Sai Dheeraj\OneDrive\Desktop\Main_Projects\CASCADE")
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"
OUT_HTML = DOCS / "OpenVerse26-CASCADE-Round2-Final.html"
OUT_PDF = DOCS / "OpenVerse26-CASCADE-Round2-Final.pdf"
PORT = 9241


def img_data_uri(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


LOGO_SVG = """
<svg width="26" height="24" viewBox="0 0 26 24" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="3" y="2" width="4.2" height="20" rx="2" transform="skewX(-14)" fill="CURRENT_DARK"/>
  <rect x="11" y="2" width="4.2" height="20" rx="2" transform="skewX(-14)" fill="#635BFF"/>
  <rect x="19" y="2" width="4.2" height="20" rx="2" transform="skewX(-14)" fill="#9BE02C"/>
</svg>
"""


def build_html() -> str:
    s1 = img_data_uri(SHOTS / "screen1_without_fix.png")
    s2 = img_data_uri(SHOTS / "screen2_with_cascade.png")
    s3 = img_data_uri(SHOTS / "screen3_compare_plans.png")
    s4 = img_data_uri(SHOTS / "screen4_proof_ai.png")
    arch = img_data_uri(DOCS / "cascade_architecture.png")
    bench = img_data_uri(DOCS / "cascade_benchmarks.png")

    logo_dark = LOGO_SVG.replace("CURRENT_DARK", "#0F172A")
    logo_light = LOGO_SVG.replace("CURRENT_DARK", "#FFFFFF")

    def header() -> str:
        return f"""
        <div class="slide-header">
          <div class="brand">{logo_dark}<span>CampusCode</span></div>
          <div class="header-meta">OPENVERSE <span>'26</span> · ROUND 2</div>
        </div>
        """

    def footer(num: str) -> str:
        return f"""
        <div class="slide-footer">
          <span>Round 2 Report · Minimum 8 pages · Maximum 25 pages</span>
          <span class="pg-num">{num}</span>
        </div>
        """

    def title_block(num: str, title: str, sub: str) -> str:
        return f"""
        <div class="title-row">
          <span class="badge-num">{num}</span>
          <h1>{title}</h1>
        </div>
        <p class="subtitle">{sub}</p>
        <div class="accent-underline"><span class="u-purple"></span><span class="u-lime"></span></div>
        """

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>OpenVerse '26 — CASCADE Round 2 Report</title>
<style>
  @page {{
    size: 11.2in 7.9in;
    margin: 0;
  }}
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}
  html, body {{
    font-family: "Segoe UI", "Inter", system-ui, -apple-system, sans-serif;
    color: #0f172a;
    background: #ffffff;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .slide {{
    width: 11.2in;
    height: 7.9in;
    padding: 0.34in 0.55in 0.30in;
    position: relative;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    page-break-after: always;
    background: #ffffff;
  }}
  .slide:last-child {{
    page-break-after: auto;
  }}

  /* Cover top triple bar */
  .cover-bar {{
    position: absolute;
    top: 0.42in;
    left: 0.55in;
    right: 0.55in;
    height: 10px;
    border-radius: 99px;
    overflow: hidden;
    display: flex;
  }}
  .cover-bar .b1 {{ flex: 1; background: #0d1117; }}
  .cover-bar .b2 {{ flex: 1; background: #635bff; }}
  .cover-bar .b3 {{ flex: 1; background: #9be02c; }}

  .cover-slide {{
    justify-content: center;
    align-items: center;
    text-align: center;
  }}
  .cover-brand {{
    display: flex;
    align-items: center;
    gap: 14px;
    font-size: 38px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #0f172a;
    margin-bottom: 10px;
  }}
  .cover-brand svg {{
    width: 44px;
    height: 40px;
  }}
  .cover-title {{
    font-size: 62px;
    font-weight: 800;
    letter-spacing: -0.03em;
    margin-bottom: 24px;
  }}
  .cover-title span {{
    color: #635bff;
  }}
  .cover-card {{
    width: 7.4in;
    background: #0d1117;
    border-radius: 20px;
    border-top: 7px solid #9be02c;
    padding: 34px 44px;
    box-shadow: 0 24px 60px rgba(15, 23, 42, 0.22);
    text-align: left;
  }}
  .cover-row {{
    display: flex;
    align-items: baseline;
    gap: 24px;
    padding: 13px 0;
    border-bottom: 1px dashed rgba(255,255,255,0.18);
  }}
  .cover-row:last-child {{
    border-bottom: none;
  }}
  .cover-label {{
    width: 155px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: #9be02c;
    text-align: right;
    flex-shrink: 0;
  }}
  .cover-value {{
    font-size: 21px;
    font-weight: 700;
    color: #ffffff;
    letter-spacing: -0.01em;
  }}
  .cover-value.college {{
    font-size: 17px;
  }}
  .cover-subpill {{
    margin-top: 26px;
    display: inline-flex;
    align-items: center;
    gap: 10px;
    background: #f1f5f9;
    border: 1px solid #cbd5e1;
    border-radius: 99px;
    padding: 8px 22px;
    font-size: 12.5px;
    font-weight: 600;
    color: #334155;
  }}
  .cover-subpill strong {{
    color: #635bff;
  }}

  /* Header & footer */
  .slide-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 10px;
    border-bottom: 1px solid #e2e8f0;
    margin-bottom: 20px;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 18px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #0f172a;
  }}
  .header-meta {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: #0f172a;
  }}
  .header-meta span {{ color: #635bff; }}

  .slide-footer {{
    margin-top: auto;
    padding-top: 10px;
    border-top: 1px solid #e2e8f0;
    display: flex;
    justify-content: space-between;
    font-size: 10.5px;
    color: #64748b;
  }}
  .pg-num {{
    font-weight: 700;
    color: #334155;
  }}

  .title-row {{
    display: flex;
    align-items: center;
    gap: 14px;
  }}
  .badge-num {{
    background: #635bff;
    color: #ffffff;
    font-size: 14px;
    font-weight: 800;
    padding: 5px 11px;
    border-radius: 9px;
  }}
  h1 {{
    font-size: 32px;
    font-weight: 800;
    letter-spacing: -0.025em;
    color: #0f172a;
  }}
  .subtitle {{
    margin-left: 52px;
    margin-top: 3px;
    font-size: 13px;
    color: #475569;
  }}
  .accent-underline {{
    margin-left: 52px;
    margin-top: 9px;
    margin-bottom: 22px;
    display: flex;
    width: 82px;
    height: 5px;
    border-radius: 99px;
    overflow: hidden;
  }}
  .u-purple {{ flex: 1; background: #635bff; }}
  .u-lime {{ flex: 1; background: #9be02c; }}

  /* Slide 2: Problem */
  .grid-problem {{
    display: grid;
    grid-template-columns: 1.85fr 1fr;
    gap: 22px;
    flex: 1;
    margin-bottom: 18px;
  }}
  .soft-card {{
    background: #f8fafc;
    border: 1.5px dashed #cbd5e1;
    border-radius: 18px;
    padding: 26px 30px;
  }}
  .dark-card {{
    background: #0d1117;
    border-radius: 18px;
    padding: 28px 26px;
    color: #e2e8f0;
    display: flex;
    flex-direction: column;
    gap: 28px;
  }}
  .dark-card h3 {{
    color: #9be02c;
    font-size: 16px;
    font-weight: 800;
    margin-bottom: 10px;
  }}
  .dark-card p {{
    font-size: 13.5px;
    line-height: 1.55;
    color: #cbd5e1;
  }}
  .dark-card .big-stat {{
    font-size: 28px;
    font-weight: 800;
    color: #ffffff;
    margin-bottom: 4px;
  }}
  .clean-list {{
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 17px;
  }}
  .clean-list li {{
    padding-left: 18px;
    position: relative;
    font-size: 13.6px;
    line-height: 1.55;
    color: #334155;
  }}
  .clean-list li::before {{
    content: "";
    position: absolute;
    left: 0;
    top: 8px;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #635bff;
  }}
  .clean-list strong {{ color: #0f172a; }}
  .tiny-note {{
    margin-top: 16px;
    font-size: 11px;
    color: #64748b;
    background: #eef2ff;
    border-radius: 8px;
    padding: 8px 12px;
  }}

  /* Slide 3: Solution */
  .hero-quote {{
    background: #f8fafc;
    border: 1.5px dashed #cbd5e1;
    border-radius: 18px;
    padding: 26px 40px;
    text-align: center;
    font-size: 19px;
    font-weight: 700;
    line-height: 1.48;
    color: #0f172a;
    margin-bottom: 24px;
  }}
  .hero-quote span {{ color: #635bff; }}
  .grid-3 {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 18px;
    flex: 1;
    margin-bottom: 18px;
  }}
  .top-card {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 22px 22px;
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
  }}
  .top-purple {{ border-top: 5px solid #635bff; }}
  .top-lime {{ border-top: 5px solid #9be02c; }}
  .kicker {{
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 0.1em;
    color: #635bff;
    text-transform: uppercase;
    margin-bottom: 8px;
  }}
  .top-card h3 {{
    font-size: 17px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 10px;
  }}
  .top-card p {{
    font-size: 13px;
    line-height: 1.55;
    color: #475569;
  }}
  .principle-bar {{
    background: #0d1117;
    color: #e2e8f0;
    border-radius: 12px;
    padding: 12px 20px;
    font-size: 12px;
    margin-bottom: 14px;
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .principle-bar strong {{ color: #9be02c; }}

  /* Slide 4: How It Works */
  .flow-4 {{
    display: grid;
    grid-template-columns: 1fr 22px 1fr 22px 1fr 22px 1fr;
    align-items: stretch;
    gap: 0;
    flex: 1;
    margin-bottom: 18px;
  }}
  .step-card {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 18px;
    padding: 26px 20px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .step-circle {{
    width: 40px;
    height: 40px;
    border-radius: 50%;
    background: #0d1117;
    color: #9be02c;
    font-size: 16px;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .step-card h3 {{
    font-size: 16px;
    font-weight: 800;
    color: #0f172a;
  }}
  .step-card p {{
    font-size: 12.8px;
    line-height: 1.58;
    color: #475569;
  }}
  .step-tag {{
    margin-top: auto;
    font-size: 10.5px;
    font-weight: 700;
    color: #635bff;
    background: #eef2ff;
    padding: 5px 10px;
    border-radius: 8px;
    align-self: flex-start;
  }}
  .flow-arrow {{
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 26px;
    font-weight: 800;
    color: #635bff;
  }}

  /* Slide 5: Features 3x2 */
  .grid-6 {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    grid-template-rows: repeat(2, 1fr);
    gap: 16px;
    flex: 1;
    margin-bottom: 18px;
  }}

  /* Slide 6: Tech Stack */
  .stack-table {{
    border: 1px solid #cbd5e1;
    border-radius: 18px;
    overflow: hidden;
    flex: 1;
    display: flex;
    flex-direction: column;
    margin-bottom: 18px;
  }}
  .stack-row {{
    display: flex;
    flex: 1;
    border-bottom: 1px solid #e2e8f0;
  }}
  .stack-row:last-child {{ border-bottom: none; }}
  .stack-key {{
    width: 225px;
    background: #0d1117;
    color: #ffffff;
    font-size: 15px;
    font-weight: 700;
    display: flex;
    align-items: center;
    padding: 0 24px;
    gap: 10px;
    border-bottom: 1px solid rgba(255,255,255,0.08);
    flex-shrink: 0;
  }}
  .stack-key .slash {{ color: #9be02c; font-weight: 800; }}
  .stack-vals {{
    flex: 1;
    background: #ffffff;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    padding: 12px 24px;
  }}
  .pill {{
    padding: 7px 14px;
    border-radius: 99px;
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    font-size: 12.5px;
    font-weight: 600;
    color: #1e293b;
  }}
  .pill.accent {{
    border-color: #c7d2fe;
    background: #eef2ff;
    color: #4338ca;
  }}

  /* Slide 7 & 8: Screenshots */
  .shots-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 18px;
    flex: 1;
    margin-bottom: 14px;
    align-items: start;
  }}
  .shot-frame {{
    background: #f8fafc;
    border: 1.5px solid #e2e8f0;
    border-radius: 16px;
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}
  .shot-frame img {{
    width: 100%;
    height: auto;
    border-radius: 10px;
    display: block;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.16);
  }}
  .shot-cap {{
    padding: 2px 4px 4px;
    font-size: 11.4px;
    line-height: 1.48;
    color: #334155;
  }}
  .shot-cap strong {{ color: #0f172a; }}
  .shot-badge {{
    display: inline-block;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.06em;
    padding: 2px 8px;
    border-radius: 6px;
    margin-right: 6px;
    text-transform: uppercase;
  }}
  .sb-red {{ background: #ffe4e6; color: #be123c; }}
  .sb-green {{ background: #dcfce7; color: #15803d; }}
  .sb-purple {{ background: #eef2ff; color: #4338ca; }}
  .sb-dark {{ background: #0d1117; color: #9be02c; }}

  /* Slide 9: Architecture */
  .arch-box {{
    flex: 1;
    background: #f8fafc;
    border: 1.5px dashed #cbd5e1;
    border-radius: 18px;
    padding: 14px 20px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    margin-bottom: 14px;
  }}
  .arch-box img {{
    width: 100%;
    max-height: 4.55in;
    object-fit: contain;
    border-radius: 10px;
  }}

  /* Slide 10: Impact & Future Scope */
  .impact-top {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 18px;
    margin-bottom: 14px;
  }}
  .impact-card {{
    background: #f8fafc;
    border: 1.5px dashed #cbd5e1;
    border-radius: 16px;
    padding: 16px 22px;
  }}
  .impact-card h3 {{
    font-size: 15.5px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 10px;
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .impact-card h3 .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }}
  .impact-card .clean-list {{
    gap: 9px;
  }}
  .impact-card .clean-list li {{
    font-size: 11.7px;
    line-height: 1.44;
  }}
  .bench-strip {{
    flex: 1;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 8px 16px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 10px;
  }}
  .bench-strip img {{
    width: 100%;
    max-height: 2.35in;
    object-fit: contain;
  }}

  /* Slide 11: Thank You */
  .thankyou-slide {{
    background: #0d1117;
    color: #ffffff;
    justify-content: center;
    align-items: center;
    text-align: center;
  }}
  .ty-brand {{
    display: flex;
    align-items: center;
    gap: 14px;
    font-size: 36px;
    font-weight: 800;
    color: #ffffff;
    margin-bottom: 28px;
  }}
  .ty-brand svg {{ width: 42px; height: 38px; }}
  .ty-title {{
    font-size: 58px;
    font-weight: 800;
    letter-spacing: -0.025em;
    margin-bottom: 18px;
  }}
  .ty-meta {{
    font-size: 17px;
    font-weight: 500;
    color: #cbd5e1;
    margin-bottom: 10px;
  }}
  .ty-sub {{
    font-size: 13px;
    color: #9be02c;
    font-weight: 600;
    letter-spacing: 0.04em;
  }}
</style>
</head>
<body>

  <!-- SLIDE 1: COVER -->
  <section class="slide cover-slide">
    <div class="cover-bar"><span class="b1"></span><span class="b2"></span><span class="b3"></span></div>
    <div class="cover-brand">{logo_dark}<span>CampusCode</span></div>
    <div class="cover-title">OpenVerse <span>'26</span></div>
    <div class="cover-card">
      <div class="cover-row">
        <div class="cover-label">TEAM NAME</div>
        <div class="cover-value">ysaidheeraj1111</div>
      </div>
      <div class="cover-row">
        <div class="cover-label">LEADER NAME</div>
        <div class="cover-value">Sai Dheeraj</div>
      </div>
      <div class="cover-row">
        <div class="cover-label">COLLEGE NAME</div>
        <div class="cover-value college">SRM INSTITUTE OF SCIENCE AND TECHNOLOGY</div>
      </div>
    </div>
    <div class="cover-subpill">
      <strong>CASCADE</strong> · AI-Powered Resilience Intelligence Engine · Round 1 Score: <strong>96 / 100</strong>
    </div>
  </section>

  <!-- SLIDE 2: 01 PROBLEM STATEMENT -->
  <section class="slide">
    {header()}
    {title_block("01", "Problem Statement", "What problem are you solving? Write it in simple words.")}
    <div class="grid-problem">
      <div class="soft-card">
        <ul class="clean-list">
          <li><strong>The core problem:</strong> In interconnected supply chains, a single disruption triggers a domino effect across factories, warehouses, distribution hubs, and retail stores.</li>
          <li><strong>What goes wrong today:</strong> Monitoring tools alert you <em>after</em> a site fails — they do not predict how damage spreads or identify where a limited emergency budget saves the most money.</li>
          <li><strong>Real example:</strong> A fire disabling one specialist power-IC supplier (S04) starves three downstream factories, drains warehouses within days, and disrupts deliveries across multiple retail stores.</li>
          <li><strong>Why solve this now:</strong> Lean inventories and tight budgets mean a single unexpected outage escalates into million-dollar lost sales in under two weeks.</li>
        </ul>
        <div class="tiny-note">
          <strong>Benchmark note:</strong> Dollar figures use a transparent, reproducible synthetic electronics network ($1.41M/day retail flow). Users can also build or upload any custom network live.
        </div>
      </div>
      <div class="dark-card">
        <div>
          <h3>Who faces this problem?</h3>
          <p>Supply-chain managers, manufacturing ops teams, pharma cold-chain distributors, retail planners, and SMEs managing multi-tier supplier dependencies.</p>
        </div>
        <div>
          <h3>How big is it?</h3>
          <div class="big-stat">$3.03M loss</div>
          <p>Expected 14-day loss on our 51-node benchmark from a single 8-day supplier outage — surging to <strong>$6.00M worst-case (CVaR95)</strong> with orders met dropping to <strong>87.1%</strong>.</p>
        </div>
      </div>
    </div>
    {footer("02")}
  </section>

  <!-- SLIDE 3: 02 OUR SOLUTION -->
  <section class="slide">
    {header()}
    {title_block("02", "Our Solution", "Your idea, explained so anyone can understand it in one minute.")}
    <div class="hero-quote">
      We built <span>CASCADE</span>, a Resilience Intelligence Engine that helps <span>supply-chain &amp; operations teams</span> to <span>predict cascading failures and choose the highest-impact recovery plan within a fixed budget.</span>
    </div>
    <div class="grid-3">
      <div class="top-card top-purple">
        <div class="kicker">Point 1</div>
        <h3>Main Idea</h3>
        <p>Model any supply chain — from plain English, sliders, or CSV/JSON — as a live dependency graph. Run hundreds of uncertain 14-day timelines to measure exact expected loss, tail risk, and order fulfillment.</p>
      </div>
      <div class="top-card top-lime">
        <div class="kicker">Point 2</div>
        <h3>What Makes It Different</h3>
        <p>Instead of stopping at risk alerts, CASCADE optimizes mixes of <strong>Repair, Protect, Buffer, and Reroute</strong> actions under your exact budget — avoiding up to <strong>5.3× more loss</strong> than “fix highest risk first” under a tight $100k budget.</p>
      </div>
      <div class="top-card top-purple">
        <div class="kicker">Point 3</div>
        <h3>Result for the User</h3>
        <p>Teams visually compare <strong>Without Fix</strong> vs. <strong>With CASCADE</strong> on an interactive dark map, test what-if budgets in seconds, and inspect the exact reason every action is recommended — zero spreadsheet guesswork.</p>
      </div>
    </div>
    <div class="principle-bar">
      <strong>Core Design Principle:</strong>
      <span>AI translates messy descriptions &amp; predicts risk in ~0.21 ms — while our deterministic simulation and optimizer compute every recovery decision.</span>
    </div>
    {footer("03")}
  </section>

  <!-- SLIDE 4: 03 HOW IT WORKS -->
  <section class="slide">
    {header()}
    {title_block("03", "How It Works", "Show the step-by-step flow. One step, one line.")}
    <div class="flow-4">
      <div class="step-card">
        <div class="step-circle">1</div>
        <h3>Define Situation</h3>
        <p>Pick a scenario, describe your company &amp; outage in plain English, tweak sliders, or upload your own CSV / JSON network files.</p>
        <span class="step-tag">Dynamic Input</span>
      </div>
      <div class="flow-arrow">›</div>
      <div class="step-card">
        <div class="step-circle">2</div>
        <h3>Build Live Graph</h3>
        <p>FastAPI validates the NetworkX DAG (no cycles, normalized flow shares) and parses incident text into structured shock events.</p>
        <span class="step-tag">Validation &amp; NLP</span>
      </div>
      <div class="flow-arrow">›</div>
      <div class="step-card">
        <div class="step-circle">3</div>
        <h3>Predict &amp; Simulate</h3>
        <p>A 4-layer PyTorch GNN forecasts risk in <strong>~0.21 ms</strong> while vectorized Monte Carlo runs 320–400 timelines with buffers &amp; contagion.</p>
        <span class="step-tag">AI + Physics</span>
      </div>
      <div class="flow-arrow">›</div>
      <div class="step-card">
        <div class="step-circle">4</div>
        <h3>Optimize &amp; Act</h3>
        <p>Compares 5 strategies on identical seeds, selects the best budgeted action mix, and renders interactive counterfactual recovery views.</p>
        <span class="step-tag">Decision Engine</span>
      </div>
    </div>
    <div class="principle-bar">
      <strong>Verified Engineering:</strong>
      <span>Running locally at <code>http://127.0.0.1:8000</code> · 9/9 automated tests passing (simulation math, REST API, dynamic text parser, CSV round-trip &amp; zero-shot GNN).</span>
    </div>
    {footer("04")}
  </section>

  <!-- SLIDE 5: 04 KEY FEATURES -->
  <section class="slide">
    {header()}
    {title_block("04", "Key Features", "Only the main features. Keep each feature to one short line.")}
    <div class="grid-6">
      <div class="top-card top-purple">
        <div class="kicker">01</div>
        <h3>Dynamic Situation Builder</h3>
        <p>Generate any custom network from plain English, sliders, or CSV/JSON upload (Electronics, Pharma, Auto, Food, Cloud).</p>
      </div>
      <div class="top-card top-lime">
        <div class="kicker">02</div>
        <h3>Interactive Resilience Map</h3>
        <p>Switch <strong>Without Fix</strong>, <strong>With CASCADE</strong>, and <strong>Risk Reduced</strong> with animated backup reroute links.</p>
      </div>
      <div class="top-card top-purple">
        <div class="kicker">03</div>
        <h3>Monte Carlo Cascade Engine</h3>
        <p>Vectorized NumPy simulation modeling inventory buffers, nonlinear starvation cliffs, edge outages &amp; stress contagion.</p>
      </div>
      <div class="top-card top-lime">
        <div class="kicker">04</div>
        <h3>Budgeted Recovery Optimizer</h3>
        <p>Selects optimal mixes of Repair, Protect, Buffer &amp; Reroute minimizing expected loss + tail risk (CVaR95).</p>
      </div>
      <div class="top-card top-purple">
        <div class="kicker">05</div>
        <h3>4-Layer Directed GNN</h3>
        <p>PyTorch message-passing model giving fast risk forecasts (0.212 ms) — works zero-shot on custom graph sizes too.</p>
      </div>
      <div class="top-card top-lime">
        <div class="kicker">06</div>
        <h3>Fair Benchmarks &amp; History</h3>
        <p>5-strategy CRN table, live budget sweeps, SQLite saved run history, live node editing &amp; JSON report export.</p>
      </div>
    </div>
    {footer("05")}
  </section>

  <!-- SLIDE 6: 05 TECH STACK -->
  <section class="slide">
    {header()}
    {title_block("05", "Tech Stack", "The tools and technologies you used to build this.")}
    <div class="stack-table">
      <div class="stack-row">
        <div class="stack-key"><span class="slash">/</span> Frontend</div>
        <div class="stack-vals">
          <span class="pill accent">React 18</span>
          <span class="pill accent">TypeScript</span>
          <span class="pill">Vite</span>
          <span class="pill">Tailwind CSS</span>
          <span class="pill">React Flow (@xyflow/react)</span>
          <span class="pill">Recharts</span>
        </div>
      </div>
      <div class="stack-row">
        <div class="stack-key"><span class="slash">/</span> Backend</div>
        <div class="stack-vals">
          <span class="pill accent">Python 3.14</span>
          <span class="pill accent">FastAPI</span>
          <span class="pill">Uvicorn</span>
          <span class="pill">Pydantic v2</span>
          <span class="pill">NetworkX</span>
        </div>
      </div>
      <div class="stack-row">
        <div class="stack-key"><span class="slash">/</span> Database</div>
        <div class="stack-vals">
          <span class="pill accent">SQLite (cascade_runs.db)</span>
          <span class="pill">JSON Import / Export</span>
          <span class="pill">CSV Node &amp; Edge Templates</span>
        </div>
      </div>
      <div class="stack-row">
        <div class="stack-key"><span class="slash">/</span> AI / Simulation</div>
        <div class="stack-vals">
          <span class="pill accent">PyTorch (4-Layer GNN)</span>
          <span class="pill accent">NumPy (Monte Carlo)</span>
          <span class="pill">SciPy</span>
          <span class="pill">Adaption Labs Hook (Ready)</span>
        </div>
      </div>
      <div class="stack-row">
        <div class="stack-key"><span class="slash">/</span> Tools</div>
        <div class="stack-vals">
          <span class="pill">pytest (9 passing tests)</span>
          <span class="pill">Git &amp; VS Code</span>
          <span class="pill">Local CPU Execution (No GPU needed)</span>
        </div>
      </div>
    </div>
    {footer("06")}
  </section>

  <!-- SLIDE 7: 06 PROTOTYPE / SCREENS (PART 1) -->
  <section class="slide">
    {header()}
    {title_block("06", "Prototype / Screens", "Real 2× Retina screenshots captured directly from the live app — no stock images.")}
    <div class="shots-2">
      <div class="shot-frame">
        <img src="{s1}" alt="Overview Without Fix" />
        <div class="shot-cap">
          <span class="shot-badge sb-red">Without Fix</span>
          <strong>Overview — Cascading Failure:</strong> Single supplier outage (<strong>S04</strong>) spreads red risk across factories (83–88%), warehouses (93–95%), DCs (73–85%), and retail stores. Fulfillment drops to <strong>87.9%</strong> (320-trial live run).
        </div>
      </div>
      <div class="shot-frame">
        <img src="{s2}" alt="Overview With CASCADE" />
        <div class="shot-cap">
          <span class="shot-badge sb-green">With CASCADE</span>
          <strong>Overview — Optimized Recovery + Inspector:</strong> Blue dashed backup reroutes (<code>S08→F02</code>, <code>S10→F05</code>) + surge buffers (<code>W02</code>, <code>W03</code>, <code>D01</code>) cut failure risk (<strong>W02: 95%→17%</strong>, <strong>W03: 93%→17%</strong>) and lift orders met to <strong>94.9%</strong>.
        </div>
      </div>
    </div>
    {footer("07")}
  </section>

  <!-- SLIDE 8: 06 PROTOTYPE / SCREENS (PART 2) -->
  <section class="slide">
    {header()}
    {title_block("06", "Prototype / Screens — Strategy Lab & AI Proof", "Live comparison tables, what-if budget controls, and reproducible AI benchmarks.")}
    <div class="shots-2">
      <div class="shot-frame">
        <img src="{s3}" alt="Compare Plans Strategy Lab" />
        <div class="shot-cap">
          <span class="shot-badge sb-purple">Compare Plans</span>
          <strong>Fair 5-Strategy Benchmark:</strong> All strategies share identical <strong>$180k budget</strong> &amp; random seeds, with live sliders for Budget, CVaR95 &amp; Stress (320-trial live UI run: <strong>$1.57M avoided</strong>, +$25.2k vs. Risk-Rank).
        </div>
      </div>
      <div class="shot-frame">
        <img src="{s4}" alt="Proof & AI Benchmarks" />
        <div class="shot-cap">
          <span class="shot-badge sb-dark">Proof &amp; AI</span>
          <strong>Budget Sweep &amp; GNN Speed:</strong> Saved 400-trial suite showing CASCADE dominating every budget (<strong>$100k–$300k</strong>), <strong>+$1.26M tight-budget gain (5.3×)</strong>, and <strong>0.212 ms</strong> PyTorch GNN inference.
        </div>
      </div>
    </div>
    {footer("08")}
  </section>

  <!-- SLIDE 9: 07 SYSTEM ARCHITECTURE -->
  <section class="slide">
    {header()}
    {title_block("07", "System Architecture", "One simple diagram: user → frontend → backend → database / AI.")}
    <div class="arch-box">
      <img src="{arch}" alt="CASCADE System Architecture" />
    </div>
    <div class="principle-bar">
      <strong>Key Reliability Choice:</strong>
      <span>LLMs never invent recovery plans — every dollar loss, failure probability, and recommended action is computed deterministically by the simulation engine.</span>
    </div>
    {footer("09")}
  </section>

  <!-- SLIDE 10: 08 IMPACT & FUTURE SCOPE -->
  <section class="slide">
    {header()}
    {title_block("08", "Impact & Future Scope", "Who benefits today, measured results, and what we will build next.")}
    <div class="impact-top">
      <div class="impact-card">
        <h3><span class="dot" style="background:#9be02c"></span>Impact</h3>
        <ul class="clean-list">
          <li><strong>Who benefits:</strong> Supply-chain planners, ops teams, pharma cold-chain distributors, and SMEs facing sudden disruptions.</li>
          <li><strong>Cost saved (400-trial suite):</strong> Avoids <strong>$1.80M (59.3%, 10.0× ROI)</strong> on S04 at $180k (+$102k vs. Risk-Rank), and <strong>$1.55M vs. $291k (+$1.26M, 5.3×)</strong> at $100k tight budget.</li>
          <li><strong>Honest validation:</strong> Dual Shock +$89k; W03+D05 ties same optimum; F02 differs 0.42% on mean loss due to CVaR95 tail weighting.</li>
        </ul>
      </div>
      <div class="impact-card">
        <h3><span class="dot" style="background:#635bff"></span>Future Scope</h3>
        <ul class="clean-list">
          <li><strong>Live Adaption Labs NLP:</strong> Plug our ready <code>incident_parser.py</code> hook into domain-adapted models for supplier emails &amp; news alerts.</li>
          <li><strong>Enterprise ERP connectors:</strong> Direct SAP / NetSuite / Kafka ingestion plus per-topology GNN fine-tuning for uploaded networks.</li>
          <li><strong>Beyond supply chains:</strong> Reuse the exact graph, Monte Carlo &amp; optimizer core for cloud microservices, power grids, and hospitals.</li>
        </ul>
      </div>
    </div>
    <div class="bench-strip">
      <img src="{bench}" alt="Benchmark Chart" />
    </div>
    {footer("10")}
  </section>

  <!-- SLIDE 11: THANK YOU -->
  <section class="slide thankyou-slide">
    <div class="ty-brand">{logo_light}<span>CampusCode</span></div>
    <div class="ty-title">Thank You</div>
    <div class="ty-meta">ysaidheeraj1111  ·  SRM INSTITUTE OF SCIENCE AND TECHNOLOGY</div>
    <div class="ty-sub">CASCADE · OpenVerse '26 Round 2 · Team Lead: Sai Dheeraj</div>
  </section>

</body>
</html>
"""


def print_pdf_via_chrome(html_path: Path, pdf_path: Path) -> None:
    tmp_dir = tempfile.mkdtemp(prefix="cascade_pdf_")
    proc = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={tmp_dir}",
            f"--remote-debugging-port={PORT}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        ws_url = None
        for _ in range(30):
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=3).read())
                page = next((t for t in targets if t.get("type") == "page"), None)
                if page and page.get("webSocketDebuggerUrl"):
                    ws_url = page["webSocketDebuggerUrl"]
                    break
            except Exception:
                time.sleep(0.35)
        if not ws_url:
            raise RuntimeError("Could not connect to headless Chrome.")

        ws = websocket.create_connection(ws_url, timeout=45)
        seq = 0

        def call(method: str, params: dict | None = None) -> dict:
            nonlocal seq
            seq += 1
            cid = seq
            ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == cid:
                    if "error" in msg:
                        raise RuntimeError(f"CDP {method} error: {msg['error']}")
                    return msg.get("result", {})

        call("Page.enable")
        call("Page.navigate", {"url": html_path.resolve().as_uri()})
        time.sleep(2.0)

        res = call(
            "Page.printToPDF",
            {
                "landscape": True,
                "printBackground": True,
                "preferCSSPageSize": True,
                "marginTop": 0,
                "marginBottom": 0,
                "marginLeft": 0,
                "marginRight": 0,
            },
        )
        pdf_path.write_bytes(base64.b64decode(res["data"]))
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    OUT_HTML.write_text(build_html(), encoding="utf-8")
    print(f"Wrote HTML deck: {OUT_HTML}")
    print_pdf_via_chrome(OUT_HTML, OUT_PDF)
    print(f"Exported final landscape PDF: {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes)")
