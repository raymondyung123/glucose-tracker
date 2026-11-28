# glucose-tracker

Simply daily glucose tracker with +-0.8 tolerance analysis.

A small script that turns a daily glucose log into a weekly PDF report
with raw data, analysis, and a plot.

## How Muse collects the data

The script above only processes the log. The data collection and
reminders run in Muse (the chat assistant), not in this repo:

- **Send readings in chat.** Fasting in the morning as `F:x.x` (a bare
  number works too), and 2 hours after lunch as
  `2hr:x.x, food:y, drink:z`.
- **Muse reminds you.** 8:00am for the fasting reading, an 8:10am nudge
  if it isn't logged yet, and 2:00pm for the 2-hour reading.
- **Lunch late?** Send `LATE: N` in advance (N = minutes). That day the
  2:00pm reminder shifts to 2:00pm + N; the next day it is back at
  2:00pm.
- **Weekly report.** Every Sunday at 5:00pm Muse runs this script and
  delivers the PDF in chat, with the raw data, analysis, and plot.

Your readings log stays private — it is never committed to this repo
(see `.gitignore`).

## Log format

Keep a file named `glucose-log.csv` next to the script, with this header:

```
date,time_pt,reading_type,mmol_L,mg_dL,food_code,drink_code,notes
```

Two readings a day:

- **Fasting** — first thing in the morning.
- **2hr** — 2 hours after food/drink, sent as `2hr:x.x, food:y, drink:z`.

Food codes: `1` = meat over rice, `2` = meat over noodle, `3` = burger.
Drink codes: `W` = water, `S` = soda.

See `glucose-log.sample.csv` for an example. Copy it to
`glucose-log.csv` and replace the rows with your own readings. Your log
file is private — it is in `.gitignore`, never commit it.

## Run it

```bash
pip install reportlab matplotlib
python generate_weekly_report.py
```

It reads `glucose-log.csv`, writes `weekly-report-YYYY-MM-DD.pdf` and
`weekly-plot.png` in the same folder. Run it weekly (for example every
Sunday) or whenever you want a fresh report.

The report shows the 7-day average and 10-day running average (mmol/L
and mg/dL), the estimated A1C from those averages, separate fasting and
2-hour averages and the gap between them, and a plot with the 10-day
running average and running A1C overlaid.

## Optional: lab A1C comparison

At the top of `generate_weekly_report.py`, set your own lab A1C if you
want the report to compare its estimate against it:

```python
LAB_A1C = 6.0
LAB_A1C_DATE = "Jan 2026"
```

Leave it as `None` to skip the comparison.

## Notes

- Estimated A1C is an estimate from average glucose, not a lab A1C.
  A1C reflects 2–3 months; a 7-day mean is only a rough guide.
- Fasting and 2-hour readings measure different things: fasting
  reflects overnight and basal control, 2-hour reflects how the meal
  was handled. Compare them separately, not pooled.
- Each reading carries about a ±0.8 mmol/L device tolerance, so
  differences smaller than that are within measurement error.
- This report is not a diagnosis or a substitute for medical advice.
  If you have symptoms of very low or very high blood sugar, seek care
  immediately.

## Contributing

Contributions are welcome. Fork the repo, make your change, and open a
pull request — bug fixes, new report features, and better plots are all
fair game. Every pull request is reviewed before it is merged.

Licensed under the MIT License — see LICENSE.
