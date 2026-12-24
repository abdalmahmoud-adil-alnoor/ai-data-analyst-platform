"""Core analysis engine for the AI Data Analyst Platform.

Honest scope note: the "assistant" here is a transparent rule based engine.
It profiles data, computes statistics, finds patterns and phrases them as
insights in English and Arabic. It does not call any external LLM and it
never invents numbers: every insight is derived from the uploaded data.
"""
from __future__ import annotations

import io
import math
import re
from typing import Any

import numpy as np
import pandas as pd

MAX_ROWS = 200_000
MAX_COLS = 200


def _clean(value: Any) -> Any:
    """Make a value JSON safe."""
    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        v = float(value)
        return None if (math.isnan(v) or math.isinf(v)) else round(v, 6)
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return str(value)


def load_table(filename: str, raw: bytes) -> pd.DataFrame:
    """Load CSV or Excel bytes into a DataFrame with safety limits."""
    name = filename.lower()
    if name.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(raw), engine="openpyxl")
    elif name.endswith((".csv", ".tsv", ".txt")):
        sep = "\t" if name.endswith(".tsv") else None
        text = None
        for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValueError("Could not decode the file text")
        df = pd.read_csv(io.StringIO(text), sep=sep, engine="python")
    else:
        raise ValueError("Unsupported file type. Upload a CSV or Excel file.")
    if df.shape[1] == 0:
        raise ValueError("The file has no columns")
    if len(df) > MAX_ROWS:
        df = df.head(MAX_ROWS)
    if df.shape[1] > MAX_COLS:
        df = df.iloc[:, :MAX_COLS]
    df.columns = [str(c).strip() or f"column_{i+1}" for i, c in enumerate(df.columns)]
    return df


def _is_datetime(series: pd.Series) -> pd.Series | None:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    if series.dtype == object:
        sample = series.dropna().astype(str).head(50)
        if len(sample) and sample.str.match(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}").mean() > 0.8:
            parsed = pd.to_datetime(series, errors="coerce")
            if parsed.notna().mean() > 0.8:
                return parsed
    return None


def column_profile(df: pd.DataFrame) -> list[dict]:
    profiles = []
    for col in df.columns:
        s = df[col]
        missing = int(s.isna().sum())
        entry: dict[str, Any] = {
            "name": col,
            "missing": missing,
            "missing_pct": round(100 * missing / len(df), 2) if len(df) else 0.0,
            "unique": int(s.nunique(dropna=True)),
        }
        dt = _is_datetime(s)
        numeric = pd.to_numeric(s, errors="coerce") if dt is None else None
        if dt is not None:
            entry["type"] = "datetime"
            entry["min"] = _clean(dt.min())
            entry["max"] = _clean(dt.max())
        elif numeric is not None and numeric.notna().mean() > 0.9 and s.dtype != object or (
            pd.api.types.is_numeric_dtype(s)
        ):
            vals = numeric.dropna()
            entry["type"] = "numeric"
            if len(vals):
                q1, q3 = vals.quantile(0.25), vals.quantile(0.75)
                iqr = q3 - q1
                outliers = int(((vals < q1 - 1.5 * iqr) | (vals > q3 + 1.5 * iqr)).sum())
                entry.update(
                    mean=_clean(vals.mean()), median=_clean(vals.median()),
                    std=_clean(vals.std()), min=_clean(vals.min()), max=_clean(vals.max()),
                    q1=_clean(q1), q3=_clean(q3), sum=_clean(vals.sum()),
                    skew=_clean(vals.skew()), outliers=outliers,
                )
        else:
            entry["type"] = "categorical"
            top = s.dropna().astype(str).value_counts().head(8)
            entry["top_values"] = [
                {"value": k, "count": int(v),
                 "pct": round(100 * v / max(len(s.dropna()), 1), 2)}
                for k, v in top.items()
            ]
        profiles.append(entry)
    return profiles


def correlations(df: pd.DataFrame, profiles: list[dict]) -> list[dict]:
    numeric_cols = [p["name"] for p in profiles if p["type"] == "numeric"]
    pairs = []
    if len(numeric_cols) >= 2:
        corr = df[numeric_cols].apply(pd.to_numeric, errors="coerce").corr()
        for i, a in enumerate(numeric_cols):
            for b in numeric_cols[i + 1:]:
                r = corr.loc[a, b]
                if pd.notna(r):
                    pairs.append({"a": a, "b": b, "r": round(float(r), 4)})
        pairs.sort(key=lambda p: abs(p["r"]), reverse=True)
    return pairs[:10]


def quality_score(df: pd.DataFrame, profiles: list[dict]) -> dict:
    """Transparent 0 to 100 score with explained deductions, bilingual."""
    score = 100.0
    notes_en, notes_ar = [], []
    total_cells = max(df.size, 1)
    missing_pct = 100 * int(df.isna().sum().sum()) / total_cells
    if missing_pct:
        d = min(missing_pct * 1.5, 35)
        score -= d
        notes_en.append(f"Missing values cover {missing_pct:.1f}% of cells (-{d:.0f})")
        notes_ar.append(f"القيم الناقصة تغطي {missing_pct:.1f}% من الخلايا (-{d:.0f})")
    dup = int(df.duplicated().sum())
    if dup:
        d = min(100 * dup / max(len(df), 1), 20)
        score -= d
        notes_en.append(f"{dup} duplicate rows (-{d:.0f})")
        notes_ar.append(f"{dup} صف مكرر (-{d:.0f})")
    constant = [p["name"] for p in profiles if p["unique"] <= 1]
    if constant:
        d = min(5 * len(constant), 15)
        score -= d
        notes_en.append(f"Constant or empty columns: {', '.join(constant)} (-{d:.0f})")
        notes_ar.append(f"أعمدة ثابتة أو فارغة: {', '.join(constant)} (-{d:.0f})")
    outlier_cols = [p for p in profiles if p.get("outliers", 0) > max(len(df) * 0.05, 5)]
    if outlier_cols:
        d = min(3 * len(outlier_cols), 12)
        score -= d
        names = ", ".join(p["name"] for p in outlier_cols)
        notes_en.append(f"Many outliers in: {names} (-{d:.0f})")
        notes_ar.append(f"قيم شاذة كثيرة في: {names} (-{d:.0f})")
    if not notes_en:
        notes_en.append("No quality issues detected")
        notes_ar.append("لا توجد مشاكل جودة مكتشفة")
    return {"score": round(max(score, 0.0), 1), "notes_en": notes_en, "notes_ar": notes_ar,
            "duplicate_rows": dup, "missing_pct": round(missing_pct, 2)}


def insights(df: pd.DataFrame, profiles: list[dict], corr: list[dict]) -> list[dict]:
    """Rule based bilingual insights, each tied to a computed fact."""
    out = []
    def add(en, ar):
        out.append({"en": en, "ar": ar})
    add(f"The dataset has {len(df):,} rows and {df.shape[1]} columns.",
        f"البيانات فيها {len(df):,} صف و{df.shape[1]} عمود.")
    worst = max(profiles, key=lambda p: p["missing_pct"], default=None)
    if worst and worst["missing_pct"] > 0:
        add(f"Column '{worst['name']}' has the most missing values at {worst['missing_pct']}%.",
            f"عمود '{worst['name']}' فيه أعلى نسبة قيم ناقصة {worst['missing_pct']}%.")
    if corr:
        top = corr[0]
        strength_en = "strong" if abs(top["r"]) > 0.7 else "moderate" if abs(top["r"]) > 0.4 else "weak"
        strength_ar = "قوية" if abs(top["r"]) > 0.7 else "متوسطة" if abs(top["r"]) > 0.4 else "ضعيفة"
        direction_en = "positive" if top["r"] > 0 else "negative"
        direction_ar = "موجبة" if top["r"] > 0 else "سالبة"
        add(f"Strongest relationship: '{top['a']}' and '{top['b']}' show a {strength_en} {direction_en} correlation (r = {top['r']}).",
            f"أقوى علاقة: '{top['a']}' و'{top['b']}' بينهما علاقة {strength_ar} {direction_ar} (r = {top['r']}).")
    for p in profiles:
        if p["type"] == "categorical" and p.get("top_values"):
            t = p["top_values"][0]
            if t["pct"] >= 40:
                add(f"'{t['value']}' dominates '{p['name']}' with {t['pct']}% of values.",
                    f"'{t['value']}' يهيمن على '{p['name']}' بنسبة {t['pct']}% من القيم.")
                break
    for p in profiles:
        if p["type"] == "numeric" and p.get("skew") is not None and abs(p["skew"]) > 2:
            add(f"'{p['name']}' is highly skewed (skew = {p['skew']}); the median {p['median']} describes it better than the mean {p['mean']}.",
                f"'{p['name']}' منحرف بشدة (الالتواء = {p['skew']})، والوسيط {p['median']} يصفه أفضل من المتوسط {p['mean']}.")
            break
    dt_cols = [p for p in profiles if p["type"] == "datetime"]
    num_cols = [p for p in profiles if p["type"] == "numeric"]
    if dt_cols and num_cols:
        dcol, ncol = dt_cols[0]["name"], num_cols[0]["name"]
        tmp = pd.DataFrame({"d": _is_datetime(df[dcol]),
                            "v": pd.to_numeric(df[ncol], errors="coerce")}).dropna()
        if len(tmp) > 10:
            tmp = tmp.sort_values("d")
            half = len(tmp) // 2
            first, second = tmp["v"].iloc[:half].mean(), tmp["v"].iloc[half:].mean()
            if first:
                change = 100 * (second - first) / abs(first)
                add(f"Average '{ncol}' changed by {change:+.1f}% between the first and second half of the period.",
                    f"متوسط '{ncol}' تغير بنسبة {change:+.1f}% بين النصف الأول والثاني من الفترة.")
    return out


def chart_specs(df: pd.DataFrame, profiles: list[dict], corr: list[dict]) -> dict:
    """JSON chart data the frontend draws with canvas, no external libraries."""
    charts: dict[str, Any] = {}
    numeric = [p for p in profiles if p["type"] == "numeric"]
    categorical = [p for p in profiles if p["type"] == "categorical" and p.get("top_values")]
    def _pick_numeric():
        for key in ("revenue", "sales", "amount", "total", "price", "value"):
            for p in numeric:
                if key in p["name"].lower():
                    return p["name"]
        return numeric[-1]["name"] if numeric else None
    if numeric:
        col = _pick_numeric()
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        counts, edges = np.histogram(vals, bins=min(20, max(5, int(np.sqrt(len(vals))))))
        charts["histogram"] = {"column": col, "counts": counts.tolist(),
                               "edges": [round(float(e), 3) for e in edges]}
    if categorical:
        p = categorical[0]
        charts["bar"] = {"column": p["name"],
                         "labels": [t["value"] for t in p["top_values"]],
                         "values": [t["count"] for t in p["top_values"]]}
    if corr:
        a, b = corr[0]["a"], corr[0]["b"]
        tmp = df[[a, b]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(tmp) > 800:
            tmp = tmp.sample(800, random_state=42)
        charts["scatter"] = {"x": a, "y": b, "r": corr[0]["r"],
                             "points": [[_clean(x), _clean(y)] for x, y in zip(tmp[a], tmp[b])]}
    dt_cols = [p for p in profiles if p["type"] == "datetime"]
    if dt_cols and numeric:
        dcol, ncol = dt_cols[0]["name"], _pick_numeric()
        tmp = pd.DataFrame({"d": _is_datetime(df[dcol]),
                            "v": pd.to_numeric(df[ncol], errors="coerce")}).dropna()
        if len(tmp):
            grouped = tmp.set_index("d").resample("M")["v"].mean().dropna()
            charts["trend"] = {"date_column": dcol, "value_column": ncol,
                               "labels": [d.strftime("%Y-%m") for d in grouped.index],
                               "values": [_clean(v) for v in grouped.values]}
    return charts


def analyze(df: pd.DataFrame, filename: str = "data") -> dict:
    profiles = column_profile(df)
    corr = correlations(df, profiles)
    preview = df.head(20).copy()
    for c in preview.columns:
        preview[c] = preview[c].map(_clean)
    return {
        "developer": "Abdalmahmoud Adil Alnoor Suliman",
        "filename": filename,
        "rows": int(len(df)), "columns": int(df.shape[1]),
        "column_names": list(df.columns),
        "profiles": profiles,
        "correlations": corr,
        "quality": quality_score(df, profiles),
        "insights": insights(df, profiles, corr),
        "charts": chart_specs(df, profiles, corr),
        "preview": preview.to_dict(orient="records"),
    }


# --- Rule based question answering in English and Arabic -------------------

_OPS = [
    (r"average|mean|متوسط", "mean"),
    (r"total|sum|مجموع|إجمالي", "sum"),
    (r"maximum|max|highest|أعلى|أكبر|الأعلى", "max"),
    (r"minimum|min|lowest|أقل|أصغر|الأقل", "min"),
    (r"median|وسيط", "median"),
    (r"count|how many|عدد|كم", "count"),
]


def answer_question(df: pd.DataFrame, question: str) -> dict:
    """Answer simple aggregate questions. Honest rule based parsing."""
    q = question.strip().lower()
    if not q:
        return {"ok": False, "en": "Ask a question about your data.",
                "ar": "اسأل سؤالاً عن بياناتك."}
    op = None
    for pattern, name in _OPS:
        if re.search(pattern, q):
            op = name
            break
    # group by: "by city" / "حسب المدينة" / "لكل مدينة"
    group_col = None
    m = re.search(r"(?:by|per|حسب|لكل)\s+([\w\u0600-\u06FF ]+)$", q)
    if m:
        candidate = m.group(1).strip()
        for col in df.columns:
            if col.lower() == candidate or col.lower() in candidate:
                group_col = col
    target = None
    for col in sorted(df.columns, key=len, reverse=True):
        if col.lower() in q and col != group_col:
            target = col
            break
    if op is None or (target is None and op != "count"):
        cols = ", ".join(df.columns)
        return {"ok": False,
                "en": f"I could not parse that. Try: average <column>, total <column> by <column>. Columns: {cols}",
                "ar": f"لم أفهم السؤال. جرّب: متوسط <عمود>، أو مجموع <عمود> حسب <عمود>. الأعمدة: {cols}"}
    if op == "count" and target is None:
        if group_col:
            counts = df[group_col].astype(str).value_counts().head(10)
            rows = [{"group": k, "value": int(v)} for k, v in counts.items()]
            return {"ok": True, "op": op, "group_by": group_col, "rows": rows,
                    "en": f"Count by {group_col}", "ar": f"العدد حسب {group_col}"}
        return {"ok": True, "op": op, "value": int(len(df)),
                "en": f"There are {len(df):,} rows.", "ar": f"يوجد {len(df):,} صف."}
    numeric = pd.to_numeric(df[target], errors="coerce")
    if numeric.notna().mean() < 0.5 and op != "count":
        return {"ok": False,
                "en": f"Column '{target}' is not numeric, so {op} does not apply.",
                "ar": f"عمود '{target}' ليس رقمياً، فلا ينطبق عليه هذا الحساب."}
    if group_col:
        tmp = pd.DataFrame({"g": df[group_col].astype(str), "v": numeric}).dropna()
        grouped = tmp.groupby("g")["v"].agg(op).sort_values(ascending=False).head(10)
        rows = [{"group": k, "value": _clean(v)} for k, v in grouped.items()]
        return {"ok": True, "op": op, "column": target, "group_by": group_col, "rows": rows,
                "en": f"{op} of {target} by {group_col}",
                "ar": f"{op} {target} حسب {group_col}"}
    value = _clean(getattr(numeric, op)())
    return {"ok": True, "op": op, "column": target, "value": value,
            "en": f"The {op} of {target} is {value}.",
            "ar": f"قيمة {target} المطلوبة هي {value}."}
