#!/usr/bin/env python3
"""Deterministic multi-step scientific data-analysis pipeline.

Loads tabular data (CSV/TSV or a SQLite table), builds a field dictionary,
cleans with logged rules (duplicates / missing / outliers), computes
descriptive statistics, runs statistical tests with assumption checks,
renders figures, and writes a report plus provenance JSON. Every number in
the report is computed from the actual data; every cleaning action is
recorded with its rule and row impact. The script never silently drops rows
and never fabricates data.

Exit codes:
  0  analysis complete
  2  analysis produced a partial result (see status in the output)
  3  bad input / no usable data
  4  missing Python dependency
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import sys

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    from scipy import stats as _st
    HAS_SCIPY = True
except Exception:  # pragma: no cover - scipy is expected in the runtime
    _st = None
    HAS_SCIPY = False


def log(msg: str) -> None:
    sys.stderr.write(f"[analyze] {msg}\n")


def json_dump(obj, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=_json_default)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return str(o)


def _num(v):
    """Coerce to float, returning None for non-numeric values."""
    try:
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------
# 1. Input detection and loading
# --------------------------------------------------------------------------

DATA_EXT = (".csv", ".tsv", ".txt", ".data", ".dat", ".table")
DB_EXT = (".sqlite", ".sqlite3", ".db")


def detect_inputs(root: str):
    """Return (data_files, db_files) under root."""
    data, dbs = [], []
    if not os.path.isdir(root):
        return data, dbs
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            low = fn.lower()
            p = os.path.join(dirpath, fn)
            if any(low.endswith(e) for e in DATA_EXT):
                data.append(p)
            elif any(low.endswith(e) for e in DB_EXT):
                dbs.append(p)
    return sorted(data), sorted(dbs)


def list_tables(db_path: str):
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        names = [r[0] for r in cur.fetchall()]
        con.close()
        return names
    except Exception as e:  # noqa: BLE001
        log(f"sqlite list_tables failed: {e}")
        return []


def load_data(path: str, table: str | None = None):
    """Load a DataFrame from CSV/TSV or SQLite. Returns (df, meta)."""
    low = path.lower()
    meta = {"path": path, "format": None, "table": None,
            "encoding": None, "separator": None}
    if any(low.endswith(e) for e in DB_EXT):
        tables = list_tables(path)
        if not tables:
            raise ValueError(f"no tables in {path}")
        meta["format"] = "sqlite"
        meta["table"] = table or tables[0]
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            df = pd.read_sql_query(f'SELECT * FROM "{meta["table"]}"', con)
        finally:
            con.close()
        return df, meta

    # Text tables: try several encodings and separators.
    meta["format"] = "text"
    last_err = None
    for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        for sep in (",", "\t", ";"):
            try:
                df = pd.read_csv(path, encoding=enc, sep=sep)
                if df.shape[1] >= 2:
                    meta["encoding"] = enc
                    meta["separator"] = sep
                    return df, meta
                if df.shape[1] == 1 and df.shape[0] >= 1:
                    # single-column CSV -> still usable
                    meta["encoding"] = enc
                    meta["separator"] = sep
                    return df, meta
            except Exception as e:  # noqa: BLE001
                last_err = e
                continue
    raise ValueError(f"could not parse {path}: {last_err}")


# --------------------------------------------------------------------------
# 2. Field dictionary and role inference
# --------------------------------------------------------------------------

def infer_role(series: pd.Series, n_rows: int):
    name = str(series.name).lower()
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_numeric_dtype(series):
        n_unique = series.nunique(dropna=True)
        if n_rows > 0 and n_unique == n_rows and any(
                k in name for k in ("id", "index", "编号", "序号")):
            return "id"
        if n_unique <= 10 and n_unique / max(n_rows, 1) <= 0.1:
            return "categorical"
        return "numeric"
    n_unique = series.nunique(dropna=True)
    if n_unique <= 20:
        return "categorical"
    return "text"


def field_dictionary(df: pd.DataFrame):
    n_rows = len(df)
    out = []
    for col in df.columns:
        s = df[col]
        n_missing = int(s.isna().sum())
        role = infer_role(s, n_rows)
        rec = {
            "name": str(col),
            "dtype": str(s.dtype),
            "role": role,
            "n_missing": n_missing,
            "missing_pct": round(100.0 * n_missing / max(n_rows, 1), 3),
            "n_unique": int(s.nunique(dropna=True)),
        }
        if role == "numeric":
            vals = pd.to_numeric(s, errors="coerce").dropna()
            rec["summary"] = {
                "count": int(len(vals)),
                "mean": round(float(vals.mean()), 6) if len(vals) else None,
                "std": round(float(vals.std(ddof=1)), 6) if len(vals) > 1 else None,
                "min": round(float(vals.min()), 6) if len(vals) else None,
                "q1": round(float(vals.quantile(0.25)), 6) if len(vals) else None,
                "median": round(float(vals.median()), 6) if len(vals) else None,
                "q3": round(float(vals.quantile(0.75)), 6) if len(vals) else None,
                "max": round(float(vals.max()), 6) if len(vals) else None,
            }
        elif role == "categorical":
            rec["summary"] = {
                "top": _top_values(s),
            }
        out.append(rec)
    return out


def _top_values(s: pd.Series, limit: int = 12):
    counts = s.value_counts(dropna=True).head(limit)
    return [{"value": _json_default(k), "count": int(v)} for k, v in counts.items()]


# --------------------------------------------------------------------------
# 3. Cleaning with logged rules
# --------------------------------------------------------------------------

def clean(df: pd.DataFrame, drop_missing: bool, drop_outliers: bool):
    """Deduplicate, handle missing, flag outliers. Returns (df, changes)."""
    changes = []
    n0 = len(df)

    # 3.1 exact duplicates (all columns equal)
    dup_mask = df.duplicated(keep="first")
    n_dup = int(dup_mask.sum())
    if n_dup > 0:
        df = df.loc[~dup_mask].reset_index(drop=True)
        changes.append({
            "step": "deduplicate",
            "rule": "drop exact duplicates across all columns, keep first occurrence",
            "rows_before": n0,
            "rows_after": len(df),
            "rows_removed": n_dup,
        })
        log(f"deduplicate: removed {n_dup} exact-duplicate rows")

    n1 = len(df)

    # 3.2 missing values: report per column; optionally drop rows
    missing_cols = {str(c): int(df[c].isna().sum()) for c in df.columns}
    if drop_missing:
        df2 = df.dropna()
        n_dropped = len(df) - len(df2)
        if n_dropped > 0:
            df = df2.reset_index(drop=True)
            changes.append({
                "step": "drop_missing",
                "rule": "drop rows with any missing value (listwise deletion)",
                "rows_before": n1,
                "rows_after": len(df),
                "rows_removed": n_dropped,
                "columns_with_missing": missing_cols,
            })
            log(f"drop_missing: removed {n_dropped} rows with any NA")
    else:
        changes.append({
            "step": "missing_report",
            "rule": "missing values reported, not imputed; tests use available data",
            "rows_before": n1,
            "rows_after": n1,
            "rows_removed": 0,
            "columns_with_missing": missing_cols,
        })

    # 3.3 outliers (IQR 1.5x rule), flagged not removed by default
    numeric_cols = [c for c in df.columns
                    if pd.api.types.is_numeric_dtype(df[c])]
    outlier_report = {}
    for c in numeric_cols:
        vals = pd.to_numeric(df[c], errors="coerce").dropna()
        if len(vals) < 4:
            continue
        q1, q3 = float(vals.quantile(0.25)), float(vals.quantile(0.75))
        iqr = q3 - q1
        if iqr <= 0:
            continue
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = (vals < lo) | (vals > hi)
        outlier_report[str(c)] = {
            "rule": "IQR 1.5x (below Q1-1.5*IQR or above Q3+1.5*IQR)",
            "q1": round(q1, 6), "q3": round(q3, 6), "iqr": round(iqr, 6),
            "lower": round(lo, 6), "upper": round(hi, 6),
            "n_outliers": int(mask.sum()),
        }
    if drop_outliers and outlier_report:
        keep = pd.Series(True, index=df.index)
        for c, rep in outlier_report.items():
            vals = pd.to_numeric(df[c], errors="coerce")
            q1, q3, iqr = rep["q1"], rep["q3"], rep["iqr"]
            if iqr <= 0:
                continue
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            keep &= (~((vals < lo) | (vals > hi))).fillna(True)
        n_out = int((~keep).sum())
        if n_out > 0:
            df = df.loc[keep].reset_index(drop=True)
            changes.append({
                "step": "drop_outliers",
                "rule": "drop rows flagged as outliers by IQR 1.5x on any numeric column",
                "rows_before": len(df) + n_out,
                "rows_after": len(df),
                "rows_removed": n_out,
            })
            log(f"drop_outliers: removed {n_out} rows")
    else:
        if outlier_report:
            changes.append({
                "step": "outlier_flag",
                "rule": "outliers flagged by IQR 1.5x, retained (removal is a scientific decision)",
                "rows_before": len(df),
                "rows_after": len(df),
                "rows_removed": 0,
                "outliers": outlier_report,
            })

    return df, changes


# --------------------------------------------------------------------------
# 4. Descriptive statistics
# --------------------------------------------------------------------------

def descriptive(df: pd.DataFrame, numeric_cols):
    stats = {}
    for c in numeric_cols:
        vals = pd.to_numeric(df[c], errors="coerce").dropna()
        if not len(vals):
            stats[str(c)] = {"count": 0}
            continue
        stats[str(c)] = {
            "count": int(len(vals)),
            "missing": int(df[c].isna().sum()),
            "mean": round(float(vals.mean()), 6),
            "std": round(float(vals.std(ddof=1)), 6) if len(vals) > 1 else None,
            "min": round(float(vals.min()), 6),
            "q1": round(float(vals.quantile(0.25)), 6),
            "median": round(float(vals.median()), 6),
            "q3": round(float(vals.quantile(0.75)), 6),
            "max": round(float(vals.max()), 6),
            "iqr": round(float(vals.quantile(0.75) - vals.quantile(0.25)), 6),
            "skew": round(float(vals.skew()), 6) if len(vals) > 2 else None,
            "kurtosis": round(float(vals.kurtosis()), 6) if len(vals) > 3 else None,
        }
    cat_stats = {}
    for c in df.columns:
        if c in numeric_cols:
            continue
        s = df[c]
        cat_stats[str(c)] = {
            "n_missing": int(s.isna().sum()),
            "n_unique": int(s.nunique(dropna=True)),
            "counts": _top_values(s, 20),
        }
    return {"numeric": stats, "categorical": cat_stats}


# --------------------------------------------------------------------------
# 5. Statistical tests (with assumption checks)
# --------------------------------------------------------------------------

def _holm(pvals):
    """Holm-Bonferroni corrected p-values. Returns list of floats."""
    pvals = [float(p) for p in pvals]
    n = len(pvals)
    if n == 0:
        return []
    idx = sorted(range(n), key=lambda i: pvals[i])
    adj = [0.0] * n
    prev = 0.0
    for rank, i in enumerate(idx):
        cand = min(1.0, pvals[i] * (n - rank))
        val = max(prev, cand)
        adj[i] = val
        prev = val
    return adj


def _is_normal(vals):
    if not HAS_SCIPY:
        return None
    v = np.asarray(vals, dtype=float)
    v = v[~np.isnan(v)]
    if len(v) < 3 or len(v) > 5000:
        return None
    _, p = _st.shapiro(v)
    return float(p)


def group_comparison(df: pd.DataFrame, group_col: str, numeric_cols):
    """One numeric response per group. Returns structured test results."""
    results = []
    groups = [g for g in df[group_col].dropna().unique()]
    groups = sorted(groups, key=str)
    if len(groups) < 2:
        return {"status": "insufficient_groups", "note": "need >=2 groups"}

    for c in numeric_cols:
        per = {}
        for g in groups:
            vals = pd.to_numeric(df.loc[df[group_col] == g, c],
                                 errors="coerce").dropna()
            per[str(g)] = {
                "n": int(len(vals)),
                "mean": round(float(vals.mean()), 6) if len(vals) else None,
                "std": round(float(vals.std(ddof=1)), 6) if len(vals) > 1 else None,
            }
        # assumption checks
        norm_p = {str(g): _is_normal(
            pd.to_numeric(df.loc[df[group_col] == g, c], errors="coerce").dropna())
            for g in groups}
        all_normal = all((p is None or p > 0.05) for p in norm_p.values()) and \
            any(p is not None for p in norm_p.values())
        # Levene across groups (equal variance)
        samples = [pd.to_numeric(df.loc[df[group_col] == g, c],
                                 errors="coerce").dropna().to_numpy()
                   for g in groups]
        levene_p = None
        if HAS_SCIPY and all(len(s) >= 2 for s in samples) and len(samples) >= 2:
            try:
                levene_p = float(_st.levene(*samples, center="median").pvalue)
            except Exception:  # noqa: BLE001
                levene_p = None

        method = "kruskal_wallis"
        main_p = None
        statistic = None
        if HAS_SCIPY:
            if all_normal and (levene_p is None or levene_p > 0.05):
                try:
                    F, p = _st.f_oneway(*samples)
                    method, statistic, main_p = "anova", float(F), float(p)
                except Exception:  # noqa: BLE001
                    method, statistic, main_p = "kruskal_wallis", None, None
            if method == "kruskal_wallis":
                try:
                    H, p = _st.kruskal(*samples)
                    statistic, main_p = float(H), float(p)
                except Exception:  # noqa: BLE001
                    statistic, main_p = None, None

        # pairwise post-hoc with Holm correction
        pairs = []
        if HAS_SCIPY:
            raw = []
            for i in range(len(groups)):
                for j in range(i + 1, len(groups)):
                    a = pd.to_numeric(df.loc[df[group_col] == groups[i], c],
                                      errors="coerce").dropna().to_numpy()
                    b = pd.to_numeric(df.loc[df[group_col] == groups[j], c],
                                      errors="coerce").dropna().to_numpy()
                    if len(a) < 2 or len(b) < 2:
                        continue
                    if method == "anova":
                        # Welch t-test as the pairwise procedure (robust),
                        # corrected with Holm.
                        try:
                            t, p = _st.ttest_ind(a, b, equal_var=False)
                        except Exception:  # noqa: BLE001
                            continue
                        stat_name = "welch_t"
                    else:
                        try:
                            u, p = _st.mannwhitneyu(a, b, alternative="two-sided")
                        except Exception:  # noqa: BLE001
                            continue
                        stat_name = "mannwhitney_u"
                    raw.append((i, j, stat_name, float(p)))
            holm = _holm([r[3] for r in raw])
            for (i, j, stat_name, p), padj in zip(raw, holm):
                pairs.append({
                    "group_a": str(groups[i]), "group_b": str(groups[j]),
                    "test": stat_name, "p": round(p, 6),
                    "p_holm": round(padj, 6),
                    "significant": bool(padj < 0.05),
                })

        # effect size
        effect = None
        n_total = sum(int(x["n"]) for x in per.values())
        if method == "anova" and statistic is not None:
            ss_between = statistic  # placeholder; replaced below if computed
            # eta^2 approximated from F: eta^2 = df_between*F / (df_between*F + df_within)
            df_b = len(groups) - 1
            df_w = max(n_total - len(groups), 1)
            if df_w > 0:
                eta2 = df_b * statistic / (df_b * statistic + df_w)
                effect = {"eta_squared": round(float(eta2), 6),
                          "interpretation": _eta_label(float(eta2))}
        elif method == "kruskal_wallis" and statistic is not None:
            eps2 = statistic / max(n_total - 1, 1)
            effect = {"epsilon_squared": round(float(eps2), 6),
                      "interpretation": _eta_label(float(eps2))}

        results.append({
            "column": str(c),
            "groups": [str(g) for g in groups],
            "method": method,
            "method_reason": (
                "ANOVA (normal & equal-variance assumptions met)" if method == "anova"
                else "Kruskal-Wallis (non-parametric; normality or equal variance not met)"),
            "statistic": round(statistic, 6) if statistic is not None else None,
            "p_value": round(main_p, 6) if main_p is not None else None,
            "significant": bool(main_p is not None and main_p < 0.05),
            "per_group": per,
            "normality_shapiro_p": norm_p,
            "levene_p": round(levene_p, 6) if levene_p is not None else None,
            "posthoc": pairs,
            "effect_size": effect,
        })
    return {"status": "ok", "tests": results}


def _eta_label(v: float):
    if v < 0.01:
        return "negligible"
    if v < 0.06:
        return "small"
    if v < 0.14:
        return "medium"
    return "large"


def correlation(df: pd.DataFrame, numeric_cols, method="pearson"):
    n = len(numeric_cols)
    if n < 2:
        return {"status": "insufficient_columns"}
    mat = np.full((n, n), np.nan)
    pmat = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(i, n):
            a = pd.to_numeric(df[numeric_cols[i]], errors="coerce")
            b = pd.to_numeric(df[numeric_cols[j]], errors="coerce")
            m = a.notna() & b.notna()
            av, bv = a[m].to_numpy(), b[m].to_numpy()
            if len(av) < 3:
                continue
            if HAS_SCIPY:
                try:
                    if method == "spearman":
                        r, p = _st.spearmanr(av, bv)
                    else:
                        r, p = _st.pearsonr(av, bv)
                    mat[i, j] = mat[j, i] = r
                    pmat[i, j] = pmat[j, i] = p
                except Exception:  # noqa: BLE001
                    r = float(np.corrcoef(av, bv)[0, 1])
                    mat[i, j] = mat[j, i] = r
            else:
                r = float(np.corrcoef(av, bv)[0, 1])
                mat[i, j] = mat[j, i] = r
    return {
        "status": "ok",
        "method": method,
        "columns": [str(c) for c in numeric_cols],
        "r": [[None if np.isnan(x) else round(float(x), 6) for x in row]
              for row in mat],
        "p": [[None if np.isnan(x) else round(float(x), 6) for x in row]
              for row in pmat],
    }


def regression(df: pd.DataFrame, target: str, features):
    if target not in df.columns:
        return {"status": "target_missing", "target": target}
    feats = [f for f in features if f in df.columns and f != target]
    if not feats:
        return {"status": "no_features"}
    sub = df[[target] + feats].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < max(3, len(feats) + 2):
        return {"status": "insufficient_data", "n": int(len(sub))}
    y = sub[target].to_numpy(dtype=float)
    X = np.column_stack([np.ones(len(sub))] +
                        [sub[f].to_numpy(dtype=float) for f in feats])
    n, k = X.shape
    beta, _res, _rank, _sv = np.linalg.lstsq(X, y, rcond=None)
    yhat = X @ beta
    resid = y - yhat
    ss_res = float(np.sum(resid ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    adj_r2 = 1 - (1 - r2) * (n - 1) / (n - k) if n > k else float("nan")
    df_resid = max(n - k, 1)
    sigma2 = ss_res / df_resid if df_resid > 0 else float("nan")
    try:
        cov = sigma2 * np.linalg.inv(X.T @ X)
    except np.linalg.LinAlgError:
        cov = np.full((k, k), np.nan)
    se = np.sqrt(np.diag(cov))
    coefs = []
    names = ["intercept"] + feats
    for i, name in enumerate(names):
        b, s = float(beta[i]), float(se[i])
        t = b / s if s > 0 else float("nan")
        p = None
        if HAS_SCIPY and not math.isnan(t) and df_resid > 0:
            p = float(2 * (1 - _st.t.cdf(abs(t), df_resid)))
        coefs.append({
            "term": name, "coefficient": round(b, 6),
            "std_error": round(s, 6) if not math.isnan(s) else None,
            "t": round(t, 6) if not math.isnan(t) else None,
            "p": round(p, 6) if p is not None else None,
        })
    # F statistic for overall fit
    ms_res = ss_res / df_resid if df_resid > 0 else float("nan")
    ms_reg = (ss_tot - ss_res) / (k - 1) if k > 1 else float("nan")
    f_stat = ms_reg / ms_res if ms_res and not math.isnan(ms_res) and ms_res > 0 else float("nan")
    f_p = None
    if HAS_SCIPY and not math.isnan(f_stat) and k > 1:
        f_p = float(1 - _st.f.cdf(f_stat, k - 1, df_resid))
    return {
        "status": "ok",
        "target": target,
        "features": feats,
        "n": int(n),
        "r_squared": round(r2, 6) if not math.isnan(r2) else None,
        "adjusted_r_squared": round(adj_r2, 6) if not math.isnan(adj_r2) else None,
        "residual_std": round(float(np.std(resid, ddof=k)), 6),
        "f_statistic": round(f_stat, 6) if not math.isnan(f_stat) else None,
        "f_p": round(f_p, 6) if f_p is not None else None,
        "coefficients": coefs,
    }


# --------------------------------------------------------------------------
# 6. Figures
# --------------------------------------------------------------------------

def make_figures(df, numeric_cols, outdir, group_col, target, corr_method):
    paths = []
    os.makedirs(outdir, exist_ok=True)
    try:
        # histograms (up to 12 numeric columns in a grid)
        cols = numeric_cols[:12]
        if cols:
            ncol = min(4, len(cols))
            nrow = math.ceil(len(cols) / ncol)
            fig, axes = plt.subplots(nrow, ncol, figsize=(3 * ncol, 2.6 * nrow))
            axes = np.atleast_1d(axes).ravel()
            for ax, c in zip(axes, cols):
                vals = pd.to_numeric(df[c], errors="coerce").dropna()
                ax.hist(vals, bins="auto", color="#4C72B0", alpha=0.85)
                ax.set_title(str(c), fontsize=8)
                ax.tick_params(labelsize=7)
            for ax in axes[len(cols):]:
                ax.axis("off")
            fig.tight_layout()
            p = os.path.join(outdir, "histograms.png")
            fig.savefig(p, dpi=110)
            plt.close(fig)
            paths.append(p)
    except Exception as e:  # noqa: BLE001
        log(f"histograms failed: {e}")

    try:
        if group_col and group_col in df.columns and numeric_cols:
            cols = numeric_cols[:6]
            for c in cols:
                fig, ax = plt.subplots(figsize=(5.2, 3.2))
                data = [pd.to_numeric(df.loc[df[group_col] == g, c],
                                      errors="coerce").dropna()
                        for g in sorted(df[group_col].dropna().unique(), key=str)]
                ax.boxplot(data, tick_labels=[str(g) for g in
                                              sorted(df[group_col].dropna().unique(), key=str)],
                           showfliers=True)
                ax.set_title(f"{c} by {group_col}", fontsize=9)
                ax.tick_params(labelsize=8)
                fig.tight_layout()
                safe = str(c).replace("/", "_").replace(" ", "_")
                p = os.path.join(outdir, f"box_{safe}.png")
                fig.savefig(p, dpi=110)
                plt.close(fig)
                paths.append(p)
    except Exception as e:  # noqa: BLE001
        log(f"boxplots failed: {e}")

    try:
        if len(numeric_cols) >= 2:
            cols = numeric_cols[:12]
            corr = correlation(df, cols, corr_method)
            if corr.get("status") == "ok":
                r = np.array(corr["r"], dtype=float)
                fig, ax = plt.subplots(figsize=(7, 6))
                im = ax.imshow(r, cmap="coolwarm", vmin=-1, vmax=1)
                ax.set_xticks(range(len(cols)))
                ax.set_yticks(range(len(cols)))
                ax.set_xticklabels([str(c)[:14] for c in cols], rotation=45,
                                   ha="right", fontsize=7)
                ax.set_yticklabels([str(c)[:14] for c in cols], fontsize=7)
                for i in range(len(cols)):
                    for j in range(len(cols)):
                        if not np.isnan(r[i, j]):
                            ax.text(j, i, f"{r[i, j]:.2f}", ha="center",
                                    va="center", fontsize=6)
                fig.colorbar(im, ax=ax, shrink=0.8)
                ax.set_title(f"{corr_method} correlation", fontsize=10)
                fig.tight_layout()
                p = os.path.join(outdir, "correlation_heatmap.png")
                fig.savefig(p, dpi=110)
                plt.close(fig)
                paths.append(p)
    except Exception as e:  # noqa: BLE001
        log(f"correlation heatmap failed: {e}")

    try:
        if target and target in df.columns and numeric_cols:
            feats = [f for f in numeric_cols if f != target][:6]
            for c in feats:
                sub = df[[target, c]].apply(pd.to_numeric,
                                            errors="coerce").dropna()
                if len(sub) < 3:
                    continue
                fig, ax = plt.subplots(figsize=(5.2, 3.6))
                ax.scatter(sub[c], sub[target], s=10, alpha=0.5,
                           color="#DD8452")
                ax.set_xlabel(str(c), fontsize=8)
                ax.set_ylabel(str(target), fontsize=8)
                ax.set_title(f"{target} vs {c}", fontsize=9)
                fig.tight_layout()
                safe = str(c).replace("/", "_").replace(" ", "_")
                p = os.path.join(outdir, f"scatter_{safe}.png")
                fig.savefig(p, dpi=110)
                plt.close(fig)
                paths.append(p)
    except Exception as e:  # noqa: BLE001
        log(f"scatter failed: {e}")

    return paths


# --------------------------------------------------------------------------
# 7. Report
# --------------------------------------------------------------------------

def write_report(outdir, meta, field_dict, changes, desc, gtests, corr, reg,
                 numeric_cols, group_col, target, n_before, n_after):
    lines = []
    lines.append("# 数据分析报告（自动生成，可复核）")
    lines.append("")
    lines.append(f"- 输入文件：`{meta['path']}`"
                 + (f"（表：`{meta['table']}`）" if meta.get("table") else ""))
    lines.append(f"- 行数：原始 {n_before} → 清洗后 {n_after}")
    lines.append(f"- 列数：{len(field_dict)}")
    lines.append("")
    lines.append("## 1. 字段字典")
    lines.append("")
    lines.append("| 字段 | 类型 | 角色 | 缺失 | 唯一值 |")
    lines.append("|---|---|---|---|---|")
    for fd in field_dict:
        lines.append(f"| {fd['name']} | {fd['dtype']} | {fd['role']} | "
                     f"{fd['n_missing']} ({fd['missing_pct']}%) | {fd['n_unique']} |")
    lines.append("")
    lines.append("## 2. 清洗规则与影响")
    lines.append("")
    for ch in changes:
        lines.append(f"- **{ch['step']}**：{ch['rule']}；"
                     f"行数 {ch.get('rows_before', '?')} → {ch.get('rows_after', '?')}；"
                     f"移除 {ch.get('rows_removed', 0)} 行")
    lines.append("")
    lines.append("## 3. 描述统计（数值字段）")
    lines.append("")
    if desc["numeric"]:
        lines.append("| 字段 | n | 均值 | 标准差 | min | Q1 | 中位数 | Q3 | max | IQR |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for c, s in desc["numeric"].items():
            if s.get("count", 0) == 0:
                continue
            lines.append(f"| {c} | {s['count']} | {s['mean']} | {s['std']} | "
                         f"{s['min']} | {s['q1']} | {s['median']} | {s['q3']} | "
                         f"{s['max']} | {s['iqr']} |")
    lines.append("")
    lines.append("## 4. 统计检验（含前提校验）")
    lines.append("")
    if gtests.get("status") == "ok":
        for t in gtests["tests"]:
            lines.append(f"### {t['column']}（{t['method']}）")
            lines.append(f"- 方法依据：{t['method_reason']}")
            lines.append(f"- 统计量 = {t['statistic']}，p = {t['p_value']}"
                         + ("，显著（p<0.05）" if t["significant"] else "，不显著"))
            if t.get("effect_size"):
                es = t["effect_size"]
                key = "eta_squared" if "eta_squared" in es else "epsilon_squared"
                lines.append(f"- 效应量 {key} = {es[key]}（{es['interpretation']}）")
            if t.get("posthoc"):
                lines.append("- 事后两两比较（Holm 校正）：")
                for pr in t["posthoc"]:
                    lines.append(f"  - {pr['group_a']} vs {pr['group_b']}: "
                                 f"{pr['test']} p={pr['p']}, Holm p={pr['p_holm']}"
                                 + ("，显著" if pr["significant"] else ""))
            lines.append("")
    if reg and reg.get("status") == "ok":
        lines.append(f"### 回归：{reg['target']} ~ {', '.join(reg['features'])}")
        lines.append(f"- R² = {reg['r_squared']}，调整 R² = {reg['adjusted_r_squared']}，"
                     f"n = {reg['n']}")
        lines.append(f"- F = {reg['f_statistic']}，p = {reg['f_p']}")
        lines.append("| 项 | 系数 | 标准误 | t | p |")
        lines.append("|---|---|---|---|---|")
        for cf in reg["coefficients"]:
            lines.append(f"| {cf['term']} | {cf['coefficient']} | "
                         f"{cf['std_error']} | {cf['t']} | {cf['p']} |")
        lines.append("")
    lines.append("## 5. 图")
    lines.append("")
    lines.append("图见 `figures/` 目录；对应文件名在 `statistics.json` 的 `figures` 中。")
    lines.append("")
    lines.append("> 本报告由 `scripts/analyze.py` 生成；正文数字与 `statistics.json`、"
                 "清洗后数据 `cleaned_data.csv` 同源，可回算。")
    with open(os.path.join(outdir, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# --------------------------------------------------------------------------
# 8. Main
# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", help="CSV/TSV file")
    ap.add_argument("--db", help="SQLite database file")
    ap.add_argument("--table", help="SQLite table name (default: first table)")
    ap.add_argument("--root", help="scan a directory for data files")
    ap.add_argument("--group", help="categorical column for group comparison")
    ap.add_argument("--target", help="continuous target column for regression")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--drop-missing", action="store_true",
                    help="drop rows with any missing value")
    ap.add_argument("--drop-outliers", action="store_true",
                    help="drop rows flagged as IQR outliers")
    ap.add_argument("--corr", default="pearson", choices=["pearson", "spearman"])
    args = ap.parse_args()

    if not HAS_SCIPY:
        log("warning: scipy not available; inference tests degrade to numpy-only")

    os.makedirs(args.out, exist_ok=True)
    try:
        if args.data:
            df, meta = load_data(args.data, args.table)
        elif args.db:
            df, meta = load_data(args.db, args.table)
        elif args.root:
            data_files, db_files = detect_inputs(args.root)
            if db_files:
                df, meta = load_data(db_files[0], args.table)
            elif data_files:
                df, meta = load_data(data_files[0], args.table)
            else:
                _write_error(args.out, "no data files found under root")
                return 3
        else:
            _write_error(args.out, "provide --data, --db, or --root")
            return 3
    except Exception as e:  # noqa: BLE001
        _write_error(args.out, f"load failed: {e}")
        return 3

    if df is None or len(df) == 0:
        _write_error(args.out, "empty dataframe")
        return 3

    n_before = len(df)

    group_col = args.group
    if not group_col:
        cat_candidates = [c for c in df.columns
                          if infer_role(df[c], len(df)) == "categorical"]
        if cat_candidates:
            group_col = cat_candidates[0]
    if group_col and group_col not in df.columns:
        group_col = None

    target = args.target
    if target and target not in df.columns:
        target = None

    # Numeric columns for analysis: exclude the group label (it is a
    # categorical factor, not a numeric response/feature).
    numeric_cols = [c for c in df.columns
                    if pd.api.types.is_numeric_dtype(df[c]) and c != group_col]
    categorical_cols = [c for c in df.columns
                        if infer_role(df[c], len(df)) == "categorical"
                        and c != group_col]

    df, changes = clean(df, args.drop_missing, args.drop_outliers)
    n_after = len(df)
    field_dict = field_dictionary(df)
    desc = descriptive(df, numeric_cols)

    gtests = {"status": "not_run"}
    if group_col:
        # group comparison responses: exclude the regression target (if any)
        gt_numeric = [c for c in numeric_cols if c != target]
        gtests = group_comparison(df, group_col, gt_numeric)

    corr = correlation(df, numeric_cols, args.corr)

    reg = None
    if target:
        reg = regression(df, target, numeric_cols)

    figures = make_figures(df, numeric_cols, os.path.join(args.out, "figures"),
                           group_col, target, args.corr)

    write_report(args.out, meta, field_dict, changes, desc, gtests, corr, reg,
                 numeric_cols, group_col, target, n_before, n_after)

    # save cleaned data + stats
    df.to_csv(os.path.join(args.out, "cleaned_data.csv"), index=False)
    stats = {
        "n_before": n_before,
        "n_after": n_after,
        "input": meta,
        "group_column": group_col,
        "target_column": target,
        "numeric_columns": [str(c) for c in numeric_cols],
        "categorical_columns": [str(c) for c in categorical_cols],
        "field_dictionary": field_dict,
        "cleaning": changes,
        "descriptive": desc,
        "group_comparison": gtests,
        "correlation": corr,
        "regression": reg,
        "figures": figures,
    }
    json_dump(stats, os.path.join(args.out, "statistics.json"))

    payload = {
        "case_id": None,  # filled by the agent from case.json
        "status": "partial",
        "status_reason": "分析流水线完成；请按 task.md 核对任务要求，回填 output_contract 字段后再定 final 状态",
        "analysis": stats,
        "artifacts": {
            "cleaned_data": os.path.join(args.out, "cleaned_data.csv"),
            "report": os.path.join(args.out, "report.md"),
            "statistics": os.path.join(args.out, "statistics.json"),
            "figures": figures,
        },
    }
    json_dump(payload, os.path.join(args.out, "analysis_result.json"))
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _write_error(out, message):
    os.makedirs(out, exist_ok=True)
    payload = {"status": "failed", "status_reason": message}
    json_dump(payload, os.path.join(out, "analysis_result.json"))
    with open(os.path.join(out, "result_error.txt"), "w", encoding="utf-8") as f:
        f.write(message + "\n")
    log(message)


if __name__ == "__main__":
    sys.exit(main())
