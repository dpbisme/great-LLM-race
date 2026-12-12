#!/usr/bin/env python3
"""
validate_metrics.py
Validates the data integrity, formatting, and boundary constraints
of llm_comprehensive_metrics.csv.
"""

import csv
import sys
from datetime import datetime
from pathlib import Path

EXPECTED_COLUMNS = [
    "family", "model_version", "release_date", "access", "params_b",
    "developer", "gpqa", "swe_bench", "arena_elo", "cost_per_m",
    "tokens_per_sec", "mmlu_pro", "tokens_per_dollar", "mmlu", "coding",
    "aime_2024", "context_k", "active_params_b", "math_500", "genebench_pro",
    "hle", "frontier_math", "terminal_bench", "aa_index", "biobench"
]

VALID_FAMILIES = {
    "GPT", "Claude", "Gemini", "Llama", "Mistral", "Qwen", "DeepSeek", "Grok"
}

VALID_ACCESS = {"Closed", "Open Weight"}

PERCENT_BENCHMARKS = [
    "gpqa", "swe_bench", "mmlu_pro", "mmlu", "coding", "aime_2024", "math_500"
]

# Modern benchmarks where older/unevaluated models legitimately have true null (blank) values
NULLABLE_PERCENT_BENCHMARKS = [
    "genebench_pro", "hle", "frontier_math", "terminal_bench", "biobench"
]

# Nullable composite index metrics (e.g., Artificial Analysis Intelligence Index, 0-150)
NULLABLE_INDEX_BENCHMARKS = {
    "aa_index": (0.0, 150.0)
}


def validate_csv(file_path="llm_comprehensive_metrics.csv"):
    path = Path(file_path)
    if not path.exists():
        print(f"❌ Error: {file_path} not found.")
        return False

    errors = []
    warnings = []

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames

        # Check required columns
        missing_cols = [c for c in EXPECTED_COLUMNS if c not in headers]
        if missing_cols:
            errors.append(f"Missing required columns: {missing_cols}")

        rows = list(reader)

    if not rows:
        errors.append("Dataset is empty.")
        return False

    print(f"🔍 Validating {len(rows)} model milestone entries in {file_path}...")

    for i, row in enumerate(rows, start=2):
        name = row.get("model_version", f"Row {i}")

        # 1. Family validation
        fam = row.get("family", "")
        if fam not in VALID_FAMILIES:
            errors.append(f"Row {i} ({name}): Invalid family '{fam}'. Allowed: {sorted(VALID_FAMILIES)}")

        # 2. Access validation
        acc = row.get("access", "")
        if acc not in VALID_ACCESS:
            errors.append(f"Row {i} ({name}): Invalid access '{acc}'. Allowed: {VALID_ACCESS}")

        # 3. Date validation
        date_str = row.get("release_date", "")
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d")
            if d.year < 2020 or d.year > 2030:
                warnings.append(f"Row {i} ({name}): Release year {d.year} is outside normal bounds (2020-2030).")
        except ValueError:
            errors.append(f"Row {i} ({name}): Invalid date format '{date_str}', expected YYYY-MM-DD.")

        # 4. Percentage benchmark bounds [0, 100]
        for bm in PERCENT_BENCHMARKS:
            val_str = row.get(bm, "")
            try:
                val = float(val_str)
                if not (0.0 <= val <= 100.0):
                    errors.append(f"Row {i} ({name}): Benchmark '{bm}' score {val} out of range [0, 100].")
            except ValueError:
                errors.append(f"Row {i} ({name}): Non-numeric value '{val_str}' for benchmark '{bm}'.")

        # 4b. Nullable percentage benchmark bounds [0, 100] (blank / NA allowed)
        for bm in NULLABLE_PERCENT_BENCHMARKS:
            val_str = (row.get(bm) or "").strip()
            if val_str == "" or val_str.upper() in {"NA", "NULL", "NONE"}:
                continue
            try:
                val = float(val_str)
                if not (0.0 <= val <= 100.0):
                    errors.append(f"Row {i} ({name}): Nullable benchmark '{bm}' score {val} out of range [0, 100].")
            except ValueError:
                errors.append(f"Row {i} ({name}): Non-numeric value '{val_str}' for nullable benchmark '{bm}'.")

        # 4c. Nullable composite index bounds (blank / NA allowed)
        for bm, (lo, hi) in NULLABLE_INDEX_BENCHMARKS.items():
            val_str = (row.get(bm) or "").strip()
            if val_str == "" or val_str.upper() in {"NA", "NULL", "NONE"}:
                continue
            try:
                val = float(val_str)
                if not (lo <= val <= hi):
                    errors.append(f"Row {i} ({name}): Index '{bm}' score {val} out of range [{lo}, {hi}].")
            except ValueError:
                errors.append(f"Row {i} ({name}): Non-numeric value '{val_str}' for index '{bm}'.")

        # 5. Arena Elo bounds [800, 2000]
        try:
            elo = float(row.get("arena_elo", 0))
            if not (800 <= elo <= 2000):
                errors.append(f"Row {i} ({name}): Chatbot Arena Elo {elo} out of reasonable range [800, 2000].")
        except ValueError:
            errors.append(f"Row {i} ({name}): Non-numeric arena_elo.")

        # 6. Cost & Reciprocal Tokens per Dollar
        try:
            cost = float(row.get("cost_per_m", 0))
            tok_per_dollar = float(row.get("tokens_per_dollar", 0))
            if cost <= 0:
                errors.append(f"Row {i} ({name}): Cost per 1M tokens must be > 0.")
            else:
                expected_tpd = 1_000_000.0 / cost
                rel_diff = abs(tok_per_dollar - expected_tpd) / expected_tpd
                if rel_diff > 0.05:  # more than 5% disparity
                    warnings.append(f"Row {i} ({name}): tokens_per_dollar ({tok_per_dollar:.0f}) differs from reciprocal 1M/cost ({expected_tpd:.0f}).")
        except ValueError:
            errors.append(f"Row {i} ({name}): Non-numeric cost_per_m or tokens_per_dollar.")

        # 7. Hardware Throughput & Architecture
        try:
            speed = float(row.get("tokens_per_sec", 0))
            if speed < 5:
                warnings.append(f"Row {i} ({name}): Generation speed {speed} tok/s is unusually low.")
        except ValueError:
            errors.append(f"Row {i} ({name}): Non-numeric tokens_per_sec.")

        try:
            ctx = float(row.get("context_k", 0))
            if ctx < 1:
                errors.append(f"Row {i} ({name}): Context length {ctx}k is invalid (< 1k).")
        except ValueError:
            errors.append(f"Row {i} ({name}): Non-numeric context_k.")

    # Summary
    if warnings:
        print(f"⚠️  {len(warnings)} Warnings:")
        for w in warnings[:10]:
            print(f"   • {w}")
        if len(warnings) > 10:
            print(f"   ... and {len(warnings) - 10} more warnings.")

    if errors:
        print(f"❌ {len(errors)} Errors found:")
        for e in errors[:15]:
            print(f"   • {e}")
        return False

    print("✅ All data integrity checks PASSED! Dataset is healthy and ready for deployment.")
    return True


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "llm_comprehensive_metrics.csv"
    success = validate_csv(target)
    sys.exit(0 if success else 1)
