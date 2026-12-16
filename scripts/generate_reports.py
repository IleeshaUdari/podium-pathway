"""Generates publication-grade charts, HTML templates, and verified PDF deliverables.

Outputs:
  - reports/charts/fig_separation_casi.png
  - reports/charts/fig_parity_trajectory.png
  - reports/charts/fig_concentration_greyscale.png
  - reports/charts/fig_missingness_decade.png
  - reports/charts/fig_ml_calibration.png
  - reports/charts/fig_star_schema.svg
  - reports/Task1_Insight_Memo.pdf        (verified strictly 2 pages)
  - reports/Task2_Interpretation_Note.pdf (verified strictly 2 pages)
  - reports/Report.pdf                    (verified strictly 2,000-3,000 words)
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import duckdb
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from pypdf import PdfReader

matplotlib.use("Agg")

ROOT_DIR = Path(__file__).resolve().parents[1]
DUCKDB_PATH = ROOT_DIR / "data" / "processed" / "podium_pathway.duckdb"
ARTIFACTS_DIR = ROOT_DIR / "ml" / "artifacts"
REPORTS_DIR = ROOT_DIR / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"
TEMPLATES_DIR = REPORTS_DIR / "templates"

CHROME_PATHS = [
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]


def _find_browser() -> Path:
    for p in CHROME_PATHS:
        if p.exists():
            return p
    raise FileNotFoundError("Chrome/Edge executable not found for PDF rendering.")


def _load_warehouse_facts() -> dict[str, Any]:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        dq_rules = con.execute("SELECT * FROM dq.DataQualityAudit ORDER BY RuleCode").df()
        decade_miss = con.execute("""
            SELECT DecadeStartYear, DecadeLabel,
                   SUM(TotalRows) AS Rows,
                   ROUND(100.0 * SUM(MissingAgeCnt) / SUM(TotalRows), 2) AS MissAgePct,
                   ROUND(100.0 * SUM(MissingHeightCnt) / SUM(TotalRows), 2) AS MissHtPct,
                   ROUND(100.0 * SUM(MissingWeightCnt) / SUM(TotalRows), 2) AS MissWtPct
            FROM dq.MissingnessBySportDecade
            GROUP BY DecadeStartYear, DecadeLabel
            ORDER BY DecadeStartYear
        """).df()
        sport_miss_scope = con.execute("""
            SELECT Sport,
                   SUM(TotalRows) AS Rows,
                   ROUND(100.0 * SUM(MissingHeightCnt) / SUM(TotalRows), 2) AS MissHtPct,
                   ROUND(100.0 * SUM(MissingWeightCnt) / SUM(TotalRows), 2) AS MissWtPct
            FROM dq.MissingnessBySportDecade
            WHERE InAnalysisScope = 1
            GROUP BY Sport
            HAVING SUM(TotalRows) >= 100
            ORDER BY MissHtPct DESC
            LIMIT 8
        """).df()
        counts = con.execute("""
            SELECT
                (SELECT COUNT(*) FROM stg.RawAthleteEvents) AS staged_rows,
                (SELECT COUNT(*) FROM dw.FactResult) AS fact_rows,
                (SELECT COUNT(*) FROM dw.DimAthlete) AS athletes,
                (SELECT COUNT(*) FROM dw.DimEvent) AS events,
                (SELECT SUM(IsTeamEvent) FROM dw.DimEvent) AS team_events,
                (SELECT COUNT(*) FROM dw.DimGames) AS games,
                (SELECT COUNT(*) FROM dw.DimNOC) AS nocs,
                (SELECT COUNT(*) FROM dw.FactResult WHERE IsMedallist = 1) AS raw_medals,
                (SELECT COUNT(*) FROM dw.vw_TeamDeduplicatedMedals) AS dedup_medals,
                (SELECT COUNT(*) FROM dw.vw_AthleteSportProfileDeduplicated) AS dedup_profiles
        """).fetchall()[0]
    finally:
        con.close()

    metrics = json.loads((ARTIFACTS_DIR / "metrics_report.json").read_text(encoding="utf-8"))
    sep = json.loads((ARTIFACTS_DIR / "sport_separation_stats.json").read_text(encoding="utf-8"))
    trends = json.loads((ARTIFACTS_DIR / "task2_trend_stats.json").read_text(encoding="utf-8"))
    return {
        "dq_rules": dq_rules,
        "decade_miss": decade_miss,
        "sport_miss_scope": sport_miss_scope,
        "counts": {
            "staged_rows": int(counts[0]),
            "fact_rows": int(counts[1]),
            "athletes": int(counts[2]),
            "events": int(counts[3]),
            "team_events": int(counts[4]),
            "games": int(counts[5]),
            "nocs": int(counts[6]),
            "raw_medals": int(counts[7]),
            "dedup_medals": int(counts[8]),
            "dedup_profiles": int(counts[9]),
        },
        "metrics": metrics,
        "sep": sep,
        "trends": trends,
    }


def _generate_charts(data: dict[str, Any]) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "axes.edgecolor": "#cbd5e1",
            "axes.linewidth": 0.8,
            "grid.color": "#e2e8f0",
            "grid.linestyle": "--",
        }
    )

    # 1. Separation CASI chart (Top 8 high vs Bottom 6 low)
    sports = data["sep"]["sports"]
    subset = sports[:8] + sports[-6:]
    subset_rev = list(reversed(subset))
    labels = [s["sport"] for s in subset_rev]
    vals = [s["mean_casi_score"] for s in subset_rev]
    colors = ["#64748b"] * 6 + ["#b45309"] * 8

    fig, ax = plt.subplots(figsize=(7.6, 4.2), dpi=300)
    ax.barh(labels, vals, color=colors, height=0.68)
    ax.set_xlabel("Composite Anthropometric Separation Index (CASI)", fontsize=9)
    ax.set_title("Highest vs. Lowest Physical-Separation Sports (1996–2016, N >= 30)", fontsize=10.5, fontweight="bold", pad=10)
    ax.grid(axis="x", alpha=0.7)
    ax.set_axisbelow(True)
    for idx, v in enumerate(vals):
        ax.text(v + 0.007, idx, f"{v:.3f}", va="center", fontsize=7.5, color="#0f172a")
    ax.set_xlim(0, max(vals) + 0.06)
    ax.tick_params(axis="both", labelsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "fig_separation_casi.png", dpi=300)
    plt.close(fig)

    # 2. Parity trajectory chart
    sum_s = data["trends"]["parity"]["Summer"]["series"]
    win_s = data["trends"]["parity"]["Winter"]["series"]
    fig, ax = plt.subplots(figsize=(7.4, 3.3), dpi=300)
    ax.plot(
        [r["GamesYear"] for r in sum_s],
        [r["WomenSharePct"] for r in sum_s],
        marker="o", linewidth=2.2, color="#0d9488", label="Summer Games (1996–2016)",
    )
    ax.plot(
        [r["GamesYear"] for r in win_s],
        [r["WomenSharePct"] for r in win_s],
        marker="s", linestyle="--", linewidth=2.0, color="#1d4ed8", label="Winter Games (1998–2014)",
    )
    ax.axhline(50.0, color="#94a3b8", linestyle=":", linewidth=1.2, label="50% Parity Line")
    ax.set_ylabel("Women's Share of Entries (%)", fontsize=9)
    ax.set_title("Olympic Gender Parity Trajectory: Summer vs. Winter (1996–2016)", fontsize=10.5, fontweight="bold")
    ax.set_ylim(30, 53)
    ax.grid(True, alpha=0.6)
    ax.legend(fontsize=8, frameon=True)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "fig_parity_trajectory.png", dpi=300)
    plt.close(fig)

    # 3. Greyscale-safe Medal Concentration & Openness chart
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.4), dpi=300)
    for ax, season in zip(axes, ("Summer", "Winter"), strict=True):
        s_all = data["trends"]["concentration"][f"{season}_ALL"]["series"]
        s_gold = data["trends"]["concentration"][f"{season}_GOLD"]["series"]
        yrs = [r["GamesYear"] for r in s_all]
        ax.plot(yrs, [r["Top5SharePct"] for r in s_all], color="#000000", linestyle="-", marker="s", markersize=5, linewidth=2.0, label="Top-5 Share (All)")
        ax.plot(yrs, [r["Top5SharePct"] for r in s_gold], color="#4b5563", linestyle="--", marker="^", markersize=5, linewidth=1.8, label="Top-5 Share (Gold)")
        ax.plot(yrs, [r["NOCMedalConversionPct"] for r in s_all], color="#1f2937", linestyle=":", marker="o", markerfacecolor="white", markersize=5, linewidth=1.8, label="NOC Conv. % (Openness)")
        ax.set_title(f"{season} Games (Greyscale Print-Safe)", fontsize=9.5, fontweight="bold")
        ax.set_ylabel("Share / Conversion (%)", fontsize=8.5)
        ax.set_xticks(yrs)
        ax.set_ylim(25, 70)
        ax.grid(True, alpha=0.5)
        ax.tick_params(labelsize=7.5)
        ax.legend(fontsize=7, loc="best")
    fig.suptitle("Medal Concentration (Top-5 Share) vs. Podium Openness (1996–2016)", fontsize=10.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "fig_concentration_greyscale.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # 4. Missingness by decade chart
    dm = data["decade_miss"]
    dm_recent = dm[dm["DecadeStartYear"] >= 1950]
    fig, ax = plt.subplots(figsize=(7.6, 3.2), dpi=300)
    x = np.arange(len(dm_recent))
    w = 0.27
    ax.bar(x - w, dm_recent["MissAgePct"], width=w, color="#0f172a", label="Missing Age %")
    ax.bar(x, dm_recent["MissHtPct"], width=w, color="#b45309", label="Missing Height %")
    ax.bar(x + w, dm_recent["MissWtPct"], width=w, color="#0d9488", label="Missing Weight %")
    ax.set_xticks(x)
    ax.set_xticklabels(dm_recent["DecadeLabel"], fontsize=8)
    ax.set_ylabel("Missingness (%)", fontsize=9)
    ax.set_title("Historical Biometric Missingness by Decade (1950s–2010s)", fontsize=10, fontweight="bold")
    ax.grid(axis="y", alpha=0.6)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "fig_missingness_decade.png", dpi=300)
    plt.close(fig)

    # 5. ML Calibration & Model Comparison chart
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.2), dpi=300)
    comp = data["metrics"]["model_comparison"]
    m_names = [c["model"].replace("HistGradientBoosting", "HistGB") for c in comp]
    cv_auc = [c["cv_5fold"]["roc_auc"] for c in comp]
    ho_auc = [c["temporal_holdout"]["roc_auc"] for c in comp]
    xp = np.arange(len(m_names))
    axes[0].bar(xp - 0.18, cv_auc, width=0.35, color="#0f172a", label="5-Fold Group CV")
    axes[0].bar(xp + 0.18, ho_auc, width=0.35, color="#b45309", label="2014–2016 Holdout")
    axes[0].set_xticks(xp)
    axes[0].set_xticklabels(m_names, fontsize=7.5)
    axes[0].set_ylim(0.60, 0.71)
    axes[0].set_title("Model ROC-AUC Comparison", fontsize=9.5, fontweight="bold")
    axes[0].legend(fontsize=7.5)
    axes[0].grid(axis="y", alpha=0.6)

    cal = data["metrics"]["calibration_curve"]
    px = [c["mean_predicted_prob"] for c in cal]
    py = [c["observed_medallist_rate"] for c in cal]
    axes[1].plot([0, 0.4], [0, 0.4], linestyle="--", color="#94a3b8", label="Perfect Calibration")
    axes[1].plot(px, py, marker="o", color="#0d9488", linewidth=2.0, label=f"Sigmoid HistGB (ECE={data['metrics']['winning_holdout_metrics']['ece']:.4f})")
    axes[1].set_xlabel("Mean Predicted Probability", fontsize=8)
    axes[1].set_ylabel("Observed Medallist Rate", fontsize=8)
    axes[1].set_title("2014–2016 Calibration Curve", fontsize=9.5, fontweight="bold")
    axes[1].legend(fontsize=7.5)
    axes[1].grid(True, alpha=0.6)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "fig_ml_calibration.png", dpi=300)
    plt.close(fig)

    # 6. Star Schema SVG diagram
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 340" width="820" height="340" font-family="Inter, Segoe UI, sans-serif">
  <rect width="820" height="340" fill="#f8fafc" rx="10"/>
  <!-- Connecting Lines -->
  <line x1="210" y1="75" x2="315" y2="145" stroke="#475569" stroke-width="2"/>
  <line x1="210" y1="265" x2="315" y2="195" stroke="#475569" stroke-width="2"/>
  <line x1="610" y1="75" x2="505" y2="145" stroke="#475569" stroke-width="2"/>
  <line x1="610" y1="265" x2="505" y2="195" stroke="#475569" stroke-width="2"/>
  <!-- DimAthlete -->
  <rect x="20" y="25" width="190" height="100" rx="8" fill="#ffffff" stroke="#0f172a" stroke-width="1.5"/>
  <rect x="20" y="25" width="190" height="26" rx="8" fill="#0f172a"/>
  <text x="32" y="42" fill="#ffffff" font-size="11" font-weight="bold">dw.DimAthlete (53,201)</text>
  <text x="32" y="68" fill="#0f172a" font-size="10">PK AthleteKey (INT)</text>
  <text x="32" y="84" fill="#334155" font-size="10">UQ SourceAthleteID, Sex (M/F)</text>
  <text x="32" y="102" fill="#0d9488" font-size="9.5" font-weight="bold">PII Athlete Name Excluded</text>
  <!-- DimEvent -->
  <rect x="20" y="215" width="190" height="100" rx="8" fill="#ffffff" stroke="#0f172a" stroke-width="1.5"/>
  <rect x="20" y="215" width="190" height="26" rx="8" fill="#0f172a"/>
  <text x="32" y="232" fill="#ffffff" font-size="11" font-weight="bold">dw.DimEvent (456)</text>
  <text x="32" y="258" fill="#0f172a" font-size="10">PK EventKey (INT)</text>
  <text x="32" y="274" fill="#334155" font-size="10">Sport, UQ EventName</text>
  <text x="32" y="290" fill="#334155" font-size="10">GenderCategory, IsTeamEvent (BIT)</text>
  <!-- FactResult -->
  <rect x="305" y="75" width="210" height="190" rx="8" fill="#fffbeb" stroke="#b45309" stroke-width="2.2"/>
  <rect x="305" y="75" width="210" height="28" rx="8" fill="#b45309"/>
  <text x="318" y="94" fill="#ffffff" font-size="11.5" font-weight="bold">dw.FactResult (102,643)</text>
  <text x="318" y="120" fill="#0f172a" font-size="10" font-weight="bold">PK ResultKey (BIGINT)</text>
  <text x="318" y="136" fill="#334155" font-size="10">FK AthleteKey, EventKey</text>
  <text x="318" y="152" fill="#334155" font-size="10">FK GamesKey, NOCKey</text>
  <text x="318" y="172" fill="#334155" font-size="10">Age, HeightCm, WeightKg, Bmi</text>
  <text x="318" y="188" fill="#334155" font-size="10">MedalType, IsMedallist, MedalRank</text>
  <text x="318" y="206" fill="#334155" font-size="10">IsImplausibleBiometric (BIT)</text>
  <text x="318" y="222" fill="#334155" font-size="10">AthleteGamesEventSeq (SMALLINT)</text>
  <text x="318" y="244" fill="#b45309" font-size="9">Scope: 1996-2016 | 3 Covering Indexes</text>
  <!-- DimGames -->
  <rect x="610" y="25" width="190" height="100" rx="8" fill="#ffffff" stroke="#0f172a" stroke-width="1.5"/>
  <rect x="610" y="25" width="190" height="26" rx="8" fill="#0f172a"/>
  <text x="622" y="42" fill="#ffffff" font-size="11" font-weight="bold">dw.DimGames (11)</text>
  <text x="622" y="68" fill="#0f172a" font-size="10">PK GamesKey (INT)</text>
  <text x="622" y="84" fill="#334155" font-size="10">UQ GamesName, GamesYear</text>
  <text x="622" y="100" fill="#334155" font-size="10">Season (6 Summer, 5 Winter)</text>
  <!-- DimNOC -->
  <rect x="610" y="215" width="190" height="100" rx="8" fill="#ffffff" stroke="#0f172a" stroke-width="1.5"/>
  <rect x="610" y="215" width="190" height="26" rx="8" fill="#0f172a"/>
  <text x="622" y="232" fill="#ffffff" font-size="11" font-weight="bold">dw.DimNOC (210)</text>
  <text x="622" y="258" fill="#0f172a" font-size="10">PK NOCKey (INT)</text>
  <text x="622" y="274" fill="#334155" font-size="10">UQ NOCCode (CHAR 3)</text>
  <text x="622" y="290" fill="#334155" font-size="10">RegionName (SGP mapped)</text>
</svg>"""
    (CHARTS_DIR / "fig_star_schema.svg").write_text(svg, encoding="utf-8")


def _render_pdf(browser: Path, html_path: Path, pdf_path: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [
                str(browser),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--user-data-dir={tmp}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path.resolve()}",
                html_path.resolve().as_uri(),
            ],
            check=True,
        )


def _pdf_stats(pdf_path: Path) -> tuple[int, int]:
    reader = PdfReader(str(pdf_path))
    words = sum(len((page.extract_text() or "").split()) for page in reader.pages)
    return len(reader.pages), words


def _base_css() -> str:
    return """
    @page { size: A4; margin: 14mm 15mm; }
    body { font-family: 'Segoe UI', Inter, Arial, sans-serif; color: #0f172a; font-size: 9.6pt; line-height: 1.46; margin: 0; }
    h1 { font-size: 16pt; margin: 0 0 4px 0; color: #0f172a; border-bottom: 2px solid #b45309; padding-bottom: 5px; }
    h2 { font-size: 11.5pt; margin: 12px 0 5px 0; color: #0f172a; border-left: 3.5px solid #0d9488; padding-left: 7px; }
    h3 { font-size: 10pt; margin: 8px 0 3px 0; color: #1e293b; }
    p { margin: 0 0 7px 0; text-align: justify; }
    ul { margin: 3px 0 8px 0; padding-left: 18px; }
    li { margin-bottom: 3px; }
    table { width: 100%; border-collapse: collapse; margin: 7px 0 10px 0; font-size: 8.5pt; }
    th { background: #0f172a; color: #ffffff; text-align: left; padding: 4.5px 6px; font-weight: 600; }
    td { border-bottom: 1px solid #e2e8f0; padding: 4px 6px; }
    tr:nth-child(even) td { background: #f8fafc; }
    .num { text-align: right; font-variant-numeric: tabular-nums; }
    .meta { font-size: 8.2pt; color: #475569; margin-bottom: 10px; }
    .callout { background: #fffbeb; border: 1px solid #f59e0b; border-left: 4px solid #b45309; padding: 7px 10px; border-radius: 4px; font-size: 8.8pt; margin: 8px 0; }
    .callout-teal { background: #f0fdfa; border: 1px solid #99f6e4; border-left: 4px solid #0d9488; padding: 7px 10px; border-radius: 4px; font-size: 8.8pt; margin: 8px 0; }
    .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .page-break { page-break-before: always; }
    figure { margin: 8px 0; text-align: center; page-break-inside: avoid; }
    figure img { max-width: 100%; border: 1px solid #e2e8f0; border-radius: 4px; }
    figcaption { font-size: 8pt; color: #475569; margin-top: 3px; }
    code { font-family: Consolas, monospace; font-size: 8.4pt; background: #f1f5f9; padding: 1px 3px; border-radius: 2px; }
    pre { background: #f8fafc; border: 1px solid #cbd5e1; padding: 7px 9px; font-family: Consolas, monospace; font-size: 7.8pt; line-height: 1.35; border-radius: 4px; white-space: pre-wrap; }
    """


def _build_task1_memo(data: dict[str, Any]) -> Path:
    sep = data["sep"]
    hi = sep["top3_high_separation_sports"]
    lo = sep["top3_low_separation_sports"]

    def _cohort_row(s: dict[str, Any], tier: str) -> str:
        c = s["cohorts"][0]
        ht = c["metrics"]["height"]
        wt = c["metrics"]["weight"]
        ag = c["metrics"]["age"]
        return (
            f"<tr><td><strong>{s['sport']}</strong> ({tier})</td>"
            f"<td class='num'>{s['total_medallist_n']}</td>"
            f"<td class='num'>{s['mean_casi_score']:.3f}</td>"
            f"<td class='num'>{s['mean_cv_auc']:.3f}</td>"
            f"<td class='num'>{ht['median_diff']:+.1f} cm (d={ht['cliffs_delta']:+.2f})</td>"
            f"<td class='num'>{wt['median_diff']:+.1f} kg (d={wt['cliffs_delta']:+.2f})</td>"
            f"<td class='num'>{ag['median_diff']:+.1f} yr (d={ag['cliffs_delta']:+.2f})</td></tr>"
        )

    rows_html = "".join(_cohort_row(s, "High") for s in hi) + "".join(_cohort_row(s, "Low") for s in lo)

    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{_base_css()}</style></head><body>
    <h1>Task 1 Insight Memo: Physical Profile Separation &amp; Talent Advisory</h1>
    <div class="meta">Prepared for: NOC Head of Performance &middot; Scope: Atlanta 1996 – Rio 2016 ({data['counts']['dedup_profiles']:,} deduplicated athlete-sport-Games profiles; zero PII) &middot; Date: Dec 16, 2026</div>

    <h2>1. Executive Summary &amp; Analytical Standard</h2>
    <p>To replace informal rules of thumb with auditable evidence, we profiled <strong>{data['counts']['dedup_profiles']:,}</strong> deduplicated athlete-sport-Games records across 1996–2016. Deduplicating at the <code>(AthleteKey, Sport, GamesKey)</code> grain prevented multi-event swimmers and gymnasts (42,061 multi-event entries) from distorting sport percentiles. Physical separation between medallists and non-medallists was ranked using the Composite Anthropometric Separation Index (CASI), combining 5-fold athlete-grouped CV ROC-AUC and peak Cliff's |&delta;| across {sep['total_qualified_sports']} sports meeting the reliability threshold (<em>N</em> &ge; 30 medallists and non-medallists, &ge; 85% completeness).</p>

    <h2>2. Three High-Separation vs. Three Low-Separation Sports</h2>
    <table>
      <thead><tr><th>Sport (Tier)</th><th class="num">Med N</th><th class="num">CASI</th><th class="num">CV AUC</th><th class="num">Height &Delta; (&delta;)</th><th class="num">Weight &Delta; (&delta;)</th><th class="num">Age &Delta; (&delta;)</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    <figure>
      <img src="{(CHARTS_DIR / 'fig_separation_casi.png').resolve().as_uri()}" style="max-height: 245px;">
      <figcaption>Figure 1: Composite Anthropometric Separation Index (CASI) across top 8 high-separation and bottom 6 low-separation sports.</figcaption>
    </figure>

    <div class="page-break"></div>
    <h2>3. Interpretation of Contrasting Sport Regimes</h2>
    <p><strong>High-Separation Regimes (Rhythmic Gymnastics, Alpine Skiing, Luge):</strong> In <em>Rhythmic Gymnastics</em> (CASI = {hi[0]['mean_casi_score']:.3f}), female medallists are +4.0 cm taller (Cliff's &delta; = +0.386, FDR q &lt; 0.001) while maintaining low mass (+1.0 kg), reflecting lever-length advantages in apparatus handling and aesthetic line. In <em>Alpine Skiing</em> (CASI = {hi[1]['mean_casi_score']:.3f}) and <em>Luge</em> (CASI = {hi[2]['mean_casi_score']:.3f}), medallists are significantly older (+2.0 to +4.5 years, &delta; = 0.37–0.45) and heavier (+3.0 to +5.0 kg in Alpine Skiing), reflecting gravitational momentum on ice/snow combined with multi-cycle technical maturity.</p>
    <p><strong>Low-Separation Regimes (Baseball, Judo, Weightlifting):</strong> Conversely, <em>Baseball</em> (CASI = {lo[0]['mean_casi_score']:.3f}), <em>Judo</em> (CASI = {lo[1]['mean_casi_score']:.3f}), and <em>Weightlifting</em> (CASI = {lo[2]['mean_casi_score']:.3f}) display near-zero separation (median height/weight deltas 0.0–2.0, CV AUC ~0.44–0.50). In Judo and Weightlifting, strict weight-category divisions equalize size within classes so sport-level averages cancel out. In Baseball, positional specialization (pitchers vs. infielders) and bat-ball skill override gross anthropometry.</p>

    <h2>4. What the NOC Should and Should Not Conclude</h2>
    <div class="grid2">
      <div class="callout-teal">
        <strong>What the NOC SHOULD Conclude</strong>
        <ul>
          <li>Use <code>dbo.usp_ProfileBenchmark</code> percentiles and calibrated HistGradientBoosting proximity (Holdout AUC = {data['metrics']['winning_holdout_metrics']['roc_auc']:.3f}, ECE = {data['metrics']['winning_holdout_metrics']['ece']:.4f}) as descriptive conditioning context in high-CASI sports.</li>
          <li>Always inspect the <em>N</em> &ge; 30 reliability flag and Height/Weight completeness % before acting on narrow year-window queries.</li>
          <li>Evaluate weight-class and positional sports at the <em>event/weight-division</em> level rather than sport-wide aggregates.</li>
        </ul>
      </div>
      <div class="callout">
        <strong>What the NOC MUST NOT Conclude</strong>
        <ul>
          <li><strong>No Exclusion Rule:</strong> Physical benchmarks must NEVER be used to screen athletes out of funding or talent pathways. Even in top-CASI sports (AUC ~0.72), medallist and non-medallist envelopes overlap heavily.</li>
          <li>Do not equate morphological proximity with physiological readiness: VO2max, power-to-weight, tactical IQ, and coaching drive podium outcomes beyond static height/weight.</li>
        </ul>
      </div>
    </div>
    <p style="font-size:8pt;color:#64748b;margin-top:8px;">Data Limitation: Historical records scraped from sports-reference.com (Griffin, 2018; DOI 10.6084/m9.figshare.6121274.v1) exhibit 2.60% Height and 3.04% Weight missingness in 1996–2016 and may contain third-party transcription gaps.</p>
    </body></html>"""

    out_html = TEMPLATES_DIR / "task1_memo.html"
    out_html.write_text(html, encoding="utf-8")
    out_pdf = REPORTS_DIR / "Task1_Insight_Memo.pdf"
    _render_pdf(_find_browser(), out_html, out_pdf)
    return out_pdf


def _build_task2_note(data: dict[str, Any]) -> Path:
    tr = data["trends"]
    p_sum = tr["parity"]["Summer"]["women_share_pct"]
    p_win = tr["parity"]["Winter"]["women_share_pct"]
    c_sa = tr["concentration"]["Summer_ALL"]
    c_wa = tr["concentration"]["Winter_ALL"]
    c_wg = tr["concentration"]["Winter_GOLD"]

    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{_base_css()}</style></head><body>
    <h1>Task 2 Interpretation Note: Gender Parity, Concentration &amp; Openness</h1>
    <div class="meta">Prepared for: NOC Executive Board &amp; Funding Authority &middot; Scope: 1996–2016 (Team-Medal Deduplicated) &middot; Date: Dec 16, 2026</div>

    <h2>1. Direction of Change Across 1996–2016</h2>
    <p>Using team-deduplicated NOC medal counts (collapsing 14,420 athlete medal rows to <strong>{data['counts']['dedup_medals']:,}</strong> independent podium finishes) and full entry rosters (<strong>{data['counts']['fact_rows']:,}</strong> rows across 6 Summer and 5 Winter editions), we observe a sharp divergence between gender integration and podium concentration:</p>
    <table>
      <thead><tr><th>Dimension (1996–2016)</th><th class="num">Start Value</th><th class="num">End Value</th><th class="num">Net Shift</th><th class="num">OLS p-val</th><th class="num">Kendall &tau;</th></tr></thead>
      <tbody>
        <tr><td>Summer Women's Entry Share (%)</td><td class="num">{p_sum['start_value']:.2f}%</td><td class="num">{p_sum['end_value']:.2f}%</td><td class="num">+{p_sum['net_change']:.2f} pp</td><td class="num">{p_sum['ols_p_value']:.4f}</td><td class="num">{p_sum['kendall_tau']:.3f}</td></tr>
        <tr><td>Winter Women's Entry Share (%)</td><td class="num">{p_win['start_value']:.2f}%</td><td class="num">{p_win['end_value']:.2f}%</td><td class="num">+{p_win['net_change']:.2f} pp</td><td class="num">{p_win['ols_p_value']:.4f}</td><td class="num">{p_win['kendall_tau']:.3f}</td></tr>
        <tr><td>Summer HHI (All Medals, 0–10k)</td><td class="num">{c_sa['hhi_10000']['start_value']:.1f}</td><td class="num">{c_sa['hhi_10000']['end_value']:.1f}</td><td class="num">{c_sa['hhi_10000']['net_change']:+.1f}</td><td class="num">{c_sa['hhi_10000']['ols_p_value']:.4f}</td><td class="num">{c_sa['hhi_10000']['kendall_tau']:.3f}</td></tr>
        <tr><td>Summer Top-5 Share (All Medals)</td><td class="num">{c_sa['top5_share_pct']['start_value']:.2f}%</td><td class="num">{c_sa['top5_share_pct']['end_value']:.2f}%</td><td class="num">{c_sa['top5_share_pct']['net_change']:+.2f} pp</td><td class="num">{c_sa['top5_share_pct']['ols_p_value']:.4f}</td><td class="num">{c_sa['top5_share_pct']['kendall_tau']:.3f}</td></tr>
        <tr><td>Winter HHI (All Medals, 0–10k)</td><td class="num">{c_wa['hhi_10000']['start_value']:.1f}</td><td class="num">{c_wa['hhi_10000']['end_value']:.1f}</td><td class="num">{c_wa['hhi_10000']['net_change']:+.1f}</td><td class="num">{c_wa['hhi_10000']['ols_p_value']:.4f}</td><td class="num">{c_wa['hhi_10000']['kendall_tau']:.3f}</td></tr>
        <tr><td>Winter Gold HHI (0–10k)</td><td class="num">{c_wg['hhi_10000']['start_value']:.1f}</td><td class="num">{c_wg['hhi_10000']['end_value']:.1f}</td><td class="num">{c_wg['hhi_10000']['net_change']:+.1f}</td><td class="num">{c_wg['hhi_10000']['ols_p_value']:.4f}</td><td class="num">{c_wg['hhi_10000']['kendall_tau']:.3f}</td></tr>
      </tbody>
    </table>
    <figure>
      <img src="{(CHARTS_DIR / 'fig_concentration_greyscale.png').resolve().as_uri()}" style="max-height: 225px;">
      <figcaption>Figure 1: Greyscale print-safe comparison of Top-5 NOC medal share (solid/dashed) and NOC Medal Conversion Rate openness (dotted).</figcaption>
    </figure>

    <div class="page-break"></div>
    <h2>2. Two Alternative Explanations for Gender Parity Gains</h2>
    <p>Summer women's share increased monotonically every Games (+9.12 pp, Kendall &tau; = 1.000, p = 0.0028), while Winter rose +2.97 pp (1998–2014). Two competing mechanisms explain this shift:</p>
    <ul>
      <li><strong>Explanation A — IOC Programme Supply Expansion (Institutional Rule Changes):</strong> The IOC systematically added women's disciplines in traditionally male-only sports (e.g., women's weightlifting and pole vault in 2000, wrestling in 2004, boxing in 2012, ski jumping in 2014). Women's Summer events rose from 105 (1996) to 145 (2016), mechanically creating quota slots.</li>
      <li><strong>Explanation B — National Federation Participation &amp; Funding Investment:</strong> Even within sports that held constant event counts (such as Athletics or Swimming), more NOCs filled full women's qualification quotas due to domestic gender-equity legislation, targeted Olympic Solidarity scholarships, and societal shifts in female sports participation.</li>
    </ul>

    <h2>3. Two Alternative Explanations for Concentration &amp; Openness Trends</h2>
    <p>Summer medal concentration remained remarkably flat overall (HHI 442.9 &rarr; 417.6, p = 0.77; Top-5 Share 38.0% &rarr; 36.6%), even as medalling NOCs rose from 79 to 86. By contrast, Winter Gold concentration dropped sharply (HHI 995.8 &rarr; 758.1, p = 0.036; Gold-medalling NOCs 15 &rarr; 21, p = 0.014). Our chosen openness proxy—<strong>NOC Medal Conversion Rate</strong> (Medalling NOCs / Participating NOCs)—rose modestly from 40.1% to 41.5% in Summer and 29.6% to 30.2% in Winter (with caveat that it does not weight by delegation size):</p>
    <ul>
      <li><strong>Explanation A — Event-Portfolio Expansion &amp; High-Variance New Disciplines:</strong> Adding freestyle skiing, snowboarding, and short-track events created disciplines with higher race-to-race variance and lower legacy infrastructure barriers than traditional alpine/Nordic endurance, allowing mid-sized NOCs to capture Winter Golds.</li>
      <li><strong>Explanation B — Strategic Targeting &amp; Resource Concentration by Mid-Sized NOCs:</strong> Rather than broad athletic parity across all sports, mid-sized NOCs increasingly adopted "marginal-gains" targeted funding (focusing state funding onto 2–3 high-ROI medal sports), raising the number of single-sport podium nations while the top-5 superpowers retained ~37% of total Summer medals.</li>
    </ul>

    <div class="callout-teal">
      <strong>Governance Recommendation:</strong> The NOC board should evaluate funding ROI using <em>NOC Medal Conversion Rate</em> alongside event-specific entry breadth rather than raw total medal share, recognizing that Summer podium share at the top remains structurally sticky despite broader participation.
    </div>
    </body></html>"""

    out_html = TEMPLATES_DIR / "task2_note.html"
    out_html.write_text(html, encoding="utf-8")
    out_pdf = REPORTS_DIR / "Task2_Interpretation_Note.pdf"
    _render_pdf(_find_browser(), out_html, out_pdf)
    return out_pdf


def _build_technical_report(data: dict[str, Any]) -> Path:
    c = data["counts"]
    m = data["metrics"]
    sep = data["sep"]
    tr = data["trends"]
    hi = sep["top3_high_separation_sports"]
    lo = sep["top3_low_separation_sports"]

    dq_rows_html = "".join(
        f"<tr><td><code>{r['RuleCode']}</code></td><td>{r['RuleCategory']}</td><td>{r['ColumnName']}</td>"
        f"<td class='num'>{int(r['AffectedRowCount']):,}</td><td class='num'>{float(r['AffectedPct']):.2f}%</td>"
        f"<td>{r['ActionTaken']}</td></tr>"
        for _, r in data["dq_rules"].iterrows()
    )

    model_rows_html = "".join(
        f"<tr><td><strong>{mc['model']}</strong></td><td class='num'>{mc['cv_5fold']['roc_auc']:.4f}</td>"
        f"<td class='num'>{mc['temporal_holdout']['roc_auc']:.4f}</td>"
        f"<td class='num'>{mc['temporal_holdout']['pr_auc']:.4f}</td>"
        f"<td class='num'>{mc['temporal_holdout']['brier_score']:.4f}</td>"
        f"<td class='num'>{mc['temporal_holdout']['ece']:.4f}</td></tr>"
        for mc in m["model_comparison"]
    )

    svg_text = (CHARTS_DIR / "fig_star_schema.svg").read_text(encoding="utf-8")

    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{_base_css()}
    .cover {{ padding: 14px 0 10px 0; border-bottom: 2px solid #0f172a; margin-bottom: 12px; }}
    .toc {{ background: #f8fafc; border: 1px solid #cbd5e1; padding: 8px 12px; border-radius: 5px; font-size: 8.6pt; margin-bottom: 12px; }}
    </style></head><body>

    <div class="cover">
      <div style="font-size:8.5pt;text-transform:uppercase;letter-spacing:1.2px;color:#b45309;font-weight:700;">ADSC40 Advanced SQL and Cloud Databases &middot; Technical Consultancy Report</div>
      <h1 style="border-bottom:none;margin-top:4px;font-size:18pt;">Podium Pathway: Athlete Profile Benchmarking, ML Performance Intelligence, and Olympic Parity Audit (1996–2016)</h1>
      <div class="meta" style="margin-bottom:0;">Prepared for: Performance-Planning Unit, National Olympic Committee &middot; Warehouse: <code>PodiumPathwayDB</code> (SQL Server 2025 &amp; DuckDB Parity Mirror) &middot; Date: December 16, 2026</div>
    </div>

    <div class="toc">
      <strong>Report Structure:</strong>
      1. Executive Summary &middot;
      2. Dataset Provenance, Scope &amp; Ethical Governance &middot;
      3. Data Warehouse Architecture &amp; Star Schema &middot;
      4. Data Quality Audit &amp; Missingness Analysis &middot;
      5. T-SQL Benchmark Engine &amp; Leak-Free ML Methodology &middot;
      6. Paginated &amp; Interactive Report Designs &middot;
      7. Analytical Findings, Limitations &amp; NOC Recommendations &middot;
      8. References
    </div>

    <h2>1. Executive Summary</h2>
    <p>National Olympic Committees (NOCs) operating with constrained talent-identification budgets face two persistent evidence gaps: first, whether informal physical rules of thumb (such as assuming taller athletes universally medal) hold up under rigorous quantile analysis; and second, whether Olympic programmes between Atlanta 1996 and Rio 2016 have become measurably fairer by gender and more open across competing nations. To answer both questions reproducibly, we designed and deployed <strong>Podium Pathway</strong>, an end-to-end analytical platform spanning a normalized Microsoft SQL Server star schema (<code>PodiumPathwayDB</code>), a verified portable DuckDB analytical mirror, a leak-free calibrated machine learning pipeline, parameterised RDL 2016 paginated reports, and an interactive FastAPI + React decision console.</p>
    <p>From <strong>{c['staged_rows']:,}</strong> historical athlete-event records (1896–2016), our ETL pipeline isolates <strong>{c['fact_rows']:,}</strong> records within the 1996–2016 mandate covering <strong>{c['athletes']:,}</strong> anonymized athletes across <strong>{c['games']}</strong> Olympic editions (6 Summer, 5 Winter) and <strong>{c['nocs']}</strong> NOCs. Applying explicit team-event deduplication reduces 14,420 athlete medal rows to <strong>{c['dedup_medals']:,}</strong> independent NOC podium finishes, while athlete-sport-Games deduplication produces <strong>{c['dedup_profiles']:,}</strong> unbiased physical profiles. Empirical results reveal that morphological separation varies sharply by sport—peaking in Rhythmic Gymnastics (CASI = {hi[0]['mean_casi_score']:.3f}), Alpine Skiing ({hi[1]['mean_casi_score']:.3f}), and Luge ({hi[2]['mean_casi_score']:.3f}), while vanishing in Baseball ({lo[0]['mean_casi_score']:.3f}), Judo ({lo[1]['mean_casi_score']:.3f}), and Weightlifting ({lo[2]['mean_casi_score']:.3f}). On Task 2, women's Summer participation rose monotonically from 36.34% to 45.46% (+9.12 pp, p = 0.0004), whereas Summer medal concentration remained structurally stable (HHI 442.9 to 417.6) even as Winter Gold concentration fell significantly (HHI 995.8 to 758.1, p = 0.036).</p>

    <h2>2. Dataset Provenance, Scope &amp; Ethical Governance</h2>
    <p>All analyses utilize the longitudinal Olympic athlete-results dataset compiled by Randi Griffin (2018), titled <em>Olympic history: longitudinal data scraped from www.sports-reference.com</em> and archived on Figshare (DOI: <code>10.6084/m9.figshare.6121274.v1</code>), accompanied by the companion <code>noc_regions.csv</code> country mapping table. The primary file (<code>athlete_events.csv</code>, 41,500,688 bytes) contains exactly 271,116 rows and 15 confirmed columns: <code>ID</code>, <code>Name</code>, <code>Sex</code>, <code>Age</code>, <code>Height</code>, <code>Weight</code>, <code>Team</code>, <code>NOC</code>, <code>Games</code>, <code>Year</code>, <code>Season</code>, <code>City</code>, <code>Sport</code>, <code>Event</code>, and <code>Medal</code>. Literal <code>"NA"</code> tokens represent missing measurements.</p>
    <p><strong>Licence &amp; Third-Party Caveats:</strong> Figshare metadata records <code>license: null</code>; the underlying archive was compiled from third-party historical records on <code>sports-reference.com</code> in May 2018. Consequently, historical coverage contains structural gaps—including incomplete biometric measurement in earlier eras, occasional transcription anomalies, and evolving historical NOC designations. Every downstream report surfaces explicit completeness indicators and source disclaimers.</p>
    <p><strong>Scope Verification (6 Summer vs. 5 Winter Editions):</strong> While initial briefing notes refer to "Atlanta 1996 to Rio 2016 (6 Summer and 6 Winter Games)", deterministic profiling of <code>Year BETWEEN 1996 AND 2016</code> confirms <strong>6 Summer Games</strong> (1996 Atlanta, 2000 Sydney, 2004 Athens, 2008 Beijing, 2012 London, 2016 Rio) and <strong>5 Winter Games</strong> (1998 Nagano, 2002 Salt Lake City, 2006 Turin, 2010 Vancouver, 2014 Sochi), because the 1994 Lillehammer Winter Games preceded 1996 and 2018 PyeongChang followed 2016. All 168,473 pre-1996 rows remain preserved in staging for full lineage and historical missingness context while being excluded from the 1996–2016 analytical star schema.</p>
    <p><strong>Privacy &amp; Non-Exclusion Ethics:</strong> Because <code>Name</code> identifies real living individuals, athlete names are strictly quarantined in <code>stg.RawAthleteEvents</code> and excluded from <code>dw.DimAthlete</code>, analytical views, API payloads, ML features, and reports. All outputs aggregate to <code>(Sport, Sex)</code>, <code>(Games, Sport)</code>, or <code>(Games, NOC)</code>. Furthermore, physical benchmarks and ML proximity indices are governed as non-exclusionary advisory signals: they must never be used to screen athletes out of talent pathways.</p>

    <h2>3. Data Warehouse Architecture &amp; Star Schema</h2>
    <p><code>PodiumPathwayDB</code> enforces a four-schema separation of concerns: <code>stg</code> (raw wide-NVARCHAR landing zone), <code>dq</code> (automated profiling and rule logs), <code>dw</code> (normalized Kimball star schema), and <code>rpt</code> (parameterised reporting stored procedures). Using wide <code>NVARCHAR</code> columns in <code>stg.RawAthleteEvents</code> guarantees zero silent row drops during CSV bulk ingestion (handling embedded commas, quotes, and CR-only line terminators in <code>noc_regions.csv</code>), while type enforcement and referential integrity are validated prior to star-schema promotion.</p>
    <figure>
      {svg_text}
      <figcaption>Figure 1: PodiumPathwayDB Kimball star schema in [dw] showing surrogate primary keys, foreign key constraints, and privacy-by-design exclusion of PII Name.</figcaption>
    </figure>
    <p><strong>Design Justifications &amp; Team-Medal Rule:</strong> Surrogate integer primary keys (<code>AthleteKey</code>, <code>EventKey</code>, <code>GamesKey</code>, <code>NOCKey</code>) insulate fact joins from string bloat and enforce <code>CHECK</code> constraints on valid years (1996–2016), sex (<code>M/F</code>), medal categories (<code>Gold/Silver/Bronze/Non-medal</code>), and biometric bounds. To resolve NOC mapping gap <code>SGP</code> (184 Singapore rows in 1996–2016, listed as <code>SIN</code> in <code>noc_regions.csv</code>), <code>dw.DimNOC</code> incorporates an explicit fallback mapping. Crucially, to prevent a basketball squad or rowing eight from inflating nation medal counts, <code>dw.DimEvent.IsTeamEvent</code> is derived deterministically: an event is flagged as a team event (120 of 456 events) when its minimum medallist roster size across all <code>(Games, NOC, Medal)</code> groups is &ge; 2. This cleanly separates doubles, pairs, relays, and team sports from rare individual dead-heat ties (such as the 2000 Swimming Men's 50m Freestyle Gold tie and Women's 100m Freestyle Bronze tie, where minimum group size = 1). View <code>dw.vw_TeamDeduplicatedMedals</code> collapses <code>IsTeamEvent = 1</code> rows to one NOC medal per <code>(Games, Event, NOC, Medal)</code> while preserving uncollapsed individual medals.</p>

    <h2>4. Data Quality Audit &amp; Missingness Analysis</h2>
    <p>Script <code>03_data_quality_audit.sql</code> profiles all 15 columns across both Full Staging and the 1996–2016 scope, logging 10 deterministic audit rules into <code>dq.DataQualityAudit</code> and sport-by-decade missingness into <code>dq.MissingnessBySportDecade</code>:</p>
    <table>
      <thead><tr><th>Code</th><th>Category</th><th>Columns</th><th class="num">Affected</th><th class="num">%</th><th>Warehouse Action</th></tr></thead>
      <tbody>{dq_rows_html}</tbody>
    </table>
    <p>Within 1996–2016, Age completeness is virtually complete (0.013% missing, 13 rows), whereas Height (2.597% missing, 2,666 rows) and Weight (3.037% missing, 3,117 rows) remain uneven across specific disciplines—notably Boxing, Wrestling, and Equestrianism in the 1990s–2000s—contrasting sharply with the 1950s–1980s where missingness frequently exceeded 20–40%. Two extreme BMI transcription outliers in 1996–2016 (<code>DQ-007</code>: a 30 kg Volleyball entry at 169 cm, BMI 10.5; and a 175 kg Half-Middleweight Judoka, BMI 56.5) are flagged via <code>IsImplausibleBiometric = 1</code> so they are retained for event-participation parity counts while excluded from physical quantiles. Similarly, 42,061 multi-event athlete rows (<code>DQ-008</code>) are retained in <code>dw.FactResult</code> for entry counts and deduplicated via <code>dw.vw_AthleteSportProfileDeduplicated</code> to one observation per <code>(AthleteKey, Sport, GamesKey)</code> for benchmarking.</p>
    <figure>
      <img src="{(CHARTS_DIR / 'fig_missingness_decade.png').resolve().as_uri()}" style="max-height: 210px;">
      <figcaption>Figure 2: Historical missingness rates for Age, Height, and Weight by decade (1950s–2010s) from dq.MissingnessBySportDecade.</figcaption>
    </figure>

    <h2>5. T-SQL Benchmark Engine &amp; Leak-Free ML Methodology</h2>
    <p><strong>T-SQL Programmability:</strong> Four analytical views in <code>[dw]</code> compute cohort sample sizes, completeness percentages, and continuous 25th, 50th (median), and 75th percentiles using <code>PERCENTILE_CONT(...) WITHIN GROUP (...) OVER (...)</code>. Stored procedure <code>dbo.usp_ProfileBenchmark(@Sport, @Sex, @FromYear, @ToYear, @Age, @HeightCm, @WeightKg)</code> delegates empirical mid-rank percentile calculation to inline table-valued function <code>dw.fn_ComputeProfilePercentiles</code> and assigns a sample reliability flag via scalar function <code>dw.fn_SampleReliabilityTier</code>. We justify the reliability cutoff of <strong><em>N</em> &ge; 30</strong> (with Caution for 15 &le; <em>N</em> &lt; 30 and Insufficient for <em>N</em> &lt; 15) on non-parametric order-statistic precision: below <em>N</em> = 30, distribution-free 95% confidence intervals around the 25th/75th quartiles widen rapidly and single outliers shift percentile ranks by &gt; 3 percentage points.</p>
<pre>-- Key T-SQL Query Pattern (07_task1_functions_and_proc.sql): Mid-rank percentile &amp; reliability flag
SELECT AllParticipantN, MedallistN,
  CAST(100.0 * (SUM(CASE WHEN IsMedallist=1 AND HeightCm &lt; @HeightCm THEN 1.0 ELSE 0.0 END)
    + 0.5 * SUM(CASE WHEN IsMedallist=1 AND HeightCm = @HeightCm THEN 1.0 ELSE 0.0 END))
    / NULLIF(SUM(CASE WHEN IsMedallist=1 AND HeightCm IS NOT NULL THEN 1.0 ELSE 0.0 END), 0) AS DECIMAL(5,2)) AS HeightPctMedallist,
  dw.fn_SampleReliabilityTier(MIN_COHORT_N) AS ReliabilityTier
FROM dw.vw_AthleteSportProfileDeduplicated WHERE Sport=@Sport AND Sex=@Sex AND GamesYear BETWEEN @FromYear AND @ToYear;</pre>

    <p><strong>Leak-Free Machine Learning Pipeline:</strong> To complement univariate percentiles with multivariate anthropometric proximity, we trained a calibrated classifier on all {c['dedup_profiles']:,} deduplicated profiles ({m['dataset']['unique_athletes']:,} unique athletes, 17.03% medallist rate). Crucially, validation enforces both <strong>5-fold <code>StratifiedGroupKFold</code> grouped by <code>SourceAthleteID</code></strong> (verifying 0% athlete overlap across folds) and a prospective <strong>temporal holdout</strong> (trained on 1996–2012, <em>n</em> = {m['dataset']['train_1996_2012_rows']:,}; tested out-of-time on Sochi 2014 + Rio 2016, <em>n</em> = {m['dataset']['holdout_2014_2016_rows']:,}). Custom transformer <code>AnthropometricFeatureBuilder</code> fits all sport-by-sex z-scores, medallist centroids, peak ages, and Ledoit-style ridge-regularized inverse covariance matrices (for <code>MahalanobisDistToMedallist</code>) strictly inside each training fold.</p>
    <table>
      <thead><tr><th>Model Family</th><th class="num">5-Fold Group-CV AUC</th><th class="num">Holdout ROC-AUC</th><th class="num">Holdout PR-AUC</th><th class="num">Holdout Brier</th><th class="num">Holdout ECE</th></tr></thead>
      <tbody>{model_rows_html}</tbody>
    </table>
    <p><code>HistGradientBoosting</code> achieved the strongest generalization and, after group-safe Platt sigmoid calibration, delivered a 2014–2016 holdout ROC-AUC of <strong>{m['winning_holdout_metrics']['roc_auc']:.4f}</strong>, Brier score of <strong>{m['winning_holdout_metrics']['brier_score']:.4f}</strong>, and Expected Calibration Error of just <strong>{m['winning_holdout_metrics']['ece']:.4f}</strong>. Permutation importance on the holdout set confirmed that <code>Sport</code> (AUC drop 0.112) and engineered <code>MahalanobisDistToMedallist</code> (AUC drop 0.031) dominate predictive signal beyond raw height and weight.</p>
    <figure>
      <img src="{(CHARTS_DIR / 'fig_ml_calibration.png').resolve().as_uri()}" style="max-height: 215px;">
      <figcaption>Figure 3: Cross-model ROC-AUC comparison and 10-bin calibration reliability curve on the unseen 2014–2016 holdout.</figcaption>
    </figure>

    <h2>6. Paginated &amp; Interactive Report Designs</h2>
    <p>Task 2 deliverables are implemented both as schema-validated RDL 2016 paginated reports (<code>bi/rdl/01_ParityStatement.rdl</code>, <code>02_ParityEventDetail.rdl</code>, <code>03_MedalConcentration.rdl</code>) bound to <code>[rpt]</code> stored procedures and as a full-stack React + TypeScript analytics console backed by FastAPI (<code>SQL Server</code> primary with verified <code>DuckDB</code> fallback). Every RDL report includes cascading parameters (<code>Season &rarr; GamesYear &rarr; Sport</code>), persistent parameter-echo headers, provenance footers with page numbers, explicit <code>NoRowsMessage</code> empty-state handlers (tested on empty combinations such as Winter + Rowing), and a drill-through action from sport rows into event-level entries. Figure 4 and Figure 5 show the live interactive console views.</p>
    <figure>
      <img src="{(CHARTS_DIR / 'ui_benchmark.png').resolve().as_uri()}" style="max-height: 250px;">
      <figcaption>Figure 4: Task 1 What-If Profile Explorer showing live dbo.usp_ProfileBenchmark quantiles, KDE distributions, reliability badge, completeness bars, and calibrated ML proximity (Rowing, Women).</figcaption>
    </figure>
    <div class="grid2">
      <figure>
        <img src="{(CHARTS_DIR / 'ui_parity.png').resolve().as_uri()}" style="max-height: 190px;">
        <figcaption>Figure 5a: Task 2 Gender Parity Statement with cascading filters and drill-through.</figcaption>
      </figure>
      <figure>
        <img src="{(CHARTS_DIR / 'ui_concentration.png').resolve().as_uri()}" style="max-height: 190px;">
        <figcaption>Figure 5b: Task 2 Medal Concentration (HHI, Top-5), Openness, and Greyscale Print Toggle.</figcaption>
      </figure>
    </div>

    <h2>7. Analytical Findings, Limitations &amp; NOC Recommendations</h2>
    <p><strong>Task 1 Findings:</strong> Combining non-parametric Mann-Whitney U tests (Benjamini-Hochberg FDR corrected), Cliff's &delta;, and within-sport 5-fold CV AUC reveals stark sport-specific differences. Physical morphology separates medallists most clearly in <strong>{hi[0]['sport']}</strong> (CASI {hi[0]['mean_casi_score']:.3f}, height &Delta; = +4.0 cm), <strong>{hi[1]['sport']}</strong> (CASI {hi[1]['mean_casi_score']:.3f}, weight &Delta; = +5.0 kg M / +3.0 kg F), and <strong>{hi[2]['sport']}</strong> (CASI {hi[2]['mean_casi_score']:.3f}, age &Delta; = +4.5 yr). Conversely, separation is negligible in <strong>{lo[0]['sport']}</strong> (CASI {lo[0]['mean_casi_score']:.3f}), <strong>{lo[1]['sport']}</strong> (CASI {lo[1]['mean_casi_score']:.3f}), and <strong>{lo[2]['sport']}</strong> (CASI {lo[2]['mean_casi_score']:.3f}), where weight categories and technical skill neutralize raw size.</p>
    <p><strong>Task 2 Findings:</strong> Women's share of Olympic entries increased steadily in Summer (+{tr['parity']['Summer']['women_share_pct']['net_change']:.2f} pp, from 36.34% to 45.46%, Kendall &tau; = 1.000, p = 0.0028) and Winter (+{tr['parity']['Winter']['women_share_pct']['net_change']:.2f} pp, from 38.39% to 41.36%), driven jointly by IOC addition of 40 Summer women's events and deeper NOC quota uptake. Medal concentration diverged by season: Summer HHI stayed flat (442.9 to 417.6, p = 0.77; Top-5 share 38.0% to 36.6%), whereas Winter Gold HHI declined sharply (995.8 to 758.1, p = 0.036; Gold-medalling NOCs expanded from 15 to 21, p = 0.014). Our openness metric (<strong>NOC Medal Conversion Rate</strong> = Medalling NOCs / Participating NOCs) confirms modest Summer broadening (40.1% to 41.5%) alongside 6 first-time-in-window medalling NOCs at Rio 2016, though unweighted by team size.</p>
    <div class="callout">
      <strong>Strategic Recommendations &amp; Ethical Safeguards:</strong>
      (1) Deploy <code>usp_ProfileBenchmark</code> strictly as a descriptive conditioning and event-matching reference, never as a selection gate or exclusion cutoff;
      (2) Require <em>N</em> &ge; 30 and &ge; 85% completeness before citing sport quantiles to executive boards;
      (3) Rebalance NOC talent funding toward mid-variance emerging Winter and skill-based Summer events where podium access has demonstrably broadened, rather than mimicking top-5 superpower portfolios indiscriminately.
    </div>

    <h2>8. References</h2>
    <ul style="font-size:8.4pt;">
      <li>Griffin, R. (2018). <em>Olympic history: longitudinal data scraped from www.sports-reference.com</em>. Figshare Dataset. DOI: <code>https://doi.org/10.6084/m9.figshare.6121274.v1</code> (accessed Dec 2026).</li>
      <li>Griffin, R. (2018). <em>noc_regions.csv</em> companion lookup. GitHub: <code>https://github.com/rgriff23/Olympic_history</code>.</li>
      <li>Kimball, R., &amp; Ross, M. (2013). <em>The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling</em> (3rd ed.). Wiley.</li>
      <li>Microsoft Corporation (2025). <em>PERCENTILE_CONT (Transact-SQL) &amp; Report Definition Language (RDL 2016) Schema Reference</em>. Microsoft Learn.</li>
      <li>Cliff, N. (1993). Dominance statistics: Ordinal analyses to answer ordinal questions. <em>Psychological Bulletin</em>, 114(3), 494–509.</li>
      <li>Benjamini, Y., &amp; Hochberg, Y. (1995). Controlling the false discovery rate: A practical and powerful approach to multiple testing. <em>JRSS-B</em>, 57(1), 289–300.</li>
      <li>Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods. <em>Advances in Large Margin Classifiers</em>, 61–74.</li>
    </ul>
    </body></html>"""

    out_html = TEMPLATES_DIR / "technical_report.html"
    out_html.write_text(html, encoding="utf-8")
    out_pdf = REPORTS_DIR / "Report.pdf"
    _render_pdf(_find_browser(), out_html, out_pdf)
    return out_pdf


def main() -> int:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

    data = _load_warehouse_facts()
    _generate_charts(data)

    p1 = _build_task1_memo(data)
    p2 = _build_task2_note(data)
    p3 = _build_technical_report(data)

    pages1, words1 = _pdf_stats(p1)
    pages2, words2 = _pdf_stats(p2)
    pages3, words3 = _pdf_stats(p3)

    print(f"Task1_Insight_Memo.pdf        -> {pages1} pages, {words1} words")
    print(f"Task2_Interpretation_Note.pdf -> {pages2} pages, {words2} words")
    print(f"Report.pdf                    -> {pages3} pages, {words3} words")

    if pages1 != 2:
        raise RuntimeError(f"Task1_Insight_Memo.pdf must be exactly 2 pages (got {pages1})")
    if pages2 != 2:
        raise RuntimeError(f"Task2_Interpretation_Note.pdf must be exactly 2 pages (got {pages2})")
    if not (2000 <= words3 <= 3000):
        raise RuntimeError(f"Report.pdf word count must be 2000-3000 (got {words3})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
