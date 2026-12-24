# AI Data Analyst Platform

**Developed by Abdalmahmoud Adil Alnoor Suliman**, Data Analyst in Riyadh, Saudi Arabia.
Portfolio: https://abdalmahmoud-adil.pages.dev · GitHub: https://github.com/abdalmahmoud-adil-alnoor

منصة تحليل بيانات متكاملة من تطوير **عبدالمحمود عادل النور سليمان**. ارفع ملف CSV أو Excel واحصل فوراً على رسوم وملاحظات وتقرير بالعربي أو الإنجليزي.

![Dashboard preview](dashboard-preview.png)

*Preview generated from the clearly labelled synthetic sample in `data/`. It is not real sales data.*

## What it does

Upload a CSV or Excel file in the browser, or use the command line, and get:

- Instant profiling: rows, columns, types, missing values, unique values, mean, median, quartiles, skew and outliers per column
- A transparent data quality score out of 100 with every deduction explained in English and Arabic
- Bilingual rule based insights: strongest correlation, dominant categories, missing value hotspots, skew warnings and period change
- Four charts drawn in the browser with canvas, no external libraries: distribution, top categories, monthly trend and the strongest relationship scatter
- Ask your data in English or Arabic, for example `total revenue_sar by city` or `متوسط revenue_sar`
- Downloadable HTML, Markdown and JSON reports, each credited to the developer
- Full Arabic interface with right to left layout, one click toggle

## Honest scope

The assistant is a transparent rule based engine written by Abdalmahmoud Adil Alnoor Suliman. It does not call an external LLM, it does not store uploaded files, and every number in every insight and report is computed from the uploaded file itself. The bundled sample is seeded synthetic data and is labelled as such everywhere it appears.

## Architecture

This is a data product and a software engineering project at the same time:

```
ai-data-analyst-platform/
  app.py                  CLI entry point: serve, analyze, demo
  src/
    analyzer.py           profiling, quality score, insights, charts, Q and A
    server.py             standard library HTTP server and JSON API
    report.py             bilingual HTML and Markdown reports
    sample_data.py        seeded synthetic sample generator
  web/
    index.html            bilingual single page app shell
    app.js                upload, rendering, canvas charts, language toggle
    style.css             responsive styling with RTL support
  tests/test_platform.py  28 unit and API tests
  data/                   labelled synthetic sample CSV
  assets/                 result images from the synthetic sample
```

Design choices: no web framework, so the whole platform runs anywhere Python runs. The API accepts base64 JSON uploads with a size guard, returns JSON safe results, and the frontend has zero external requests so it works offline and can be hosted free as static files plus this small server, or adapted to any cloud.

## Run it

```bash
pip install -r requirements.txt
python3 app.py serve --port 8000
# open http://127.0.0.1:8000
```

Command line analysis without the browser:

```bash
python3 app.py demo
python3 app.py demo --lang ar
python3 app.py analyze data/sample_sales_synthetic.csv
```

## API

| Endpoint | Method | Body |
|---|---|---|
| `/api/health` | GET | returns status and developer credit |
| `/api/sample` | GET | analysis of the synthetic sample |
| `/api/analyze` | POST | `{"filename": "x.csv", "content_base64": "..."}` |
| `/api/ask` | POST | analyze body plus `{"question": "total revenue_sar by city"}` |
| `/api/report` | POST | analyze body plus `{"lang": "ar", "format": "html"}` |

## Sample results (synthetic data)

From the 1,500 row synthetic sample, seed 42:

- Data quality score 96.7/100, missing cells 0.19%, no duplicate rows
- Strongest relationship: unit price and revenue, r = 0.7949
- Online channel share 45.47% of orders
- Total revenue by city answer: Riyadh 413,210 SAR at the top
- Mean revenue per order 1,425.57 SAR

## Tests

```bash
python3 -m unittest discover -s tests -v
```

28 tests pass, covering CSV and Excel loading, Arabic columns, profiling, quality scoring, bilingual insights, question answering in both languages, report generation and the live HTTP API.

## Skills demonstrated

Python software engineering, REST API design, pandas data analysis, data quality engineering, statistics, bilingual product design with RTL, frontend JavaScript with canvas visualisation, automated testing, and honest data storytelling.

## Licence

MIT. Developed by Abdalmahmoud Adil Alnoor Suliman.
