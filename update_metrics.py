#!/usr/bin/env python3
"""
update_metrics.py
Automated pipeline to check, pull, and update LLM metrics, pricing,
and context windows, then synchronize the dashboard.

Usage:
    python3 update_metrics.py --check           # Inspect live pricing & detect diffs (dry-run)
    python3 update_metrics.py --update-pricing  # Apply live pricing & tokens/$ updates
    python3 update_metrics.py --validate        # Validate dataset integrity
    python3 update_metrics.py --rebuild         # Rebuild interactive_dashboard.html
"""

import argparse
import csv
import json
import ssl
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

MASTER_CSV = "llm_comprehensive_metrics.csv"

# Model alias mapping: Maps canonical model_version strings in our dataset
# to known API identifiers on OpenRouter / LiteLLM
MODEL_ALIASES = {
    # GPT
    "GPT-4o": ["openai/gpt-4o", "openai/gpt-4o-2024-11-20"],
    "GPT-4o mini": ["openai/gpt-4o-mini"],
    "o1": ["openai/o1"],
    "o1-preview": ["openai/o1-preview"],
    "o3-mini": ["openai/o3-mini"],
    "GPT-4 Turbo": ["openai/gpt-4-turbo"],
    "GPT-4": ["openai/gpt-4"],
    "GPT-3.5 Turbo": ["openai/gpt-3.5-turbo"],

    # Claude
    "Claude 3.5 Sonnet": ["anthropic/claude-3.5-sonnet", "anthropic/claude-3-5-sonnet-20241022"],
    "Claude 3.5 Sonnet v2": ["anthropic/claude-3-5-sonnet-20241022", "anthropic/claude-3.5-sonnet"],
    "Claude 3.7 Sonnet": ["anthropic/claude-3.7-sonnet"],
    "Claude 3 Opus": ["anthropic/claude-3-opus"],
    "Claude 3 Haiku": ["anthropic/claude-3-haiku"],

    # Gemini
    "Gemini 2.0 Flash": ["google/gemini-2.0-flash-001", "google/gemini-2.0-flash-exp:free"],
    "Gemini 2.0 Pro": ["google/gemini-2.0-pro-exp-02-05:free"],
    "Gemini 1.5 Pro": ["google/gemini-pro-1.5", "google/gemini-1.5-pro-latest"],
    "Gemini 1.5 Flash": ["google/gemini-flash-1.5"],

    # DeepSeek
    "DeepSeek V3 (671B)": ["deepseek/deepseek-chat"],
    "DeepSeek R1 (671B)": ["deepseek/deepseek-r1"],
    "DeepSeek Coder V2": ["deepseek/deepseek-coder"],

    # Qwen
    "Qwen 2.5 (72B)": ["qwen/qwen-2.5-72b-instruct"],
    "Qwen 2.5-Coder (32B)": ["qwen/qwen-2.5-coder-32b-instruct"],
    "Qwen 2.5-Max": ["qwen/qwen-2.5-max"],

    # Llama
    "Llama 3.3 (70B)": ["meta-llama/llama-3.3-70b-instruct"],
    "Llama 3.1 (405B)": ["meta-llama/llama-3.1-405b-instruct"],
    "Llama 3 (70B)": ["meta-llama/llama-3-70b-instruct"],

    # Mistral
    "Mistral Large 2": ["mistralai/mistral-large-2407"],
    "Mistral Large 3": ["mistralai/mistral-large-2411"],
    "Mixtral 8x7B": ["mistralai/mixtral-8x7b-instruct"],
    "Mixtral 8x22B": ["mistralai/mixtral-8x22b-instruct"],

    # Grok
    "Grok-2": ["x-ai/grok-2"],
    "Grok-3": ["x-ai/grok-3"],
}


def create_ssl_context():
    """Create SSL context handling macOS framework certificates."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl._create_unverified_context()


def fetch_openrouter_catalog():
    """Fetch real-time model pricing and context lengths from OpenRouter API."""
    url = "https://openrouter.ai/api/v1/models"
    req = urllib.request.Request(url, headers={"User-Agent": "LLM-Benchmark-Harvester/1.0"})
    ctx = create_ssl_context()

    try:
        with urllib.request.urlopen(req, context=ctx, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = data.get("data", [])
            catalog = {}
            for m in models:
                mid = m.get("id", "")
                pricing = m.get("pricing", {})
                completion_cost = float(pricing.get("completion", 0)) * 1_000_000.0
                prompt_cost = float(pricing.get("prompt", 0)) * 1_000_000.0
                context_length = m.get("context_length", 0)

                catalog[mid] = {
                    "id": mid,
                    "name": m.get("name", ""),
                    "cost_per_m_completion": completion_cost,
                    "cost_per_m_prompt": prompt_cost,
                    "cost_per_m_blended": round(completion_cost * 0.75 + prompt_cost * 0.25, 2),
                    "context_k": round(context_length / 1000.0, 1),
                }
            return catalog
    except Exception as e:
        print(f"⚠️  Could not reach OpenRouter API: {e}")
        return {}


def check_updates(apply_updates=False):
    """Check for price adjustments and metric sync opportunities."""
    print("🌐 Connecting to provider catalogs...")
    api_catalog = fetch_openrouter_catalog()
    if not api_catalog:
        print("❌ Unable to fetch remote catalog. Check network connectivity.")
        return

    print(f"📥 Received {len(api_catalog)} models from OpenRouter API.")

    with open(MASTER_CSV, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames
        rows = list(reader)

    diffs = []
    updated_count = 0

    for row in rows:
        version = row["model_version"]
        aliases = MODEL_ALIASES.get(version, [])

        matched_api = None
        for a in aliases:
            if a in api_catalog:
                matched_api = api_catalog[a]
                break

        if matched_api:
            api_cost = matched_api["cost_per_m_completion"]
            current_cost = float(row["cost_per_m"])

            # Detect pricing change > $0.05
            if api_cost > 0 and abs(api_cost - current_cost) > 0.05:
                diffs.append({
                    "model": version,
                    "metric": "cost_per_m",
                    "current": current_cost,
                    "latest": api_cost,
                    "action": f"${current_cost:.2f} ➔ ${api_cost:.2f} / 1M tokens",
                })
                if apply_updates:
                    row["cost_per_m"] = f"{api_cost:.2f}"
                    # Recalculate reciprocal Tokens per Dollar
                    row["tokens_per_dollar"] = f"{round(1_000_000.0 / api_cost):.0f}"
                    updated_count += 1

    print("\n" + "=" * 70)
    print(f"📊 Price & Metric Differential Analysis ({len(diffs)} items)")
    print("=" * 70)

    if not diffs:
        print("✨ All tracked models match current provider pricing schedules.")
    else:
        for d in diffs:
            print(f" • {d['model']:<25} | {d['metric']:<12} | {d['action']}")

    if apply_updates:
        if updated_count > 0:
            with open(MASTER_CSV, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=headers)
                writer.writeheader()
                writer.writerows(rows)
            print(f"\n💾 Saved {updated_count} price updates to {MASTER_CSV}.")
            rebuild_dashboard()
        else:
            print("\nNo rows modified.")
    else:
        print(f"\n💡 Dry-run complete. Run 'python3 update_metrics.py --update-pricing' to apply.")


def rebuild_dashboard():
    """Trigger build_dashboard.py to regenerate standalone HTML and JSON feeds."""
    print("\n🔨 Rebuilding interactive_dashboard.html & JSON data...")
    res = subprocess.run([sys.executable, "build_dashboard.py"], capture_output=True, text=True)
    if res.returncode == 0:
        print("✅ " + res.stdout.strip())
    else:
        print("❌ Build failed:\n" + res.stderr)


def validate_dataset():
    """Run data integrity validation script."""
    res = subprocess.run([sys.executable, "validate_metrics.py"], capture_output=True, text=True)
    print(res.stdout)
    if res.stderr:
        print(res.stderr)
    return res.returncode == 0


def main():
    parser = argparse.ArgumentParser(description="LLM Race Metric Harvester & Dashboard Synchronizer")
    parser.add_argument("--check", action="store_true", help="Check for differences without modifying data (dry-run)")
    parser.add_argument("--update-pricing", action="store_true", help="Apply updated pricing from live APIs")
    parser.add_argument("--validate", action="store_true", help="Validate dataset health and constraints")
    parser.add_argument("--rebuild", action="store_true", help="Regenerate interactive_dashboard.html and JSON")

    args = parser.parse_args()

    if args.validate:
        validate_dataset()
    elif args.update_pricing:
        check_updates(apply_updates=True)
    elif args.rebuild:
        rebuild_dashboard()
    else:
        # Default action is dry-run check
        check_updates(apply_updates=False)


if __name__ == "__main__":
    main()
