#!/usr/bin/env python3
"""
Model Benchmarker for LM Studio
Compares local models on speed (TTFT, tokens/sec) and quality (MMLU).

Setup:
    1. Open LM Studio → Server tab → ensure API server is running
    2. Copy your API key from the Server tab
    3. Update LM_STUDIO_API_KEY at the top of this file
    4. Update MODELS list with your loaded model names (exact names from LM Studio sidebar)

CRITICAL for --sequential mode:
    LM Studio loads ALL models simultaneously by default, consuming massive RAM.
    This script will guide you to unload all models, load only ONE at a time,
    then benchmark it. Do NOT have multiple models loaded — you will run out of RAM.

Usage:
    # Sequential mode (recommended — one model at a time):
    python3 model_benchmarker.py --sequential

    # Run all loaded models at once (requires enough RAM for all):
    python3 model_benchmarker.py

Configuration is at the top of the file (search for CONFIGURATION).
"""

import argparse
import json
import sys
import time
import statistics
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional

# Try to find packages in system Python if not in current environment
def _find_and_add_system_packages():
    """If packages aren't in the current environment, try system Python paths."""
    import os
    system_paths = [
        "/Library/Frameworks/Python.framework/Versions/3.13/lib/python3.13/site-packages",
        "/Library/Frameworks/Python.framework/Versions/3.12/lib/python3.12/site-packages",
        "/usr/local/lib/python3.13/site-packages",
        "/usr/local/lib/python3.12/site-packages",
    ]
    for sp in system_paths:
        if os.path.isdir(sp) and sp not in sys.path:
            sys.path.insert(0, sp)

_find_and_add_system_packages()

try:
    from openai import OpenAI
except ImportError:
    print("\n  ERROR: The 'openai' Python package is not installed.")
    print("  Install it with: conda run pip install openai requests tqdm datasets")
    print("  Or use system Python: /Library/Frameworks/Python.framework/Versions/3.13/bin/python3")
    sys.exit(1)

try:
    import requests
    from tqdm import tqdm
except ImportError:
    print("\n  ERROR: The 'requests' or 'tqdm' Python package is not installed.")
    print("  Install it with: conda run pip install openai requests tqdm datasets")
    sys.exit(1)


# =============================================================================
# CONFIGURATION — Edit these before running
# =============================================================================

LM_STUDIO_URL = "http://localhost:1234/v1"
# Get your API key from LM Studio: Settings > Developer > API Key
# If you haven't set one, LM Studio generates a default key shown in the Server tab
LM_STUDIO_API_KEY = "sk-lm-Cxe3TQKz:rosEcDQ9tosLSHcx1iP9"

# Which models to benchmark (must be loaded in LM Studio)
# Use the exact model name as shown in LM Studio's sidebar (click a model to see its ID)
# Common patterns: "Qwen/Qwen3.6-35B-A3B-Qwen2.5-VN-3B-4bit", "Google/gemma-4-31b-it-4bit", etc.
MODELS = [
    {"name": "qwen/qwen3.6-35b-a3b", "display": "Qwen 3.6 35B (A3B)"},
    {"name": "google/gemma-4-31b",   "display": "Gemma 4 31B"},
    {"name": "phi-4-mini-reasoning", "display": "Phi-4-mini Reasoning"},
    {"name": "deepseek-r1-distill-llama-70b", "display": "DeepSeek R1 Distill Llama 70B"},
]

# MMLU subset configuration
# Categories to include (full list: https://github.com/hendrycks/test)
MMLU_CATEGORIES = [
    "college_biology",
    "college_computer_science",
    "college_mathematics",
    "computer_security",
    "conceptual_physics",
    "high_school_biology",
    "high_school_computer_science",
    "high_school_mathematics",
    "logical_fallacies",
    "moral_disputes",
    "professional_medicine",
    "virology",
]

NUM_QUESTIONS_PER_CATEGORY = 10  # Total questions = categories * this number
SEED = 42  # For reproducibility

# Generation parameters
MAX_TOKENS = 2048  # Increased from 256 to accommodate reasoning output
TEMPERATURE = 0.0
SYSTEM_PROMPT = (
    "You are a test-taker answering multiple-choice questions. "
    "Read the question carefully, then provide your answer. "
    "Your response must end with a single letter on its own line: A, B, C, or D."
)

# Output
OUTPUT_DIR = Path("benchmark_results")


# =============================================================================
# MMLU Dataset Download
# =============================================================================

def download_mmlu_subset(categories: list, num_per_category: int, seed: int) -> list:
    """Download a subset of MMLU questions from the HuggingFace dataset."""
    try:
        from datasets import load_dataset
    except ImportError:
        raise RuntimeError(
            "Install datasets: pip3 install datasets\n"
            "Or use --skip-download to load from a local JSON file."
        )

    print(f"\n{'='*60}")
    print(f"Downloading MMLU subset: {len(categories)} categories x {num_per_category} questions")
    print(f"{'='*60}\n")

    all_questions = []
    hf = load_dataset("cais/mmlu", "all", split="test")

    for cat in tqdm(categories, desc="Categories"):
        cat_data = hf.filter(lambda x: x["subject"] == cat)
        cat_list = list(cat_data)
        if len(cat_list) < num_per_category:
            print(f"  Warning: Category '{cat}' has only {len(cat_list)} questions, using all available.")
            num_per_category = len(cat_list)

        import random
        rng = random.Random(seed)
        selected = rng.sample(cat_list, min(num_per_category, len(cat_list)))

        for item in selected:
            all_questions.append({
                "category": cat,
                "question": item["question"],
                "choices": item["choices"],  # List of 4 strings
                "answer": item["answer"],    # Index 0-3
            })

    # Shuffle for balanced evaluation
    import random
    rng = random.Random(seed)
    rng.shuffle(all_questions)

    print(f"\nTotal questions loaded: {len(all_questions)}")
    return all_questions


def load_local_questions(filepath: str) -> list:
    """Load questions from a local JSON file."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Questions file not found: {filepath}")
    with open(path) as f:
        return json.load(f)


# =============================================================================
# Benchmark Engine
# =============================================================================

@dataclass
class ModelResult:
    model_name: str
    model_display: str
    # Speed metrics
    avg_ttft_ms: float = 0.0
    min_ttft_ms: float = 0.0
    max_ttft_ms: float = 0.0
    avg_tokens_per_sec: float = 0.0
    min_tokens_per_sec: float = 0.0
    max_tokens_per_sec: float = 0.0
    avg_total_time_sec: float = 0.0
    # Quality metrics
    accuracy: float = 0.0
    accuracy_by_category: dict = field(default_factory=dict)
    total_questions: int = 0
    correct_answers: int = 0
    # Raw per-question data
    question_results: list = field(default_factory=list)


def extract_answer(model_output) -> Optional[str]:
    """Extract the final A/B/C/D answer from model output."""
    # Ensure we have a string (handle cases where model returns unexpected types)
    if model_output is None:
        return None
    if not isinstance(model_output, str):
        model_output = str(model_output)
    
    output = model_output.strip()

    # Check for standalone letter at the end
    lines = output.split("\n")
    for line in reversed(lines):
        stripped = line.strip()
        if stripped in ("A", "B", "C", "D"):
            return stripped

    # Check for "Answer: X" or "The answer is X" patterns
    import re
    # Use non-capturing groups to avoid tuple returns from findall
    patterns = [
        r'\bAnswer[:(]\s*([A-D])\b',
        r'\bThe\s+answer\s+is\s+([A-D])\b',
        r'\b([A-D])\s+is\s+(?:correct|the\s+right\s+answer|the\s+best\s+choice)\b',
        r'\b([A-D])\b',
    ]
    for pattern in patterns:
        matches = re.findall(pattern, output, re.IGNORECASE)
        if matches:
            # findall with one group returns strings, with multiple groups returns tuples
            last = matches[-1]
            if isinstance(last, tuple):
                last = last[0]  # Take first element of tuple
            return str(last).upper()

    return None


def benchmark_model(client: OpenAI, model_config: dict, questions: list, max_tokens: int, temperature: float, system_prompt: str) -> ModelResult:
    """Run benchmark on a single model."""
    model_name = model_config["name"]
    model_display = model_config["display"]

    print(f"\n{'='*60}")
    print(f"Benchmarking: {model_display}")
    print(f"  Model ID: {model_name}")
    print(f"  Questions: {len(questions)}")
    print(f"{'='*60}\n")

    results = ModelResult(model_name=model_name, model_display=model_display, total_questions=len(questions))
    ttfts = []
    tokens_per_sec = []
    total_times = []
    correct = 0
    category_scores = {}

    for i, q in tqdm(enumerate(questions), total=len(questions), desc=f"{model_display}"):
        # Build user message with choices
        choices_text = "\n".join([f"{chr(65+j)}. {c}" for j, c in enumerate(q["choices"])])
        user_message = f"Question:\n{q['question']}\n\nChoices:\n{choices_text}\n\nPlease select the correct answer."

        start_time = time.time()
        ttft = None

        # Stream to measure TTFT
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True,
                stream_options={"include_usage": True},  # Include token usage in last chunk
            )

            model_output = []
            reasoning_output = []
            first_token = True
            total_chunks = 0
            
            for chunk in response:
                if first_token:
                    ttft = (time.time() - start_time) * 1000  # ms
                    ttfts.append(ttft)
                    first_token = False
                total_chunks += 1

                # Capture ALL content fields from the delta
                delta = chunk.choices[0].delta if chunk.choices else None
                if delta is None:
                    continue

                # Reasoning content (for reasoning models like DeepSeek, Qwen, o1, etc.)
                # This is the PRIMARY output field for many models - capture it first
                if hasattr(delta, 'reasoning_content') and delta.reasoning_content:
                    reasoning_output.append(delta.reasoning_content)

                if hasattr(delta, 'reasoning') and delta.reasoning:
                    reasoning_output.append(delta.reasoning)

                # Regular content - append after reasoning
                if delta.content:
                    model_output.append(delta.content)

            total_time = time.time() - start_time
            total_times.append(total_time)

            # Combine all output fields
            # For reasoning models, reasoning_content is the primary output
            # For non-reasoning models, content is the primary output
            full_reasoning = "".join(reasoning_output)
            full_text = "".join(model_output)

            # If reasoning content exists, use it as the primary output
            # (many models like Qwen, DeepSeek put their answer in reasoning_content)
            if full_reasoning and not full_text:
                full_text = full_reasoning
            elif full_reasoning:
                full_text = full_reasoning + "\n\n" + full_text  # Prepend reasoning to content

            # If streaming returned nothing, try non-streaming as fallback
            if not full_text and not full_reasoning:
                try:
                    response2 = client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_message},
                        ],
                        max_tokens=max_tokens,
                        temperature=temperature,
                        stream=False,
                    )
                    full_text = response2.choices[0].message.content or ""
                    if hasattr(response2.choices[0].message, 'reasoning') and response2.choices[0].message.reasoning:
                        full_reasoning = response2.choices[0].message.reasoning
                    if hasattr(response2.choices[0].message, 'reasoning_content') and response2.choices[0].message.reasoning_content:
                        full_reasoning = response2.choices[0].message.reasoning_content
                    total_time = time.time() - start_time
                    total_times[-1] = total_time  # Update with actual time
                    ttfts[-1] = 0  # TTFT not applicable for non-streaming
                except Exception as fallback_err:
                    print(f"\n  Stream + fallback failed: {fallback_err}")

            # Calculate tokens/sec
            # Use response metadata if available, otherwise estimate from output length
            token_estimate = len(full_text.split()) * 1.3  # rough estimate
            tps = token_estimate / total_time if total_time > 0 else 0
            tokens_per_sec.append(tps)

            # Evaluate
            predicted = extract_answer(full_text)
            expected = chr(65 + q["answer"])  # Convert index to letter
            is_correct = predicted == expected

            if is_correct:
                correct += 1

            cat = q["category"]
            if cat not in category_scores:
                category_scores[cat] = {"correct": 0, "total": 0}
            category_scores[cat]["total"] += 1
            if is_correct:
                category_scores[cat]["correct"] += 1

            results.question_results.append({
                "question_index": i,
                "category": cat,
                "expected": expected,
                "predicted": predicted,
                "correct": is_correct,
                "ttft_ms": round(ttft, 1) if ttft else None,
                "total_time_sec": round(total_time, 3),
                "model_output": full_text[:200],  # Truncate for storage
                "reasoning_output": full_reasoning[:200],
                "total_chunks": total_chunks,
            })

        except Exception as e:
            print(f"\n  Error on question {i}: {e}")
            results.question_results.append({
                "question_index": i,
                "category": q["category"],
                "expected": chr(65 + q["answer"]),
                "predicted": "ERROR",
                "correct": False,
                "error": str(e),
            })

    # Aggregate metrics
    if ttfts:
        results.avg_ttft_ms = round(statistics.mean(ttfts), 1)
        results.min_ttft_ms = round(min(ttfts), 1)
        results.max_ttft_ms = round(max(ttfts), 1)

    if tokens_per_sec:
        results.avg_tokens_per_sec = round(statistics.mean(tokens_per_sec), 2)
        results.min_tokens_per_sec = round(min(tokens_per_sec), 2)
        results.max_tokens_per_sec = round(max(tokens_per_sec), 2)

    if total_times:
        results.avg_total_time_sec = round(statistics.mean(total_times), 3)

    results.correct_answers = correct
    results.accuracy = round(correct / len(questions) * 100, 1) if questions else 0
    results.accuracy_by_category = {
        cat: round(scores["correct"] / scores["total"] * 100, 1)
        for cat, scores in category_scores.items()
    }

    return results


# =============================================================================
# Reporting
# =============================================================================

def print_summary_table(all_results: list):
    """Print a formatted summary table."""
    print(f"\n{'='*80}")
    print("  MODEL BENCHMARK RESULTS")
    print(f"{'='*80}\n")

    # Speed table
    print("  SPEED METRICS")
    print(f"  {'Model':<35} {'TTFT (ms)':>12} {'Tokens/s':>12} {'Total Time (s)':>16}")
    print(f"  {'-'*35} {'-'*12} {'-'*12} {'-'*16}")
    for r in all_results:
        print(f"  {r.model_display:<35} {r.avg_ttft_ms:>12.1f} {r.avg_tokens_per_sec:>12.2f} {r.avg_total_time_sec:>16.3f}")

    # Quality table
    print(f"\n  QUALITY METRICS (MMLU Accuracy)")
    print(f"  {'Model':<35} {'Accuracy':>10} {'Correct/Total':>15}")
    print(f"  {'-'*35} {'-'*10} {'-'*15}")
    for r in all_results:
        print(f"  {r.model_display:<35} {r.accuracy:>9.1f}% {r.correct_answers}/{r.total_questions}")

    # Category breakdown
    print(f"\n  ACCURACY BY CATEGORY")
    all_cats = set()
    for r in all_results:
        all_cats.update(r.accuracy_by_category.keys())
    all_cats = sorted(all_cats)

    print(f"  {'Category':<30}", end="")
    for r in all_results:
        print(f" {r.model_display[:12]:>14}", end="")
    print()
    print(f"  {'-'*30}", end="")
    for _ in all_results:
        print(f" {'-'*14}", end="")
    print()

    for cat in all_cats:
        print(f"  {cat:<30}", end="")
        for r in all_results:
            acc = r.accuracy_by_category.get(cat, None)
            if acc is not None:
                print(f" {acc:>13.1f}%", end="")
            else:
                print(f" {'N/A':>14}", end="")
        print()

    # Detailed per-question results
    print(f"\n{'='*80}")
    print("  DETAILED RESULTS (first 5 wrong answers per model)")
    print(f"{'='*80}")

    for r in all_results:
        wrong = [qr for qr in r.question_results if not qr.get("correct", False) and qr.get("predicted") != "ERROR"][:5]
        print(f"\n  {r.model_display} — Wrong Answers:")
        for qr in wrong:
            print(f"    Cat: {qr['category']:<28} Expected: {qr['expected']}  Got: {qr['predicted']}  TTFT: {qr.get('ttft_ms', 'N/A')}ms")


def save_results(all_results: list, questions: list, output_dir: Path):
    """Save detailed results to JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = output_dir / f"benchmark_{timestamp}.json"

    data = {
        "timestamp": timestamp,
        "models": [asdict(r) for r in all_results],
        "config": {
            "lm_studio_url": LM_STUDIO_URL,
            "num_questions_per_category": NUM_QUESTIONS_PER_CATEGORY,
            "categories": MMLU_CATEGORIES,
            "max_tokens": MAX_TOKENS,
            "temperature": TEMPERATURE,
        },
        "questions_sample": questions[:5],  # Save first 5 as sample
    }

    with open(filename, "w") as f:
        json.dump(data, f, indent=2)

    print(f"\n  Detailed results saved to: {filename}")
    return filename


# =============================================================================
# Main
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="DIY Transcriptomics Model Benchmarker")
    parser.add_argument("--sequential", action="store_true",
                        help="Benchmark models one at a time (load each in LM Studio before running)")
    args = parser.parse_args()

    print("\n" + "="*60)
    print("  DIY Transcriptomics Model Benchmarker")
    print("  LM Studio API")
    print("="*60)

    # Connect to LM Studio
    print(f"\nConnecting to LM Studio at {LM_STUDIO_URL}...")
    try:
        client = OpenAI(base_url=LM_STUDIO_URL, api_key=LM_STUDIO_API_KEY)
        models_response = client.models.list()
        available = [m.id for m in models_response.data]
        print(f"  Connected! Loaded models: {', '.join(available)}")
    except Exception as e:
        print(f"  ERROR: Could not connect to LM Studio: {e}")
        print()
        print("  To fix this:")
        print("  1. Open LM Studio and go to the Server tab (left sidebar)")
        print("  2. Find your API key (shown under 'API Server')")
        print("  3. Copy it and update LM_STUDIO_API_KEY at the top of this script")
        print(f"  4. Ensure the server is running on: {LM_STUDIO_URL}")
        return

    # Download questions (once, shared across all models)
    questions = None
    try:
        questions = download_mmlu_subset(MMLU_CATEGORIES, NUM_QUESTIONS_PER_CATEGORY, SEED)
    except ImportError:
        print("\n  'datasets' library not found. Attempting to load from local file...")
        local_file = Path("mmlu_questions.json")
        if local_file.exists():
            questions = load_local_questions(str(local_file))
            print(f"  Loaded {len(questions)} questions from {local_file}")
        else:
            print(f"\n  To download MMLU, install: pip3 install datasets")
            print(f"  Or create a local JSON file with this structure:")
            print(f"""  [
    {{
        "category": "college_biology",
        "question": "What is the function of mitochondria?",
        "choices": ["Protein synthesis", "Energy production", "DNA replication", "Cell division"],
        "answer": 1
    }}
]""")
            return

    # Sequential mode: benchmark one model at a time
    # IMPORTANT: Only ONE model should be loaded in LM Studio at a time
    # to avoid running out of RAM. The script will guide you through this.
    if args.sequential:
        all_results = []
        # Track which models have been benchmarked
        benchmarked = set()

        while len(benchmarked) < len(MODELS):
            print(f"\n{'='*60}")
            print(f"  MODEL {len(benchmarked)+1}/{len(MODELS)}")
            print(f"{'='*60}")

            # Refresh available models
            try:
                models_response = client.models.list()
                available = [m.id for m in models_response.data]
            except Exception:
                print("  ERROR: Could not refresh model list.")
                continue

            # Find which configured models are currently loaded
            loaded_configured = []
            for model_config in MODELS:
                if model_config["name"] in available and model_config["name"] not in benchmarked:
                    loaded_configured.append(model_config)

            # Find any other models loaded that aren't in our list
            other_loaded = [m for m in available if m not in [mc["name"] for mc in MODELS]]

            if loaded_configured:
                print(f"\n  ✓ Models found and ready to benchmark:")
                for mc in loaded_configured:
                    print(f"    - {mc['display']} ({mc['name']})")

                if len(loaded_configured) > 1:
                    print(f"\n  Multiple models loaded. Which one should I benchmark?")
                    for i, mc in enumerate(loaded_configured):
                        print(f"    {i+1}. {mc['display']}")
                    try:
                        choice = int(input("  Enter number (1-{}): ".format(len(loaded_configured)))) - 1
                        if 0 <= choice < len(loaded_configured):
                            model_config = loaded_configured[choice]
                        else:
                            print("  Invalid choice. Skipping this round.")
                            continue
                    except ValueError:
                        print("  Invalid input. Skipping this round.")
                        continue
                else:
                    model_config = loaded_configured[0]

                # Check for other non-configured models
                if other_loaded:
                    print(f"\n  Note: {len(other_loaded)} other model(s) are also loaded:")
                    for om in other_loaded:
                        print(f"    - {om}")
                    print(f"  These won't be benchmarked, but they are consuming RAM.")

                # Benchmark the selected model
                result = benchmark_model(client, model_config, questions, MAX_TOKENS, TEMPERATURE, SYSTEM_PROMPT)
                all_results.append(result)
                benchmarked.add(model_config["name"])

                # Save partial results
                save_results(all_results, questions, OUTPUT_DIR)

                print(f"\n  ✓ {model_config['display']} complete!")
                print(f"  {len(benchmarked)}/{len(MODELS)} models done")

            else:
                # No models from our list are loaded
                print(f"\n  No benchmarking models are currently loaded.")
                if other_loaded:
                    print(f"\n  Other models are loaded ({', '.join(other_loaded)}).")
                    print(f"  These are consuming RAM. Consider unloading them.")
                print(f"\n  Please load ONE model from this list:")
                for mc in MODELS:
                    status = "✓" if mc["name"] in benchmarked else " "
                    print(f"    [{status}] {mc['display']} ({mc['name']})")
                print(f"\n  Press Enter when ready...")
                input()
                continue  # Loop back to check again

    # Non-sequential mode: all models must be loaded
    else:
        print(f"\nConfigured models:")
        for m in MODELS:
            status = "✓ loaded" if m["name"] in available else "✗ NOT FOUND"
            print(f"  [{status}] {m['display']} ({m['name']})")

        missing = [m for m in MODELS if m["name"] not in available]
        if missing:
            print(f"\n  The following models were not found in LM Studio:")
            for m in missing:
                print(f"    - {m['display']} ({m['name']})")
            print(f"\n  Use --sequential to benchmark models one at a time, or load all models first.")
            return

        # Run benchmarks
        all_results = []
        for model_config in MODELS:
            result = benchmark_model(client, model_config, questions, MAX_TOKENS, TEMPERATURE, SYSTEM_PROMPT)
            all_results.append(result)

    # Print and save final results
    print_summary_table(all_results)
    save_results(all_results, questions, OUTPUT_DIR)

    print(f"\n{'='*80}")
    print("  Benchmark complete!")
    print(f"{'='*80}\n")


if __name__ == "__main__":
    main()
