"""Build the final, submission-ready OpenVerse '26 Round 2 Report (.docx) with real screenshots & SRM branding."""

from __future__ import annotations

import json
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(r"c:\Users\Sai Dheeraj\OneDrive\Desktop\Main_Projects\CASCADE")
DOCS_DIR = ROOT / "docs"
SHOTS_DIR = DOCS_DIR / "screenshots"
BENCH_JSON = ROOT / "artifacts" / "benchmark_results.json"
TEMPLATE_PATH = Path(r"c:\Users\Sai Dheeraj\Downloads\openverse-r2-template1-editable.docx")
OUT_DOCX = DOCS_DIR / "OpenVerse26-CASCADE-Round2-Report.docx"
ARCH_PNG = DOCS_DIR / "cascade_architecture.png"
BENCH_PNG = DOCS_DIR / "cascade_benchmarks.png"

COLLEGE_NAME = "SRM INSTITUTE OF SCIENCE AND TECHNOLOGY"
TEAM_NAME = "ysaidheeraj1111  ·  CASCADE"
LEADER_NAME = "Sai Dheeraj"

PURPLE = "#6D5EF1"
LIME = "#8CD61C"
INK = "#0F172A"
MUTED = "#475569"
BG_SOFT = "#F8FAFC"


def build_architecture_png() -> None:
    fig, ax = plt.subplots(figsize=(11, 5.1), dpi=220)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 5.1)
    ax.axis("off")

    ax.text(0.35, 4.66, "CASCADE — End-to-End System Architecture", fontsize=14, fontweight="bold", color=INK)
    ax.text(0.35, 4.33, "Dynamic user situations  →  Interactive 5-tier graph  →  FastAPI + NetworkX  →  GNN + Monte Carlo  →  Recovery Optimizer", fontsize=9.0, color=MUTED)

    boxes = [
        (0.35, 2.3, 1.85, 1.55, "#0F172A", "white", "1. USER / INPUT",
         "• Plain-English situation\n• Sliders / CSV / JSON\n• Incident alert text\n• Fixed budget ($)"),
        (2.55, 2.3, 1.85, 1.55, "#EEF2FF", INK, "2. FRONTEND UI",
         "• React 18 + TypeScript\n• React Flow 5-tier map\n• Recharts analytics\n• Live node editor"),
        (4.75, 2.3, 1.85, 1.55, "#F0FDF4", INK, "3. FASTAPI ENGINE",
         "• Dynamic NetworkX DAG\n• Normalized flow shares\n• Incident parser\n• REST + validation"),
        (6.95, 2.3, 1.85, 1.55, "#0F172A", "white", "4. AI + SIMULATOR",
         "• 4-layer PyTorch GNN\n  (0.21 ms zero-shot)\n• Monte Carlo (NumPy)\n  buffers & contagion"),
        (9.15, 2.3, 1.55, 1.55, "#F4FCE3", INK, "5. OPTIMIZER",
         "• Budget-constrained\n• Greedy + 1-swap\n• Expected + CVaR95\n• 5-strategy proof"),
    ]
    for x, y, w, h, fc, tc, title, body in boxes:
        edge = PURPLE if fc in ("#EEF2FF", "#0F172A") else LIME
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.14",
                              facecolor=fc, edgecolor=edge, linewidth=1.8)
        ax.add_patch(rect)
        title_color = LIME if fc == "#0F172A" else PURPLE
        ax.text(x + 0.14, y + h - 0.30, title, fontsize=8.4, fontweight="bold", color=title_color)
        ax.text(x + 0.14, y + h - 0.56, body, fontsize=7.6, color=tc, va="top", linespacing=1.45)

    for x1, x2 in [(2.24, 2.51), (4.44, 4.71), (6.64, 6.91), (8.84, 9.11)]:
        ax.add_patch(FancyArrowPatch((x1, 3.07), (x2, 3.07), arrowstyle="-|>,head_length=6,head_width=4",
                                     color=PURPLE, linewidth=2.0))

    bottom_boxes = [
        (0.35, 0.5, 3.15, 1.2, BG_SOFT, "DYNAMIC INPUT SOURCES",
         "CSV/JSON templates · Domain presets\n(Electronics, Pharma, Auto, Food, Cloud)\nAdaption Labs hook ready (credits preserved)"),
        (3.85, 0.5, 3.25, 1.2, BG_SOFT, "SQLITE & ARTIFACTS",
         "cascade_runs.db (persisted run history)\ncascade_gnn.pt (trained 4-layer GNN weights)\nbenchmark_results.json / .csv (audit evidence)"),
        (7.45, 0.5, 3.25, 1.2, "#0F172A", "DECISION OUTPUTS",
         "Optimal action mix (Repair · Protect · Buffer · Reroute)\nExpected loss, avoided loss, service level & ROI\nCounterfactual curves & JSON report export"),
    ]
    for x, y, w, h, fc, title, body in bottom_boxes:
        sc = "#CBD5E1" if fc == "#0F172A" else MUTED
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.12",
                              facecolor=fc, edgecolor="#CBD5E1" if fc != "#0F172A" else LIME, linewidth=1.3)
        ax.add_patch(rect)
        ax.text(x + 0.16, y + h - 0.28, title, fontsize=8.0, fontweight="bold", color=LIME if fc == "#0F172A" else PURPLE)
        ax.text(x + 0.16, y + h - 0.52, body, fontsize=7.4, color=sc, va="top", linespacing=1.42)

    for (x1, y1), (x2, y2) in [
        ((1.28, 1.74), (1.28, 2.26)),
        ((5.65, 2.26), (5.65, 1.74)),
        ((7.85, 2.26), (7.85, 1.74)),
        ((9.92, 2.26), (9.92, 1.74)),
    ]:
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>,head_length=5,head_width=3.5",
                                     color="#64748B", linewidth=1.4, linestyle="--"))

    plt.tight_layout(pad=0.25)
    plt.savefig(ARCH_PNG, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def build_benchmarks_png() -> None:
    data = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
    sweep = data["s04_budget_sweep"]
    gnn = data["gnn_benchmark"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 3.65), dpi=220)
    fig.patch.set_facecolor("white")

    budgets = [r["budget_usd"] / 1000 for r in sweep]
    c_opt = [r["cascade_opt_avoided_usd"] / 1e6 for r in sweep]
    c_risk = [r["risk_rank_avoided_usd"] / 1e6 for r in sweep]
    c_cent = [r["centrality_avoided_usd"] / 1e6 for r in sweep]

    ax1.plot(budgets, c_opt, marker="o", linewidth=2.6, color="#10B981", label="CASCADE Optimizer")
    ax1.plot(budgets, c_risk, marker="s", linewidth=2.0, linestyle="--", color="#F59E0B", label="Highest Individual Risk")
    ax1.plot(budgets, c_cent, marker="^", linewidth=1.8, linestyle=":", color=PURPLE, label="Highest Centrality")
    ax1.annotate("5.3x better\n(+$1.26M)", xy=(100, c_opt[0]), xytext=(132, 0.90),
                 fontsize=7.8, fontweight="bold", color="#047857",
                 arrowprops=dict(arrowstyle="->", color="#047857", lw=1.2))
    ax1.set_title("S04 Fire: Avoided Loss vs. Budget", fontsize=10.5, fontweight="bold", color=INK, pad=10)
    ax1.set_xlabel("Recovery Budget ($k)", fontsize=8.8, color=MUTED)
    ax1.set_ylabel("Avoided Loss ($M)", fontsize=8.8, color=MUTED)
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(fontsize=7.6, frameon=False, loc="lower right")

    labels = ["4-Layer\nDirected GNN", "Node-Only\nMLP", "Local\nBaseline"]
    maes = [gnn["gnn_mae"], gnn["mlp_mae"], gnn["structural_mae"]]
    colors = [PURPLE, "#94A3B8", "#CBD5E1"]
    bars = ax2.bar(labels, maes, color=colors, width=0.56)
    for bar, val in zip(bars, maes):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 0.008, f"{val:.4f}",
                 ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=INK)
    ax2.set_ylim(0, max(maes) * 1.25)
    ax2.set_title("Risk Forecast Error (MAE, lower is better)", fontsize=10.5, fontweight="bold", color=INK, pad=10)
    ax2.set_ylabel("Mean Absolute Error", fontsize=8.8, color=MUTED)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.text(
        0.5,
        -0.02,
        f"Source: Reproducible 51-node benchmark ({data['eval_trials']} eval / {data['search_trials']} search CRN Monte Carlo trials; GNN R² = {gnn['gnn_spearman_proxy_r2']:.3f}, {gnn['gnn_inference_ms']:.2f} ms/episode).",
        ha="center",
        fontsize=7.5,
        color=MUTED,
    )
    plt.tight_layout(pad=0.8)
    plt.savefig(BENCH_PNG, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def set_para_text_keep_style(para, new_text: str, bold_prefix: str | None = None) -> None:
    base_font_name = para.runs[0].font.name if para.runs else None
    base_font_size = para.runs[0].font.size if para.runs else None
    base_color = para.runs[0].font.color.rgb if (para.runs and para.runs[0].font.color) else None

    for r in list(para.runs):
        r._element.getparent().remove(r._element)

    if bold_prefix and new_text.startswith(bold_prefix):
        r1 = para.add_run(bold_prefix)
        r1.bold = True
        if base_font_name:
            r1.font.name = base_font_name
        if base_font_size:
            r1.font.size = base_font_size
        if base_color:
            r1.font.color.rgb = base_color
        r2 = para.add_run(new_text[len(bold_prefix):])
        r2.bold = False
        if base_font_name:
            r2.font.name = base_font_name
        if base_font_size:
            r2.font.size = base_font_size
        if base_color:
            r2.font.color.rgb = base_color
    else:
        r = para.add_run(new_text)
        if base_font_name:
            r.font.name = base_font_name
        if base_font_size:
            r.font.size = base_font_size
        if base_color:
            r.font.color.rgb = base_color


def set_table_cell_text(cell, lines: list[tuple[str, bool, int, RGBColor | None]]) -> None:
    cell.text = ""
    p0 = cell.paragraphs[0]
    for i, (txt, is_bold, sz, color) in enumerate(lines):
        p = p0 if i == 0 else cell.add_paragraph()
        p.alignment = p0.alignment
        r = p.add_run(txt)
        r.bold = is_bold
        r.font.size = Pt(sz)
        if color:
            r.font.color.rgb = color


def embed_screenshot_in_cell(cell, img_path: Path, width_in: float = 5.95) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(img_path), width=Inches(width_in))


def remove_element(el) -> None:
    parent = el.getparent()
    if parent is not None:
        parent.remove(el)


def insert_paragraph_before(anchor_p, text: str = "", bold: bool = False, size_pt: float = 9.5, color: RGBColor | None = None, align=WD_ALIGN_PARAGRAPH.LEFT, space_after: float = 4.0):
    new_p_el = OxmlElement("w:p")
    anchor_p._p.addprevious(new_p_el)
    new_p = docx.text.paragraph.Paragraph(new_p_el, anchor_p._parent)
    new_p.alignment = align
    new_p.paragraph_format.space_before = Pt(2)
    new_p.paragraph_format.space_after = Pt(space_after)
    if text:
        r = new_p.add_run(text)
        r.bold = bold
        r.font.size = Pt(size_pt)
        if color:
            r.font.color.rgb = color
    return new_p


def add_page_break_before(anchor_p) -> None:
    pb_p = insert_paragraph_before(anchor_p, "", space_after=0)
    pb_p.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)


def fill_template() -> None:
    doc = docx.Document(str(TEMPLATE_PATH))
    p = doc.paragraphs

    # --- PAGE 1: COVER ---
    t0 = doc.tables[0]
    set_table_cell_text(t0.rows[0].cells[0], [
        ("TEAM NAME", True, 9, RGBColor(0x9B, 0xE0, 0x2C)),
        (TEAM_NAME, True, 16, RGBColor(0xFF, 0xFF, 0xFF)),
    ])
    set_table_cell_text(t0.rows[1].cells[0], [
        ("LEADER NAME", True, 9, RGBColor(0x9B, 0xE0, 0x2C)),
        (LEADER_NAME, True, 16, RGBColor(0xFF, 0xFF, 0xFF)),
    ])
    set_table_cell_text(t0.rows[2].cells[0], [
        ("COLLEGE NAME", True, 9, RGBColor(0x9B, 0xE0, 0x2C)),
        (COLLEGE_NAME, True, 14, RGBColor(0xFF, 0xFF, 0xFF)),
    ])

    # Replace yellow instructions box T1 with a clean executive summary badge
    set_table_cell_text(doc.tables[1].rows[0].cells[0], [
        ("PROJECT: CASCADE — An AI-Powered Resilience Intelligence Engine   ·   Round 1 Score: 96 / 100 (Selected)", True, 9.5, RGBColor(0x0F, 0x17, 0x2A)),
        ("Live prototype running locally at http://127.0.0.1:8000  ·  9/9 automated tests passing  ·  Real screenshots & measured benchmarks inside.", False, 9, RGBColor(0x33, 0x41, 0x55)),
    ])

    # --- PAGE 2: 01 PROBLEM STATEMENT ---
    set_table_cell_text(doc.tables[3].rows[0].cells[0], [
        ("In interconnected supply chains, a single failure (like a supplier fire or port delay) triggers a "
         "domino effect across factories, warehouses, and retail stores. Today's monitoring tools only alert "
         "you after a site fails — they do not predict how damage will spread or tell you where a limited "
         "recovery budget saves the most money.", False, 11.2, RGBColor(0x0F, 0x17, 0x2A)),
    ])
    set_para_text_keep_style(
        p[11],
        "Who faces this problem? Supply-chain managers, operations teams, manufacturers, pharma cold-chain "
        "distributors, and retail networks that depend on multi-tier suppliers.",
        bold_prefix="Who faces this problem?",
    )
    set_para_text_keep_style(
        p[12],
        "What goes wrong today? Teams react to the single loudest alert instead of the wider chain reaction. "
        "Fixing only the most obvious failed node often wastes limited emergency budget while downstream "
        "facilities quietly run out of stock.",
        bold_prefix="What goes wrong today?",
    )
    set_para_text_keep_style(
        p[13],
        "Real example: When a fire disables one specialist power-IC supplier (S04), three factories lose up "
        "to half their parts, draining warehouses within days and cutting deliveries across multiple retail stores.",
        bold_prefix="Real example:",
    )
    set_para_text_keep_style(
        p[14],
        "Why solve this now? Modern networks are leaner with minimal buffer stock and tighter recovery budgets, "
        "so one unexpected outage escalates into million-dollar lost sales in under two weeks.",
        bold_prefix="Why solve this now?",
    )
    set_para_text_keep_style(
        p[15],
        "Measured benchmark scale: On our 51-node electronics supply-chain benchmark ($1.41M/day retail flow), "
        "one 8-day supplier outage causes $3.03M expected loss ($6.00M worst-case 5% tail risk) and drops "
        "order fulfillment to 87.1% if no intervention is taken.",
        bold_prefix="Measured benchmark scale:",
    )
    set_para_text_keep_style(p[16], "Note: Dollar figures come from a transparent, reproducible synthetic electronics benchmark; users can also build or upload any custom network live.")

    # --- PAGE 3: 02 OUR SOLUTION ---
    set_table_cell_text(doc.tables[5].rows[0].cells[0], [
        ("We built CASCADE, a Resilience Intelligence Engine that helps supply-chain and operations teams "
         "predict cascading failures and choose the highest-impact recovery plan within a fixed budget.", True, 11.2, RGBColor(0x0F, 0x17, 0x2A)),
    ])
    set_para_text_keep_style(
        p[23],
        "Point 1 — Main idea: Represent any supply chain (built from plain English, sliders, or CSV/JSON) "
        "as a live dependency graph, simulate hundreds of uncertain 14-day disruption timelines, and measure "
        "exact expected damage and order fulfillment.",
        bold_prefix="Point 1 — Main idea:",
    )
    set_para_text_keep_style(
        p[24],
        "Point 2 — What makes it different: Instead of stopping at risk alerts, CASCADE compares mixes of "
        "Repair, Protect, Surge Buffer, and Backup Reroute actions under your exact budget — outperforming "
        "naive 'fix highest risk first' strategies (up to 5.3× more loss avoided under a tight $100k budget).",
        bold_prefix="Point 2 — What makes it different:",
    )
    set_para_text_keep_style(
        p[25],
        "Point 3 — Result for the user: Teams instantly see the chain reaction Without Fix vs. With CASCADE, "
        "understand why a recommended mix of actions saves more money, and test 'what-if' budget or failure "
        "changes in seconds — no spreadsheet guesswork.",
        bold_prefix="Point 3 — Result for the user:",
    )
    set_para_text_keep_style(p[26], "Core design principle: AI translates unstructured descriptions & speeds up risk forecasting (~0.21 ms), while our deterministic simulation and optimizer compute every recovery decision.")

    # --- PAGE 4: 03 HOW IT WORKS ---
    set_para_text_keep_style(
        p[32],
        "Step 1 — Define your situation: Pick a scenario, type your company setup and incident in plain English, "
        "adjust sliders, or upload your own CSV/JSON supply-chain files.",
        bold_prefix="Step 1 — Define your situation:",
    )
    set_para_text_keep_style(
        p[33],
        "Step 2 — Build live dependency graph: The backend validates the network (DAG check, flow-share normalization) "
        "and converts incident text into structured shock events (affected node, severity, duration).",
        bold_prefix="Step 2 — Build live dependency graph:",
    )
    set_para_text_keep_style(
        p[34],
        "Step 3 — Predict & simulate cascades: A 4-layer PyTorch GNN forecasts risk in ~0.21 ms while the vectorized "
        "Monte Carlo engine runs 320–400 uncertain timelines modeling buffers, starvation cliffs, and contagion.",
        bold_prefix="Step 3 — Predict & simulate cascades:",
    )
    set_para_text_keep_style(
        p[35],
        "Step 4 — Optimize & visualize recovery: CASCADE compares 5 strategies on identical random seeds, picks the "
        "best budgeted mix (Repair / Protect / Buffer / Reroute), and displays side-by-side results in the dark dashboard.",
        bold_prefix="Step 4 — Optimize & visualize recovery:",
    )
    set_para_text_keep_style(p[36], "Verified live at http://127.0.0.1:8000 with 9/9 passing automated tests covering simulation math, REST API, dynamic text parsing, CSV round-trip, and zero-shot GNN inference.")

    # --- PAGE 5: 04 KEY FEATURES ---
    features = [
        (42, "Dynamic Situation Builder — ", "Create any custom network from plain English, interactive sliders, or uploaded CSV/JSON files (Pharma, Auto, Food, Cloud, Electronics)."),
        (43, "Interactive Resilience Map — ", "Toggle Without Fix, With CASCADE, and Risk Reduced on a live React Flow graph with animated backup reroute links."),
        (44, "Monte Carlo Cascade Engine — ", "Vectorized NumPy simulator modeling inventory buffers, nonlinear starvation cliffs, edge outages, and secondary contagion."),
        (45, "Budgeted Recovery Optimizer — ", "Finds the best combination of Repair, Protect, Buffer, and Reroute actions minimizing expected loss + tail risk (CVaR95)."),
        (46, "4-Layer Directed GNN — ", "PyTorch message-passing model giving fast risk forecasts (~0.21 ms) — works zero-shot on custom graph sizes too."),
        (47, "Fair Benchmarks & SQLite History — ", "Compares 5 strategies under identical seeds, supports live budget sweeps, saves every run in SQLite, and exports JSON reports."),
    ]
    for idx, prefix, body in features:
        set_para_text_keep_style(p[idx], prefix + body, bold_prefix=prefix.rstrip())
    set_para_text_keep_style(p[48], "UX polish: Deep obsidian dark theme, click any location to view its 14-day recovery curve, simulate/restore failures live, or adjust backup stock, daily sales, and action costs.")

    # --- PAGE 6: 05 TECH STACK ---
    stack = [
        (54, "Frontend — ", "React 18, TypeScript, Vite, Tailwind CSS, React Flow (@xyflow/react), Recharts, Lucide Icons"),
        (55, "Backend — ", "Python 3.14, FastAPI, Uvicorn, Pydantic v2, NetworkX (DAG validation & graph algorithms)"),
        (56, "Database — ", "SQLite (cascade_runs.db for persisted optimization history) + JSON / CSV import & export templates"),
        (57, "AI / Simulation — ", "PyTorch (4-layer directed message-passing GNN, zero-shot capable), NumPy (vectorized Monte Carlo), SciPy"),
        (58, "Tools & Integrations — ", "pytest (9 automated unit/API/dynamic tests), Git, Adaption Labs adapter hook (credits preserved for production NLP extraction)"),
    ]
    for idx, prefix, body in stack:
        set_para_text_keep_style(p[idx], prefix + body, bold_prefix=prefix.rstrip())
    set_para_text_keep_style(p[59], "Runs completely locally on CPU (no cloud GPU required).\nOne-command launch: .\\CASCADE\\start.ps1")

    # Grab references before deleting tables 14 & 15 (deleting shifts indices!)
    t14_old = doc.tables[14]
    t15_old = doc.tables[15]
    t17_arch = doc.tables[17]
    t18_caption = doc.tables[18]

    # --- PAGE 7: 06 PROTOTYPE / SCREENS (2 huge crisp real screenshots, tight fit on 1 page!) ---
    embed_screenshot_in_cell(doc.tables[10].rows[0].cells[0], SHOTS_DIR / "screen1_without_fix.png", width_in=5.35)
    set_table_cell_text(doc.tables[11].rows[0].cells[0], [
        ("Screen 1 — Overview (Without Fix): Live 51-node network showing S04 fire cascading into high-risk red factories (83–88%), warehouses (93–95%), DCs (73–85%), and retail stores. Fulfillment drops to 87.9% (320-trial live run).", False, 8.2, RGBColor(0x33, 0x41, 0x55)),
    ])
    embed_screenshot_in_cell(doc.tables[12].rows[0].cells[0], SHOTS_DIR / "screen2_with_cascade.png", width_in=5.35)
    set_table_cell_text(doc.tables[13].rows[0].cells[0], [
        ("Screen 2 — Overview (With CASCADE + Node Inspector): Blue dashed backup reroutes (S08→F02, S10→F05) + surge buffers (W02, W03, D01) slash downstream risk (W02: 95%→17%, W03: 93%→17%) and lift orders met to 94.9%.", False, 8.2, RGBColor(0x33, 0x41, 0x55)),
    ])
    # Cleanly remove leftover Screen 3 placeholder boxes & trailing orphan line so Page 7 fits tightly
    remove_element(t14_old._tbl)
    remove_element(t15_old._tbl)
    set_para_text_keep_style(p[71], "")
    p[71].paragraph_format.space_before = Pt(0)
    p[71].paragraph_format.space_after = Pt(0)
    remove_element(p[71]._p)

    # Remove ALL leftover empty paragraphs between p[64]..p[72] so ZERO blank pages appear
    for ep in range(64, 73):
        if ep == 71:
            continue
        p[ep].paragraph_format.space_before = Pt(0)
        p[ep].paragraph_format.space_after = Pt(0)
        p[ep].paragraph_format.page_break_before = False
        if not p[ep].text.strip():
            remove_element(p[ep]._p)

    # Insert clean Page 8 (Strategy Lab & Proof & AI) strictly right before p[73] (eyebrow 07)
    anchor = p[73]
    eyebrow_06c = insert_paragraph_before(anchor, "OPENVERSE '26  ·  ROUND 2  ·  06 (CONT.)", bold=True, size_pt=9, color=RGBColor(0x6D, 0x5E, 0xF1), space_after=2)
    eyebrow_06c.paragraph_format.page_break_before = True
    insert_paragraph_before(anchor, "Prototype / Screens — Strategy Lab & AI Proof", bold=True, size_pt=19, color=RGBColor(0x0F, 0x17, 0x2A), space_after=2)
    insert_paragraph_before(anchor, "Real live comparison tables, what-if budget controls, and reproducible AI benchmarks.", bold=False, size_pt=9.5, color=RGBColor(0x47, 0x55, 0x69), space_after=6)

    img3_p = insert_paragraph_before(anchor, "", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    img3_p.add_run().add_picture(str(SHOTS_DIR / "screen3_compare_plans.png"), width=Inches(5.65))
    insert_paragraph_before(
        anchor,
        "Screen 3 — Compare Plans (Strategy Lab): Fair side-by-side table comparing all 5 strategies on identical $180k budget & random seeds, with live sliders for Budget, CVaR95 Risk Aversion, and Contagion Stress (320-trial live run: $1.57M avoided, +$25.2k vs. Risk-Rank).",
        size_pt=8.1,
        color=RGBColor(0x33, 0x41, 0x55),
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=8,
    )

    img4_p = insert_paragraph_before(anchor, "", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    img4_p.add_run().add_picture(str(SHOTS_DIR / "screen4_proof_ai.png"), width=Inches(5.65))
    insert_paragraph_before(
        anchor,
        "Screen 4 — Proof & AI: Saved 400-trial empirical benchmark showing CASCADE dominating Highest Individual Risk and Centrality at every budget ($100k–$300k), +$1.26M tight-budget breakthrough (5.3× better), and 0.212 ms 4-layer GNN inference.",
        size_pt=8.1,
        color=RGBColor(0x33, 0x41, 0x55),
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=0,
    )

    # Guarantee eyebrow "OPENVERSE '26 · ROUND 2 · 07" starts cleanly on Page 9 right above System Architecture
    anchor.paragraph_format.page_break_before = True

    # --- PAGE 9: 07 SYSTEM ARCHITECTURE ---
    c17 = t17_arch.rows[0].cells[0]
    c17.text = ""
    ap = c17.paragraphs[0]
    ap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ap.add_run().add_picture(str(ARCH_PNG), width=Inches(6.15))
    set_table_cell_text(t18_caption.rows[0].cells[0], [
        ("User defines a network & incident  →  React Flow dark dashboard  →  FastAPI + NetworkX engine  →  PyTorch GNN + NumPy Monte Carlo  →  Budgeted recovery optimizer & SQLite run store.", False, 9.2, RGBColor(0x33, 0x41, 0x55)),
    ])
    set_para_text_keep_style(p[79], "Key reliability choice: Large language models never invent recovery plans — every dollar figure, failure probability, and recommended intervention is computed deterministically by the simulation engine.")

    # --- PAGE 10: 08 IMPACT & FUTURE SCOPE ---
    set_para_text_keep_style(
        p[85],
        "Impact — Who benefits: Supply-chain planners, manufacturing ops leads, pharma cold-chain managers, "
        "and SMEs who cannot afford slow consulting studies during an active disruption.",
        bold_prefix="Impact — Who benefits:",
    )
    set_para_text_keep_style(
        p[86],
        "Impact — Measured cost savings (400-trial suite): On S04 Fire ($180k budget), CASCADE avoids $1.80M loss "
        "(59.3%, 10.0× ROI), beating 'fix highest risk' by +$102k. On a tight $100k budget, it avoids $1.55M vs. $291k (+$1.26M, 5.3× better).",
        bold_prefix="Impact — Measured cost savings (400-trial suite):",
    )
    set_para_text_keep_style(
        p[87],
        "Impact — Honest benchmarking: On Dual Shock (S01+S05), CASCADE saves +$89k more using 7 surgical downstream fixes. "
        "On W03+D05 both tie on the same optimum, and on F02 mean loss differs by 0.42% (due to CVaR95 tail-risk weighting).",
        bold_prefix="Impact — Honest benchmarking:",
    )
    set_para_text_keep_style(
        p[88],
        "Future Scope — Live Adaption Labs NLP: Connect our existing incident_parser.py hook to domain-adapted models "
        "for parsing messy emails, supplier PDFs, and regional news alerts automatically.",
        bold_prefix="Future Scope — Live Adaption Labs NLP:",
    )
    set_para_text_keep_style(
        p[89],
        "Future Scope — Real ERP & multi-domain connectors: Add direct SAP / NetSuite / Kafka adapters plus GNN retraining "
        "per custom uploaded topology to tighten zero-shot risk predictions even further.",
        bold_prefix="Future Scope — Real ERP & multi-domain connectors:",
    )
    set_para_text_keep_style(
        p[90],
        "Future Scope — Beyond supply chains: Apply the exact same dependency graph, simulation, and optimizer core "
        "to cloud microservices, power-grid resilience, and hospital resource networks.",
        bold_prefix="Future Scope — Beyond supply chains:",
    )

    set_para_text_keep_style(p[91], "")
    p[91].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p[91].add_run().add_picture(str(BENCH_PNG), width=Inches(6.1))

    # --- PAGE 11: THANK YOU ---
    set_para_text_keep_style(p[95], f"{TEAM_NAME}  ·  {COLLEGE_NAME}")
    set_para_text_keep_style(p[96], f"OpenVerse '26 · Round 2  ·  Team Lead: {LEADER_NAME}  ·  CASCADE Resilience Intelligence Engine")

    doc.save(str(OUT_DOCX))
    print(f"Saved final editable report: {OUT_DOCX}")


if __name__ == "__main__":
    build_architecture_png()
    build_benchmarks_png()
    fill_template()
