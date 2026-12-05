"""Live public-data intelligence endpoints for the Aarogya Darpan dashboard.

Only aggregate statistics and a bounded, de-identified report sample are returned.
No report identifiers, narrative text, or direct identifiers are exposed to the UI.
"""
from __future__ import annotations

import json
import base64
import math
import os
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/live", tags=["live intelligence"])
FDA_URL = "https://api.fda.gov/drug/event.json"
CACHE_SECONDS = 300
LIVE_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

ALIASES = {
    "paracetamol": ["paracetamol", "acetaminophen"],
    "acetaminophen": ["acetaminophen", "paracetamol"],
    "crocin": ["crocin", "paracetamol", "acetaminophen"],
    "dolo 650": ["dolo 650", "paracetamol", "acetaminophen"],
    "metformin": ["metformin"],
    "amoxicillin": ["amoxicillin"],
    "ibuprofen": ["ibuprofen"],
    "atorvastatin": ["atorvastatin"],
    "aspirin": ["aspirin", "acetylsalicylic acid"],
}


def _clean_term(value: str, *, max_len: int = 64) -> str:
    value = re.sub(r"[^A-Za-z0-9 -]", " ", value).strip()
    value = re.sub(r"\s+", " ", value)[:max_len].strip()
    if len(value) < 2:
        raise HTTPException(status_code=422, detail="Enter a medicine name with at least two letters.")
    return value


def _drug_terms(value: str) -> list[str]:
    clean = _clean_term(value).lower()
    return ALIASES.get(clean, [clean])


def _drug_query(terms: list[str]) -> str:
    clauses = [f'patient.drug.medicinalproduct:"{term.upper()}"' for term in terms]
    return " OR ".join(clauses)


def _fda(params: dict[str, str | int], *, label: str = "query") -> dict[str, Any]:
    api_key = os.getenv("OPENFDA_API_KEY")
    url = FDA_URL + "?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": "AarogyaDarpan/1.0 (public safety analytics)", "Accept": "application/json"}
    if api_key:
        # openFDA supports Basic Auth, which keeps the key out of request URLs and logs.
        token = base64.b64encode(f"{api_key}:".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {token}"
    request = urllib.request.Request(url, headers=headers)
    started = time.monotonic()
    try:
        # Do not inherit workspace or hosting proxy variables for this public FDA endpoint.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
            print(f"openFDA {label} completed in {time.monotonic() - started:.2f}s")
            return payload
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {"meta": {"results": {"total": 0}}, "results": []}
        if error.code == 429:
            raise HTTPException(status_code=503, detail="The FDA public API rate limit was reached. Wait a moment and refresh.") from error
        if error.code >= 500:
            raise HTTPException(status_code=503, detail="The FDA public data service is temporarily unavailable.") from error
        raise HTTPException(status_code=502, detail=f"FDA data request failed ({error.code}).") from error
    except (TimeoutError, urllib.error.URLError, json.JSONDecodeError) as error:
        reason = getattr(error, "reason", None)
        print(f"openFDA {label} failed after {time.monotonic() - started:.2f}s: {type(error).__name__}; reason={reason!r}")
        raise HTTPException(status_code=503, detail="Could not reach the FDA public data service. Try refresh in a moment.") from error


def _total(payload: dict[str, Any]) -> int:
    try:
        return int(payload.get("meta", {}).get("results", {}).get("total", 0))
    except (TypeError, ValueError):
        return 0


def _bucket_term(row: dict[str, Any]) -> str:
    return str(row.get("term", "Unknown")).strip() or "Unknown"


def _count_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    output = []
    for row in payload.get("results", []):
        try:
            output.append({"name": _bucket_term(row), "value": int(row.get("count", 0))})
        except (TypeError, ValueError):
            continue
    return output


def _received_day(value: Any) -> str | None:
    if not value:
        return None
    try:
        received = datetime.strptime(str(value), "%Y%m%d").date()
        if received.year < 1900 or received > datetime.now(timezone.utc).date():
            return None
        return received.isoformat()
    except (TypeError, ValueError):
        return None


def _month_key(value: Any) -> str | None:
    if isinstance(value, int) or (isinstance(value, str) and value.isdigit() and len(value) > 8):
        try:
            epoch = int(value)
            if epoch > 10**12:
                epoch //= 1000
            parsed = datetime.fromtimestamp(epoch, timezone.utc)
        except (ValueError, OSError, OverflowError):
            return None
    else:
        date_text = str(value or "")
        try:
            if len(date_text) == 8 and date_text.isdigit():
                parsed = datetime.strptime(date_text, "%Y%m%d")
            elif len(date_text) >= 7 and date_text[4:5] == "-":
                parsed = datetime.strptime(date_text[:7], "%Y-%m")
            else:
                return None
        except ValueError:
            return None
    if parsed.year < 1900 or parsed.date() > datetime.now(timezone.utc).date():
        return None
    return parsed.strftime("%Y-%m")


def _timeseries(payload: dict[str, Any]) -> list[dict[str, Any]]:
    totals: dict[str, int] = {}
    for row in payload.get("results", []):
        month = _month_key(row.get("time", row.get("term")))
        if month:
            try:
                totals[month] = totals.get(month, 0) + int(row.get("count", 0))
            except (TypeError, ValueError):
                pass
    keys = sorted(totals)
    if not keys:
        return []
    first_year, first_month = (int(value) for value in keys[0].split("-"))
    last_year, last_month = (int(value) for value in keys[-1].split("-"))
    months = []
    year, month = first_year, first_month
    while (year, month) <= (last_year, last_month):
        key = f"{year:04d}-{month:02d}"
        months.append({"month": key, "reports": totals.get(key, 0)})
        month += 1
        if month == 13:
            month, year = 1, year + 1
    return months[-60:]


def _timeline_heatmap(series: list[dict[str, Any]]) -> dict[str, Any]:
    """Return a year-by-calendar-month view of the same source timeline."""
    years = sorted({row["month"][:4] for row in series})
    months = [f"{month:02d}" for month in range(1, 13)]
    values = {(row["month"][:4], row["month"][5:7]): int(row["reports"]) for row in series}
    return {"years": years, "months": months,
            "cells": [{"year": year, "month": month, "reports": values.get((year, month), 0)}
                      for year in years for month in months]}


def _age_years(patient: dict[str, Any]) -> float | None:
    try:
        age = float(patient.get("patientonsetage"))
        unit = str(patient.get("patientonsetageunit", ""))
        factor = {"800": 1, "801": 1 / 12, "802": 1 / 52.1429, "803": 1 / 365.25}.get(unit)
        if factor is not None and 0 <= age * factor <= 120:
            return age * factor
    except (TypeError, ValueError):
        pass
    return None


def _sample_profile(reports: list[dict[str, Any]]) -> dict[str, Any]:
    sex: dict[str, int] = {}
    age: dict[str, int] = {"0–17": 0, "18–44": 0, "45–64": 0, "65+": 0, "Not reported": 0}
    country: dict[str, int] = {}
    role: dict[str, int] = {"Primary suspect": 0, "Secondary suspect": 0, "Concomitant": 0, "Interacting": 0, "Unspecified": 0}
    serious: dict[str, int] = {"Serious": 0, "Non-serious": 0, "Not reported": 0}
    outcomes: dict[str, int] = {"Death": 0, "Hospitalization": 0, "Life-threatening": 0, "Disabling": 0, "Congenital anomaly": 0, "Other serious": 0}
    sample_events: dict[str, dict[str, int]] = {}
    sampled_dates: dict[str, int] = {}
    age_sex = {(age_band, sex_band): 0 for age_band in age for sex_band in ("Female", "Male", "Unknown", "Not reported")}
    completeness = {"Age at event": 0, "Sex": 0, "Reporter country": 0, "Received date": 0,
                    "Seriousness field": 0, "Reaction term": 0, "Drug role": 0}
    drug_record_count = 0
    valid_reports = 0
    for report in reports:
        patient = report.get("patient") or {}
        valid_reports += 1
        sex_code = str(patient.get("patientsex", ""))
        sex_name = {"1": "Male", "2": "Female", "0": "Unknown"}.get(sex_code, "Not reported")
        sex[sex_name] = sex.get(sex_name, 0) + 1
        if sex_name != "Not reported": completeness["Sex"] += 1
        years = _age_years(patient)
        age_name = "Not reported" if years is None else "0–17" if years < 18 else "18–44" if years < 45 else "45–64" if years < 65 else "65+"
        age[age_name] += 1
        if years is not None: completeness["Age at event"] += 1
        age_sex[(age_name, sex_name)] += 1
        source = report.get("primarysource") or {}
        region = str(source.get("reportercountry") or report.get("primarysourcecountry") or report.get("occurcountry") or "Not reported").strip().upper()
        country[region or "Not reported"] = country.get(region or "Not reported", 0) + 1
        if region and region != "Not reported": completeness["Reporter country"] += 1
        serious_flag = str(report.get("serious", ""))
        serious["Serious" if serious_flag == "1" else "Non-serious" if serious_flag == "2" else "Not reported"] += 1
        if serious_flag in ("1", "2"): completeness["Seriousness field"] += 1
        outcome_field_map = {
            "Death": "seriousnessdeath", "Hospitalization": "seriousnesshospitalization",
            "Life-threatening": "seriousnesslifethreatening", "Disabling": "seriousnessdisabling",
            "Congenital anomaly": "seriousnesscongenitalanomali", "Other serious": "seriousnessother",
        }
        for label, key in outcome_field_map.items():
            if str(report.get(key, "")) == "1":
                outcomes[label] += 1
        drugs = patient.get("drug", []) or []
        drug_record_count += len(drugs)
        for item in drugs:
            role_code = str(item.get("drugcharacterization", ""))
            role_name = {"1": "Primary suspect", "2": "Secondary suspect", "3": "Concomitant", "4": "Interacting"}.get(role_code, "Unspecified")
            role[role_name] += 1
            if role_name != "Unspecified": completeness["Drug role"] += 1
        date_text = _received_day(report.get("receiptdate") or report.get("receivedate"))
        if date_text:
            completeness["Received date"] += 1
            month = date_text[:7]
            sampled_dates[month] = sampled_dates.get(month, 0) + 1
        reactions = patient.get("reaction", []) or []
        if reactions: completeness["Reaction term"] += 1
        report_events = {str(reaction.get("reactionmeddrapt", "")).strip()
                         for reaction in reactions if str(reaction.get("reactionmeddrapt", "")).strip()}
        for event in report_events:
            agg = sample_events.setdefault(event, {"reports": 0, "serious": 0, "non_serious": 0, "unknown": 0})
            agg["reports"] += 1
            agg["serious"] += int(serious_flag == "1")
            agg["non_serious"] += int(serious_flag == "2")
            agg["unknown"] += int(serious_flag not in ("1", "2"))
    def buckets(values: dict[str, int]) -> list[dict[str, Any]]:
        return [{"name": key, "value": count} for key, count in sorted(values.items(), key=lambda item: (-item[1], item[0]))]
    completeness_rows = []
    for label, count in completeness.items():
        denominator = drug_record_count if label == "Drug role" else valid_reports
        completeness_rows.append({"name": label, "provided": count, "missing": max(0, denominator - count),
                                  "coverage": round(count / denominator, 4) if denominator else 0,
                                  "coverage_pct": round(100 * count / denominator, 1) if denominator else 0,
                                  "denominator": denominator})
    reaction_severity = [{"name": event, **counts} for event, counts in
                         sorted(sample_events.items(), key=lambda item: (-item[1]["reports"], item[0]))[:12]]
    return {
        "sample_size": valid_reports,
        "sex": buckets(sex), "age": buckets(age), "geography": buckets(country)[:12],
        "drug_roles": buckets(role), "seriousness": buckets(serious), "outcomes": buckets(outcomes),
        "sample_reactions": sample_events,
        "reaction_severity": reaction_severity,
        "age_sex": [{"age": age_band, "sex": sex_band, "reports": count}
                    for age_band in age for sex_band in ("Female", "Male", "Unknown", "Not reported")
                    if (count := age_sex[(age_band, sex_band)]) > 0],
        "completeness": completeness_rows,
        "sample_timeline": [{"month": key, "reports": sampled_dates[key]} for key in sorted(sampled_dates)],
    }


def _forecast(series: list[dict[str, Any]]) -> dict[str, Any]:
    points = [float(row["reports"]) for row in series]
    if len(points) < 18:
        return {"status": "insufficient_history", "note": "At least 18 consecutive monthly buckets are needed to compare a 12-month seasonal-naive baseline with a three-month forecast horizon.", "points": []}
    # Rolling-origin comparison against a seasonal-naive benchmark. Each fold
    # predicts only from observations available before that origin.
    recent = points[-36:]
    def forecasts(train: list[float]) -> dict[str, list[float]]:
        """Eight lightweight, transparent monthly count models for a 3-month horizon."""
        def mean_last(window: int) -> float:
            values = train[-window:]
            return sum(values) / len(values) if values else 0.0

        level3 = mean_last(3)
        level6 = mean_last(6)
        level12 = mean_last(12)
        prior3 = sum(train[-6:-3]) / 3 if len(train) >= 6 else level3
        slope = (level3 - prior3) / 3
        damped = [max(0.0, level3 + slope * step * (0.72 ** (step - 1))) for step in (1, 2, 3)]
        # Least-squares trend on the latest year, damped toward a nonnegative count.
        fitted = train[-12:]
        n = len(fitted)
        x_mean = (n - 1) / 2 if n else 0.0
        y_mean = sum(fitted) / n if n else 0.0
        denominator = sum((index - x_mean) ** 2 for index in range(n))
        trend_slope = (sum((index - x_mean) * (value - y_mean) for index, value in enumerate(fitted)) / denominator
                       if denominator else 0.0)
        linear = [max(0.0, y_mean + trend_slope * (n - 1 + step - x_mean)) for step in (1, 2, 3)]
        # Simple exponential smoothing, alpha fixed in advance to avoid fold leakage.
        smooth = train[0] if train else 0.0
        for value in train[1:]:
            smooth = 0.3 * value + 0.7 * smooth
        seasonal = [max(0.0, train[-12 + step - 1]) for step in (1, 2, 3)] if len(train) >= 12 else [level3] * 3
        weighted = sum((weight * value for weight, value in zip((0.2, 0.3, 0.5), train[-3:]))) if len(train) >= 3 else level3
        return {
            "Seasonal naive": seasonal,
            "Recent 3-month level": [max(0.0, level3)] * 3,
            "Recent 6-month level": [max(0.0, level6)] * 3,
            "Trailing 12-month level": [max(0.0, level12)] * 3,
            "Weighted recent level": [max(0.0, weighted)] * 3,
            "Damped trend": damped,
            "Linear trend (12-month)": linear,
            "Exponential smoothing": [max(0.0, smooth)] * 3,
        }

    model_names = list(forecasts(recent).keys())
    candidates: dict[str, list[float]] = {name: [] for name in model_names}
    calibration_errors: dict[str, list[float]] = {name: [] for name in candidates}
    interval_hits: dict[str, list[bool]] = {name: [] for name in candidates}
    fold_count = 0
    start = max(15, len(recent) - 21)
    for origin in range(start, len(recent) - 2):
        train = recent[:origin]
        actual = recent[origin:origin + 3]
        predictions = forecasts(train)
        fold_count += 1
        for name, forecast_values in predictions.items():
            prior_errors = calibration_errors[name]
            if len(prior_errors) >= 6:
                sorted_errors = sorted(prior_errors)
                q80_prior = sorted_errors[min(len(sorted_errors) - 1, math.ceil(.8 * len(sorted_errors)) - 1)]
                interval_hits[name].extend(abs(actual[i] - forecast_values[i]) <=
                                           max(q80_prior * math.sqrt(i + 1), 1.28 * math.sqrt(max(forecast_values[i], 1)))
                                           for i in range(len(actual)))
            for i, actual_value in enumerate(actual):
                error = abs(forecast_values[i] - actual_value)
                candidates[name].append(error)
                calibration_errors[name].append(error)
    model_mae = {name: sum(errors) / len(errors) for name, errors in candidates.items() if errors}
    baseline_name = "Seasonal naive" if "Seasonal naive" in model_mae else "Recent 3-month level"
    model = min(model_mae, key=model_mae.get)
    residual = model_mae[model]
    scale = (sum(abs(recent[i] - recent[i - 12]) for i in range(12, len(recent))) / max(1, len(recent) - 12)
             if len(recent) >= 15 else
             sum(abs(recent[i] - recent[i - 1]) for i in range(1, len(recent))) / max(1, len(recent) - 1))
    mase = round(residual / max(1.0, scale), 2)
    comparison = [{"name": name, "mae": round(mae, 1), "mase": round(mae / max(1.0, scale), 2),
                   "folds": fold_count, "is_baseline": name == baseline_name,
                   "interval_coverage80": round(sum(interval_hits[name]) / len(interval_hits[name]), 3) if interval_hits[name] else None,
                   "beats_baseline": name == baseline_name or mae < model_mae.get(baseline_name, mae)}
                  for name, mae in sorted(model_mae.items(), key=lambda item: item[1])]
    coverage = (sum(interval_hits[model]) / len(interval_hits[model])) if interval_hits[model] else None
    final_predictions = forecasts(recent)[model]
    final_errors = sorted(calibration_errors[model])
    q80 = final_errors[min(len(final_errors) - 1, math.ceil(.8 * len(final_errors)) - 1)] if final_errors else residual
    last_month = series[-1]["month"]
    year, month = [int(value) for value in last_month.split("-")]
    points_out = []
    for step in range(1, 4):
        next_month = month + step
        next_year = year + (next_month - 1) // 12
        next_month = ((next_month - 1) % 12) + 1
        center = max(0.0, final_predictions[step - 1])
        spread = max(q80 * math.sqrt(step), 1.28 * math.sqrt(max(center, 1.0)))
        points_out.append({"month": f"{next_year:04d}-{next_month:02d}", "forecast": round(center, 1),
                           "lower80": round(max(0.0, center - spread), 1), "upper80": round(center + spread, 1)})
    beats_baseline = model == baseline_name or residual < model_mae.get(baseline_name, residual)
    note = "Exploratory report-volume forecast; it does not estimate incidence, risk, or future clinical harm. "
    note += ("Selected model did not beat the seasonal-naive benchmark in rolling-origin backtests." if not beats_baseline
             else "Selected model matched or improved on the seasonal-naive benchmark in rolling-origin backtests.")
    return {"status": "ready", "model": model, "backtest_mae": round(residual, 1), "mase": mase,
            "interval_coverage80": round(coverage, 3) if coverage is not None else None,
            "backtest_folds": fold_count, "beats_baseline": beats_baseline,
            "models": comparison, "forecast_horizon_months": 3, "note": note, "points": points_out}


def _make_recommendations(drug_rows: list[dict[str, Any]], event_totals: dict[str, int],
                          product_total: int, global_total: int, seriousness: dict[str, int],
                          sample_events: dict[str, dict[str, int]], trend: list[dict[str, Any]]) -> list[dict[str, Any]]:
    recent = sum(item["reports"] for item in trend[-3:])
    previous = sum(item["reports"] for item in trend[-6:-3])
    growth = ((recent - previous) / previous) if previous else 0.0
    recs = []
    for row in drug_rows:
        event = row["name"]
        a = int(row.get("co_reports", 0))
        b = max(product_total - a, 0)
        event_total = max(int(event_totals.get(event, 0)), a)
        c = max(event_total - a, 0)
        d = max(global_total - a - b - c, 0)
        if min(a, b, c, d) <= 0:
            continue
        total = a + b + c + d
        prr = (a / max(1, a + b)) / (c / max(1, c + d))
        ror = (a * d) / max(1, b * c)
        chi_square = (total * (a * d - b * c) ** 2 /
                      max(1, (a + b) * (c + d) * (a + c) * (b + d)))
        se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
        lower = math.exp(math.log(max(ror, 1e-12)) - 1.96 * se)
        sample_event = sample_events.get(event, {})
        sample_n = int(sample_event.get("reports", 0))
        serious_rate = (sample_event.get("serious", 0) / sample_n) if sample_n else 0.0
        strength = min(1.0, max(0.0, math.log2(max(prr, 1)) / 4))
        confidence = 1.0 if lower > 1 else 0.0
        volume = min(1.0, math.log10(a + 1) / 3)
        severity = min(1.0, serious_rate / 0.65)
        weights = {"strength": 0.4, "confidence": 0.3, "volume": 0.2, "sample_severity": 0.1 if sample_n else 0.0}
        raw_components = {"strength": strength, "confidence": confidence, "volume": volume, "sample_severity": severity}
        active_weight = sum(weights.values())
        score_components = {name: round(100 * weights[name] * raw_components[name] / active_weight, 1)
                            for name in weights if weights[name] > 0}
        score = round(sum(score_components.values()))
        evans_flag = prr >= 2 and chi_square >= 4 and a >= 3
        action = ("Validate coding, case context, and alternative explanations" if evans_flag else
                  "Review the 2×2 table and assess stability before prioritizing" if lower > 1 else
                  "Monitor reporting volume and reassess when evidence grows")
        recs.append({"event": event, "score": score, "priority": "High" if score >= 70 else "Review" if score >= 45 else "Monitor",
                     "co_reports": a, "prr": round(prr, 2), "ror": round(ror, 2), "ror_lower95": round(lower, 2),
                     "chi_square": round(chi_square, 2), "evans_flag": evans_flag,
                     "contingency_table": {"a_drug_event": a, "b_drug_other": b,
                                            "c_other_drug_event": c, "d_other_drug_other": d},
                     "score_components": score_components, "suggested_action": action,
                     "serious_share_sample": round(serious_rate, 3), "sample_event_reports": sample_n,
                     "reasons": [f"{a:,} co-reports in {product_total:,} medicine-matched reports",
                                 f"PRR {prr:.2f}; chi-square {chi_square:.2f}; 95% ROR lower bound {lower:.2f}",
                                 f"{serious_rate:.0%} serious in the bounded {sample_n:,}-report sample" if sample_n else "Seriousness component omitted: no sampled event reports; remaining score weights renormalized"]})
    return sorted(recs, key=lambda item: (-item["score"], -item["co_reports"]))[:10]


@router.get("/analyze")
def analyze_product(drug: str = Query(min_length=2, max_length=64), refresh: bool = False) -> dict[str, Any]:
    clean = _clean_term(drug)
    cache_key = clean.lower()
    now = time.time()
    cached = LIVE_CACHE.get(cache_key)
    if cached and now - cached[0] < CACHE_SECONDS and not refresh:
        result = dict(cached[1])
        result["ai_available"] = bool(os.getenv("OPENAI_API_KEY"))
        result["cache"] = "5-minute edge-process cache"
        return result
    terms = _drug_terms(clean)
    product_query = _drug_query(terms)
    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            # Sorting every matching product report by date forces a full scan and can
            # take nearly a minute. The bounded sample is explicitly not date-sorted.
            product_future = pool.submit(_fda, {"search": product_query, "limit": 250}, label="product sample")
            reactions_future = pool.submit(_fda, {"search": product_query, "count": "patient.reaction.reactionmeddrapt.exact", "limit": 25}, label="product reactions")
            timeline_future = pool.submit(_fda, {"search": product_query, "count": "receiptdate", "limit": 120}, label="product timeline")
            global_future = pool.submit(_fda, {"limit": 1}, label="global report total")
            global_reactions_future = pool.submit(_fda, {"count": "patient.reaction.reactionmeddrapt.exact", "limit": 250}, label="global reaction baseline")
            product_payload = product_future.result()
            reactions_payload = reactions_future.result()
            timeline_payload = timeline_future.result()
            global_total_payload = global_future.result()
            global_reactions_payload = global_reactions_future.result()
        product_total = _total(product_payload)
        if not product_total:
            return {"status": "no_matches", "product": clean, "aliases_searched": terms,
                    "retrieved_at": datetime.now(timezone.utc).isoformat(), "source": "openFDA / FAERS",
                    "message": "No public FDA reports matched these product terms. Try a generic name or a known synonym."}
        reports = product_payload.get("results", [])
        profile = _sample_profile(reports)
        trend = _timeseries(timeline_payload)
        drug_reactions = _count_rows(reactions_payload)
        global_reactions = {row["name"]: row["value"] for row in _count_rows(global_reactions_payload)}
        global_total = _total(global_total_payload)
        event_totals = {row["name"]: row["value"] for row in _count_rows(global_reactions_payload)}
        for row in drug_reactions:
            row["co_reports"] = row["value"]
        recommendations = _make_recommendations(drug_reactions, event_totals, product_total, global_total,
                                                 profile["seriousness"], profile["sample_reactions"], trend)
        forecast = _forecast(trend)
        signal_rows = [{"name": item["event"], "reports": item["co_reports"], "prr": item["prr"], "ror": item["ror"], "ror_lower95": item["ror_lower95"], "score": item["score"]}
                       for item in recommendations]
        result = {
            "status": "ready", "product": clean, "aliases_searched": terms, "source": "openFDA / FAERS",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "ai_available": bool(os.getenv("OPENAI_API_KEY")),
            "source_updated_through": product_payload.get("meta", {}).get("last_updated"),
            "source_note": "FDA FAERS public reports; openFDA updates quarterly and may lag. Spontaneous reports do not establish causality.",
            "report_count": product_total, "global_report_count": global_total,
            "sample_size": profile["sample_size"], "sample_limit": 250,
            "sample_basis": "Bounded report sample returned by openFDA without a date sort; sample-derived demographic and seriousness distributions are not population estimates.",
            "top_reactions": [{"name": row["name"], "value": row["value"], "co_reports": row.get("co_reports", row["value"])} for row in drug_reactions[:20]],
            "signal_map": signal_rows,
            "timeline": trend,
            "timeline_heatmap": _timeline_heatmap(trend),
            "profile": profile,
            "recommendations": recommendations,
            "forecast": forecast,
            "cache": "fresh public API response",
        }
        LIVE_CACHE[cache_key] = (now, result)
        if len(LIVE_CACHE) > 64:
            oldest = min(LIVE_CACHE, key=lambda key: LIVE_CACHE[key][0])
            LIVE_CACHE.pop(oldest, None)
        return result
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="Live intelligence could not be assembled. Refresh once or try a different medicine.") from error


class AIAnalysisRequest(BaseModel):
    product: str = Field(min_length=2, max_length=64)
    evidence: dict[str, Any]


@router.post("/ai-analyzer")
def ai_analyzer(payload: AIAnalysisRequest) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=424, detail="AI Analyzer is ready in the product but needs an OPENAI_API_KEY configured in the Vercel project environment.")
    product = _clean_term(payload.product)
    evidence = json.dumps(payload.evidence, ensure_ascii=True, separators=(",", ":"))[:18000]
    model = os.getenv("OPENAI_MODEL", "gpt-6-luna")
    instructions = (
        "You are a pharmacovigilance evidence analyst. Analyze only the supplied aggregate public FAERS evidence. "
        "Do not infer causality, incidence, patient risk, or medical advice. Separate observations from hypotheses. "
        "Name small-sample, reporting, confounding, duplicate, and quarterly-lag limits where relevant. "
        "Cite each numerical claim by its matching input field. Return concise markdown sections: Signal readout, "
        "What deserves review, Uncertainty, Next validation steps. If evidence is weak or insufficient, say so plainly."
    )
    body = json.dumps({"model": model, "instructions": instructions,
                       "input": f"Medicine: {product}. Aggregate evidence JSON (no patient narrative or identifiers): {evidence}",
                       "max_output_tokens": 650, "store": False}).encode("utf-8")
    request = urllib.request.Request("https://api.openai.com/v1/responses", data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            data = json.loads(response.read().decode("utf-8"))
        answer = data.get("output_text")
        if not answer:
            answer = "\n".join(part.get("text", "") for item in data.get("output", []) for part in item.get("content", []) if part.get("type") == "output_text")
        if not answer:
            raise ValueError("Model returned no text.")
        return {"status": "ready", "model": model, "analysis": answer,
                "notice": "AI-generated evidence summary; verify all findings against the displayed source data. Not a causality assessment or medical advice."}
    except urllib.error.HTTPError as error:
        raise HTTPException(status_code=502, detail="The configured AI provider rejected the request. Check the Vercel secret and model access.") from error
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as error:
        raise HTTPException(status_code=503, detail="AI analysis is temporarily unavailable. Your underlying evidence dashboard remains available.") from error
