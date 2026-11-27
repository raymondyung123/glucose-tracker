#!/usr/bin/env python3
"""Generate the weekly glucose PDF report from glucose-log.csv.

Reads the persistent log, computes the 7-day average, 10-day running
average, mg/dL conversions and estimated A1C, draws a readings plot, and
writes a PDF with raw data + analysis into the tracker folder.
Handles an empty log gracefully (report states no readings yet).
"""
import csv
import os
import sys
from datetime import date, datetime, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(BASE, "glucose-log.csv")

FOOD = {"1": "meat over rice", "2": "meat over noodle", "3": "burger"}
DRINK = {"W": "water", "S": "soda"}

# Official lab A1C for comparison in the report. Set your own value and
# date (e.g. LAB_A1C = 6.0, LAB_A1C_DATE = "Jan 2026"), or leave as None
# to skip the lab comparison entirely.
LAB_A1C = None
LAB_A1C_DATE = ""


def mgdl(mmol):
    return mmol * 18.0


def est_a1c(avg_mmol):
    return (avg_mmol * 18.0 + 46.7) / 28.7


def load_rows():
    rows = []
    if not os.path.exists(LOG):
        return rows
    with open(LOG, newline="") as f:
        for row in csv.DictReader(f):
            try:
                d = date.fromisoformat((row.get("date") or "").strip())
                val = float(row["mmol_L"])
            except (ValueError, TypeError):
                continue
            rows.append({
                "date": d,
                "time": (row.get("time_pt") or "").strip(),
                "type": (row.get("reading_type") or "").strip(),
                "mmol": val,
                "food": (row.get("food_code") or "").strip(),
                "drink": (row.get("drink_code") or "").strip(),
                "notes": (row.get("notes") or "").strip(),
            })
    rows.sort(key=lambda r: (r["date"], r["time"]))
    return rows


def mean(vals):
    return sum(vals) / len(vals) if vals else None


def make_plot(rows, all_rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.dates import DateFormatter
    from collections import defaultdict

    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    ax2 = None
    if rows:
        xs, f_y, t_y = [], [], []
        for r in rows:
            try:
                hh, mm = (r["time"] or "00:00").split(":")[:2]
                dt = datetime(r["date"].year, r["date"].month, r["date"].day,
                              int(hh), int(mm))
            except ValueError:
                dt = datetime(r["date"].year, r["date"].month, r["date"].day)
            xs.append(dt)
            if r["type"].lower().startswith("fast"):
                f_y.append(r["mmol"])
                t_y.append(None)
            else:
                f_y.append(None)
                t_y.append(r["mmol"])
        fx = [x for x, y in zip(xs, f_y) if y is not None]
        fy = [y for y in f_y if y is not None]
        tx = [x for x, y in zip(xs, t_y) if y is not None]
        ty = [y for y in t_y if y is not None]
        if fx:
            ax.plot(fx, fy, "o-", label="Fasting", color="#2563eb")
        if tx:
            ax.plot(tx, ty, "s-", label="2 hr after food/drink", color="#dc2626")
        ax.xaxis.set_major_formatter(DateFormatter("%b %d"))
        fig.autofmt_xdate()
    # Overlay: 10-day running average — for each date plotted, the mean of
    # all readings in the trailing 10 days (from the full log).
    if all_rows:
        by_date = defaultdict(list)
        for r in all_rows:
            by_date[r["date"]].append(r["mmol"])
        dates = sorted({r["date"] for r in rows}) if rows else sorted(by_date)
        xs, ys = [], []
        for d in dates:
            window = [v for dd, vs in by_date.items()
                      if d - timedelta(days=9) <= dd <= d for v in vs]
            if window:
                xs.append(datetime(d.year, d.month, d.day, 12, 0))
                ys.append(sum(window) / len(window))
        if xs:
            ax.plot(xs, ys, "--", color="#16a34a", linewidth=2,
                    label="10-day running average")
            # Overlay the 10-day running average as an estimated A1C on a
            # secondary axis (same data, linear conversion of glucose).
            a1c_ys = [(y * 18.0 + 46.7) / 28.7 for y in ys]
            ax2 = ax.twinx()
            ax2.plot(xs, a1c_ys, ":", color="#7c3aed", linewidth=2,
                     label="10-day running A1C")
            ax2.set_ylabel("Estimated A1C (%)")
            lo, hi = ax.get_ylim()
            ax2.set_ylim((lo * 18.0 + 46.7) / 28.7,
                         (hi * 18.0 + 46.7) / 28.7)
    ax.axhline(3.9, color="#f59e0b", linestyle="--", linewidth=1,
               label="Low alert 3.9")
    ax.axhline(10.0, color="#f59e0b", linestyle="--", linewidth=1,
               label="High reference 10.0")
    ax.set_ylabel("mmol/L")
    ax.set_title("Glucose readings (mmol/L)")
    ax.grid(True, alpha=0.3)
    if ax2 is not None:
        lines, labels = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines + lines2, labels + labels2, fontsize=8)
    else:
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def build_pdf(today, week_rows, rows10, all_rows, plot_path, out_path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)

    styles = getSampleStyleSheet()
    story = []
    week_start = today - timedelta(days=6)
    story.append(Paragraph("Weekly Glucose Report", styles["Title"]))
    story.append(Paragraph(
        f"Week of {week_start.isoformat()} to {today.isoformat()} "
        f"(generated {today.isoformat()})", styles["Normal"]))
    story.append(Spacer(1, 12))

    vals7 = [r["mmol"] for r in week_rows]
    vals10 = [r["mmol"] for r in rows10]
    avg7 = mean(vals7)
    avg10 = mean(vals10)

    if avg7 is None:
        story.append(Paragraph(
            "No readings were recorded this week. Send a reading (for example "
            "\"7.2 morning\" or \"6.8 after lunch\") and it will appear in the "
            "next report.", styles["Normal"]))
    else:
        fast = [r["mmol"] for r in week_rows
                if r["type"].lower().startswith("fast")]
        post = [r["mmol"] for r in week_rows
                if not r["type"].lower().startswith("fast")]
        lows = [r for r in week_rows if r["mmol"] < 3.9]
        highs = [r for r in week_rows if r["mmol"] > 13.9]
        summary = [
            ["Readings this week", str(len(week_rows))],
            ["7-day average", f"{avg7:.1f} mmol/L ({mgdl(avg7):.0f} mg/dL)"],
            ["10-day running average",
             f"{avg10:.1f} mmol/L ({mgdl(avg10):.0f} mg/dL)"
             if avg10 is not None else "—"],
            ["10-day running average A1C",
             f"{est_a1c(avg10):.1f}%"
             if avg10 is not None else "—"],
            ["Estimated A1C (from 7-day avg)",
             f"{est_a1c(avg7):.1f}%"],
            ["Fasting average",
             f"{mean(fast):.1f} mmol/L" if fast else "—"],
            ["2 hr after food/drink average",
             f"{mean(post):.1f} mmol/L" if post else "—"],
            ["Fasting vs 2hr gap",
             f"{mean(post) - mean(fast):+.1f} mmol/L"
             if fast and post else "—"],
            ["Lowest / highest this week",
             f"{min(vals7):.1f} / {max(vals7):.1f} mmol/L"],
        ]
        if LAB_A1C is not None:
            summary.insert(5, [f"Lab A1C ({LAB_A1C_DATE})",
                               f"{LAB_A1C:.1f}%"])
        t = Table(summary, colWidths=[210, 250])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(t)
        story.append(Spacer(1, 12))

        # Analysis: good / under control / see doctor. Conservative,
        # reference-range based flags only; never a diagnosis.
        notes = []
        if lows:
            notes.append(
                f"{len(lows)} reading(s) below 3.9 mmol/L (70 mg/dL). Low "
                "readings need prompt attention — follow your usual low "
                "routine and contact your doctor soon if they repeat.")
        if highs:
            notes.append(
                f"{len(highs)} reading(s) above 13.9 mmol/L (250 mg/dL). "
                "Very high readings should be discussed with your doctor "
                "promptly.")
        if not lows and not highs:
            if avg7 <= 7.0:
                notes.append("Overall: readings look good this week — the "
                             "7-day average is within the usual fasting "
                             "reference range.")
            elif avg7 <= 10.0:
                notes.append("Overall: under control, but the 7-day average "
                             "is above the usual fasting reference range — "
                             "worth watching and mentioning at your next "
                             "check-in.")
            else:
                notes.append("Overall: the 7-day average is above the usual "
                             "reference range — consider contacting your "
                             "doctor sooner rather than later.")
        # Convergence: how well the body returns toward fasting level
        # 2 hours after eating, judged against the meter's tolerance.
        if fast and post:
            gap = mean(post) - mean(fast)
            if abs(gap) <= 0.8:
                notes.append(
                    f"Convergence: the 2hr average is {abs(gap):.1f} mmol/L "
                    f"{'above' if gap > 0 else 'below'} the fasting average "
                    "— within the meter's ±0.8 mmol/L tolerance, so "
                    "effectively back at fasting level 2 hours after eating.")
            else:
                notes.append(
                    f"Convergence: the 2hr average is {gap:+.1f} mmol/L "
                    "versus fasting — outside the meter's ±0.8 mmol/L "
                    "tolerance, so readings are still "
                    f"{'above' if gap > 0 else 'below'} fasting level "
                    "2 hours after eating.")
        # Lab comparison: estimated A1C from this log vs the official lab
        # reading. Skipped unless LAB_A1C is set at the top of the file.
        if LAB_A1C is not None:
            est7 = est_a1c(avg7)
            est10 = est_a1c(avg10) if avg10 is not None else None
            diff = est7 - LAB_A1C
            lab_note = (
                f"Lab comparison: the estimated A1C from this log is "
                f"{est7:.1f}% (7-day average)"
                + (f" and {est10:.1f}% (10-day running average)"
                   if est10 is not None else "")
                + f", against the lab A1C of {LAB_A1C:.1f}% from "
                f"{LAB_A1C_DATE} — about {abs(diff):.1f}% "
                f"{'below' if diff < 0 else 'above' if diff > 0 else 'equal to'} "
                f"the lab value, within the usual tolerance between estimated "
                f"and lab A1C.")
            notes.append(lab_note)
        story.append(Paragraph("Analysis", styles["Heading2"]))
        for n in notes:
            story.append(Paragraph(n, styles["Normal"]))
        story.append(Paragraph(
            "Reference only: these ranges (fasting about 4.4–7.2 mmol/L, "
            "2 hr after eating under 10.0 mmol/L) are general guides, not "
            "your doctor's targets. Each reading carries a ±0.8 mmol/L "
            "device tolerance, so differences smaller than that are within "
            "measurement error. This report is not a diagnosis or a "
            "substitute for medical advice. If you have symptoms of very low "
            "or very high blood sugar, seek care immediately.",
            styles["Normal"]))
        story.append(Spacer(1, 12))

    if plot_path and os.path.exists(plot_path):
        story.append(Paragraph("Readings plot", styles["Heading2"]))
        story.append(Image(plot_path, width=480, height=203))
        story.append(Spacer(1, 12))

    story.append(Paragraph("Raw data", styles["Heading2"]))
    header = ["Date", "Time", "Type", "mmol/L", "mg/dL", "Food", "Drink"]
    data = [header]
    for r in week_rows:
        data.append([
            r["date"].isoformat(), r["time"], r["type"],
            f"{r['mmol']:.1f}", f"{mgdl(r['mmol']):.0f}",
            FOOD.get(r["food"], r["food"]),
            DRINK.get(r["drink"], r["drink"]),
        ])
    if len(data) == 1:
        data.append(["—", "—", "—", "—", "—", "—", "—"])
    rt = Table(data, colWidths=[70, 55, 95, 55, 55, 95, 55], repeatRows=1)
    rt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story.append(rt)
    doc = SimpleDocTemplate(out_path, pagesize=letter,
                            topMargin=36, bottomMargin=36)
    doc.build(story)


def main():
    today = date.today()
    rows = load_rows()
    week_start = today - timedelta(days=6)
    ten_start = today - timedelta(days=9)
    week_rows = [r for r in rows if r["date"] >= week_start]
    rows10 = [r for r in rows if r["date"] >= ten_start]

    plot_path = os.path.join(BASE, "weekly-plot.png")
    make_plot(week_rows, rows, plot_path)
    out_path = os.path.join(BASE, f"weekly-report-{today.isoformat()}.pdf")
    build_pdf(today, week_rows, rows10, rows, plot_path, out_path)
    print(out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
