"""Standalone bilingual HTML and Markdown report generation."""
from __future__ import annotations

import html


def markdown_report(result: dict, lang: str = "en") -> str:
    ar = lang == "ar"
    lines = []
    lines.append(f"# {'تقرير تحليل البيانات' if ar else 'Data Analysis Report'}: {result['filename']}")
    lines.append("")
    lines.append(f"- {'الصفوف' if ar else 'Rows'}: {result['rows']:,}")
    lines.append(f"- {'الأعمدة' if ar else 'Columns'}: {result['columns']}")
    lines.append(f"- {'درجة جودة البيانات' if ar else 'Data quality score'}: {result['quality']['score']}/100")
    lines.append("")
    lines.append(f"## {'أهم الملاحظات' if ar else 'Key insights'}")
    for ins in result["insights"]:
        lines.append(f"- {ins['ar' if ar else 'en']}")
    lines.append("")
    lines.append(f"## {'ملف الأعمدة' if ar else 'Column profiles'}")
    lines.append(f"| {'العمود' if ar else 'Column'} | {'النوع' if ar else 'Type'} | {'الناقص %' if ar else 'Missing %'} | {'الفريد' if ar else 'Unique'} |")
    lines.append("|---|---|---|---|")
    for p in result["profiles"]:
        lines.append(f"| {p['name']} | {p['type']} | {p['missing_pct']} | {p['unique']} |")
    if result["correlations"]:
        lines.append("")
        lines.append(f"## {'أقوى العلاقات' if ar else 'Top correlations'}")
        for c in result["correlations"][:5]:
            lines.append(f"- {c['a']} / {c['b']}: r = {c['r']}")
    lines.append("")
    lines.append("> Developed by Abdalmahmoud Adil Alnoor Suliman, Data Analyst in Riyadh. "
                 "AI Data Analyst Platform, rule based analysis, every number computed from the uploaded file.")
    return "\n".join(lines)


def html_report(result: dict, lang: str = "en") -> str:
    ar = lang == "ar"
    direction = "rtl" if ar else "ltr"
    title = "تقرير تحليل البيانات" if ar else "Data Analysis Report"
    insights = "".join(f"<li>{html.escape(i['ar' if ar else 'en'])}</li>" for i in result["insights"])
    rows = "".join(
        f"<tr><td>{html.escape(p['name'])}</td><td>{p['type']}</td>"
        f"<td>{p['missing_pct']}%</td><td>{p['unique']}</td>"
        f"<td>{p.get('mean', '')}</td><td>{p.get('median', '')}</td></tr>"
        for p in result["profiles"])
    corr = "".join(f"<li>{html.escape(c['a'])} / {html.escape(c['b'])}: r = {c['r']}</li>"
                   for c in result["correlations"][:5])
    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{direction}"><head><meta charset="utf-8">
<title>{title}: {html.escape(result['filename'])}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:900px;margin:40px auto;padding:0 20px;color:#14202b}}
h1{{color:#0b6e6e}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #d7e0e6;padding:8px;text-align:start}}
.kpi{{display:flex;gap:16px;flex-wrap:wrap}}.card{{background:#eef6f6;border-radius:12px;padding:16px 22px}}
.card b{{font-size:28px;display:block}}</style></head><body>
<h1>{title}</h1><p>{html.escape(result['filename'])}</p>
<div class="kpi">
<div class="card"><b>{result['rows']:,}</b>{'صف' if ar else 'Rows'}</div>
<div class="card"><b>{result['columns']}</b>{'عمود' if ar else 'Columns'}</div>
<div class="card"><b>{result['quality']['score']}/100</b>{'جودة البيانات' if ar else 'Data quality'}</div>
</div>
<h2>{'أهم الملاحظات' if ar else 'Key insights'}</h2><ul>{insights}</ul>
<h2>{'ملف الأعمدة' if ar else 'Column profiles'}</h2>
<table><tr><th>{'العمود' if ar else 'Column'}</th><th>{'النوع' if ar else 'Type'}</th>
<th>{'الناقص' if ar else 'Missing'}</th><th>{'الفريد' if ar else 'Unique'}</th>
<th>{'المتوسط' if ar else 'Mean'}</th><th>{'الوسيط' if ar else 'Median'}</th></tr>{rows}</table>
<h2>{'أقوى العلاقات' if ar else 'Top correlations'}</h2><ul>{corr}</ul>
<p><small>Developed by Abdalmahmoud Adil Alnoor Suliman, Data Analyst in Riyadh. AI Data Analyst Platform, rule based analysis computed from the uploaded file.</small></p>
</body></html>"""
