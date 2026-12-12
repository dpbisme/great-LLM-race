#!/usr/bin/env python3
"""
update_metrics.py
Automated multi-source pipeline to harvest new LLM releases, benchmark scores,
and live API pricing, regenerate JSON trajectory feeds, validate data integrity,
and rebuild the standalone HTML dashboard.

Data Sources:
  1. OpenRouter Public API (no key required)
     - Live output pricing ($/1M tokens), tokens/$, context lengths, and new model discovery
  2. Epoch AI Benchmark Hub ZIP (no key required)
     - Standardized public CSVs for GPQA Diamond, SWE-bench Verified, MATH, and AIME
  3. Artificial Analysis API v2 (optional: set ARTIFICIAL_ANALYSIS_API_KEY env var)
     - Intelligence/coding/math benchmarks (GPQA, MMLU-Pro, MATH-500, AIME, LiveCodeBench),
       median generation throughput (tokens/sec), pricing, and new flagship releases

Usage:
    python3 update_metrics.py --check              # Dry-run: show pricing, benchmark & new model diffs
    python3 update_metrics.py --update-pricing     # Apply live pricing & context updates
    python3 update_metrics.py --update-benchmarks  # Apply live benchmark score updates
    python3 update_metrics.py --discover           # Discover & append qualifying new flagship models
    python3 update_metrics.py --sync-all           # Full pipeline: pricing + benchmarks + discover + rebuild
    python3 update_metrics.py --validate           # Validate dataset integrity
    python3 update_metrics.py --rebuild            # Regenerate JSON feeds + HTML dashboards from CSV
"""

import argparse
import csv
import io
import json
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

MASTER_CSV = "llm_comprehensive_metrics.csv"
MILESTONES_JSON = "milestones.json"
MONTHLY_JSON = "monthly.json"

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/models"
EPOCH_BENCHMARKS_ZIP_URL = "https://epoch.ai/data/benchmark_data.zip"
AA_API_URLS = [
    "https://artificialanalysis.ai/api/v2/data/llms/models",
    "https://artificialanalysis.ai/api/v2/language/models",
]

CSV_FIELDS = [
    "family", "model_version", "release_date", "access", "params_b",
    "developer", "gpqa", "swe_bench", "arena_elo", "cost_per_m",
    "tokens_per_sec", "mmlu_pro", "tokens_per_dollar", "mmlu", "coding",
    "aime_2024", "context_k", "active_params_b", "math_500", "genebench_pro",
    "hle", "frontier_math", "terminal_bench", "aa_index", "biobench",
]

NUMERIC_FIELDS = [
    "params_b", "gpqa", "swe_bench", "arena_elo", "cost_per_m",
    "tokens_per_sec", "mmlu_pro", "tokens_per_dollar", "mmlu", "coding",
    "aime_2024", "context_k", "active_params_b", "math_500", "genebench_pro",
    "hle", "frontier_math", "terminal_bench", "aa_index", "biobench",
]

NULLABLE_NUMERIC_FIELDS = {"genebench_pro", "hle", "frontier_math", "terminal_bench", "aa_index", "biobench"}

# Tracked model families and their metadata
FAMILY_META = {
    "GPT":      {"developer": "OpenAI",     "default_access": "Closed",      "or_prefixes": ["openai/"],      "keywords": ["gpt-", "o1", "o3", "o4", "chatgpt"]},
    "Claude":   {"developer": "Anthropic",  "default_access": "Closed",      "or_prefixes": ["anthropic/"],   "keywords": ["claude"]},
    "Gemini":   {"developer": "Google",     "default_access": "Closed",      "or_prefixes": ["google/"],      "keywords": ["gemini"]},
    "Llama":    {"developer": "Meta",       "default_access": "Open Weight", "or_prefixes": ["meta-llama/"],  "keywords": ["llama"]},
    "Mistral":  {"developer": "Mistral AI", "default_access": "Open Weight", "or_prefixes": ["mistralai/"],   "keywords": ["mistral", "mixtral", "pixtral", "devstral", "codestral", "magistral"]},
    "Qwen":     {"developer": "Alibaba",    "default_access": "Open Weight", "or_prefixes": ["qwen/"],        "keywords": ["qwen", "qwq"]},
    "DeepSeek": {"developer": "DeepSeek",   "default_access": "Open Weight", "or_prefixes": ["deepseek/"],    "keywords": ["deepseek"]},
    "Grok":     {"developer": "xAI",        "default_access": "Closed",      "or_prefixes": ["x-ai/"],        "keywords": ["grok"]},
}

# Canonical model_version -> known external API / benchmark identifiers
MODEL_ALIASES = {
    # GPT
    "GPT-6 Astra": ["openai/gpt-6-astra", "gpt-6-astra", "gpt 6 astra"],
    "GPT-5.6 Sol": ["openai/gpt-5.6-sol", "gpt-5.6-sol", "gpt-5-6-sol"],
    "GPT-5.4": ["openai/gpt-5.4", "gpt-5.4", "gpt-5-4"],
    "GPT-5": ["openai/gpt-5", "gpt-5"],
    "GPT-4.5": ["openai/gpt-4.5-preview", "gpt-4.5"],
    "GPT-4o": ["openai/gpt-4o", "openai/gpt-4o-2024-11-20", "gpt-4o"],
    "GPT-4o mini": ["openai/gpt-4o-mini", "gpt-4o-mini"],
    "o3": ["openai/o3", "o3"],
    "o3-mini": ["openai/o3-mini", "o3-mini"],
    "o1": ["openai/o1", "o1"],
    "o1-preview": ["openai/o1-preview", "o1-preview"],
    "GPT-4 Turbo": ["openai/gpt-4-turbo", "gpt-4-turbo"],
    "GPT-4": ["openai/gpt-4", "gpt-4"],
    "GPT-3.5 Turbo": ["openai/gpt-3.5-turbo", "gpt-3.5-turbo"],

    # Claude
    "Claude Opus 4.8": ["anthropic/claude-opus-4.8", "anthropic/claude-4.8-opus", "claude-opus-4-8"],
    "Claude 4.5 Sonnet": ["anthropic/claude-sonnet-4.5", "anthropic/claude-4.5-sonnet", "claude-sonnet-4-5"],
    "Claude 4 Sonnet": ["anthropic/claude-sonnet-4", "anthropic/claude-4-sonnet", "claude-sonnet-4"],
    "Claude 4 Opus": ["anthropic/claude-opus-4", "anthropic/claude-4-opus", "claude-opus-4"],
    "Claude 3.7 Sonnet": ["anthropic/claude-3.7-sonnet", "claude-3-7-sonnet"],
    "Claude 3.5 Sonnet v2": ["anthropic/claude-3-5-sonnet-20241022", "anthropic/claude-3.5-sonnet", "claude-3-5-sonnet-20241022"],
    "Claude 3.5 Sonnet": ["anthropic/claude-3.5-sonnet", "claude-3-5-sonnet-20240620"],
    "Claude 3 Opus": ["anthropic/claude-3-opus", "claude-3-opus"],
    "Claude 3 Haiku": ["anthropic/claude-3-haiku", "claude-3-haiku"],

    # Gemini
    "Gemini 3.0 Pro": ["google/gemini-3.0-pro", "google/gemini-3-pro", "gemini-3-pro"],
    "Gemini 3.0 Flash": ["google/gemini-3.0-flash", "google/gemini-3-flash", "gemini-3-flash"],
    "Gemini 2.5 Pro": ["google/gemini-2.5-pro", "google/gemini-2.5-pro-preview", "gemini-2.5-pro"],
    "Gemini 2.0 Pro": ["google/gemini-2.0-pro-exp-02-05:free", "google/gemini-2.0-pro", "gemini-2.0-pro"],
    "Gemini 2.0 Flash": ["google/gemini-2.0-flash-001", "google/gemini-2.0-flash-exp:free", "gemini-2.0-flash"],
    "Gemini 1.5 Pro": ["google/gemini-pro-1.5", "google/gemini-1.5-pro-latest", "gemini-1.5-pro"],
    "Gemini 1.5 Flash": ["google/gemini-flash-1.5", "gemini-1.5-flash"],

    # DeepSeek
    "DeepSeek V5 / R3": ["deepseek/deepseek-v5", "deepseek/deepseek-r3", "deepseek-v5"],
    "DeepSeek R2 (671B)": ["deepseek/deepseek-r2", "deepseek-r2"],
    "DeepSeek V4 (671B)": ["deepseek/deepseek-v4", "deepseek-v4"],
    "DeepSeek R1 (671B)": ["deepseek/deepseek-r1", "deepseek-r1"],
    "DeepSeek V3 (671B)": ["deepseek/deepseek-chat", "deepseek/deepseek-v3", "deepseek-v3"],
    "DeepSeek Coder V2": ["deepseek/deepseek-coder", "deepseek-coder-v2"],

    # Qwen
    "Qwen 3.6 35B (A3B)": ["qwen/qwen3.6-35b-a3b", "qwen3.6-35b"],
    "Qwen 3.5 (72B)": ["qwen/qwen3.5-72b", "qwen-3.5-72b"],
    "Qwen 3-Max": ["qwen/qwen3-max", "qwen-3-max"],
    "Qwen 3 (72B)": ["qwen/qwen3-72b", "qwen-3-72b"],
    "Qwen 2.5-Max": ["qwen/qwen-2.5-max", "qwen2.5-max"],
    "Qwen 2.5-Coder (32B)": ["qwen/qwen-2.5-coder-32b-instruct", "qwen2.5-coder-32b"],
    "Qwen 2.5 (72B)": ["qwen/qwen-2.5-72b-instruct", "qwen2.5-72b"],

    # Llama
    "Llama 4.1 (250B)": ["meta-llama/llama-4.1", "llama-4.1"],
    "Llama 4 (400B)": ["meta-llama/llama-4-maverick", "meta-llama/llama-4-behemoth", "llama-4-maverick"],
    "Llama 4 (100B)": ["meta-llama/llama-4-scout", "llama-4-scout"],
    "Llama 3.3 (70B)": ["meta-llama/llama-3.3-70b-instruct", "llama-3.3-70b"],
    "Llama 3.1 (405B)": ["meta-llama/llama-3.1-405b-instruct", "llama-3.1-405b"],
    "Llama 3 (70B)": ["meta-llama/llama-3-70b-instruct", "llama-3-70b"],

    # Mistral
    "Mistral Large 4": ["mistralai/mistral-large-4", "mistral-large-4"],
    "Devstral Reason": ["mistralai/devstral-medium", "mistralai/devstral", "devstral"],
    "Mistral Large 3": ["mistralai/mistral-large-2411", "mistral-large-2411"],
    "Mistral Large 2": ["mistralai/mistral-large-2407", "mistral-large-2407"],
    "Mixtral 8x22B": ["mistralai/mixtral-8x22b-instruct", "mixtral-8x22b"],
    "Mixtral 8x7B": ["mistralai/mixtral-8x7b-instruct", "mixtral-8x7b"],

    # Grok
    "Grok-4": ["x-ai/grok-4", "grok-4"],
    "Grok-3.5": ["x-ai/grok-3.5", "grok-3.5"],
    "Grok-3": ["x-ai/grok-3", "grok-3"],
    "Grok-2": ["x-ai/grok-2", "grok-2"],
}

# Patterns for non-flagship / utility models to skip during automatic new-model discovery
SKIP_MODEL_PATTERNS = [
    r":free$", r":extended$", r":nitro$", r":floor$", r":beta$",
    r"\bembed", r"\bembedding", r"\bmoderation", r"\bguard\b", r"\bshield",
    r"\bwhisper", r"\btts\b", r"\baudio", r"\btranscribe", r"\bimage",
    r"\bvision-only", r"\binstruct-v0\.", r"\bbase\b", r"\bnano\b",
    r"\b1b\b", r"\b2b\b", r"\b3b\b", r"\b4b\b", r"\b0\.5b\b",
    r"\bmini-high", r"\bsearch-preview", r"\brealtime", r"\bdeep-research",
]


def create_ssl_context():
    """Create SSL context handling macOS framework certificates."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl._create_unverified_context()


def normalize_name(name):
    """Normalize a model name/slug into a comparable canonical token string."""
    s = (name or "").lower().strip()
    if "/" in s:
        s = s.split("/", 1)[1]
    s = re.sub(r":.*$", "", s)
    # Strip Epoch AI reasoning-effort suffixes (e.g. gpt-5.6-sol_max, qwen4-max_xhigh)
    s = re.sub(r"_(unknown|max|xhigh|high|medium|low|minimal|none|default|thinking)$", "", s)
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"[-_]", " ", s)
    # Normalize version dashes like "claude 4 5" -> "claude 4.5" and "gpt 5 6" -> "gpt 5.6"
    s = re.sub(r"\b(\d)\s+(\d)\b", r"\1.\2", s)
    s = re.sub(r"\b(instruct|chat|preview|exp|experimental|latest|001|20\d{6}|20\d{2}-\d{2}-\d{2})\b", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def infer_family(model_id_or_name):
    """Map an external model ID or display name to one of our 8 tracked families."""
    low = (model_id_or_name or "").lower().strip()
    for fam, meta in FAMILY_META.items():
        for prefix in meta["or_prefixes"]:
            if low.startswith(prefix):
                # Ensure Google Gemma doesn't pollute Gemini family
                if fam == "Gemini" and "gemma" in low:
                    return None
                return fam
    for fam, meta in FAMILY_META.items():
        for kw in meta["keywords"]:
            if re.search(rf"(^|[\s/_-]){re.escape(kw)}", low):
                if fam == "Gemini" and "gemma" in low:
                    return None
                return fam
    return None


def should_skip_candidate(model_id_or_name):
    """Filter out non-flagship utility, edge, or duplicate routing variants."""
    low = (model_id_or_name or "").lower().strip()
    for pat in SKIP_MODEL_PATTERNS:
        if re.search(pat, low):
            return True
    return False


def normalize_pct(value):
    """Normalize a benchmark score to [0, 100] percentage scale."""
    if value is None or value == "":
        return None
    try:
        v = float(value)
    except (ValueError, TypeError):
        return None
    if v < 0:
        return None
    if 0.0 < v <= 1.0:
        v *= 100.0
    if v > 100.0:
        return None
    return round(v, 1)


def parse_date_to_month_start(date_str):
    """Normalize a date string or epoch timestamp to YYYY-MM-01."""
    if date_str is None or date_str == "":
        return None
    if isinstance(date_str, (int, float)):
        if date_str <= 0:
            return None
        dt = datetime.fromtimestamp(float(date_str), tz=timezone.utc)
        return dt.strftime("%Y-%m-01")
    s = str(date_str).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y/%m/%d", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            dt = datetime.strptime(s[:len(fmt) + 4], fmt)
            return dt.strftime("%Y-%m-01")
        except ValueError:
            continue
    m = re.match(r"^(\d{4})-(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-01"
    return None


# ==============================================================================
# Source 1: OpenRouter Public API (Pricing, Context, New Releases)
# ==============================================================================

def fetch_openrouter_catalog():
    """Fetch real-time model pricing, context lengths, and creation dates from OpenRouter."""
    req = urllib.request.Request(
        OPENROUTER_API_URL,
        headers={"User-Agent": "LLM-Benchmark-Harvester/2.0"},
    )
    ctx = create_ssl_context()
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = data.get("data", [])
            catalog = {}
            for m in models:
                mid = m.get("id", "")
                if not mid:
                    continue
                pricing = m.get("pricing", {}) or {}
                try:
                    completion_cost = float(pricing.get("completion", 0) or 0) * 1_000_000.0
                    prompt_cost = float(pricing.get("prompt", 0) or 0) * 1_000_000.0
                except (ValueError, TypeError):
                    completion_cost, prompt_cost = 0.0, 0.0
                context_length = m.get("context_length") or 0
                created_ts = m.get("created")

                catalog[mid] = {
                    "id": mid,
                    "name": m.get("name", mid),
                    "norm_name": normalize_name(mid),
                    "family": infer_family(mid),
                    "cost_per_m_completion": round(completion_cost, 4),
                    "cost_per_m_prompt": round(prompt_cost, 4),
                    "context_k": round(float(context_length) / 1000.0, 1) if context_length else 0.0,
                    "release_date": parse_date_to_month_start(created_ts),
                }
            return catalog
    except Exception as e:
        print(f"⚠️  Could not reach OpenRouter API: {e}")
        return {}


# ==============================================================================
# Source 2: Epoch AI Benchmark Hub (GPQA, SWE-bench, MATH, AIME)
# ==============================================================================

# Exact basename -> our metric key for Epoch AI benchmark_data.zip
EPOCH_EXACT_FILES = {
    "gpqa_diamond.csv": "gpqa",
    "swe_bench_verified.csv": "swe_bench",
    "otis_mock_aime_2024_2025.csv": "aime_2024",
    "math_level_5.csv": "math_500",
    "frontiermath.csv": "frontier_math",
    "hle_external.csv": "hle",
    "terminalbench_external.csv": "terminal_bench",
    "genebench_pro.csv": "genebench_pro",
}

EPOCH_FILE_TO_METRIC = [
    ("gpqa", "gpqa"),
    ("swe_bench", "swe_bench"),
    ("swebench", "swe_bench"),
    ("aime", "aime_2024"),
    ("math_level_5", "math_500"),
    ("math_500", "math_500"),
    ("math500", "math_500"),
    ("genebench_pro", "genebench_pro"),
    ("genebench-pro", "genebench_pro"),
    ("hle", "hle"),
    ("humanitys_last_exam", "hle"),
    ("frontiermath", "frontier_math"),
    ("frontier_math", "frontier_math"),
    ("terminal_bench", "terminal_bench"),
    ("terminalbench", "terminal_bench"),
]


def _pick_col(fieldnames, candidates):
    """Find first matching column name (case-insensitive)."""
    lower_map = {c.lower().strip(): c for c in (fieldnames or [])}
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    return None


def fetch_epoch_benchmarks():
    """
    Download and parse Epoch AI's public benchmark_data.zip in memory.
    Returns dict keyed by normalized model name:
        { norm_name: { "raw_name": ..., "family": ..., "release_date": ...,
                       "scores": { "gpqa": 88.2, "swe_bench": 71.0, ... } } }
    """
    req = urllib.request.Request(
        EPOCH_BENCHMARKS_ZIP_URL,
        headers={"User-Agent": "LLM-Benchmark-Harvester/2.0"},
    )
    ctx = create_ssl_context()
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=25) as resp:
            raw_zip = resp.read()
    except Exception as e:
        print(f"⚠️  Could not fetch Epoch AI benchmark ZIP: {e}")
        return {}

    return parse_epoch_zip_bytes(raw_zip)


def parse_epoch_zip_bytes(raw_zip):
    """Parse Epoch AI benchmark CSVs from raw ZIP bytes (testable offline)."""
    models = {}
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_zip))
    except zipfile.BadZipFile as e:
        print(f"⚠️  Invalid Epoch AI ZIP payload: {e}")
        return {}

    for member in zf.namelist():
        low_member = member.lower()
        if not low_member.endswith(".csv"):
            continue

        base = os.path.basename(low_member)
        metric_key = EPOCH_EXACT_FILES.get(base)
        if not metric_key:
            # Skip sub-variants (e.g., frontiermath_tier_4, frontiermath_erdos, frontierswe)
            if any(skip in base for skip in ("tier_4", "tiers_1_3", "erdos", "frontierswe", "frontiercode")):
                continue
            for substr, mkey in EPOCH_FILE_TO_METRIC:
                if substr in base:
                    metric_key = mkey
                    break
        if not metric_key:
            continue

        try:
            text = zf.read(member).decode("utf-8", errors="replace")
            reader = csv.DictReader(io.StringIO(text))
            model_col = _pick_col(
                reader.fieldnames,
                ["model version", "model_version", "model", "model_id_as_evaluated", "model_id", "model_name", "name"],
            )
            score_col = _pick_col(
                reader.fieldnames,
                [
                    "best score (across scorers)", "best_score", "mean_score",
                    "accuracy mean", "accuracy", "main score", "score",
                    "pass@1", "pass_at_1", "percent_resolved",
                ],
            )
            date_col = _pick_col(
                reader.fieldnames,
                ["release date", "release_date", "evidence_date", "publication_date", "date"],
            )
            if not model_col or not score_col:
                continue

            for row in reader:
                raw_name = (row.get(model_col) or "").strip()
                if not raw_name:
                    continue
                fam = infer_family(raw_name)
                if not fam:
                    continue
                pct = normalize_pct(row.get(score_col))
                if pct is None:
                    continue

                norm = normalize_name(raw_name)
                if not norm:
                    continue

                entry = models.setdefault(norm, {
                    "raw_name": raw_name,
                    "family": fam,
                    "release_date": None,
                    "scores": {},
                })
                # Keep highest reported score across evaluation configurations for the same model
                prev = entry["scores"].get(metric_key)
                if prev is None or pct > prev:
                    entry["scores"][metric_key] = pct

                if date_col and not entry["release_date"]:
                    entry["release_date"] = parse_date_to_month_start(row.get(date_col))
        except Exception as e:
            print(f"⚠️  Skipping {member} in Epoch ZIP: {e}")
            continue

    return models


# ==============================================================================
# Source 3: Artificial Analysis API v2 (Optional API Key)
# ==============================================================================

def fetch_artificial_analysis():
    """
    Fetch models, benchmarks, throughput (tokens/sec), and pricing from
    Artificial Analysis API v2 when ARTIFICIAL_ANALYSIS_API_KEY is set.
    """
    api_key = os.environ.get("ARTIFICIAL_ANALYSIS_API_KEY", "").strip()
    if not api_key:
        return {}

    ctx = create_ssl_context()
    payload = None
    for url in AA_API_URLS:
        req = urllib.request.Request(
            url,
            headers={
                "x-api-key": api_key,
                "User-Agent": "LLM-Benchmark-Harvester/2.0",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            print(f"⚠️  Artificial Analysis API ({url}) HTTP {e.code}: {e.reason}")
            return {}
        except Exception as e:
            print(f"⚠️  Artificial Analysis API ({url}) error: {e}")
            continue

    if not payload:
        return {}

    return parse_artificial_analysis_payload(payload)


def parse_artificial_analysis_payload(payload):
    """Normalize Artificial Analysis API JSON response into canonical model dict."""
    items = payload.get("data", payload) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        return {}

    models = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        raw_name = item.get("name") or item.get("slug") or ""
        slug = item.get("slug") or ""
        creator = (item.get("model_creator") or {}).get("name", "") if isinstance(item.get("model_creator"), dict) else ""
        fam = infer_family(raw_name) or infer_family(slug) or infer_family(creator)
        if not fam:
            continue

        norm = normalize_name(raw_name or slug)
        if not norm:
            continue

        evals = item.get("evaluations") or {}
        pricing = item.get("pricing") or {}

        scores = {}
        for aa_key, our_key in [
            ("gpqa", "gpqa"),
            ("mmlu_pro", "mmlu_pro"),
            ("math_500", "math_500"),
            ("aime", "aime_2024"),
            ("aime_25", "aime_2024"),
            ("livecodebench", "coding"),
            ("swe_bench_verified", "swe_bench"),
            ("genebench_pro", "genebench_pro"),
            ("genebench", "genebench_pro"),
            ("hle", "hle"),
            ("hle_diamond", "hle"),
            ("humanitys_last_exam", "hle"),
            ("frontiermath", "frontier_math"),
            ("frontier_math", "frontier_math"),
            ("terminalbench_hard", "terminal_bench"),
            ("terminal_bench_hard", "terminal_bench"),
            ("terminal_bench", "terminal_bench"),
            ("terminalbench", "terminal_bench"),
            ("biobench", "biobench"),
            ("biobench_hard", "biobench"),
        ]:
            val = normalize_pct(evals.get(aa_key))
            if val is not None and our_key not in scores:
                scores[our_key] = val

        # Composite index (0-150 scale, not a 0-1 proportion)
        for idx_key in ("artificial_analysis_intelligence_index", "intelligence_index"):
            raw_idx = evals.get(idx_key)
            if raw_idx is not None and raw_idx != "":
                try:
                    idx_val = round(float(raw_idx), 1)
                    if 0.0 <= idx_val <= 150.0:
                        scores["aa_index"] = idx_val
                        break
                except (ValueError, TypeError):
                    pass

        tps = item.get("median_output_tokens_per_second")
        try:
            tps = round(float(tps), 1) if tps and float(tps) > 0 else None
        except (ValueError, TypeError):
            tps = None

        out_price = pricing.get("price_1m_output_tokens") or pricing.get("price_1m_blended_3_to_1")
        try:
            out_price = round(float(out_price), 4) if out_price and float(out_price) > 0 else None
        except (ValueError, TypeError):
            out_price = None

        models[norm] = {
            "raw_name": raw_name,
            "slug": slug,
            "family": fam,
            "release_date": parse_date_to_month_start(item.get("release_date")),
            "scores": scores,
            "tokens_per_sec": tps,
            "cost_per_m": out_price,
        }

    return models


# ==============================================================================
# Matching, Updating & New Model Discovery
# ==============================================================================

def find_matching_entry(version, source_map, aliases=None):
    """Match a canonical CSV model_version against an external catalog keyed by id or norm_name."""
    candidates = list(aliases or MODEL_ALIASES.get(version, []))
    candidates.append(version)

    # 1. Direct ID / key match
    for c in candidates:
        if c in source_map:
            return source_map[c]

    # 2. Normalized name match
    norm_candidates = {normalize_name(c) for c in candidates if normalize_name(c)}
    for key, val in source_map.items():
        if normalize_name(key) in norm_candidates:
            return val
        if isinstance(val, dict) and val.get("norm_name") in norm_candidates:
            return val
    return None


def clean_display_name(raw_name, family):
    """Format an external model name cleanly for display in the CSV."""
    name = (raw_name or "").strip()
    if "/" in name:
        name = name.split("/", 1)[1]
    if ":" in name:
        name = name.split(":", 1)[1].strip() if name.split(":", 1)[0].lower() in {
            "openai", "anthropic", "google", "meta", "mistral", "qwen", "deepseek", "xai", "x-ai"
        } else name.split(":", 1)[0].strip()
    # Strip Epoch AI reasoning-effort suffixes (e.g. _max, _xhigh, _unknown)
    name = re.sub(r"_(unknown|max|xhigh|high|medium|low|minimal|none|default|thinking)$", "", name, flags=re.IGNORECASE)
    # Replace hyphens/underscores with spaces if it looks like a raw slug
    if " " not in name and ("-" in name or "_" in name):
        name = re.sub(r"[_-]+", " ", name).title()
        # Restore version dots like "5 2" -> "5.2"
        name = re.sub(r"\b(\d)\s+(\d)\b", r"\1.\2", name)
        # Preserve well-known casing
        for proper in ("GPT", "o1", "o3", "o4", "DeepSeek", "Qwen", "Mixtral", "Mistral", "Devstral", "Claude", "Gemini", "Llama", "Grok"):
            name = re.sub(rf"\b{re.escape(proper)}\b", proper, name, flags=re.IGNORECASE)
    return name


def infer_params_from_name(name, fallback_total, fallback_active):
    """Extract parameter count (e.g. 70B, 671B, A3B) from model name when present."""
    low = (name or "").lower()
    total_m = re.search(r"\b(\d+(?:\.\d+)?)b\b", low)
    active_m = re.search(r"\ba(\d+(?:\.\d+)?)b\b", low)
    total_b = float(total_m.group(1)) if total_m else float(fallback_total)
    active_b = float(active_m.group(1)) if active_m else (total_b if total_m else float(fallback_active))
    if active_b > total_b:
        active_b = total_b
    return round(total_b, 1), round(active_b, 1)


def discover_new_models(rows, or_catalog, epoch_models, aa_models, min_benchmarks=2):
    """
    Identify newly released flagship models across the 8 tracked families that are
    not yet present in llm_comprehensive_metrics.csv and have verified benchmark scores.
    """
    existing_norms = set()
    latest_by_family = {}
    family_months = {}

    for row in rows:
        fam = row["family"]
        ver = row["model_version"]
        existing_norms.add(normalize_name(ver))
        for a in MODEL_ALIASES.get(ver, []):
            existing_norms.add(normalize_name(a))
        family_months.setdefault(fam, set()).add(row["release_date"][:7])
        prev = latest_by_family.get(fam)
        if prev is None or row["release_date"] >= prev["release_date"]:
            latest_by_family[fam] = row

    # Merge candidate pool from Epoch AI + Artificial Analysis (sources with real benchmarks)
    pool = {}
    for norm, ep in epoch_models.items():
        if norm in existing_norms or should_skip_candidate(ep["raw_name"]):
            continue
        pool[norm] = {
            "raw_name": ep["raw_name"],
            "family": ep["family"],
            "release_date": ep.get("release_date"),
            "scores": dict(ep.get("scores", {})),
            "tokens_per_sec": None,
            "cost_per_m": None,
            "context_k": None,
            "sources": ["Epoch AI"],
        }

    for norm, aa in aa_models.items():
        if norm in existing_norms or should_skip_candidate(aa["raw_name"]):
            continue
        cand = pool.setdefault(norm, {
            "raw_name": aa["raw_name"],
            "family": aa["family"],
            "release_date": aa.get("release_date"),
            "scores": {},
            "tokens_per_sec": None,
            "cost_per_m": None,
            "context_k": None,
            "sources": [],
        })
        for k, v in aa.get("scores", {}).items():
            cand["scores"].setdefault(k, v)
        if aa.get("tokens_per_sec"):
            cand["tokens_per_sec"] = aa["tokens_per_sec"]
        if aa.get("cost_per_m"):
            cand["cost_per_m"] = aa["cost_per_m"]
        if aa.get("release_date") and not cand["release_date"]:
            cand["release_date"] = aa["release_date"]
        if "Artificial Analysis" not in cand["sources"]:
            cand["sources"].append("Artificial Analysis")

    # Enrich candidates with OpenRouter live pricing, context window, and release date
    or_by_norm = {v["norm_name"]: v for v in or_catalog.values() if v.get("norm_name")}
    new_rows = []
    added_family_months = set()

    for norm, cand in sorted(pool.items(), key=lambda kv: kv[1].get("release_date") or "9999-99-99"):
        fam = cand["family"]
        if fam not in latest_by_family:
            continue

        or_match = or_by_norm.get(norm)
        if or_match:
            if or_match.get("cost_per_m_completion", 0) > 0 and not cand["cost_per_m"]:
                cand["cost_per_m"] = round(or_match["cost_per_m_completion"], 2)
            if or_match.get("context_k", 0) > 0:
                cand["context_k"] = or_match["context_k"]
            if or_match.get("release_date") and not cand["release_date"]:
                cand["release_date"] = or_match["release_date"]
            if "OpenRouter" not in cand["sources"]:
                cand["sources"].append("OpenRouter")

        # Require at least `min_benchmarks` real measured scores
        if len(cand["scores"]) < min_benchmarks:
            continue

        prev = latest_by_family[fam]
        rel_date = cand["release_date"] or datetime.now(timezone.utc).strftime("%Y-%m-01")

        # Only add models newer than the family's current latest milestone to keep trajectory clean
        if rel_date <= prev["release_date"]:
            continue
        ym = rel_date[:7]
        if ym in family_months.get(fam, set()) or (fam, ym) in added_family_months:
            continue

        # Require the candidate to represent genuine frontier progress on at least one core metric
        prev_gpqa = float(prev["gpqa"])
        prev_swe = float(prev["swe_bench"])
        cand_gpqa = cand["scores"].get("gpqa")
        cand_swe = cand["scores"].get("swe_bench")
        if (cand_gpqa is not None and cand_gpqa < prev_gpqa - 10) and (cand_swe is not None and cand_swe < prev_swe - 10):
            continue

        display_name = clean_display_name(cand["raw_name"], fam)
        params_b, active_params_b = infer_params_from_name(display_name, prev["params_b"], prev["active_params_b"])
        cost_per_m = cand["cost_per_m"] if (cand["cost_per_m"] and cand["cost_per_m"] > 0) else float(prev["cost_per_m"])
        tokens_per_dollar = round(1_000_000.0 / cost_per_m, 4) if cost_per_m > 0 else float(prev["tokens_per_dollar"])
        context_k = cand["context_k"] if (cand["context_k"] and cand["context_k"] >= 1) else float(prev["context_k"])
        tps = cand["tokens_per_sec"] if cand["tokens_per_sec"] else float(prev["tokens_per_sec"])

        # Backfill unmeasured secondary metrics conservatively from previous family milestone
        new_row = {
            "family": fam,
            "model_version": display_name,
            "release_date": rel_date,
            "access": FAMILY_META[fam]["default_access"],
            "params_b": _fmt_num(params_b),
            "developer": FAMILY_META[fam]["developer"],
            "gpqa": _fmt_num(cand["scores"].get("gpqa", float(prev["gpqa"]))),
            "swe_bench": _fmt_num(cand["scores"].get("swe_bench", float(prev["swe_bench"]))),
            "arena_elo": _fmt_num(cand["scores"].get("arena_elo", float(prev["arena_elo"]))),
            "cost_per_m": _fmt_num(round(cost_per_m, 2)),
            "tokens_per_sec": _fmt_num(tps),
            "mmlu_pro": _fmt_num(cand["scores"].get("mmlu_pro", float(prev["mmlu_pro"]))),
            "tokens_per_dollar": _fmt_num(round(tokens_per_dollar, 4)),
            "mmlu": _fmt_num(cand["scores"].get("mmlu", float(prev["mmlu"]))),
            "coding": _fmt_num(cand["scores"].get("coding", float(prev["coding"]))),
            "aime_2024": _fmt_num(cand["scores"].get("aime_2024", float(prev["aime_2024"]))),
            "context_k": _fmt_num(context_k),
            "active_params_b": _fmt_num(active_params_b),
            "math_500": _fmt_num(cand["scores"].get("math_500", float(prev["math_500"]))),
            "genebench_pro": _fmt_num(cand["scores"]["genebench_pro"]) if "genebench_pro" in cand["scores"] else "",
            "hle": _fmt_num(cand["scores"]["hle"]) if "hle" in cand["scores"] else "",
            "frontier_math": _fmt_num(cand["scores"]["frontier_math"]) if "frontier_math" in cand["scores"] else "",
            "terminal_bench": _fmt_num(cand["scores"]["terminal_bench"]) if "terminal_bench" in cand["scores"] else "",
            "aa_index": _fmt_num(cand["scores"]["aa_index"]) if "aa_index" in cand["scores"] else "",
            "biobench": _fmt_num(cand["scores"]["biobench"]) if "biobench" in cand["scores"] else "",
        }

        new_rows.append({
            "row": new_row,
            "measured_keys": sorted(cand["scores"].keys()),
            "sources": cand["sources"],
        })
        added_family_months.add((fam, ym))
        latest_by_family[fam] = new_row

    return new_rows


def _fmt_num(val):
    """Format numeric value cleanly without trailing .0 where integer."""
    f = float(val)
    if f.is_integer():
        return str(int(f))
    return f"{f:.4f}".rstrip("0").rstrip(".")


def load_master_csv(csv_path=MASTER_CSV):
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames), list(reader)


def save_master_csv(headers, rows, csv_path=MASTER_CSV):
    # Keep chronologically sorted by release_date then family
    rows_sorted = sorted(rows, key=lambda r: (r["release_date"], r["family"], r["model_version"]))
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows_sorted)


# ==============================================================================
# Synchronize milestones.json & monthly.json from Master CSV
# ==============================================================================

def _month_sequence(start_ym, end_ym):
    """Generate consecutive (YYYY, MM) tuples inclusive."""
    y, m = start_ym
    ey, em = end_ym
    out = []
    while (y, m) <= (ey, em):
        out.append((y, m))
        m += 1
        if m > 12:
            m = 1
            y += 1
    return out


def _to_json_num(val, nullable=False):
    if val is None or str(val).strip() == "" or str(val).strip().upper() in {"NA", "NULL", "NONE"}:
        if nullable:
            return None
        raise ValueError(f"Unexpected empty value for non-nullable numeric field: {val!r}")
    f = float(val)
    return int(f) if f.is_integer() else round(f, 4)


def sync_json_from_csv(csv_path=MASTER_CSV, milestones_path=MILESTONES_JSON, monthly_path=MONTHLY_JSON):
    """
    Regenerate milestones.json and monthly.json directly from llm_comprehensive_metrics.csv,
    matching app.R's exact forward-fill expansion and dynamically extending the timeline
    whenever new models are released after September 2026.
    """
    _, rows = load_master_csv(csv_path)
    rows_sorted = sorted(rows, key=lambda r: (r["release_date"], r["family"]))

    milestones = []
    for r in rows_sorted:
        item = {
            "family": r["family"],
            "model_version": r["model_version"],
            "release_date": r["release_date"],
            "access": r["access"],
            "developer": r["developer"],
        }
        for col in NUMERIC_FIELDS:
            item[col] = _to_json_num(r.get(col, ""), nullable=(col in NULLABLE_NUMERIC_FIELDS))
        # Preserve exact key order
        ordered = {k: item[k] for k in CSV_FIELDS}
        milestones.append(ordered)

    # Compute dynamic monthly timeline: June 2020 -> max(Sep 2026, latest release_date)
    max_rel = max(m["release_date"] for m in milestones)
    end_date_str = max("2026-09-01", max_rel[:7] + "-01")
    end_y, end_m = int(end_date_str[:4]), int(end_date_str[5:7])
    all_months = _month_sequence((2020, 6), (end_y, end_m))
    month_lookup = {}
    for idx, (y, m) in enumerate(all_months, start=1):
        d_str = f"{y:04d}-{m:02d}-01"
        m_str = datetime(y, m, 1).strftime("%b %Y")
        month_lookup[d_str] = (m_str, idx)

    # Preserve family order of appearance
    seen_families = []
    for m in milestones:
        if m["family"] not in seen_families:
            seen_families.append(m["family"])

    monthly = []
    for fam in seen_families:
        fam_miles = sorted([m for m in milestones if m["family"] == fam], key=lambda x: x["release_date"])
        by_date = {}
        for fm in fam_miles:
            # If multiple milestones exist for the same family in the same month, latest row wins
            by_date[fm["release_date"][:7] + "-01"] = fm

        first_ym = fam_miles[0]["release_date"][:7] + "-01"
        current = None
        for y, m in all_months:
            d_str = f"{y:04d}-{m:02d}-01"
            if d_str < first_ym:
                continue
            if d_str in by_date:
                current = by_date[d_str]
            if current is None:
                continue
            m_str, m_idx = month_lookup[d_str]
            rec = {
                "family": fam,
                "date": d_str,
                "month": m_str,
                "month_idx": m_idx,
                "model_version": current["model_version"],
                "access": current["access"],
                "params_b": current["params_b"],
                "developer": current["developer"],
            }
            for col in NUMERIC_FIELDS:
                if col != "params_b":
                    rec[col] = current[col]
            monthly.append(rec)

    with open(milestones_path, "w", encoding="utf-8") as f:
        json.dump(milestones, f, separators=(",", ":"))
    with open(monthly_path, "w", encoding="utf-8") as f:
        json.dump(monthly, f, separators=(",", ":"))

    print(f"📦 Synced {len(milestones)} milestones & {len(monthly)} monthly frames ({len(all_months)} months through {all_months[-1][0]}-{all_months[-1][1]:02d}).")


# ==============================================================================
# Main Orchestration
# ==============================================================================

def run_sync(update_pricing=False, update_benchmarks=False, discover=False, min_benchmarks=2):
    headers, rows = load_master_csv()

    print("🌐 Connecting to external LLM data sources...")
    or_catalog = fetch_openrouter_catalog()
    print(f"  • OpenRouter API:        {len(or_catalog)} models fetched")

    epoch_models = fetch_epoch_benchmarks()
    print(f"  • Epoch AI Benchmarks:   {len(epoch_models)} tracked-family models parsed")

    aa_models = fetch_artificial_analysis()
    if os.environ.get("ARTIFICIAL_ANALYSIS_API_KEY", "").strip():
        print(f"  • Artificial Analysis:   {len(aa_models)} tracked-family models fetched")
    else:
        print("  • Artificial Analysis:   skipped (set ARTIFICIAL_ANALYSIS_API_KEY to enable)")

    pricing_diffs = []
    benchmark_diffs = []
    modified_rows = 0

    for row in rows:
        version = row["model_version"]
        row_changed = False

        # 1. Pricing & Context Sync (OpenRouter + Artificial Analysis fallback)
        or_match = find_matching_entry(version, or_catalog)
        aa_match = find_matching_entry(version, aa_models)

        api_cost = None
        if or_match and or_match.get("cost_per_m_completion", 0) > 0:
            api_cost = or_match["cost_per_m_completion"]
        elif aa_match and aa_match.get("cost_per_m"):
            api_cost = aa_match["cost_per_m"]

        if api_cost is not None and api_cost > 0:
            current_cost = float(row["cost_per_m"])
            if abs(api_cost - current_cost) > 0.05:
                pricing_diffs.append({
                    "model": version,
                    "metric": "cost_per_m",
                    "action": f"${current_cost:.2f} ➔ ${api_cost:.2f} / 1M tokens",
                })
                if update_pricing:
                    row["cost_per_m"] = f"{api_cost:.2f}"
                    row["tokens_per_dollar"] = f"{round(1_000_000.0 / api_cost):.0f}"
                    row_changed = True

        # 2. Benchmark & Speed Sync (Epoch AI + Artificial Analysis)
        ep_match = find_matching_entry(version, epoch_models)
        combined_scores = {}
        if ep_match:
            combined_scores.update(ep_match.get("scores", {}))
        if aa_match:
            for k, v in aa_match.get("scores", {}).items():
                combined_scores.setdefault(k, v)

        for metric_key, latest_val in combined_scores.items():
            if metric_key not in row:
                continue
            max_bound = 150.0 if metric_key == "aa_index" else 100.0
            unit_suffix = "" if metric_key == "aa_index" else "%"
            raw_cur = (row.get(metric_key) or "").strip()
            if raw_cur == "" or raw_cur.upper() in {"NA", "NULL", "NONE"}:
                if 0 <= latest_val <= max_bound:
                    benchmark_diffs.append({
                        "model": version,
                        "metric": metric_key,
                        "action": f"— ➔ {latest_val:.1f}{unit_suffix}",
                    })
                    if update_benchmarks:
                        row[metric_key] = _fmt_num(latest_val)
                        row_changed = True
                continue
            cur_val = float(raw_cur)
            # Only update when external score differs meaningfully (>= 1.0 pt) and is plausible
            if abs(latest_val - cur_val) >= 1.0 and 0 <= latest_val <= max_bound:
                benchmark_diffs.append({
                    "model": version,
                    "metric": metric_key,
                    "action": f"{cur_val:.1f}{unit_suffix} ➔ {latest_val:.1f}{unit_suffix}",
                })
                if update_benchmarks:
                    row[metric_key] = _fmt_num(latest_val)
                    row_changed = True

        if aa_match and aa_match.get("tokens_per_sec"):
            latest_tps = aa_match["tokens_per_sec"]
            cur_tps = float(row["tokens_per_sec"])
            if abs(latest_tps - cur_tps) >= 5.0:
                benchmark_diffs.append({
                    "model": version,
                    "metric": "tokens_per_sec",
                    "action": f"{cur_tps:.0f} ➔ {latest_tps:.0f} tok/s",
                })
                if update_benchmarks:
                    row["tokens_per_sec"] = _fmt_num(latest_tps)
                    row_changed = True

        if row_changed:
            modified_rows += 1

    # 3. Discover Newly Released Flagship Models
    discovered = discover_new_models(rows, or_catalog, epoch_models, aa_models, min_benchmarks=min_benchmarks)

    print("\n" + "=" * 72)
    print(f"📊 Sync Summary: {len(pricing_diffs)} pricing diffs | {len(benchmark_diffs)} benchmark diffs | {len(discovered)} new releases")
    print("=" * 72)

    if pricing_diffs:
        print("\n💰 Pricing Differentials:")
        for d in pricing_diffs:
            print(f"  • {d['model']:<25} | {d['metric']:<14} | {d['action']}")

    if benchmark_diffs:
        print("\n🧪 Benchmark & Throughput Differentials:")
        for d in benchmark_diffs:
            print(f"  • {d['model']:<25} | {d['metric']:<14} | {d['action']}")

    if discovered:
        print("\n🚀 Newly Discovered Flagship Releases:")
        for item in discovered:
            r = item["row"]
            src = ", ".join(item["sources"])
            meas = ", ".join(item["measured_keys"])
            print(f"  • [{r['family']}] {r['model_version']} ({r['release_date']}) — GPQA {r['gpqa']}%, SWE {r['swe_bench']}% | measured: [{meas}] via {src}")

    if not pricing_diffs and not benchmark_diffs and not discovered:
        print("✨ All tracked models, pricing, and benchmarks are up to date.")

    added_count = 0
    if discover and discovered:
        for item in discovered:
            rows.append(item["row"])
            added_count += 1

    any_write = (update_pricing or update_benchmarks or discover) and (modified_rows > 0 or added_count > 0)
    if any_write:
        save_master_csv(headers, rows)
        print(f"\n💾 Saved {modified_rows} updated row(s) and {added_count} new release(s) to {MASTER_CSV}.")
        rebuild_dashboard()
    elif not (update_pricing or update_benchmarks or discover):
        print("\n💡 Dry-run complete. Run 'python3 update_metrics.py --sync-all' to apply all updates.")
    else:
        print("\nNo dataset changes required.")


def rebuild_dashboard():
    """Regenerate JSON trajectory feeds from CSV and rebuild HTML dashboards."""
    sync_json_from_csv()
    print("🔨 Rebuilding interactive_dashboard.html & index.html...")
    res = subprocess.run([sys.executable, "build_dashboard.py"], capture_output=True, text=True)
    if res.returncode == 0:
        print("✅ " + res.stdout.strip())
    else:
        print("❌ Build failed:\n" + res.stderr)
        sys.exit(1)


def validate_dataset():
    """Run data integrity validation script."""
    res = subprocess.run([sys.executable, "validate_metrics.py"], capture_output=True, text=True)
    print(res.stdout)
    if res.stderr:
        print(res.stderr)
    return res.returncode == 0


def main():
    parser = argparse.ArgumentParser(description="LLM Race Multi-Source Metric Harvester & Dashboard Synchronizer")
    parser.add_argument("--check", action="store_true", help="Dry-run: inspect pricing, benchmarks, and new releases")
    parser.add_argument("--update-pricing", action="store_true", help="Apply live pricing updates from OpenRouter / AA")
    parser.add_argument("--update-benchmarks", action="store_true", help="Apply benchmark & speed updates from Epoch AI / AA")
    parser.add_argument("--discover", action="store_true", help="Discover and append qualifying new flagship model releases")
    parser.add_argument("--sync-all", action="store_true", help="Run pricing + benchmarks + discovery + JSON/HTML rebuild")
    parser.add_argument("--min-benchmarks", type=int, default=2, help="Minimum measured benchmarks required to auto-add a new model (default: 2)")
    parser.add_argument("--validate", action="store_true", help="Validate dataset health and constraints")
    parser.add_argument("--rebuild", action="store_true", help="Regenerate JSON feeds and HTML dashboards from CSV")

    args = parser.parse_args()

    if args.validate:
        ok = validate_dataset()
        sys.exit(0 if ok else 1)
    elif args.rebuild:
        rebuild_dashboard()
    elif args.sync_all:
        run_sync(update_pricing=True, update_benchmarks=True, discover=True, min_benchmarks=args.min_benchmarks)
    elif args.update_pricing or args.update_benchmarks or args.discover:
        run_sync(
            update_pricing=args.update_pricing,
            update_benchmarks=args.update_benchmarks,
            discover=args.discover,
            min_benchmarks=args.min_benchmarks,
        )
    else:
        run_sync(update_pricing=False, update_benchmarks=False, discover=False, min_benchmarks=args.min_benchmarks)


if __name__ == "__main__":
    main()
