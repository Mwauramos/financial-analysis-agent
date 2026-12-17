"""Portable charts, workbook, and PDF export for deterministic analysis outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


CHART_METRICS = {
    "revenue": ("Revenue", 1_000_000_000, "USD billions"),
    "net_profit_margin": ("Net profit margin", 100, "Percent"),
    "liabilities_to_assets": ("Liabilities to assets", 100, "Percent"),
    "operating_cash_flow": ("Operating cash flow", 1_000_000_000, "USD billions"),
}


def write_charts(rows: list[dict[str, Any]], output_dir: Path) -> list[Path]:
    """Create issuer-year line charts with the differing fiscal calendars disclosed."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for metric, (title, divisor, unit) in CHART_METRICS.items():
        fig, ax = plt.subplots(figsize=(10, 5.5), constrained_layout=True)
        plotted = False
        tickers = sorted({str(row.get("ticker") or row.get("cik") or "Company") for row in rows})
        for ticker in tickers:
            history = sorted(
                (row for row in rows if str(row.get("ticker") or row.get("cik") or "Company") == ticker
                 and isinstance(row.get(metric), (int, float))),
                key=lambda row: str(row.get("period_end") or ""),
            )
            if not history:
                continue
            years = [int(row["fiscal_year"]) for row in history]
            values = [float(row[metric]) / divisor for row in history]
            ax.plot(years, values, marker="o", linewidth=1.8, markersize=4, label=ticker)
            plotted = True
        ax.set_title(title)
        ax.set_xlabel("Issuer fiscal year (company year ends differ)")
        ax.set_ylabel(unit)
        ax.grid(True, alpha=0.25)
        if plotted:
            ax.legend(ncol=min(3, max(1, len(tickers))), fontsize=8, frameon=False)
        else:
            ax.text(0.5, 0.5, "No values available", ha="center", va="center", transform=ax.transAxes)
        ax.spines[["top", "right"]].set_visible(False)
        path = output_dir / f"{metric}_trend.png"
        fig.savefig(path, dpi=160)
        plt.close(fig)
        paths.append(path)
    return paths


def write_excel(rows: list[dict[str, Any]], output_path: Path) -> None:
    """Export an auditable workbook with latest metrics, full history, and sources."""
    from .comparison import build_comparison_summary

    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    overview = workbook.active
    overview.title = "Latest metrics"
    summary = build_comparison_summary(rows)
    metric_names = list(summary["metric_units"])
    overview_headers = ["Company", "Ticker", "CIK", "Fiscal year", "Period end", "Form", "Filing", *metric_names]
    overview.append(overview_headers)
    for company in summary["companies"]:
        period = company["latest_period"]
        overview.append([
            company["company"], company["ticker"], company["cik"], period["fiscal_year"],
            period["period_end"], period["form"], period["filing_url"],
            *[company["latest_metrics"].get(name) for name in metric_names],
        ])
        filing_cell = overview.cell(overview.max_row, 7)
        if filing_cell.value:
            filing_cell.hyperlink = filing_cell.value
            filing_cell.style = "Hyperlink"

    history_sheet = workbook.create_sheet("Company-year history")
    fields = [key for key in rows[0] if key not in ("fact_sources", "warnings", "validation_findings")] if rows else ["ticker", "company", "cik", "fiscal_year", "period_end"]
    history_sheet.append(fields)
    for row in rows:
        history_sheet.append([
            json.dumps(row.get(field), sort_keys=True) if isinstance(row.get(field), (dict, list)) else row.get(field)
            for field in fields
        ])

    source_sheet = workbook.create_sheet("Sources and checks")
    source_sheet.append(["Ticker", "Company", "Fiscal year", "Period end", "Filing URL", "Fact sources", "Warnings", "Validation findings"])
    for row in rows:
        source_sheet.append([
            row.get("ticker"), row.get("company"), row.get("fiscal_year"), row.get("period_end"),
            row.get("filing_url"), json.dumps(row.get("fact_sources") or {}, sort_keys=True),
            " | ".join(row.get("warnings") or []), json.dumps(row.get("validation_findings") or [], sort_keys=True),
        ])
        cell = source_sheet.cell(source_sheet.max_row, 5)
        if cell.value:
            cell.hyperlink = cell.value
            cell.style = "Hyperlink"

    units_sheet = workbook.create_sheet("Metric units")
    units_sheet.append(["Metric", "Unit and interpretation"])
    for metric, unit in summary["metric_units"].items():
        units_sheet.append([metric, unit])

    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="17365D")
        for column in sheet.columns:
            width = min(42, max(12, max((len(str(cell.value or "")) for cell in list(column)[:50]), default=10) + 2))
            sheet.column_dimensions[column[0].column_letter].width = width
    workbook.save(output_path)


def write_pdf(rows: list[dict[str, Any]], output_path: Path, chart_paths: list[Path]) -> None:
    """Create a landscape PDF summary followed by generated trend charts."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story: list[Any] = [
        Paragraph("Public-company annual financial comparison", styles["Title"]),
        Paragraph("SEC 10-K values; fiscal years follow each issuer's own year-end. This is descriptive and not investment advice.", styles["BodyText"]),
        Spacer(1, 0.18 * inch),
    ]
    headers = ["Company", "FY", "Period end", "Revenue (USD B)", "Net income (USD B)", "Net margin", "Liabilities / assets", "OCF (USD B)", "10-K source"]
    data = [headers]
    for row in rows:
        def money(metric: str) -> str:
            value = row.get(metric)
            return "—" if value is None else f"{value / 1_000_000_000:,.2f}"
        def percent(metric: str) -> str:
            value = row.get(metric)
            return "—" if value is None else f"{value:.1%}"
        data.append([
            str(row.get("ticker") or row.get("company")), str(row.get("fiscal_year") or ""),
            str(row.get("period_end") or ""), money("revenue"), money("net_income"),
            percent("net_profit_margin"), percent("liabilities_to_assets"), money("operating_cash_flow"),
            "SEC filing",
        ])
    table = Table(data, repeatRows=1, colWidths=[1.0*inch, .45*inch, .8*inch, .9*inch, .95*inch, .8*inch, 1.0*inch, .9*inch, .8*inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#C9D2DC")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F8")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(table)
    for index, row in enumerate(rows, start=1):
        url = str(row.get("filing_url") or "")
        if url:
            story.append(Paragraph(f'<link href="{url}" color="#1769AA">{row.get("ticker") or row.get("company")} FY{row.get("fiscal_year")} SEC filing</link>', styles["BodyText"]))
    for chart in chart_paths:
        story.extend([PageBreak(), Paragraph(chart.stem.replace("_", " ").title(), styles["Heading1"]), Image(str(chart), width=9.3*inch, height=5.1*inch)])
    SimpleDocTemplate(str(output_path), pagesize=landscape(letter), rightMargin=.45*inch, leftMargin=.45*inch, topMargin=.5*inch, bottomMargin=.5*inch).build(story)
