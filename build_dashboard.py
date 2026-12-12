import json
import os
from datetime import datetime
import numpy as np

# Privacy-friendly analytics (GoatCounter — no cookies, GDPR-friendly).
# Uses https://<GOATCOUNTER_CODE>.goatcounter.com; override via env var GOATCOUNTER_CODE
# or set to "" to disable tracking completely.
GOATCOUNTER_CODE = os.environ.get("GOATCOUNTER_CODE", "great-llm-race").strip()
goatcounter_tag = (
    f'  <script data-goatcounter="https://{GOATCOUNTER_CODE}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'
    if GOATCOUNTER_CODE else ""
)

# Read monthly and milestones JSON
with open("monthly.json", "r") as f:
    monthly_data = json.load(f)

with open("milestones.json", "r") as f:
    milestones_data = json.load(f)

with open("omggif.min.js", "r") as f:
    omggif_js = f.read()

# Dynamic timeline metadata derived from monthly_data
max_month_idx = max(row["month_idx"] for row in monthly_data) - 1
total_months = max_month_idx + 1
latest_row = max(monthly_data, key=lambda r: r["month_idx"])
latest_month_str = latest_row["month"]
latest_year = latest_row["date"][:4]

# Compute smooth interpolated metric trajectories across months (null-safe for sparse modern benchmarks)
num_cols = ["gpqa", "swe_bench", "arena_elo", "cost_per_m", "tokens_per_dollar", 
            "tokens_per_sec", "mmlu_pro", "mmlu", "coding", "params_b",
            "aime_2024", "context_k", "active_params_b", "math_500", "genebench_pro",
            "hle", "frontier_math", "terminal_bench", "aa_index", "biobench"]

for fam in set(m["family"] for m in milestones_data):
    f_miles = sorted([m for m in milestones_data if m["family"] == fam], key=lambda x: x["release_date"])
    f_monthly = [m for m in monthly_data if m["family"] == fam]
    for col in num_cols:
        valid_pairs = [
            (datetime.strptime(m["release_date"], "%Y-%m-%d").timestamp(), float(m[col]))
            for m in f_miles
            if m.get(col) is not None
        ]
        if not valid_pairs:
            for row in f_monthly:
                row[col + "_smooth"] = None
            continue
        v_dates = [p[0] for p in valid_pairs]
        v_vals = [p[1] for p in valid_pairs]
        first_valid_ts = v_dates[0]
        for row in f_monthly:
            row_dt = datetime.strptime(row["date"], "%Y-%m-%d").timestamp()
            if row_dt < first_valid_ts:
                row[col + "_smooth"] = None
            elif len(v_dates) == 1:
                row[col + "_smooth"] = round(v_vals[0], 4)
            else:
                row[col + "_smooth"] = round(float(np.interp(row_dt, v_dates, v_vals)), 4)

html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>The Great LLM Race — Interactive Hans Rosling Dashboard (2020 – 2026)</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" />
{goatcounter_tag}
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
    body {{
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background-color: #F8FAFC;
    }}
    .slider {{
      -webkit-appearance: none;
      height: 8px;
      border-radius: 4px;
      background: #E2E8F0;
      outline: none;
      transition: background .2s;
    }}
    .slider::-webkit-slider-thumb {{
      -webkit-appearance: none;
      appearance: none;
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: #2563EB;
      cursor: pointer;
      box-shadow: 0 2px 6px rgba(37,99,235,0.4);
      border: 2px solid white;
    }}
    .slider::-moz-range-thumb {{
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: #2563EB;
      cursor: pointer;
      box-shadow: 0 2px 6px rgba(37,99,235,0.4);
      border: 2px solid white;
    }}
  </style>
</head>
<body class="text-slate-800 antialiased min-h-screen flex flex-col">

  <!-- Header -->
  <header class="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-sm">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap justify-between items-center gap-3">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
          <i class="fa-solid fa-chart-line text-lg"></i>
        </div>
        <div>
          <h1 class="text-lg font-bold text-slate-900 leading-tight">The Great LLM Race</h1>
          <p class="text-xs text-slate-500 font-medium">Interactive Hans Rosling Bubble Explorer (2020 – 2026)</p>
        </div>
      </div>
      <div class="flex items-center space-x-2">
        <button id="btnStoryMode" class="px-3 py-1 text-xs font-semibold rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 border border-indigo-200 transition flex items-center space-x-1.5 shadow-sm">
          <i class="fa-solid fa-book-open"></i>
          <span>Milestones</span>
        </button>
        <button id="btnPositiveTrends" class="px-3 py-1 text-xs font-semibold rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200 transition flex items-center space-x-1.5 shadow-sm">
          <i class="fa-solid fa-seedling"></i>
          <span>Positive Trends</span>
        </button>
        <button id="btnToggleTable" class="px-3 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition border border-slate-200">
          <i class="fa-solid fa-table me-1"></i> Data
        </button>
        <button id="btnToggleAbout" class="px-3 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition border border-slate-200">
          <i class="fa-solid fa-circle-info me-1"></i> About
        </button>
        <button id="btnOpenExport" class="px-3 py-1 text-xs font-semibold rounded-lg bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white shadow-sm flex items-center space-x-1.5 transition">
          <i class="fa-solid fa-video"></i>
          <span>Export Video / GIF</span>
        </button>
      </div>
    </div>
  </header>

  <!-- Main Container -->
  <main class="max-w-7xl mx-auto px-4 sm:px-6 py-4 flex-1 w-full grid grid-cols-1 lg:grid-cols-12 gap-5">

    <!-- Sidebar Controls -->
    <aside class="lg:col-span-3 space-y-4">
      
      <!-- Presets Card -->
      <div class="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Curated 2D Presets</label>
        <select id="selectPreset" class="w-full text-xs font-medium border border-slate-300 rounded-lg p-2.5 bg-slate-50 hover:bg-white focus:ring-2 focus:ring-blue-500 focus:outline-none transition">
          <option value="custom">Custom Selection</option>
          <option value="preset_a" selected>Frontier Reasoning: GPQA vs SWE-bench</option>
          <option value="preset_frontier_2026">Unsaturated Frontier: HLE vs Terminal-Bench</option>
          <option value="preset_bio">Biomedical & Genomics Frontier: GPQA vs GeneBench-Pro</option>
          <option value="preset_biobench">Agentic Biology Frontier: GPQA vs LatchBio BioBench</option>
          <option value="preset_aa_econ">Intelligence vs Cost: Tokens/$ vs AA Intelligence Index</option>
          <option value="preset_reasoning">Reasoning Paradigm: Olympiad Math (AIME) vs SWE-bench</option>
          <option value="preset_context">Long-Context Frontier: Context Window (Log) vs GPQA</option>
          <option value="preset_moe">Sparse MoE Efficiency: Active Params vs Speed</option>
          <option value="preset_math_code">Competition Math vs Code: MATH-500 vs HumanEval</option>
          <option value="preset_b">Economics vs Elo: Tokens/$ vs Chatbot Arena Elo</option>
          <option value="preset_c">Quality vs Throughput: Generation Speed vs MMLU-Pro</option>
          <option value="preset_d">Classic: General Knowledge vs Code (MMLU vs HumanEval)</option>
          <option value="preset_e">Cost vs Speed: Cost/1M vs Generation Speed</option>
        </select>
      </div>

      <!-- Axes Configuration -->
      <div class="bg-white p-4 rounded-xl border border-slate-200 shadow-sm space-y-3">
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500">Axis Selection</label>
        
        <!-- X Axis -->
        <div>
          <div class="flex justify-between items-center mb-1">
            <span class="text-xs font-semibold text-slate-700">X-Axis Metric</span>
            <label class="inline-flex items-center cursor-pointer text-xs text-slate-500">
              <input type="checkbox" id="chkLogX" class="sr-only peer">
              <div class="w-7 h-4 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-3 after:w-3 after:transition-all peer-checked:bg-blue-600 relative"></div>
              <span class="ml-1.5 text-[11px] font-medium">Log</span>
            </label>
          </div>
          <select id="selectX" class="w-full text-xs font-medium border border-slate-300 rounded-lg p-2 bg-white focus:ring-2 focus:ring-blue-500 focus:outline-none"></select>
        </div>

        <!-- Y Axis -->
        <div>
          <div class="flex justify-between items-center mb-1">
            <span class="text-xs font-semibold text-slate-700">Y-Axis Metric</span>
            <label class="inline-flex items-center cursor-pointer text-xs text-slate-500">
              <input type="checkbox" id="chkLogY" class="sr-only peer">
              <div class="w-7 h-4 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-3 after:w-3 after:transition-all peer-checked:bg-blue-600 relative"></div>
              <span class="ml-1.5 text-[11px] font-medium">Log</span>
            </label>
          </div>
          <select id="selectY" class="w-full text-xs font-medium border border-slate-300 rounded-lg p-2 bg-white focus:ring-2 focus:ring-blue-500 focus:outline-none"></select>
        </div>

        <div class="pt-2 border-t border-slate-100">
          <label class="inline-flex items-center cursor-pointer text-xs text-slate-700">
            <input type="checkbox" id="chkLockAxes" checked class="sr-only peer">
            <div class="w-7 h-4 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-3 after:w-3 after:transition-all peer-checked:bg-blue-600 relative"></div>
            <span class="ml-2 font-semibold text-slate-800">Lock Fixed Axes (Hans Rosling)</span>
          </label>
          <p class="text-[10.5px] text-slate-400 mt-0.5 leading-snug">Keeps global bounds fixed across 2020–2026 to reveal true motion without rescaling.</p>
        </div>
      </div>

      <!-- Bubble Visual Settings -->
      <div class="bg-white p-4 rounded-xl border border-slate-200 shadow-sm space-y-3">
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500">Bubble Appearance</label>
        
        <div>
          <span class="text-xs font-semibold text-slate-700 block mb-1">Size Metric</span>
          <select id="selectSize" class="w-full text-xs font-medium border border-slate-300 rounded-lg p-2 bg-white focus:ring-2 focus:ring-blue-500 focus:outline-none">
            <option value="params_b" selected>Total Parameters (Billions)</option>
            <option value="active_params_b">Active Parameters (Sparse MoE Billions)</option>
            <option value="context_k">Context Window Size (Kilotokens)</option>
            <option value="cost_per_m">Inference Cost ($/1M Tokens)</option>
            <option value="fixed">Uniform Size (Fixed)</option>
          </select>
        </div>

        <div>
          <div class="flex justify-between text-xs text-slate-600 mb-1">
            <span>Bubble Scale</span>
            <span id="lblScaleVal" class="font-bold">28px</span>
          </div>
          <input id="rngScale" type="range" min="15" max="50" value="28" class="w-full slider" />
        </div>

        <div class="pt-2 border-t border-slate-100 space-y-2.5">
          <label class="flex items-center space-x-2 text-xs text-slate-700 cursor-pointer">
            <input type="checkbox" id="chkSmoothMotion" checked class="rounded text-blue-600 focus:ring-blue-500 h-3.5 w-3.5" />
            <span class="font-semibold text-slate-800">Smooth Continuous Motion</span>
          </label>

          <!-- Trajectory Trail Mode -->
          <div>
            <span class="text-xs font-semibold text-slate-700 block mb-1">Trajectory Trails</span>
            <div class="grid grid-cols-3 gap-1 bg-slate-100 p-1 rounded-lg text-xs font-medium text-center">
              <button type="button" class="trail-mode-btn py-1 rounded bg-white text-blue-600 shadow-sm" data-trail="comet">☄️ Comet</button>
              <button type="button" class="trail-mode-btn py-1 rounded text-slate-600 hover:text-slate-900" data-trail="full">Full</button>
              <button type="button" class="trail-mode-btn py-1 rounded text-slate-600 hover:text-slate-900" data-trail="off">Off</button>
            </div>
          </div>

          <!-- Comet Tail Settings (Visible when Comet mode is active) -->
          <div id="cometSettings" class="space-y-1.5 bg-blue-50/70 p-2.5 rounded-lg border border-blue-100 transition">
            <div class="flex justify-between text-[11px] text-slate-700">
              <span class="font-semibold text-blue-950">Comet Tail Length</span>
              <span id="lblCometLen" class="font-bold text-blue-700">12 Months</span>
            </div>
            <input id="rngCometLen" type="range" min="3" max="36" value="12" step="1" class="w-full slider" />
            <p class="text-[10px] text-slate-500 leading-tight">Recent trajectory with fading dust beads behind active models.</p>
          </div>

          <label class="flex items-center space-x-2 text-xs text-slate-700 cursor-pointer pt-0.5">
            <input type="checkbox" id="chkLabels" checked class="rounded text-blue-600 focus:ring-blue-500 h-3.5 w-3.5" />
            <span>Show Model Name Labels</span>
          </label>
        </div>
      </div>

      <!-- Filters -->
      <div class="bg-white p-4 rounded-xl border border-slate-200 shadow-sm space-y-3">
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500">Filters</label>
        
        <div>
          <span class="text-xs font-semibold text-slate-700 block mb-1">Access Type</span>
          <div class="grid grid-cols-3 gap-1 bg-slate-100 p-1 rounded-lg text-xs font-medium text-center">
            <button class="filter-access py-1 rounded bg-white text-blue-600 shadow-sm" data-access="All">All</button>
            <button class="filter-access py-1 rounded text-slate-600 hover:text-slate-900" data-access="Closed">Closed</button>
            <button class="filter-access py-1 rounded text-slate-600 hover:text-slate-900" data-access="Open Weight">Open</button>
          </div>
        </div>

        <div>
          <div class="flex justify-between items-center mb-1">
            <span class="text-xs font-semibold text-slate-700">Model Families</span>
            <div class="space-x-1 text-[11px]">
              <button id="btnAllFam" class="text-blue-600 hover:underline">All</button>
              <span class="text-slate-300">|</span>
              <button id="btnNoneFam" class="text-slate-500 hover:underline">None</button>
            </div>
          </div>
          <div id="familyCheckboxes" class="grid grid-cols-2 gap-1.5 pt-1"></div>
        </div>
      </div>

    </aside>

    <!-- Main Visualization Column -->
    <section class="lg:col-span-9 space-y-4 flex flex-col">
      
      <!-- KPI Row -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
        
        <div class="bg-white p-3 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-3">
          <div class="w-9 h-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center text-sm font-bold">
            <i class="fa-regular fa-calendar"></i>
          </div>
          <div class="overflow-hidden">
            <p class="text-[11px] text-slate-500 font-semibold uppercase">Timeline Month</p>
            <p id="kpiMonth" class="text-sm font-bold text-slate-800 truncate">{latest_month_str}</p>
          </div>
        </div>

        <div class="bg-white p-3 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-3">
          <div class="w-9 h-9 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center text-sm font-bold">
            <i class="fa-solid fa-trophy"></i>
          </div>
          <div class="overflow-hidden">
            <p class="text-[11px] text-slate-500 font-semibold uppercase truncate">Frontier Leader</p>
            <p id="kpiLeader" class="text-sm font-bold text-slate-800 truncate">—</p>
          </div>
        </div>

        <div class="bg-white p-3 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-3">
          <div class="w-9 h-9 rounded-lg bg-cyan-50 text-cyan-600 flex items-center justify-center text-sm font-bold">
            <i class="fa-solid fa-bolt"></i>
          </div>
          <div class="overflow-hidden">
            <p class="text-[11px] text-slate-500 font-semibold uppercase truncate">Speed Champion</p>
            <p id="kpiSpeed" class="text-sm font-bold text-slate-800 truncate">—</p>
          </div>
        </div>

        <div class="bg-white p-3 rounded-xl border border-slate-200 shadow-sm flex items-center space-x-3">
          <div class="w-9 h-9 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center text-sm font-bold">
            <i class="fa-solid fa-coins"></i>
          </div>
          <div class="overflow-hidden">
            <p class="text-[11px] text-slate-500 font-semibold uppercase truncate">Cost Champion</p>
            <p id="kpiCost" class="text-sm font-bold text-slate-800 truncate">—</p>
          </div>
        </div>

      </div>

      <!-- Timeline Player Bar -->
      <div class="bg-white p-3.5 rounded-xl border border-slate-200 shadow-sm space-y-2">
        <div class="flex flex-wrap justify-between items-center gap-2">
          <div class="flex items-center space-x-2">
            <button id="btnPlay" class="w-8 h-8 rounded-lg bg-blue-600 hover:bg-blue-700 text-white flex items-center justify-center text-xs shadow-sm transition">
              <i class="fa-solid fa-play"></i>
            </button>
            <button id="btnPrev" class="w-8 h-8 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 flex items-center justify-center text-xs transition">
              <i class="fa-solid fa-backward-step"></i>
            </button>
            <button id="btnNext" class="w-8 h-8 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 flex items-center justify-center text-xs transition">
              <i class="fa-solid fa-forward-step"></i>
            </button>
            <span class="text-xs font-bold text-slate-700 ml-1" id="lblCurrentMonth">{latest_month_str}</span>
          </div>

          <!-- Landmark Chapter Badges -->
          <div class="flex items-center space-x-1 text-[11px] overflow-x-auto py-0.5">
            <button class="chapter-btn px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-slate-700 font-medium transition" data-chapter="0">1. Dawn (2020)</button>
            <button class="chapter-btn px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-slate-700 font-medium transition" data-chapter="1">2. ChatGPT (2022)</button>
            <button class="chapter-btn px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-slate-700 font-medium transition" data-chapter="2">3. GPT-4 (2023)</button>
            <button class="chapter-btn px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-slate-700 font-medium transition" data-chapter="3">4. Open Source (2024)</button>
            <button class="chapter-btn px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-slate-700 font-medium transition" data-chapter="4">5. 2M & Sonnet (2024)</button>
            <button class="chapter-btn px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-slate-700 font-medium transition" data-chapter="5">6. Reasoning (o1 & R1)</button>
            <button class="chapter-btn px-2.5 py-1 rounded-lg border border-blue-200 bg-blue-50 text-blue-700 font-semibold hover:bg-blue-100 transition" data-chapter="6">7. Frontier {latest_year}</button>
          </div>
        </div>

        <div class="pt-1">
          <input id="timelineSlider" type="range" min="0" max="{max_month_idx}" value="{max_month_idx}" class="w-full slider" />
        </div>
      </div>

      <!-- Story Mode Chapter Callout Card -->
      <div id="storyCard" class="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 text-white p-4 rounded-xl border border-indigo-900/60 shadow-md relative overflow-hidden transition-all duration-300">
        <!-- Background accent subtle glow -->
        <div class="absolute -right-10 -bottom-10 w-44 h-44 bg-indigo-500/10 rounded-full blur-2xl pointer-events-none"></div>

        <div class="flex flex-wrap items-start justify-between gap-3 relative z-10">
          <div class="space-y-1.5 flex-1 min-w-[280px]">
            <div class="flex items-center space-x-2">
              <span id="storyChapterPill" class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-500/30 text-indigo-300 border border-indigo-500/40 uppercase tracking-wide">
                Chapter 7 of 7
              </span>
              <span id="storyBadge" class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                Present Frontier
              </span>
              <span id="storyDate" class="text-xs font-semibold text-slate-300">September 2026</span>
            </div>

            <h3 id="storyTitle" class="text-base font-bold text-white tracking-tight leading-snug">
              Frontier Convergence: The 2026 Horizon
            </h3>

            <p id="storyDescription" class="text-xs text-slate-300 leading-relaxed font-normal">
              The frontier converges with GPT-5, Claude 4.5 Sonnet, DeepSeek V5/R3, and Gemini 3.0 Pro exceeding 92% on GPQA Diamond and 80%+ on autonomous software engineering.
            </p>

            <div id="storyModels" class="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
              <span class="text-slate-400 text-[10px] uppercase font-bold tracking-wider mr-1">Models:</span>
            </div>
          </div>

          <!-- Story Card Action Panel -->
          <div class="flex flex-col sm:items-end justify-between space-y-2 shrink-0 relative z-10">
            <div class="flex items-center space-x-1.5">
              <button id="btnStoryPrev" class="px-2.5 py-1 text-xs rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition flex items-center space-x-1" title="Previous Chapter">
                <i class="fa-solid fa-arrow-left"></i>
                <span class="hidden sm:inline">Prev</span>
              </button>
              <button id="btnStoryNext" class="px-2.5 py-1 text-xs rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition flex items-center space-x-1" title="Next Chapter">
                <span class="hidden sm:inline">Next</span>
                <i class="fa-solid fa-arrow-right"></i>
              </button>
              <button id="btnCloseStory" class="w-6 h-6 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white flex items-center justify-center text-xs transition ml-1" title="Hide Story Card">
                <i class="fa-solid fa-xmark"></i>
              </button>
            </div>

            <button id="btnStoryApplyPreset" class="text-[11px] px-2.5 py-1 rounded-lg bg-indigo-900/60 hover:bg-indigo-800/80 text-indigo-200 border border-indigo-700/50 transition flex items-center space-x-1 self-start sm:self-end">
              <i class="fa-solid fa-sliders text-[10px]"></i>
              <span id="lblRecommendedPreset">Apply Recommended Axes</span>
            </button>
          </div>
        </div>
      </div>

      <!-- Positive Trends (Factfulness / OWID Lens) Callout Card -->
      <div id="positiveTrendsCard" class="hidden bg-gradient-to-r from-emerald-950 via-teal-950 to-slate-900 text-white p-4 rounded-xl border border-emerald-800/60 shadow-md relative overflow-hidden transition-all duration-300">
        <div class="absolute -right-10 -bottom-10 w-44 h-44 bg-emerald-500/10 rounded-full blur-2xl pointer-events-none"></div>

        <div class="space-y-2.5 relative z-10">
          <!-- Trend Selector Pills + Nav -->
          <div class="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-emerald-800/50">
            <div id="ptPills" class="flex flex-wrap items-center gap-1.5 text-[11px]"></div>
            <div class="flex items-center space-x-1.5 shrink-0">
              <button id="btnPtPrev" class="px-2 py-1 text-xs rounded-lg bg-emerald-900/70 hover:bg-emerald-800 text-emerald-100 border border-emerald-700/60 transition" title="Previous Theme">
                <i class="fa-solid fa-arrow-left"></i>
              </button>
              <button id="btnPtNext" class="px-2 py-1 text-xs rounded-lg bg-emerald-900/70 hover:bg-emerald-800 text-emerald-100 border border-emerald-700/60 transition" title="Next Theme">
                <i class="fa-solid fa-arrow-right"></i>
              </button>
              <button id="btnClosePt" class="w-6 h-6 rounded-lg bg-emerald-900/70 hover:bg-emerald-800 text-emerald-300 hover:text-white flex items-center justify-center text-xs transition ml-1" title="Hide Positive Trends">
                <i class="fa-solid fa-xmark"></i>
              </button>
            </div>
          </div>

          <!-- Active Trend Content -->
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div class="space-y-1 flex-1 min-w-[280px]">
              <div class="flex flex-wrap items-center gap-2">
                <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/25 text-emerald-200 border border-emerald-400/40 uppercase tracking-wide">
                  <i class="fa-solid fa-seedling mr-1"></i>Factfulness Lens
                </span>
                <span id="ptStatBadge" class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-teal-500/20 text-teal-200 border border-teal-400/30"></span>
              </div>
              <h3 id="ptTitle" class="text-base font-bold text-white tracking-tight leading-snug"></h3>
              <p id="ptDescription" class="text-xs text-emerald-100/85 leading-relaxed font-normal"></p>
            </div>
            <div class="flex flex-col sm:items-end justify-end shrink-0">
              <button id="btnPtAnimate" class="text-[11px] px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold shadow-sm transition flex items-center space-x-1.5">
                <i class="fa-solid fa-play text-[10px]"></i>
                <span>Replay This Trend</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- Chart Container -->
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-2 flex-1 flex flex-col min-h-[580px]">
        <div class="flex justify-between items-center px-3 pt-2 pb-1 text-xs text-slate-500 font-medium">
          <span id="chartHeading" class="font-bold text-slate-800 text-sm">Reasoning Frontier (GPQA vs SWE-bench)</span>
          <div class="flex items-center space-x-3">
            <span class="inline-flex items-center"><span class="w-2.5 h-2.5 rounded-full bg-slate-700 mr-1.5"></span> Closed / Proprietary (Solid)</span>
            <span class="inline-flex items-center"><span class="w-2.5 h-2.5 rounded-full border-2 border-slate-700 bg-white mr-1.5"></span> Open Weight (Hollow)</span>
          </div>
        </div>
        <div id="plotlyChart" class="w-full flex-1 min-h-[550px]"></div>
      </div>

    </section>

  </main>

  <!-- Expandable Data Table Modal / Section -->
  <div id="tableSection" class="fixed inset-0 bg-slate-900/40 backdrop-blur-sm z-50 hidden flex items-center justify-center p-4">
    <div class="bg-white rounded-2xl max-w-6xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-slate-200 overflow-hidden">
      <div class="px-6 py-4 border-b border-slate-200 flex justify-between items-center">
        <div>
          <h3 class="text-base font-bold text-slate-900">Landmark Model Release Dataset (2020 – {latest_year})</h3>
          <p class="text-xs text-slate-500">{len(milestones_data)} landmark frontier & open-weight releases with 16 evaluated benchmarks</p>
        </div>
        <button id="btnCloseTable" class="w-8 h-8 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center text-sm">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </div>
      <div class="px-6 py-2.5 bg-slate-50 border-b border-slate-200 text-[11px] text-slate-600 flex flex-wrap items-center gap-x-3 gap-y-1">
        <span class="font-bold text-slate-700 uppercase tracking-wide"><i class="fa-solid fa-link text-blue-600 mr-1"></i>Data Sources:</span>
        <a href="https://benchmarks.bio" target="_blank" class="text-blue-600 hover:underline font-medium">LatchBio BioBench (benchmarks.bio)</a>
        <span class="text-slate-300">•</span>
        <a href="https://www.biorxiv.org/content/10.64898/2026.06.29.735386v2" target="_blank" class="text-blue-600 hover:underline font-medium">GeneBench-Pro (OpenAI / bioRxiv)</a>
        <span class="text-slate-300">•</span>
        <a href="https://epoch.ai/benchmarks" target="_blank" class="text-blue-600 hover:underline font-medium">Epoch AI Benchmark Hub</a>
        <span class="text-slate-300">•</span>
        <a href="https://artificialanalysis.ai/" target="_blank" class="text-blue-600 hover:underline font-medium">Artificial Analysis</a>
        <span class="text-slate-300">•</span>
        <a href="https://openrouter.ai/" target="_blank" class="text-blue-600 hover:underline font-medium">OpenRouter Pricing</a>
        <span class="text-slate-300">•</span>
        <a href="https://lmarena.ai/" target="_blank" class="text-blue-600 hover:underline font-medium">LMArena</a>
        <span class="text-slate-400 ml-auto">("—" denotes unevaluated true null)</span>
      </div>
      <div class="p-4 border-b border-slate-100 flex items-center justify-between">
        <input id="tblSearch" type="text" placeholder="Filter by model, family, or developer..." class="text-xs border border-slate-300 rounded-lg px-3 py-2 w-72 focus:outline-none focus:ring-2 focus:ring-blue-500" />
        <span id="tblCount" class="text-xs text-slate-500 font-medium">Showing {len(milestones_data)} models</span>
      </div>
      <div class="overflow-auto flex-1 p-4">
        <table class="w-full text-xs text-left text-slate-700">
          <thead class="text-[11px] text-slate-500 uppercase bg-slate-50 sticky top-0 border-b border-slate-200">
            <tr>
              <th class="py-2.5 px-3">Family</th>
              <th class="py-2.5 px-3">Model</th>
              <th class="py-2.5 px-3">Release Date</th>
              <th class="py-2.5 px-3">Access</th>
              <th class="py-2.5 px-3">Params</th>
              <th class="py-2.5 px-3">Active</th>
              <th class="py-2.5 px-3">Context</th>
              <th class="py-2.5 px-3">AIME 2024</th>
              <th class="py-2.5 px-3">MATH-500</th>
              <th class="py-2.5 px-3">GPQA</th>
              <th class="py-2.5 px-3">SWE-bench</th>
              <th class="py-2.5 px-3">GeneBench-Pro</th>
              <th class="py-2.5 px-3">BioBench</th>
              <th class="py-2.5 px-3">HLE</th>
              <th class="py-2.5 px-3">FrontierMath</th>
              <th class="py-2.5 px-3">Terminal-Bench</th>
              <th class="py-2.5 px-3">AA Index</th>
              <th class="py-2.5 px-3">Arena Elo</th>
              <th class="py-2.5 px-3">Tokens/s</th>
              <th class="py-2.5 px-3">MMLU-Pro</th>
              <th class="py-2.5 px-3">MMLU</th>
              <th class="py-2.5 px-3">HumanEval</th>
              <th class="py-2.5 px-3">Cost / 1M</th>
              <th class="py-2.5 px-3">Tokens / $</th>
            </tr>
          </thead>
          <tbody id="tblBody" class="divide-y divide-slate-100 font-medium"></tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- About & Data Sources Modal -->
  <div id="aboutModal" class="fixed inset-0 bg-slate-900/40 backdrop-blur-sm z-50 hidden flex items-center justify-center p-4">
    <div class="bg-white rounded-2xl max-w-5xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-slate-200 overflow-hidden">
      <!-- Modal Header -->
      <div class="px-6 py-4 border-b border-slate-200 flex justify-between items-center bg-slate-50">
        <div class="flex items-center space-x-3">
          <div class="w-9 h-9 rounded-xl bg-blue-600 text-white flex items-center justify-center text-base shadow-sm">
            <i class="fa-solid fa-circle-info"></i>
          </div>
          <div>
            <h3 class="text-base font-bold text-slate-900">About The Great LLM Race</h3>
            <p class="text-xs text-slate-500">Methodology, Benchmark Definitions & Comprehensive Data Sources</p>
          </div>
        </div>
        <button id="btnCloseAbout" class="w-8 h-8 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center text-sm transition">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </div>

      <!-- Scrollable Modal Content -->
      <div class="overflow-y-auto flex-1 p-6 space-y-6 text-slate-700 text-xs leading-relaxed">
        
        <!-- 1. Overview & Visual Methodology -->
        <section class="space-y-3">
          <div class="flex items-center space-x-2 text-slate-900 font-bold text-sm">
            <i class="fa-solid fa-compass text-blue-600"></i>
            <span>Overview & Visual Methodology</span>
          </div>
          <p class="text-slate-600 leading-normal">
            This interactive dashboard adapts the classic <strong class="text-slate-900">Hans Rosling (Gapminder / Our World in Data)</strong> visual methodology to trace the exponential evolution of artificial intelligence foundation models from June 2020 through September 2026. Rather than relying on static snapshot leaderboards, it visualizes the dynamic, multidimensional trajectories of competing model families across 76 consecutive months.
          </p>
          <div class="grid grid-cols-1 md:grid-cols-4 gap-3 pt-1">
            <div class="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1">
              <div class="font-bold text-blue-700 flex items-center space-x-1.5">
                <i class="fa-solid fa-timeline text-xs"></i>
                <span>Family Trajectories</span>
              </div>
              <p class="text-[11px] text-slate-500 leading-snug">Each bubble tracks the current flagship state of a persistent model family (GPT, Claude, Gemini, Llama, Mistral, Qwen, DeepSeek, Grok) with optional fading comet dust trails.</p>
            </div>
            <div class="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1">
              <div class="font-bold text-emerald-700 flex items-center space-x-1.5">
                <i class="fa-solid fa-circle-dot text-xs"></i>
                <span>Open vs. Closed Access</span>
              </div>
              <p class="text-[11px] text-slate-500 leading-snug">Solid filled discs represent proprietary commercial APIs. Hollow rings with colored borders represent open-weight model releases available for self-hosting.</p>
            </div>
            <div class="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1">
              <div class="font-bold text-indigo-700 flex items-center space-x-1.5">
                <i class="fa-solid fa-expand text-xs"></i>
                <span>Dynamic Bubble Sizing</span>
              </div>
              <p class="text-[11px] text-slate-500 leading-snug">Map bubble radii to Total Parameters (7B–1000B+), Sparse MoE Active Parameters, Context Window Capacity (kilotokens), or standard API Inference Cost.</p>
            </div>
            <div class="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1">
              <div class="font-bold text-amber-700 flex items-center space-x-1.5">
                <i class="fa-solid fa-lock text-xs"></i>
                <span>Fixed Rosling Coordinates</span>
              </div>
              <p class="text-[11px] text-slate-500 leading-snug">Maintains constant global coordinate bounds over the entire 6-year span to reveal genuine evolutionary velocity without deceptive visual auto-rescaling.</p>
            </div>
          </div>
        </section>

        <!-- 2. Benchmark Datasets & Evaluation Sources -->
        <section class="space-y-3">
          <div class="flex items-center space-x-2 text-slate-900 font-bold text-sm">
            <i class="fa-solid fa-database text-blue-600"></i>
            <span>Benchmark Datasets & Evaluation Sources</span>
          </div>
          <p class="text-slate-600 leading-normal">
            All benchmark measurements are curated from peer-reviewed scientific publications, standardized public evaluation harnesses, official laboratory technical reports, and independent benchmarking authorities:
          </p>
          <div class="border border-slate-200 rounded-xl overflow-hidden shadow-sm">
            <table class="w-full text-left text-xs">
              <thead class="bg-slate-100/80 text-[11px] font-semibold text-slate-600 uppercase border-b border-slate-200">
                <tr>
                  <th class="py-2.5 px-3">Benchmark Metric</th>
                  <th class="py-2.5 px-3">Primary Research Source & Authors</th>
                  <th class="py-2.5 px-3">Evaluation Protocol</th>
                  <th class="py-2.5 px-3">Primary Data Source / Leaderboard</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 bg-white">
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">GPQA Diamond (%)</td>
                  <td class="py-2 px-3">
                    <div>Rein et al. (2023), NYU & Anthropic</div>
                    <a href="https://arxiv.org/abs/2311.12022" target="_blank" class="text-blue-600 hover:underline">arXiv:2311.12022</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">198 Google-proof, PhD-level questions in Biology, Chemistry, and Physics. Zero-shot / CoT evaluation on expert-validated diamond subset.</td>
                  <td class="py-2 px-3 text-slate-600">Official lab technical reports (OpenAI, Anthropic, Google DeepMind, DeepSeek, Meta AI).</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">SWE-bench Verified (%)</td>
                  <td class="py-2 px-3">
                    <div>Jimenez et al. (2024), Princeton NLP & OpenAI</div>
                    <a href="https://arxiv.org/abs/2310.06770" target="_blank" class="text-blue-600 hover:underline">arXiv:2310.06770</a> | 
                    <a href="https://www.swebench.com/" target="_blank" class="text-blue-600 hover:underline">swebench.com</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">Autonomous resolution of 500 human-verified real-world GitHub issues. Scored on passing complete repository regression test suites.</td>
                  <td class="py-2 px-3 text-slate-600">Princeton SWE-bench Official Leaderboard & developer verified evaluation submissions.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">GeneBench-Pro (%)</td>
                  <td class="py-2 px-3">
                    <div>OpenAI (2026)</div>
                    <a href="https://www.biorxiv.org/content/10.64898/2026.06.29.735386v2" target="_blank" class="text-blue-600 hover:underline">bioRxiv:735386v2</a> | 
                    <a href="https://openai.com/index/introducing-genebench-pro/" target="_blank" class="text-blue-600 hover:underline">OpenAI</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">129 multi-stage computational biology, genomics, and translational biomedicine analysis tasks scored on strict end-to-end pass rate. Unevaluated models are stored as true nulls.</td>
                  <td class="py-2 px-3 text-slate-600">GeneBench-Pro preprint & third-party evaluations (Artificial Analysis / Mercor).</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">LatchBio BioBench (%)</td>
                  <td class="py-2 px-3">
                    <div>LatchBio (2026)</div>
                    <a href="https://benchmarks.bio" target="_blank" class="text-blue-600 hover:underline">benchmarks.bio</a> | 
                    <a href="https://latch.bio/" target="_blank" class="text-blue-600 hover:underline">latch.bio</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">1,200+ end-to-end experimental biology analyses in sandboxed bioinformatics environments (single-cell, spatial transcriptomics, variants, pharmacology, oncology). Evaluated with standardized agent harnesses; unevaluated models stored as true nulls.</td>
                  <td class="py-2 px-3 text-slate-600">LatchBio Benchmarks Leaderboard (benchmarks.bio) & Artificial Analysis partnership.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">Humanity's Last Exam (HLE %)</td>
                  <td class="py-2 px-3">
                    <div>Center for AI Safety & Scale AI (2025)</div>
                    <a href="https://agi.safe.ai/" target="_blank" class="text-blue-600 hover:underline">agi.safe.ai</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">Search-resistant, expert-authored frontier questions across 100+ academic disciplines designed to remain unsaturated beyond GPQA and MMLU-Pro.</td>
                  <td class="py-2 px-3 text-slate-600">Artificial Analysis API v2 & Epoch AI Benchmark Hub.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">FrontierMath (%)</td>
                  <td class="py-2 px-3">
                    <div>Epoch AI (2024–2026)</div>
                    <a href="https://epoch.ai/frontiermath" target="_blank" class="text-blue-600 hover:underline">epoch.ai/frontiermath</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">Unpublished, research-level mathematics problems authored by professional mathematicians to test deep reasoning beyond saturated AIME/MATH suites.</td>
                  <td class="py-2 px-3 text-slate-600">Epoch AI Benchmark Hub & Artificial Analysis API v2.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">Terminal-Bench (%)</td>
                  <td class="py-2 px-3">
                    <div>Stanford / Laude Institute (2025–2026)</div>
                    <a href="https://www.tbench.ai/" target="_blank" class="text-blue-600 hover:underline">tbench.ai</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">End-to-end autonomous command-line, DevOps, and systems engineering tasks executed inside real container environments.</td>
                  <td class="py-2 px-3 text-slate-600">Artificial Analysis API v2 & Epoch AI Benchmark Hub.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">AA Intelligence Index</td>
                  <td class="py-2 px-3">
                    <div>Artificial Analysis</div>
                    <a href="https://artificialanalysis.ai/" target="_blank" class="text-blue-600 hover:underline">artificialanalysis.ai</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">Composite non-saturating intelligence index aggregating reasoning, coding, math, and knowledge evaluations on a unified scale.</td>
                  <td class="py-2 px-3 text-slate-600">Artificial Analysis Data API v2.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">AIME 2024 (%)</td>
                  <td class="py-2 px-3">
                    <div>Mathematical Association of America (MAA)</div>
                    <span class="text-slate-400">American Invitational Mathematics Exam (2024)</span>
                  </td>
                  <td class="py-2 px-3 text-slate-600">30 competition-grade mathematics problems with integer solutions [000–999]. Pass@1 accuracy with reasoning/test-time compute.</td>
                  <td class="py-2 px-3 text-slate-600">OpenAI o1/o3 technical cards, DeepSeek-R1 evaluation report, Anthropic Claude 3.7 reports.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">MATH-500 (%)</td>
                  <td class="py-2 px-3">
                    <div>Hendrycks et al. (2021) / Lightman et al. (OpenAI, 2023)</div>
                    <a href="https://arxiv.org/abs/2103.03874" target="_blank" class="text-blue-600 hover:underline">arXiv:2103.03874</a> & 
                    <a href="https://arxiv.org/abs/2305.20050" target="_blank" class="text-blue-600 hover:underline">arXiv:2305.20050</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">500 representative test-split problems spanning 7 mathematics domains. Graded via exact LaTeX mathematical answer parsing.</td>
                  <td class="py-2 px-3 text-slate-600">Standardized OpenAI MATH-500 test harness & official model cards.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">Chatbot Arena Elo</td>
                  <td class="py-2 px-3">
                    <div>Chiang et al. (2024), LMSYS Org / UC Berkeley</div>
                    <a href="https://arxiv.org/abs/2403.04132" target="_blank" class="text-blue-600 hover:underline">arXiv:2403.04132</a> | 
                    <a href="https://lmarena.ai/" target="_blank" class="text-blue-600 hover:underline">lmarena.ai</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">Crowdsourced, blind pairwise human preference evaluations in wild conversational prompts. Computed via Bradley-Terry rating models.</td>
                  <td class="py-2 px-3 text-slate-600">LMSYS Chatbot Arena Leaderboard (lmarena.ai) aggregate ratings.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">MMLU-Pro (%)</td>
                  <td class="py-2 px-3">
                    <div>Wang et al. (2024), TIGER Lab, Univ. of Waterloo</div>
                    <a href="https://arxiv.org/abs/2406.01574" target="_blank" class="text-blue-600 hover:underline">arXiv:2406.01574</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">12,032 rigorous questions across 14 subjects with 10 multiple-choice options (10% random guessing floor). Eliminates saturation noise.</td>
                  <td class="py-2 px-3 text-slate-600">TIGER Lab Official MMLU-Pro Leaderboard & model release cards.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">Classic MMLU (%)</td>
                  <td class="py-2 px-3">
                    <div>Hendrycks et al. (ICLR 2021), UC Berkeley</div>
                    <a href="https://arxiv.org/abs/2009.03300" target="_blank" class="text-blue-600 hover:underline">arXiv:2009.03300</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">57 undergraduate-level subjects covering STEM, humanities, and social sciences. Evaluated under standard 5-shot prompt regime.</td>
                  <td class="py-2 px-3 text-slate-600">Hugging Face Open LLM Leaderboard & foundation model whitepapers.</td>
                </tr>
                <tr class="hover:bg-slate-50/60 transition">
                  <td class="py-2 px-3 font-semibold text-slate-900">HumanEval (%)</td>
                  <td class="py-2 px-3">
                    <div>Chen et al. (2021), OpenAI</div>
                    <a href="https://arxiv.org/abs/2107.03374" target="_blank" class="text-blue-600 hover:underline">arXiv:2107.03374</a>
                  </td>
                  <td class="py-2 px-3 text-slate-600">164 hand-written Python programming problems assessing functional correctness with unit test suites (pass@1).</td>
                  <td class="py-2 px-3 text-slate-600">OpenAI Codex technical report & BigCode evaluation benchmark harness.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- 3. Computational, Economic & Architectural Sources -->
        <section class="space-y-3">
          <div class="flex items-center space-x-2 text-slate-900 font-bold text-sm">
            <i class="fa-solid fa-microchip text-blue-600"></i>
            <span>Computational, Economic & Architectural Sources</span>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div class="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
              <div class="font-bold text-slate-900 flex items-center space-x-1.5">
                <i class="fa-solid fa-bolt text-amber-500"></i>
                <span>Generation Speed (Tokens / Second)</span>
              </div>
              <p class="text-[11px] text-slate-600">Throughput represents median output tokens per second generated under sustained production load on standard high-end serving infrastructure (e.g. NVIDIA H100/H200, Google TPU v5e/v6e) with standard FP8/BF16 tensor parallelism.</p>
              <div class="text-[11px] text-slate-500"><strong class="text-slate-700">Primary Source:</strong> <a href="https://artificialanalysis.ai/" target="_blank" class="text-blue-600 hover:underline">Artificial Analysis Independent LLM Observatory</a> & provider serving benchmarks.</div>
            </div>
            <div class="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
              <div class="font-bold text-slate-900 flex items-center space-x-1.5">
                <i class="fa-solid fa-coins text-emerald-600"></i>
                <span>API Cost & Tokens per Dollar</span>
              </div>
              <p class="text-[11px] text-slate-600">Cost is normalized to USD per 1,000,000 output tokens ($/1M) at standard developer API pricing. Economic efficiency is computed as the exact reciprocal: <code class="bg-white px-1.5 py-0.5 rounded border text-slate-800">Tokens per $1 = 1,000,000 / Cost per 1M</code>.</p>
              <div class="text-[11px] text-slate-500"><strong class="text-slate-700">Primary Source:</strong> Published developer pricing from OpenAI, Anthropic, Google Cloud Vertex AI, DeepSeek Platform, Mistral AI, Together AI, and Fireworks AI.</div>
            </div>
            <div class="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
              <div class="font-bold text-slate-900 flex items-center space-x-1.5">
                <i class="fa-solid fa-layer-group text-blue-600"></i>
                <span>Model Parameters & Sparse MoE Compute</span>
              </div>
              <p class="text-[11px] text-slate-600">Distinguishes between total model parameter capacity (weights stored in memory) and active parameters executed per token in Sparse Mixture-of-Experts (MoE) architectures (e.g., DeepSeek-V3: 671B total vs. 37B active; Mixtral 8x7B: 47B total vs. 12.9B active).</p>
              <div class="text-[11px] text-slate-500"><strong class="text-slate-700">Primary Source:</strong> Architectural disclosures in official lab technical whitepapers and open-source model repository cards.</div>
            </div>
            <div class="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
              <div class="font-bold text-slate-900 flex items-center space-x-1.5">
                <i class="fa-solid fa-arrows-left-right-to-line text-rose-500"></i>
                <span>Effective Context Window (Kilotokens)</span>
              </div>
              <p class="text-[11px] text-slate-600">Native context attention window capacity expressed in kilotokens (k-tok) on a logarithmic scale, illustrating the leap from 2k tokens in 2020 (GPT-3) to 1,000k–2,000k+ tokens in Gemini 1.5/2.0 and Claude 3.5/3.7.</p>
              <div class="text-[11px] text-slate-500"><strong class="text-slate-700">Primary Source:</strong> Official provider model API specifications and documentation.</div>
            </div>
          </div>
        </section>

        <!-- 4. Data Curation & Temporal Processing Pipeline -->
        <section class="space-y-2 border-t border-slate-100 pt-4">
          <div class="flex items-center space-x-2 text-slate-900 font-bold text-sm">
            <i class="fa-solid fa-gears text-blue-600"></i>
            <span>Data Curation & Temporal Processing Pipeline</span>
          </div>
          <p class="text-slate-600 leading-normal">
            The underlying master dataset records {len(milestones_data)} verified frontier and open-weight release milestones across 8 flagship model families spanning {total_months} consecutive months (June 2020 through {latest_month_str}).
          </p>
          <ul class="list-disc list-inside space-y-1 text-[11px] text-slate-500">
            <li><strong class="text-slate-700">Discrete Milestone Mode:</strong> Preserves authentic step-function jumps, where each model family maintains its incumbent capabilities until a newer family version is formally released.</li>
            <li><strong class="text-slate-700">Continuous Smooth Mode:</strong> Applies piece-wise linear spline interpolation across months to visualize the steady industry capability velocity and frontier progression.</li>
            <li><strong class="text-slate-700">True-Null Sparse Benchmarks:</strong> Modern unsaturated benchmarks (GeneBench-Pro, LatchBio BioBench, HLE, FrontierMath, Terminal-Bench, AA Intelligence Index) store unevaluated historical models as true nulls rather than artificial zeros, cleanly hiding families on those axes until a real score exists.</li>
            <li><strong class="text-slate-700">Automated Weekly Sync:</strong> GitHub Actions periodically syncs live pricing, throughput, benchmark scores, and newly released flagship models from OpenRouter, Epoch AI Benchmark Hub, and Artificial Analysis API v2.</li>
          </ul>
        </section>

      </div>
    </div>
  </div>

  <!-- Video / Animation Export Modal -->
  <div id="exportModal" class="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 hidden flex items-center justify-center p-4">
    <div class="bg-white rounded-2xl max-w-xl w-full flex flex-col shadow-2xl border border-slate-200 overflow-hidden transition-all">
      <!-- Modal Header -->
      <div class="px-6 py-4 bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 text-white flex justify-between items-center">
        <div class="flex items-center space-x-3">
          <div class="w-9 h-9 rounded-xl bg-indigo-500/20 text-indigo-400 border border-indigo-500/30 flex items-center justify-center text-base">
            <i class="fa-solid fa-video"></i>
          </div>
          <div>
            <h3 class="text-base font-bold text-white leading-tight">Export Benchmark Animation</h3>
            <p class="text-xs text-indigo-200/80">Record full timeline (June 2020 – September 2026) directly to video or GIF</p>
          </div>
        </div>
        <button id="btnCloseExport" class="w-8 h-8 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white flex items-center justify-center text-sm transition">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </div>

      <!-- Modal Body -->
      <div class="p-6 space-y-4 text-xs text-slate-700">
        
        <!-- Format Selection -->
        <div>
          <label class="font-bold text-slate-800 block mb-2 text-xs uppercase tracking-wider">Export Format</label>
          <div class="grid grid-cols-3 gap-2">
            <label class="cursor-pointer border-2 rounded-xl p-3 flex flex-col items-center text-center space-y-1 transition hover:border-indigo-400 border-indigo-600 bg-indigo-50/50 export-fmt-card" data-format="webm">
              <input type="radio" name="exportFmt" value="webm" checked class="hidden" />
              <i class="fa-solid fa-film text-lg text-indigo-600"></i>
              <span class="font-bold text-slate-900 text-xs">WebM Video</span>
              <span class="text-[10px] text-slate-500">VP9 / High Quality</span>
            </label>

            <label class="cursor-pointer border-2 rounded-xl p-3 flex flex-col items-center text-center space-y-1 transition hover:border-indigo-400 border-slate-200 bg-white export-fmt-card" data-format="mp4">
              <input type="radio" name="exportFmt" value="mp4" class="hidden" />
              <i class="fa-brands fa-apple text-lg text-blue-600"></i>
              <span class="font-bold text-slate-900 text-xs">MP4 Video</span>
              <span class="text-[10px] text-slate-500">H.264 / Universal</span>
            </label>

            <label class="cursor-pointer border-2 rounded-xl p-3 flex flex-col items-center text-center space-y-1 transition hover:border-indigo-400 border-slate-200 bg-white export-fmt-card" data-format="gif">
              <input type="radio" name="exportFmt" value="gif" class="hidden" />
              <i class="fa-regular fa-image text-lg text-emerald-600"></i>
              <span class="font-bold text-slate-900 text-xs">Animated GIF</span>
              <span class="text-[10px] text-slate-500">Looping / Embed</span>
            </label>
          </div>
        </div>

        <!-- Resolution & Speed Row -->
        <div class="grid grid-cols-2 gap-3 pt-1">
          <div>
            <label class="font-bold text-slate-800 block mb-1">Resolution</label>
            <select id="exportResolution" class="w-full text-xs border border-slate-300 rounded-lg p-2 focus:ring-2 focus:ring-indigo-500 bg-white">
              <option value="1280x720" selected>HD 720p (1280 × 720) - Balanced</option>
              <option value="1920x1080">Full HD 1080p (1920 × 1080) - Crisp</option>
              <option value="960x540">Compact 540p (960 × 540) - Lightweight</option>
            </select>
          </div>

          <div>
            <label class="font-bold text-slate-800 block mb-1">Animation Speed</label>
            <select id="exportSpeed" class="w-full text-xs border border-slate-300 rounded-lg p-2 focus:ring-2 focus:ring-indigo-500 bg-white">
              <option value="normal" selected>Normal (~9 seconds, 8 fps)</option>
              <option value="detailed">Detailed (~15 seconds, 5 fps)</option>
              <option value="fast">Fast (~5 seconds, 14 fps)</option>
            </select>
          </div>
        </div>

        <!-- Video Overlay Options -->
        <div class="bg-slate-50 p-3 rounded-xl border border-slate-200 space-y-2">
          <span class="font-bold text-slate-800 block text-[11px] uppercase tracking-wider">Overlay & Polish</span>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <label class="flex items-center space-x-2 text-xs text-slate-700 cursor-pointer">
              <input id="chkExportHeader" type="checkbox" checked class="rounded text-indigo-600 focus:ring-indigo-500 h-3.5 w-3.5" />
              <span>Include Dynamic Title Banner</span>
            </label>
            <label class="flex items-center space-x-2 text-xs text-slate-700 cursor-pointer">
              <input id="chkExportPauseEnd" type="checkbox" checked class="rounded text-indigo-600 focus:ring-indigo-500 h-3.5 w-3.5" />
              <span>Hold Final Frame (2s at {latest_month_str})</span>
            </label>
          </div>
        </div>

        <!-- Live Progress Container (Hidden until start) -->
        <div id="exportProgressBox" class="hidden space-y-2 pt-2">
          <div class="flex justify-between items-center text-xs font-semibold">
            <span id="exportStatusText" class="text-indigo-700 flex items-center space-x-1.5">
              <i class="fa-solid fa-spinner fa-spin text-indigo-600"></i>
              <span>Rendering frame 1 of {total_months}...</span>
            </span>
            <span id="exportPercentText" class="text-slate-600">0%</span>
          </div>
          <div class="w-full bg-slate-200 rounded-full h-2.5 overflow-hidden">
            <div id="exportProgressBar" class="bg-gradient-to-r from-indigo-500 to-purple-600 h-2.5 rounded-full transition-all duration-150" style="width: 0%"></div>
          </div>
        </div>

      </div>

      <!-- Modal Footer -->
      <div class="px-6 py-3.5 bg-slate-50 border-t border-slate-200 flex justify-between items-center">
        <span class="text-[11px] text-slate-500">
          <i class="fa-solid fa-shield-halved text-emerald-600 me-1"></i> Rendered 100% locally in browser
        </span>
        <div class="flex items-center space-x-2">
          <button id="btnCancelExport" class="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 transition hidden">
            Cancel
          </button>
          <button id="btnStartExport" class="px-4 py-1.5 text-xs font-bold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white shadow-md shadow-indigo-500/20 transition flex items-center space-x-1.5">
            <i class="fa-solid fa-circle-play"></i>
            <span>Start Export</span>
          </button>
        </div>
      </div>
    </div>
  </div>

  <!-- Data and Application Script -->
  <script>
    const MONTHLY_DATA = {json.dumps(monthly_data)};
    const MILESTONES_DATA = {json.dumps(milestones_data)};

    const FAMILY_COLORS = {{
      "GPT":      "#10A37F",
      "Claude":   "#D97706",
      "Gemini":   "#2563EB",
      "Llama":    "#7C3AED",
      "Mistral":  "#EA580C",
      "Qwen":     "#059669",
      "DeepSeek": "#0284C7",
      "Grok":     "#E11D48"
    }};

    const FAMILY_DEVELOPERS = {{
      "GPT":      "OpenAI",
      "Claude":   "Anthropic",
      "Gemini":   "Google",
      "Llama":    "Meta",
      "Mistral":  "Mistral AI",
      "Qwen":     "Alibaba",
      "DeepSeek": "DeepSeek",
      "Grok":     "xAI"
    }};

    const ALL_FAMILIES = Object.keys(FAMILY_COLORS);

    // Precompute initial milestone per family for trace-constancy parking
    const INITIAL_MILESTONES = {{}};
    for (const fam of ALL_FAMILIES) {{
      const famMilestones = MILESTONES_DATA
        .filter(d => d.family === fam)
        .sort((a, b) => new Date(a.release_date) - new Date(b.release_date));
      if (famMilestones.length > 0) {{
        INITIAL_MILESTONES[fam] = famMilestones[0];
      }}
    }}

    const METRIC_DEFS = {{
      "gpqa": {{ label: "PhD-Level Science Reasoning (GPQA Diamond %)", short: "GPQA Diamond (%)", unit: "%", defaultLog: false }},
      "swe_bench": {{ label: "Autonomous Software Engineering (SWE-bench Verified %)", short: "SWE-bench Verified (%)", unit: "%", defaultLog: false }},
      "genebench_pro": {{ label: "Genomics & Quantitative Biology (GeneBench-Pro %)", short: "GeneBench-Pro (%)", unit: "%", defaultLog: false }},
      "biobench": {{ label: "Agentic Experimental Biology (LatchBio BioBench %)", short: "BioBench (%)", unit: "%", defaultLog: false }},
      "hle": {{ label: "Expert Frontier Knowledge (Humanity's Last Exam %)", short: "HLE (%)", unit: "%", defaultLog: false }},
      "frontier_math": {{ label: "Research-Level Math (FrontierMath %)", short: "FrontierMath (%)", unit: "%", defaultLog: false }},
      "terminal_bench": {{ label: "Autonomous CLI & Systems Engineering (Terminal-Bench %)", short: "Terminal-Bench (%)", unit: "%", defaultLog: false }},
      "aa_index": {{ label: "Composite Intelligence (AA Intelligence Index)", short: "AA Index", unit: "", defaultLog: false }},
      "aime_2024": {{ label: "Olympiad Math Reasoning (AIME 2024 pass@1 %)", short: "AIME 2024 (%)", unit: "%", defaultLog: false }},
      "context_k": {{ label: "Context Window Capacity (Kilotokens, Log Scale)", short: "Context Window (k-tok)", unit: "k", defaultLog: true }},
      "active_params_b": {{ label: "Active Inference Parameters (MoE Sparse Compute, Billions)", short: "Active Params (B)", unit: "B", defaultLog: false }},
      "math_500": {{ label: "Challenging Competition Math (MATH-500 %)", short: "MATH-500 (%)", unit: "%", defaultLog: false }},
      "arena_elo": {{ label: "Human Preference (Chatbot Arena ELO Rating)", short: "Chatbot Arena ELO", unit: "Elo", defaultLog: false }},
      "tokens_per_dollar": {{ label: "Economic Efficiency (Tokens per $1)", short: "Tokens per Dollar", unit: "tok/$", defaultLog: true }},
      "tokens_per_sec": {{ label: "Generation Throughput (Tokens per Second)", short: "Generation Speed (tok/s)", unit: "t/s", defaultLog: false }},
      "mmlu_pro": {{ label: "Challenging Multi-Task Reasoning (MMLU-Pro %)", short: "MMLU-Pro (%)", unit: "%", defaultLog: false }},
      "mmlu": {{ label: "General Knowledge (Classic MMLU 5-Shot %)", short: "MMLU (%)", unit: "%", defaultLog: false }},
      "coding": {{ label: "Python Code Generation (HumanEval pass@1 %)", short: "HumanEval (%)", unit: "%", defaultLog: false }},
      "cost_per_m": {{ label: "Inference Cost ($ per 1M Output Tokens)", short: "Cost / 1M Tokens ($)", unit: "$", defaultLog: true }},
      "params_b": {{ label: "Model Parameter Capacity (Total Billions)", short: "Total Params (Billions)", unit: "B", defaultLog: false }}
    }};

    // Extract month strings
    const MONTH_STRINGS = Array.from(new Set(MONTHLY_DATA.map(d => d.month)));

    // Fixed Global Axis Ranges (Hans Rosling Constant Domain)
    function getMetricRange(metric, isLog) {{
      switch(metric) {{
        case "gpqa": return isLog ? [Math.log10(10), Math.log10(105)] : [10, 105];
        case "swe_bench": return isLog ? [Math.log10(1), Math.log10(95)] : [-3, 90];
        case "genebench_pro": return isLog ? [Math.log10(1), Math.log10(100)] : [-2, 55];
        case "biobench": return isLog ? [Math.log10(1), Math.log10(100)] : [-2, 75];
        case "hle": return isLog ? [Math.log10(1), Math.log10(100)] : [-2, 70];
        case "frontier_math": return isLog ? [Math.log10(1), Math.log10(100)] : [-2, 70];
        case "terminal_bench": return isLog ? [Math.log10(1), Math.log10(100)] : [-2, 90];
        case "aa_index": return isLog ? [Math.log10(5), Math.log10(120)] : [0, 105];
        case "aime_2024": return isLog ? [Math.log10(0.5), Math.log10(105)] : [-2, 102];
        case "context_k": return isLog ? [Math.log10(1.5), Math.log10(5000)] : [0, 4200];
        case "active_params_b": return isLog ? [Math.log10(1), Math.log10(600)] : [0, 560];
        case "math_500": return isLog ? [Math.log10(1), Math.log10(105)] : [0, 105];
        case "arena_elo": return isLog ? [Math.log10(900), Math.log10(1550)] : [950, 1500];
        case "tokens_per_dollar": return isLog ? [Math.log10(1.5e4), Math.log10(1.5e7)] : [0, 6000000];
        case "tokens_per_sec": return isLog ? [Math.log10(15), Math.log10(240)] : [10, 220];
        case "mmlu_pro": return isLog ? [Math.log10(15), Math.log10(105)] : [10, 102];
        case "mmlu": return isLog ? [Math.log10(35), Math.log10(105)] : [38, 102];
        case "coding": return isLog ? [Math.log10(1), Math.log10(105)] : [-3, 102];
        case "cost_per_m": return isLog ? [Math.log10(0.12), Math.log10(55)] : [0, 48];
        case "params_b": return isLog ? [Math.log10(5), Math.log10(1200)] : [0, 1050];
        default: return null;
      }}
    }}

    // Story Mode Landmark Chapters
    const STORY_CHAPTERS = [
      {{
        id: 1,
        chapter: "Chapter 1 of 7",
        title: "The Dawn of Scale: Emergent In-Context Learning",
        date: "June 2020",
        month_idx: 0,
        badge: "Emergence",
        badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30",
        headline: "OpenAI releases GPT-3 (175B)",
        description: "Scaling autoregressive transformers up to 175 billion parameters unlocks emergent zero-shot and few-shot in-context learning. For the first time, a single general-purpose foundation model performs translation, summarization, and reasoning without task-specific fine-tuning.",
        key_models: ["GPT-3 (175B)"],
        preset: "preset_d",
        preset_label: "Classic: MMLU vs HumanEval"
      }},
      {{
        id: 2,
        chapter: "Chapter 2 of 7",
        title: "The ChatGPT Moment: Alignment & Mass Adoption",
        date: "November 2022",
        month_idx: 29,
        badge: "Alignment",
        badgeColor: "bg-blue-500/20 text-blue-300 border-blue-500/30",
        headline: "GPT-3.5 Turbo brings RLHF to 100M users",
        description: "Reinforcement Learning from Human Feedback (RLHF) transforms raw text predictors into helpful, steerable conversational assistants. Combined with a 10x cost reduction ($2/1M tokens) and 65 tok/s throughput, ChatGPT becomes the fastest-growing consumer app in history.",
        key_models: ["GPT-3.5 Turbo", "PaLM"],
        preset: "preset_b",
        preset_label: "Capability vs Economics: Tokens/$ vs Elo"
      }},
      {{
        id: 3,
        chapter: "Chapter 3 of 7",
        title: "The GPT-4 Shockwave & Frontier Leap",
        date: "March 2023",
        month_idx: 33,
        badge: "Frontier Leap",
        badgeColor: "bg-amber-500/20 text-amber-300 border-amber-500/30",
        headline: "GPT-4 and Claude 1 set unprecedented cognitive standards",
        description: "OpenAI releases GPT-4, demonstrating human-level performance across academic benchmarks, the Uniform Bar Exam, and complex coding. Anthropic launches Claude 1. The industry enters an intense multi-lab race towards artificial general intelligence.",
        key_models: ["GPT-4", "Claude 1", "Llama 1 (65B)"],
        preset: "preset_a",
        preset_label: "Frontier Reasoning: GPQA vs SWE-bench"
      }},
      {{
        id: 4,
        chapter: "Chapter 4 of 7",
        title: "The Open-Source Rebellion & MoE Revolution",
        date: "April 2024",
        month_idx: 46,
        badge: "Open Weights",
        badgeColor: "bg-purple-500/20 text-purple-300 border-purple-500/30",
        headline: "Llama 3 & Mixtral prove open models can rival closed APIs",
        description: "Meta releases Llama 3 (70B) while Mistral champions sparse Mixture-of-Experts (Mixtral 8x7B/8x22B). Open-weight models match GPT-4-class reasoning while running on local developer workstations and self-hosted inference clusters at near-zero marginal cost.",
        key_models: ["Llama 3 (70B)", "Mixtral 8x22B", "Qwen 1.5 (72B)", "Claude 3 Opus"],
        preset: "preset_moe",
        preset_label: "Sparse MoE Efficiency: Active Params vs Speed"
      }},
      {{
        id: 5,
        chapter: "Chapter 5 of 7",
        title: "The Million-Token Window & Coding Mastery",
        date: "June 2024",
        month_idx: 48,
        badge: "Context & Agents",
        badgeColor: "bg-cyan-500/20 text-cyan-300 border-cyan-500/30",
        headline: "Gemini 1.5 Pro & Claude 3.5 Sonnet redefine software engineering",
        description: "Google breaks the context barrier with native 1M–2M token windows in Gemini 1.5 Pro. Simultaneously, Anthropic's Claude 3.5 Sonnet surges past 49% on SWE-bench Verified, kicking off the era of autonomous software agents and multi-file code refactoring.",
        key_models: ["Claude 3.5 Sonnet", "Gemini 1.5 Pro", "GPT-4o", "DeepSeek Coder V2"],
        preset: "preset_context",
        preset_label: "Long-Context Frontier: Context Window vs GPQA"
      }},
      {{
        id: 6,
        chapter: "Chapter 6 of 7",
        title: "The Reasoning Era: Test-Time Compute & Pure RL",
        date: "January 2025",
        month_idx: 55,
        badge: "Test-Time Compute",
        badgeColor: "bg-rose-500/20 text-rose-300 border-rose-500/30",
        headline: "OpenAI o1 & DeepSeek-R1 break Olympiad Math",
        description: "Pretraining scaling hits data walls, pivoting the frontier to test-time search and reasoning tokens. OpenAI o1 and the open-weights DeepSeek-R1 (trained with pure RL) rocket AIME 2024 scores from 15% to 80%+, unlocking PhD-level science and verified autonomous SWE-bench solving.",
        key_models: ["DeepSeek R1 (671B)", "o1", "o3-mini", "Claude 3.7 Sonnet"],
        preset: "preset_reasoning",
        preset_label: "Reasoning Paradigm: Olympiad Math vs SWE-bench"
      }},
      {{
        id: 7,
        chapter: "Chapter 7 of 7",
        title: "Frontier Convergence: The 2026 Horizon",
        date: "September 2026",
        month_idx: {max_month_idx},
        badge: "Present Frontier",
        badgeColor: "bg-emerald-500/20 text-emerald-300 border-emerald-500/30",
        headline: "Ubiquitous reasoning, 4M context, and open-weight parity",
        description: "The frontier converges with GPT-5, Claude 4.5 Sonnet, DeepSeek V5/R3, and Gemini 3.0 Pro exceeding 92% on GPQA Diamond and 80%+ on autonomous software engineering. Open-weight sparse MoE models like Qwen 3.6 A3B deliver frontier intelligence at blazing speeds on consumer silicon.",
        key_models: ["GPT-5", "Claude 4.5 Sonnet", "DeepSeek V5 / R3", "Gemini 3.0 Pro", "Qwen 3.6 35B"],
        preset: "preset_reasoning",
        preset_label: "Reasoning Paradigm: Olympiad Math vs SWE-bench"
      }}
    ];

    // State
    let currentMonthIdx = {max_month_idx}; // {latest_month_str}
    let currentChapterIdx = 6;
    let storyMode = true;
    let xMetric = "gpqa";
    let yMetric = "swe_bench";
    let logX = false;
    let logY = false;
    let lockAxes = true;
    let smoothMotion = true;
    let sizeMetric = "params_b";
    let bubbleScale = 28;
    let trailStyle = "comet"; // "comet" | "full" | "off"
    let cometLength = 12;      // 3 to 36 months
    let showLabels = true;
    let accessFilter = "All";
    let activeFamilies = Object.keys(FAMILY_COLORS);
    let isPlaying = false;
    let playInterval = null;

    // Initialize Dropdowns
    const selectX = document.getElementById("selectX");
    const selectY = document.getElementById("selectY");
    for (const [key, val] of Object.entries(METRIC_DEFS)) {{
      selectX.innerHTML += `<option value="${{key}}"${{key === "gpqa" ? " selected" : ""}}>${{val.label}}</option>`;
      selectY.innerHTML += `<option value="${{key}}"${{key === "swe_bench" ? " selected" : ""}}>${{val.label}}</option>`;
    }}

    // Initialize Family Checkboxes
    const famContainer = document.getElementById("familyCheckboxes");
    for (const [fam, col] of Object.entries(FAMILY_COLORS)) {{
      famContainer.innerHTML += `
        <label class="flex items-center space-x-1.5 text-xs text-slate-700 cursor-pointer">
          <input type="checkbox" value="${{fam}}" checked class="fam-check rounded text-blue-600 focus:ring-blue-500 h-3 w-3" />
          <span class="w-2.5 h-2.5 rounded-full inline-block" style="background-color: ${{col}};"></span>
          <span>${{fam}}</span>
        </label>
      `;
    }}

    // Privacy-friendly GoatCounter custom event tracker (no-op offline or if disabled)
    function trackEvent(eventPath, title) {{
      try {{
        if (window.goatcounter && typeof window.goatcounter.count === "function") {{
          window.goatcounter.count({{
            path: eventPath,
            title: title || eventPath,
            event: true
          }});
        }}
      }} catch (e) {{}}
    }}

    // Presets Handler
    document.getElementById("selectPreset").addEventListener("change", (e) => {{
      const p = e.target.value;
      if (p && p !== "custom") trackEvent(`event/preset/${{p}}`, `Preset: ${{p}}`);
      if (p === "preset_a") {{
        setAxes("gpqa", false, "swe_bench", false);
      }} else if (p === "preset_frontier_2026") {{
        setAxes("hle", false, "terminal_bench", false);
      }} else if (p === "preset_bio") {{
        setAxes("gpqa", false, "genebench_pro", false);
      }} else if (p === "preset_biobench") {{
        setAxes("gpqa", false, "biobench", false);
      }} else if (p === "preset_aa_econ") {{
        setAxes("tokens_per_dollar", true, "aa_index", false);
      }} else if (p === "preset_reasoning") {{
        setAxes("aime_2024", false, "swe_bench", false);
      }} else if (p === "preset_context") {{
        setAxes("context_k", true, "gpqa", false);
      }} else if (p === "preset_moe") {{
        setAxes("active_params_b", false, "tokens_per_sec", false);
      }} else if (p === "preset_math_code") {{
        setAxes("math_500", false, "coding", false);
      }} else if (p === "preset_b") {{
        setAxes("tokens_per_dollar", true, "arena_elo", false);
      }} else if (p === "preset_c") {{
        setAxes("tokens_per_sec", false, "mmlu_pro", false);
      }} else if (p === "preset_d") {{
        setAxes("mmlu", false, "coding", false);
      }} else if (p === "preset_e") {{
        setAxes("cost_per_m", true, "tokens_per_sec", false);
      }}
    }});

    function setAxes(x, lx, y, ly) {{
      xMetric = x; logX = lx;
      yMetric = y; logY = ly;
      selectX.value = x;
      selectY.value = y;
      document.getElementById("chkLogX").checked = lx;
      document.getElementById("chkLogY").checked = ly;
      updateChart();
    }}

    // Event Listeners
    selectX.addEventListener("change", (e) => {{ xMetric = e.target.value; document.getElementById("selectPreset").value = "custom"; updateChart(); trackEvent(`event/axes/${{xMetric}}-vs-${{yMetric}}`, `Axes: ${{xMetric}} vs ${{yMetric}}`); }});
    selectY.addEventListener("change", (e) => {{ yMetric = e.target.value; document.getElementById("selectPreset").value = "custom"; updateChart(); trackEvent(`event/axes/${{xMetric}}-vs-${{yMetric}}`, `Axes: ${{xMetric}} vs ${{yMetric}}`); }});
    document.getElementById("chkLogX").addEventListener("change", (e) => {{ logX = e.target.checked; updateChart(); }});
    document.getElementById("chkLogY").addEventListener("change", (e) => {{ logY = e.target.checked; updateChart(); }});
    document.getElementById("selectSize").addEventListener("change", (e) => {{ sizeMetric = e.target.value; updateChart(); }});
    document.getElementById("rngScale").addEventListener("input", (e) => {{
      bubbleScale = parseInt(e.target.value);
      document.getElementById("lblScaleVal").innerText = bubbleScale + "px";
      updateChart();
    }});
    // Trail Mode Buttons
    document.querySelectorAll(".trail-mode-btn").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".trail-mode-btn").forEach(b => {{
          b.className = "trail-mode-btn py-1 rounded text-slate-600 hover:text-slate-900";
        }});
        btn.className = "trail-mode-btn py-1 rounded bg-white text-blue-600 shadow-sm font-semibold";
        trailStyle = btn.dataset.trail;
        const cSettings = document.getElementById("cometSettings");
        if (trailStyle === "comet") {{
          cSettings.classList.remove("hidden");
        }} else {{
          cSettings.classList.add("hidden");
        }}
        updateChart();
      }});
    }});

    // Comet Tail Length Slider
    document.getElementById("rngCometLen").addEventListener("input", (e) => {{
      cometLength = parseInt(e.target.value);
      document.getElementById("lblCometLen").innerText = cometLength + " Months";
      if (trailStyle === "comet") {{
        updateChart();
      }}
    }});
    document.getElementById("chkLabels").addEventListener("change", (e) => {{ showLabels = e.target.checked; updateChart(); }});
    document.getElementById("chkLockAxes").addEventListener("change", (e) => {{ lockAxes = e.target.checked; updateChart(); }});
    document.getElementById("chkSmoothMotion").addEventListener("change", (e) => {{ smoothMotion = e.target.checked; updateChart(); }});

    // Access Buttons
    document.querySelectorAll(".filter-access").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".filter-access").forEach(b => {{
          b.className = "filter-access py-1 rounded text-slate-600 hover:text-slate-900";
        }});
        btn.className = "filter-access py-1 rounded bg-white text-blue-600 shadow-sm font-semibold";
        accessFilter = btn.dataset.access;
        updateChart();
      }});
    }});

    // Family Checkboxes
    document.querySelectorAll(".fam-check").forEach(chk => {{
      chk.addEventListener("change", () => {{
        activeFamilies = Array.from(document.querySelectorAll(".fam-check:checked")).map(c => c.value);
        updateChart();
      }});
    }});
    document.getElementById("btnAllFam").addEventListener("click", () => {{
      document.querySelectorAll(".fam-check").forEach(c => c.checked = true);
      activeFamilies = Object.keys(FAMILY_COLORS);
      updateChart();
    }});
    document.getElementById("btnNoneFam").addEventListener("click", () => {{
      document.querySelectorAll(".fam-check").forEach(c => c.checked = false);
      activeFamilies = [];
      updateChart();
    }});

    // Timeline Slider
    const slider = document.getElementById("timelineSlider");
    slider.addEventListener("input", (e) => {{
      currentMonthIdx = parseInt(e.target.value);
      updateTimelineDisplay();
      updateChart();
    }});

    // Story Mode Controller
    function updateStoryCard() {{
      const ch = STORY_CHAPTERS.findLast(c => c.month_idx <= currentMonthIdx) || STORY_CHAPTERS[0];
      currentChapterIdx = STORY_CHAPTERS.indexOf(ch);

      document.getElementById("storyChapterPill").innerText = ch.chapter;
      const bEl = document.getElementById("storyBadge");
      bEl.innerText = ch.badge;
      bEl.className = "px-2 py-0.5 rounded-full text-[10px] font-semibold border " + ch.badgeColor;
      document.getElementById("storyDate").innerText = ch.date;
      document.getElementById("storyTitle").innerText = ch.title;
      document.getElementById("storyDescription").innerText = ch.description;
      document.getElementById("lblRecommendedPreset").innerText = "Apply: " + ch.preset_label;

      const mContainer = document.getElementById("storyModels");
      mContainer.innerHTML = '<span class="text-slate-400 text-[10px] uppercase font-bold tracking-wider mr-1">Models:</span>';
      ch.key_models.forEach(m => {{
        let col = "#6366F1";
        for (const [fam, c] of Object.entries(FAMILY_COLORS)) {{
          if (m.toLowerCase().includes(fam.toLowerCase())) {{ col = c; break; }}
        }}
        mContainer.innerHTML += `<span class="px-2 py-0.5 rounded-full font-semibold border shadow-sm" style="background-color:${{col}}20; color:${{col}}; border-color:${{col}}40;"><span class="w-1.5 h-1.5 rounded-full inline-block mr-1" style="background-color:${{col}};"></span>${{m}}</span>`;
      }});

      // Highlight active chapter button
      document.querySelectorAll(".chapter-btn").forEach((btn, idx) => {{
        if (idx === currentChapterIdx) {{
          btn.className = "chapter-btn px-2.5 py-1 rounded-lg border border-blue-400 bg-blue-600 text-white font-bold shadow-sm transition";
        }} else {{
          btn.className = "chapter-btn px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-slate-700 font-medium transition";
        }}
      }});
    }}

    // Chapter Navigation & Apply Preset
    document.querySelectorAll(".chapter-btn").forEach(btn => {{
      btn.addEventListener("click", () => {{
        const cIdx = parseInt(btn.dataset.chapter);
        goToChapter(cIdx);
      }});
    }});

    function goToChapter(cIdx) {{
      if (cIdx < 0) cIdx = 0;
      if (cIdx >= STORY_CHAPTERS.length) cIdx = STORY_CHAPTERS.length - 1;
      const ch = STORY_CHAPTERS[cIdx];
      currentMonthIdx = ch.month_idx;
      slider.value = currentMonthIdx;
      updateTimelineDisplay();
      updateChart();
      trackEvent(`event/milestones/chapter-${{ch.id}}`, `Milestone: ${{ch.title}}`);
    }}

    document.getElementById("btnStoryPrev").addEventListener("click", () => {{
      goToChapter(currentChapterIdx - 1);
    }});

    document.getElementById("btnStoryNext").addEventListener("click", () => {{
      goToChapter(currentChapterIdx + 1);
    }});

    document.getElementById("btnStoryApplyPreset").addEventListener("click", () => {{
      const ch = STORY_CHAPTERS[currentChapterIdx];
      const selP = document.getElementById("selectPreset");
      selP.value = ch.preset;
      selP.dispatchEvent(new Event("change"));
    }});

    // Story Mode Visibility Toggle
    const btnStoryMode = document.getElementById("btnStoryMode");
    const storyCard = document.getElementById("storyCard");
    const btnPositiveTrends = document.getElementById("btnPositiveTrends");
    const positiveTrendsCard = document.getElementById("positiveTrendsCard");

    // Positive Trends (Hans Rosling / Our World in Data Factfulness Themes)
    const POSITIVE_TRENDS = [
      {{
        short: "1. Democratization",
        stat: "Hollow rings close the frontier gap",
        title: "The Great Democratization: Open-Weight Parity",
        description: "In 2020–2023, frontier intelligence lived exclusively behind closed commercial APIs (solid discs). Watch the hollow rings (Llama, Mistral, Qwen, DeepSeek) surge upward from 2024 onward—bringing PhD-level science and coding to universities, hospitals, and independent researchers on local hardware.",
        x: "gpqa", logX: false, y: "swe_bench", logY: false, startMonthIdx: 33
      }},
      {{
        short: "2. 100× Cost Collapse",
        stat: "22k ➔ 5M+ tokens per $1",
        title: "The 100× Collapse in the Cost of Expertise",
        description: "In 2023, GPT-4-class reasoning cost $45 per million tokens (~22k tokens/$). Within three years, far more capable models deliver millions of tokens per dollar—turning expert tutoring, translation, coding, and data analysis from a luxury product into a global public utility.",
        x: "tokens_per_dollar", logX: true, y: "arena_elo", logY: false, startMonthIdx: 33
      }},
      {{
        short: "3. Doing More With Less",
        stat: "3B–37B active MoE params",
        title: "Efficiency Over Brute Force: Sparse MoE",
        description: "Early AI progress looked like an unsustainable 'bigger is always better' race. Sparse Mixture-of-Experts architectures (DeepSeek activating 37B of 671B params; Qwen 3.6 activating just 3B) decouple intelligence from inference compute—delivering faster, greener AI on smaller silicon.",
        x: "active_params_b", logX: false, y: "tokens_per_sec", logY: false, startMonthIdx: 42
      }},
      {{
        short: "4. Scientific Discovery",
        stat: "129 multi-stage genomics tasks",
        title: "From Chatbots to Real Biomedical & Scientific Discovery",
        description: "Pairing PhD science (GPQA Diamond) with GeneBench-Pro shows AI crossing from Q&A trivia into multi-stage genomics, quantitative biology, and translational biomedicine—acting as a force multiplier for small academic labs tackling complex biological datasets.",
        x: "gpqa", logX: false, y: "genebench_pro", logY: false, startMonthIdx: 69
      }},
      {{
        short: "5. Global Pluralism",
        stat: "8 labs • 3 continents • no monopoly",
        title: "Global Competition Prevents a Single-Lab Monopoly",
        description: "Across US labs (OpenAI, Anthropic, Google, Meta, xAI), Europe (Mistral), and China (DeepSeek, Qwen), no single organization holds a permanent lead. Every breakthrough is matched within months—keeping competition fierce, weights open, and prices falling.",
        x: "gpqa", logX: false, y: "swe_bench", logY: false, startMonthIdx: 33
      }}
    ];

    let positiveTrendsMode = false;
    let currentTrendIdx = 0;

    function setStoryVisible(visible) {{
      storyMode = visible;
      if (visible) {{
        storyCard.classList.remove("hidden");
        btnStoryMode.className = "px-3 py-1 text-xs font-semibold rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 shadow-sm transition flex items-center space-x-1.5";
      }} else {{
        storyCard.classList.add("hidden");
        btnStoryMode.className = "px-3 py-1 text-xs font-semibold rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 border border-indigo-200 transition flex items-center space-x-1.5 shadow-sm";
      }}
    }}

    function setPositiveTrendsVisible(visible) {{
      positiveTrendsMode = visible;
      if (visible) {{
        positiveTrendsCard.classList.remove("hidden");
        btnPositiveTrends.className = "px-3 py-1 text-xs font-semibold rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 shadow-sm transition flex items-center space-x-1.5";
        applyPositiveTrend(currentTrendIdx, false);
      }} else {{
        positiveTrendsCard.classList.add("hidden");
        btnPositiveTrends.className = "px-3 py-1 text-xs font-semibold rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200 transition flex items-center space-x-1.5 shadow-sm";
      }}
    }}

    function renderPositiveTrendUI() {{
      const t = POSITIVE_TRENDS[currentTrendIdx];
      document.getElementById("ptStatBadge").innerText = t.stat;
      document.getElementById("ptTitle").innerText = t.title;
      document.getElementById("ptDescription").innerText = t.description;
      const pills = document.getElementById("ptPills");
      pills.innerHTML = POSITIVE_TRENDS.map((item, idx) => `
        <button class="pt-pill px-2.5 py-1 rounded-lg border transition ${{idx === currentTrendIdx ? 'bg-emerald-500 text-slate-950 border-emerald-400 font-bold shadow-sm' : 'bg-emerald-950/60 text-emerald-200 border-emerald-800 hover:bg-emerald-900/70 font-medium'}}" data-pt="${{idx}}">
          ${{item.short}}
        </button>
      `).join("");
      pills.querySelectorAll(".pt-pill").forEach(btn => {{
        btn.addEventListener("click", () => applyPositiveTrend(parseInt(btn.dataset.pt), false));
      }});
    }}

    function applyPositiveTrend(idx, autoPlay) {{
      currentTrendIdx = (idx + POSITIVE_TRENDS.length) % POSITIVE_TRENDS.length;
      const t = POSITIVE_TRENDS[currentTrendIdx];
      renderPositiveTrendUI();
      document.getElementById("selectPreset").value = "custom";
      setAxes(t.x, t.logX, t.y, t.logY);
      trackEvent(
        autoPlay ? `event/positive-trends/replay-${{currentTrendIdx + 1}}` : `event/positive-trends/theme-${{currentTrendIdx + 1}}`,
        `Positive Trend: ${{t.short}}`
      );
      if (autoPlay) {{
        pauseAnimation();
        currentMonthIdx = Math.min(t.startMonthIdx, MONTH_STRINGS.length - 1);
        slider.value = currentMonthIdx;
        updateTimelineDisplay();
        updateChart(0);
        playAnimation();
      }}
    }}

    btnStoryMode.addEventListener("click", () => {{
      const next = !storyMode;
      if (next) {{
        setPositiveTrendsVisible(false);
        trackEvent("event/milestones/open", "Open Milestones");
      }}
      setStoryVisible(next);
    }});

    document.getElementById("btnCloseStory").addEventListener("click", () => setStoryVisible(false));

    btnPositiveTrends.addEventListener("click", () => {{
      const next = !positiveTrendsMode;
      if (next) {{
        setStoryVisible(false);
        trackEvent("event/positive-trends/open", "Open Positive Trends");
      }}
      setPositiveTrendsVisible(next);
    }});

    document.getElementById("btnClosePt").addEventListener("click", () => setPositiveTrendsVisible(false));
    document.getElementById("btnPtPrev").addEventListener("click", () => applyPositiveTrend(currentTrendIdx - 1, false));
    document.getElementById("btnPtNext").addEventListener("click", () => applyPositiveTrend(currentTrendIdx + 1, false));
    document.getElementById("btnPtAnimate").addEventListener("click", () => applyPositiveTrend(currentTrendIdx, true));

    // Play/Pause Animation
    const btnPlay = document.getElementById("btnPlay");
    btnPlay.addEventListener("click", () => {{
      if (isPlaying) {{
        pauseAnimation();
      }} else {{
        playAnimation();
      }}
    }});
    document.getElementById("btnPrev").addEventListener("click", () => {{
      if (currentMonthIdx > 0) {{
        currentMonthIdx--;
        slider.value = currentMonthIdx;
        updateTimelineDisplay();
        updateChart();
      }}
    }});
    document.getElementById("btnNext").addEventListener("click", () => {{
      if (currentMonthIdx < MONTH_STRINGS.length - 1) {{
        currentMonthIdx++;
        slider.value = currentMonthIdx;
        updateTimelineDisplay();
        updateChart();
      }}
    }});

    function playAnimation() {{
      isPlaying = true;
      trackEvent("event/play-timeline", "Play Timeline Animation");
      btnPlay.innerHTML = '<i class="fa-solid fa-pause"></i>';
      btnPlay.className = "w-8 h-8 rounded-lg bg-red-600 hover:bg-red-700 text-white flex items-center justify-center text-xs shadow-sm transition";
      if (currentMonthIdx >= MONTH_STRINGS.length - 1) {{
        currentMonthIdx = 0;
        slider.value = 0;
      }}
      playInterval = setInterval(() => {{
        if (currentMonthIdx < MONTH_STRINGS.length - 1) {{
          currentMonthIdx++;
          slider.value = currentMonthIdx;
          updateTimelineDisplay();
          updateChart();
        }} else {{
          pauseAnimation();
        }}
      }}, 300);
    }}

    function pauseAnimation() {{
      isPlaying = false;
      btnPlay.innerHTML = '<i class="fa-solid fa-play"></i>';
      btnPlay.className = "w-8 h-8 rounded-lg bg-blue-600 hover:bg-blue-700 text-white flex items-center justify-center text-xs shadow-sm transition";
      if (playInterval) clearInterval(playInterval);
    }}

    function updateTimelineDisplay() {{
      const mStr = MONTH_STRINGS[currentMonthIdx];
      document.getElementById("lblCurrentMonth").innerText = mStr;
      document.getElementById("kpiMonth").innerText = mStr;
      updateStoryCard();
    }}

    // Table Modal Toggle
    document.getElementById("btnToggleTable").addEventListener("click", () => {{
      document.getElementById("tableSection").classList.remove("hidden");
      renderMilestonesTable();
      trackEvent("event/data-table/open", "Open Data Table");
    }});
    document.getElementById("btnCloseTable").addEventListener("click", () => {{
      document.getElementById("tableSection").classList.add("hidden");
    }});
    document.getElementById("tableSection").addEventListener("click", (e) => {{
      if (e.target === document.getElementById("tableSection")) {{
        document.getElementById("tableSection").classList.add("hidden");
      }}
    }});

    // About Modal Toggle
    const aboutModal = document.getElementById("aboutModal");
    const btnToggleAbout = document.getElementById("btnToggleAbout");
    const btnCloseAbout = document.getElementById("btnCloseAbout");

    function openAboutModal() {{
      if (aboutModal) aboutModal.classList.remove("hidden");
      trackEvent("event/about/open", "Open About Modal");
    }}
    function closeAboutModal() {{
      if (aboutModal) aboutModal.classList.add("hidden");
    }}
    if (btnToggleAbout) btnToggleAbout.addEventListener("click", openAboutModal);
    if (btnCloseAbout) btnCloseAbout.addEventListener("click", closeAboutModal);
    if (aboutModal) {{
      aboutModal.addEventListener("click", (e) => {{
        if (e.target === aboutModal) closeAboutModal();
      }});
    }}

    // Global ESC key listener to dismiss open modals
    document.addEventListener("keydown", (e) => {{
      if (e.key === "Escape") {{
        closeAboutModal();
        if (document.getElementById("tableSection")) document.getElementById("tableSection").classList.add("hidden");
        if (typeof exportModal !== "undefined" && exportModal && !isExportRunning) {{
          exportModal.classList.add("hidden");
        }}
      }}
    }});

    // Render Milestone Table
    function renderMilestonesTable() {{
      const tbody = document.getElementById("tblBody");
      const search = document.getElementById("tblSearch").value.toLowerCase();
      let filtered = MILESTONES_DATA;
      if (search) {{
        filtered = filtered.filter(d => 
          d.family.toLowerCase().includes(search) ||
          d.model_version.toLowerCase().includes(search) ||
          d.developer.toLowerCase().includes(search)
        );
      }}
      document.getElementById("tblCount").innerText = `Showing ${{filtered.length}} models`;
      tbody.innerHTML = filtered.map(d => `
        <tr class="hover:bg-slate-50 transition">
          <td class="py-2 px-3 font-semibold text-slate-800"><span class="w-2 h-2 rounded-full inline-block mr-1.5" style="background:${{FAMILY_COLORS[d.family] || '#999'}}"></span>${{d.family}}</td>
          <td class="py-2 px-3 font-medium">${{d.model_version}}</td>
          <td class="py-2 px-3 text-slate-500">${{d.release_date}}</td>
          <td class="py-2 px-3"><span class="px-1.5 py-0.5 rounded text-[10px] ${{d.access === 'Closed' ? 'bg-slate-100 text-slate-700' : 'bg-emerald-50 text-emerald-700 font-semibold'}}">${{d.access}}</span></td>
          <td class="py-2 px-3 font-mono">${{d.params_b}}B</td>
          <td class="py-2 px-3 font-mono">${{d.active_params_b}}B</td>
          <td class="py-2 px-3 font-mono">${{d.context_k >= 1000 ? (d.context_k / 1000).toFixed(1) + 'M' : d.context_k + 'k'}}</td>
          <td class="py-2 px-3 font-mono text-indigo-600 font-bold">${{d.aime_2024}}%</td>
          <td class="py-2 px-3 font-mono font-semibold">${{d.math_500}}%</td>
          <td class="py-2 px-3 font-mono">${{d.gpqa}}%</td>
          <td class="py-2 px-3 font-mono">${{d.swe_bench}}%</td>
          <td class="py-2 px-3 font-mono ${{d.genebench_pro != null ? 'text-emerald-700 font-semibold' : 'text-slate-400'}}">${{d.genebench_pro != null ? d.genebench_pro + '%' : '—'}}</td>
          <td class="py-2 px-3 font-mono ${{d.biobench != null ? 'text-emerald-700 font-semibold' : 'text-slate-400'}}">${{d.biobench != null ? d.biobench + '%' : '—'}}</td>
          <td class="py-2 px-3 font-mono ${{d.hle != null ? 'text-indigo-700 font-semibold' : 'text-slate-400'}}">${{d.hle != null ? d.hle + '%' : '—'}}</td>
          <td class="py-2 px-3 font-mono ${{d.frontier_math != null ? 'text-indigo-700 font-semibold' : 'text-slate-400'}}">${{d.frontier_math != null ? d.frontier_math + '%' : '—'}}</td>
          <td class="py-2 px-3 font-mono ${{d.terminal_bench != null ? 'text-indigo-700 font-semibold' : 'text-slate-400'}}">${{d.terminal_bench != null ? d.terminal_bench + '%' : '—'}}</td>
          <td class="py-2 px-3 font-mono ${{d.aa_index != null ? 'text-blue-700 font-semibold' : 'text-slate-400'}}">${{d.aa_index != null ? d.aa_index : '—'}}</td>
          <td class="py-2 px-3 font-mono">${{d.arena_elo}}</td>
          <td class="py-2 px-3 font-mono">${{d.tokens_per_sec}}</td>
          <td class="py-2 px-3 font-mono">${{d.mmlu_pro}}%</td>
          <td class="py-2 px-3 font-mono">${{d.mmlu}}%</td>
          <td class="py-2 px-3 font-mono">${{d.coding}}%</td>
          <td class="py-2 px-3 font-mono">$${{d.cost_per_m.toFixed(2)}}</td>
          <td class="py-2 px-3 font-mono">${{Math.round(d.tokens_per_dollar).toLocaleString()}}</td>
        </tr>
      `).join("");
    }}
    document.getElementById("tblSearch").addEventListener("input", renderMilestonesTable);

    // Main Chart Render Function
    function updateChart(transitionDuration = null) {{
      const targetMonthStr = MONTH_STRINGS[currentMonthIdx];
      const xMeta = METRIC_DEFS[xMetric];
      const yMeta = METRIC_DEFS[yMetric];

      document.getElementById("chartHeading").innerText = `${{xMeta.short}} vs. ${{yMeta.short}} (${{targetMonthStr}})`;

      // Filter Current Month Data
      let curMonthData = MONTHLY_DATA.filter(d => d.month_idx === (currentMonthIdx + 1));
      if (accessFilter !== "All") {{
        curMonthData = curMonthData.filter(d => d.access === accessFilter);
      }}
      curMonthData = curMonthData.filter(d => activeFamilies.includes(d.family));

      // Filter History Data for Trails
      let histData = MONTHLY_DATA.filter(d => d.month_idx <= (currentMonthIdx + 1));
      if (accessFilter !== "All") {{
        histData = histData.filter(d => d.access === accessFilter);
      }}
      histData = histData.filter(d => activeFamilies.includes(d.family));

      // Helper to resolve metric value (returns null when unmeasured / sparse)
      function getMetricVal(d, metric) {{
        if (!d) return null;
        const v = (smoothMotion && ((metric + "_smooth") in d)) ? d[metric + "_smooth"] : d[metric];
        return (v === null || v === undefined || Number.isNaN(v)) ? null : v;
      }}

      // Update KPIs
      if (curMonthData.length > 0) {{
        const validY = curMonthData.filter(d => d[yMetric] !== null && d[yMetric] !== undefined);
        if (validY.length > 0) {{
          const sortedY = [...validY].sort((a, b) => b[yMetric] - a[yMetric]);
          document.getElementById("kpiLeader").innerText = `${{sortedY[0].family}} (${{sortedY[0][yMetric].toFixed(1)}}${{yMeta.unit}})`;
        }} else {{
          document.getElementById("kpiLeader").innerText = "—";
        }}

        const sortedSpeed = [...curMonthData].sort((a, b) => b.tokens_per_sec - a.tokens_per_sec);
        document.getElementById("kpiSpeed").innerText = `${{sortedSpeed[0].family}} (${{Math.round(sortedSpeed[0].tokens_per_sec)}} t/s)`;

        const sortedCost = [...curMonthData].sort((a, b) => a.cost_per_m - b.cost_per_m);
        document.getElementById("kpiCost").innerText = `${{sortedCost[0].family}} ($${{sortedCost[0].cost_per_m.toFixed(2)}}/1M)`;
      }} else {{
        document.getElementById("kpiLeader").innerText = "—";
        document.getElementById("kpiSpeed").innerText = "—";
        document.getElementById("kpiCost").innerText = "—";
      }}

      // Build Traces for Plotly with Object Constancy (16 fixed trace slots)
      // Trace Slots 0..7: Trajectory Line Trails (one per family in ALL_FAMILIES)
      // Trace Slots 8..15: Active Month Bubbles (one per family in ALL_FAMILIES)
      const traces = [];

      // 1. Trajectory Line Trails (Slots 0..7)
      for (const fam of ALL_FAMILIES) {{
        const col = FAMILY_COLORS[fam];
        const initM = INITIAL_MILESTONES[fam];
        let initX = (initM && initM[xMetric] != null) ? initM[xMetric] : 1;
        let initY = (initM && initM[yMetric] != null) ? initM[yMetric] : 1;
        if (logX && initX <= 0) initX = 0.1;
        if (logY && initY <= 0) initY = 0.1;

        const isFamActive = activeFamilies.includes(fam);
        const famHist = isFamActive
          ? histData.filter(d => d.family === fam && getMetricVal(d, xMetric) !== null && getMetricVal(d, yMetric) !== null)
          : [];

        if (trailStyle === "off" || !isFamActive || famHist.length < 2) {{
          // Parked invisible trail trace anchored at birth coordinates (mode: lines+markers preserves DOM constancy)
          traces.push({{
            x: [initX, initX],
            y: [initY, initY],
            type: "scatter",
            mode: "lines+markers",
            line: {{ color: col, width: 0, dash: "solid" }},
            marker: {{
              size: [0.001, 0.001],
              color: col,
              opacity: [0, 0]
            }},
            opacity: 0,
            showlegend: false,
            hoverinfo: "none"
          }});
        }} else if (trailStyle === "full") {{
          // Full solid historical trajectory
          const xPts = famHist.map(d => {{
            let val = getMetricVal(d, xMetric);
            return (logX && val <= 0) ? 0.1 : val;
          }});
          const yPts = famHist.map(d => {{
            let val = getMetricVal(d, yMetric);
            return (logY && val <= 0) ? 0.1 : val;
          }});
          traces.push({{
            x: xPts,
            y: yPts,
            type: "scatter",
            mode: "lines+markers",
            line: {{ color: col, width: 1.6, dash: "solid" }},
            marker: {{
              size: new Array(xPts.length).fill(0.001),
              color: col,
              opacity: new Array(xPts.length).fill(0)
            }},
            opacity: 0.35,
            showlegend: false,
            hoverinfo: "none"
          }});
        }} else {{
          // trailStyle === "comet": Recent momentum trail with decaying opacity and tapering size
          const cometSlice = famHist.slice(-cometLength);
          if (cometSlice.length < 2) {{
            traces.push({{
              x: [initX, initX],
              y: [initY, initY],
              type: "scatter",
              mode: "lines+markers",
              line: {{ color: col, width: 0, dash: "solid" }},
              marker: {{
                size: [0.001, 0.001],
                color: col,
                opacity: [0, 0]
              }},
              opacity: 0,
              showlegend: false,
              hoverinfo: "none"
            }});
          }} else {{
            const xPts = cometSlice.map(d => {{
              let val = getMetricVal(d, xMetric);
              return (logX && val <= 0) ? 0.1 : val;
            }});
            const yPts = cometSlice.map(d => {{
              let val = getMetricVal(d, yMetric);
              return (logY && val <= 0) ? 0.1 : val;
            }});
            const K = cometSlice.length;
            const markerSizes = cometSlice.map((_, i) => (K <= 1 ? 3 : (2.5 + 5.0 * (i / (K - 1)))));
            const markerOpacities = cometSlice.map((_, i) => (K <= 1 ? 0.1 : (0.08 + 0.77 * Math.pow(i / (K - 1), 1.5))));
            traces.push({{
              x: xPts,
              y: yPts,
              type: "scatter",
              mode: "lines+markers",
              line: {{ color: col, width: 2.0, dash: "solid" }},
              marker: {{
                size: markerSizes,
                color: col,
                opacity: markerOpacities
              }},
              opacity: 0.85,
              showlegend: false,
              hoverinfo: "none"
            }});
          }}
        }}
      }}

      // 2. Active Month Bubbles (Slots 8..15)
      for (const fam of ALL_FAMILIES) {{
        const col = FAMILY_COLORS[fam];
        const initM = INITIAL_MILESTONES[fam];
        let initX = (initM && initM[xMetric] != null) ? initM[xMetric] : 1;
        let initY = (initM && initM[yMetric] != null) ? initM[yMetric] : 1;
        if (logX && initX <= 0) initX = 0.1;
        if (logY && initY <= 0) initY = 0.1;

        const isFamActive = activeFamilies.includes(fam);
        const famRow = isFamActive ? curMonthData.find(d => d.family === fam) : null;
        let xVal = famRow ? getMetricVal(famRow, xMetric) : null;
        let yVal = famRow ? getMetricVal(famRow, yMetric) : null;

        if (famRow && xVal !== null && yVal !== null) {{
          const isClosed = famRow.access === "Closed";
          if (logX && xVal <= 0) xVal = 0.1;
          if (logY && yVal <= 0) yVal = 0.1;

          let bubbleSize = bubbleScale;
          if (sizeMetric === "params_b") {{
            bubbleSize = Math.max(14, Math.min(48, (famRow.params_b / 1000) * (bubbleScale * 1.2) + 12));
          }} else if (sizeMetric === "active_params_b") {{
            bubbleSize = Math.max(14, Math.min(48, (famRow.active_params_b / 400) * (bubbleScale * 1.2) + 12));
          }} else if (sizeMetric === "context_k") {{
            bubbleSize = Math.max(12, Math.min(50, (Math.log10(famRow.context_k) / Math.log10(4000)) * (bubbleScale * 1.2) + 10));
          }} else if (sizeMetric === "cost_per_m") {{
            bubbleSize = Math.max(12, Math.min(45, (famRow.cost_per_m / 45) * (bubbleScale * 1.1) + 12));
          }}

          const ctxStr = famRow.context_k >= 1000 ? `${{(famRow.context_k / 1000).toFixed(1)}}M` : `${{famRow.context_k}}k`;
          const gbLine = (famRow.genebench_pro != null) ? `<b>GeneBench-Pro:</b> ${{famRow.genebench_pro.toFixed(1)}}%<br>` : "";
          const bbLine = (famRow.biobench != null) ? `<b>LatchBio BioBench:</b> ${{famRow.biobench.toFixed(1)}}%<br>` : "";
          const hoverText = `
            <b style="font-size:14px; color:${{col}};">${{famRow.family}} — ${{famRow.model_version}}</b><br>
            <b>Developer:</b> ${{famRow.developer}} (${{famRow.access}})<br>
            <b>Parameters:</b> ${{famRow.params_b}}B total (${{famRow.active_params_b}}B active)<br>
            <b>Context Window:</b> ${{ctxStr}} tokens<br>
            <b>${{xMeta.short}}:</b> ${{xVal.toLocaleString(undefined, {{maximumFractionDigits: 1}})}} ${{xMeta.unit}}<br>
            <b>${{yMeta.short}}:</b> ${{yVal.toLocaleString(undefined, {{maximumFractionDigits: 1}})}} ${{yMeta.unit}}<br>
            ${{gbLine}}${{bbLine}}<b>Olympiad Math (AIME):</b> ${{famRow.aime_2024.toFixed(1)}}%<br>
            <b>Throughput:</b> ${{Math.round(famRow.tokens_per_sec)}} tok/s | <b>Cost:</b> $${{famRow.cost_per_m.toFixed(2)}} / 1M tok
          `;

          traces.push({{
            x: [xVal],
            y: [yVal],
            type: "scatter",
            mode: showLabels ? "markers+text" : "markers",
            name: `${{fam}} (${{FAMILY_DEVELOPERS[fam] || ''}})`,
            text: [`${{famRow.family}} (${{famRow.model_version}})`],
            textposition: "top right",
            textfont: {{ size: 11, color: "#1E293B", family: "Inter, sans-serif" }},
            hovertext: [hoverText],
            hoverinfo: "text",
            opacity: 1,
            marker: {{
              size: [bubbleSize],
              color: isClosed ? col : "white",
              symbol: "circle",
              opacity: 0.9,
              line: {{
                width: isClosed ? 1.5 : 3.2,
                color: col
              }}
            }},
            showlegend: true
          }});
        }} else {{
          // Parked invisible bubble at birth coordinates with identical trace structure
          // (Identical mode & showlegend prevents SVG DOM teardown; opacity 0 hides entire trace)
          traces.push({{
            x: [initX],
            y: [initY],
            type: "scatter",
            mode: showLabels ? "markers+text" : "markers",
            name: `${{fam}} (${{FAMILY_DEVELOPERS[fam] || ''}})`,
            text: [`${{fam}} (${{initM ? initM.model_version : ''}})`],
            textposition: "top right",
            textfont: {{ size: 11, color: "#1E293B", family: "Inter, sans-serif" }},
            hoverinfo: "none",
            opacity: 0,
            marker: {{
              size: [0.001],
              color: col,
              symbol: "circle",
              opacity: 0,
              line: {{ width: 0, color: col }}
            }},
            showlegend: true
          }});
        }}
      }}

      // Plotly Layout
      const layout = {{
        uirevision: "constant",
        annotations: [
          {{
            x: 0.5,
            y: 0.5,
            xref: "paper",
            yref: "paper",
            text: targetMonthStr.toUpperCase(),
            font: {{ size: 85, color: "rgba(226, 232, 240, 0.7)", family: "Inter, sans-serif", weight: "bold" }},
            showarrow: false
          }}
        ],
        xaxis: {{
          title: {{ text: `<b>${{xMeta.label}}</b>`, font: {{ size: 12.5, color: "#1E293B" }} }},
          type: logX ? "log" : "linear",
          range: lockAxes ? getMetricRange(xMetric, logX) : null,
          gridcolor: "#F1F5F9",
          zerolinecolor: "#E2E8F0"
        }},
        yaxis: {{
          title: {{ text: `<b>${{yMeta.label}}</b>`, font: {{ size: 12.5, color: "#1E293B" }} }},
          type: logY ? "log" : "linear",
          range: lockAxes ? getMetricRange(yMetric, logY) : null,
          gridcolor: "#F1F5F9",
          zerolinecolor: "#E2E8F0"
        }},
        plot_bgcolor: "#FAFAF9",
        paper_bgcolor: "#FAFAF9",
        legend: {{
          title: {{ text: "<b>Model Family</b>" }},
          orientation: "v",
          x: 1.02,
          y: 0.95
        }},
        transition: {{
          duration: (typeof transitionDuration === "number" ? transitionDuration : (smoothMotion ? 260 : 0)),
          easing: "cubic-in-out",
          ordering: "traces first"
        }},
        margin: {{ t: 25, r: 175, b: 60, l: 75 }},
        hoverlabel: {{ bgcolor: "#FFFFFF", bordercolor: "#E2E8F0", font: {{ family: "Inter, sans-serif" }} }}
      }};

      return Plotly.react("plotlyChart", traces, layout, {{ responsive: true, displayModeBar: true, displaylogo: false }});
    }}

    // -------------------------------------------------------------------------
    // Direct WebM / MP4 / GIF Video Export Engine
    // -------------------------------------------------------------------------
    /*OMGGIF_CODE_PLACEHOLDER*/

    function quantizeFrame(rgbaData, width, height, maxColors = 256) {{
      const len = rgbaData.length;
      const colorMap = new Map();
      for (let i = 0; i < len; i += 4) {{
        const rgb = (rgbaData[i] << 16) | (rgbaData[i+1] << 8) | rgbaData[i+2];
        colorMap.set(rgb, (colorMap.get(rgb) || 0) + 1);
      }}
      let palette = Array.from(colorMap.keys());
      if (palette.length > maxColors) {{
        palette.sort((a, b) => colorMap.get(b) - colorMap.get(a));
        palette = palette.slice(0, maxColors);
      }}
      let targetLen = 2;
      while (targetLen < palette.length && targetLen < 256) targetLen <<= 1;
      while (palette.length < targetLen) palette.push(0);

      const paletteIndexMap = new Map();
      for (let i = 0; i < palette.length; i++) paletteIndexMap.set(palette[i], i);

      function getClosest(rgb) {{
        if (paletteIndexMap.has(rgb)) return paletteIndexMap.get(rgb);
        const r = (rgb >> 16) & 0xff, g = (rgb >> 8) & 0xff, b = rgb & 0xff;
        let minD = Infinity, best = 0;
        for (let i = 0; i < targetLen; i++) {{
          const pr = (palette[i] >> 16) & 0xff, pg = (palette[i] >> 8) & 0xff, pb = palette[i] & 0xff;
          const d = (r - pr)**2 + (g - pg)**2 + (b - pb)**2;
          if (d < minD) {{ minD = d; best = i; }}
        }}
        paletteIndexMap.set(rgb, best);
        return best;
      }}
      const numPixels = len / 4;
      const indexed = new Uint8Array(numPixels);
      for (let i = 0, p = 0; i < len; i += 4, p++) {{
        const rgb = (rgbaData[i] << 16) | (rgbaData[i+1] << 8) | rgbaData[i+2];
        indexed[p] = getClosest(rgb);
      }}
      return {{ palette, indexed }};
    }}

    // Modal UI Controller
    const exportModal = document.getElementById("exportModal");
    const btnOpenExport = document.getElementById("btnOpenExport");
    const btnCloseExport = document.getElementById("btnCloseExport");
    const btnStartExport = document.getElementById("btnStartExport");
    const btnCancelExport = document.getElementById("btnCancelExport");
    const exportProgressBox = document.getElementById("exportProgressBox");
    const exportProgressBar = document.getElementById("exportProgressBar");
    const exportStatusText = document.getElementById("exportStatusText");
    const exportPercentText = document.getElementById("exportPercentText");

    let isExportRunning = false;
    let isExportCancelled = false;

    function getBestVideoMimeType(preferredFormat) {{
      const mp4Types = [
        "video/mp4;codecs=avc1.42E01E",
        "video/mp4;codecs=avc1",
        "video/mp4;codecs=h264",
        "video/mp4"
      ];
      const webmTypes = [
        "video/webm;codecs=vp8",
        "video/webm;codecs=vp9",
        "video/webm;codecs=h264",
        "video/webm"
      ];

      if (typeof MediaRecorder === "undefined") {{
        return {{ mime: "", isNativeMp4: false }};
      }}

      if (preferredFormat === "mp4") {{
        for (let i = 0; i < mp4Types.length; i++) {{
          if (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported(mp4Types[i])) {{
            return {{ mime: mp4Types[i], isNativeMp4: true }};
          }}
        }}
        for (let j = 0; j < webmTypes.length; j++) {{
          if (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported(webmTypes[j])) {{
            return {{ mime: webmTypes[j], isNativeMp4: false }};
          }}
        }}
        return {{ mime: "", isNativeMp4: false }};
      }} else {{
        for (let k = 0; k < webmTypes.length; k++) {{
          if (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported(webmTypes[k])) {{
            return {{ mime: webmTypes[k], isNativeMp4: false }};
          }}
        }}
        return {{ mime: "", isNativeMp4: false }};
      }}
    }}

    function openExportModal() {{
      exportModal.classList.remove("hidden");
      exportProgressBox.classList.add("hidden");
      btnCancelExport.classList.add("hidden");
      btnStartExport.classList.remove("hidden");
      btnStartExport.disabled = false;
      btnStartExport.innerHTML = '<i class="fa-solid fa-circle-play"></i><span>Start Export</span>';
    }}

    btnOpenExport.addEventListener("click", openExportModal);
    btnCloseExport.addEventListener("click", () => {{
      if (!isExportRunning) {{
        exportModal.classList.add("hidden");
      }} else if (confirm("Export is currently running. Cancel export?")) {{
        isExportCancelled = true;
        exportModal.classList.add("hidden");
      }}
    }});

    // Format selection cards
    document.querySelectorAll(".export-fmt-card").forEach(card => {{
      card.addEventListener("click", () => {{
        document.querySelectorAll(".export-fmt-card").forEach(c => {{
          c.classList.remove("border-indigo-600", "bg-indigo-50/50");
          c.classList.add("border-slate-200", "bg-white");
        }});
        card.classList.add("border-indigo-600", "bg-indigo-50/50");
        card.classList.remove("border-slate-200", "bg-white");
        card.querySelector("input[type=radio]").checked = true;
      }});
    }});

    btnCancelExport.addEventListener("click", () => {{
      isExportCancelled = true;
      exportStatusText.innerText = "Cancelling export...";
      btnCancelExport.disabled = true;
    }});

    btnStartExport.addEventListener("click", async () => {{
      if (isExportRunning) return;
      isExportRunning = true;
      isExportCancelled = false;

      if (isPlaying) pauseAnimation();

      const originalMonth = currentMonthIdx;
      const fmt = document.querySelector("input[name=exportFmt]:checked").value;
      const [W, H] = document.getElementById("exportResolution").value.split("x").map(Number);
      trackEvent(`event/export/${{fmt}}-${{W}}x${{H}}`, `Export ${{fmt.toUpperCase()}} (${{W}}x${{H}})`);
      const speedSetting = document.getElementById("exportSpeed").value;
      const includeHeader = document.getElementById("chkExportHeader").checked;
      const holdEnd = document.getElementById("chkExportPauseEnd").checked;

      let frameDelay = 100;
      if (speedSetting === "detailed") frameDelay = 170;
      if (speedSetting === "fast") frameDelay = 60;

      exportProgressBox.classList.remove("hidden");
      btnCancelExport.classList.remove("hidden");
      btnCancelExport.disabled = false;
      btnStartExport.disabled = true;
      btnStartExport.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i><span>Exporting...</span>';
      exportProgressBar.style.width = "0%";
      exportPercentText.innerText = "0%";

      const canvas = document.createElement("canvas");
      canvas.width = W; canvas.height = H;
      const ctx = canvas.getContext("2d");

      try {{
        if (fmt === "gif") {{
          exportStatusText.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Initializing GIF encoder...';
          const N = MONTH_STRINGS.length;
          const maxBufSize = W * H * 4 * N + 65536;
          const buf = new Uint8Array(maxBufSize);
          const gif = new GifWriter(buf, W, H, {{ loop: 0 }});
          const delayHundredths = Math.max(4, Math.round(frameDelay / 10));

          for (let m = 0; m < N; m++) {{
            if (isExportCancelled) break;
            const pct = Math.round(((m + 1) / N) * 100);
            exportProgressBar.style.width = pct + "%";
            exportPercentText.innerText = pct + "%";
            exportStatusText.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Encoding GIF frame ${{m + 1}} of ${{N}} (${{MONTH_STRINGS[m]}})...`;

            currentMonthIdx = m;
            updateTimelineDisplay();
            await updateChart(0);
            await new Promise(r => setTimeout(r, 40));

            const imgUrl = await Plotly.toImage("plotlyChart", {{ format: "png", width: W, height: H }});
            const img = new Image();
            await new Promise(res => {{ img.onload = res; img.src = imgUrl; }});

            ctx.fillStyle = "#FAFAF9";
            ctx.fillRect(0, 0, W, H);
            ctx.drawImage(img, 0, 0, W, H);

            if (includeHeader) {{
              drawExportHeader(ctx, W, H, MONTH_STRINGS[m]);
            }}

            const imgData = ctx.getImageData(0, 0, W, H);
            const {{ palette, indexed }} = quantizeFrame(imgData.data, W, H, 256);
            gif.addFrame(0, 0, W, H, indexed, {{ palette, delay: delayHundredths, disposal: 2 }});
          }}

          if (!isExportCancelled && holdEnd) {{
            const imgData = ctx.getImageData(0, 0, W, H);
            const {{ palette, indexed }} = quantizeFrame(imgData.data, W, H, 256);
            gif.addFrame(0, 0, W, H, indexed, {{ palette, delay: 180, disposal: 2 }});
          }}

          if (!isExportCancelled) {{
            exportStatusText.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Packaging GIF file...';
            const actLen = gif.end();
            const blob = new Blob([buf.subarray(0, actLen)], {{ type: "image/gif" }});
            const fname = `llm_race_${{xMetric}}_vs_${{yMetric}}.gif`;
            downloadBlob(blob, fname);
            showExportSuccess("GIF animation exported successfully!");
          }}

        }} else {{
          const codecInfo = getBestVideoMimeType(fmt);
          const stream = canvas.captureStream(25);
          let recorder;
          const recorderOpts = {{ videoBitsPerSecond: 6000000 }};
          if (codecInfo.mime) {{
            recorderOpts.mimeType = codecInfo.mime;
          }}
          try {{
            recorder = new MediaRecorder(stream, recorderOpts);
          }} catch (e1) {{
            console.warn("MediaRecorder creation with mimeType failed, falling back to default:", e1);
            try {{
              recorder = new MediaRecorder(stream);
            }} catch (e2) {{
              throw new Error("MediaRecorder is not supported in this browser: " + e2.message);
            }}
          }}
          const chunks = [];
          recorder.ondataavailable = e => {{ if (e.data.size > 0) chunks.push(e.data); }};
          recorder.start();

          const N = MONTH_STRINGS.length;
          for (let m = 0; m < N; m++) {{
            if (isExportCancelled) break;
            const pct = Math.round(((m + 1) / N) * 100);
            exportProgressBar.style.width = pct + "%";
            exportPercentText.innerText = pct + "%";
            exportStatusText.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Capturing frame ${{m + 1}} of ${{N}} (${{MONTH_STRINGS[m]}})...`;

            currentMonthIdx = m;
            updateTimelineDisplay();
            await updateChart(0);
            await new Promise(r => setTimeout(r, 40));

            const imgUrl = await Plotly.toImage("plotlyChart", {{ format: "png", width: W, height: H }});
            const img = new Image();
            await new Promise(res => {{ img.onload = res; img.src = imgUrl; }});

            ctx.fillStyle = "#FAFAF9";
            ctx.fillRect(0, 0, W, H);
            ctx.drawImage(img, 0, 0, W, H);

            if (includeHeader) {{
              drawExportHeader(ctx, W, H, MONTH_STRINGS[m]);
            }}

            await new Promise(r => setTimeout(r, frameDelay));
          }}

          if (!isExportCancelled && holdEnd) {{
            exportStatusText.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Holding frontier finale...';
            for (let k = 0; k < 8; k++) {{
              if (isExportCancelled) break;
              ctx.drawImage(img, 0, 0, W, H);
              if (includeHeader) {{
                drawExportHeader(ctx, W, H, MONTH_STRINGS[N - 1]);
              }}
              await new Promise(r => setTimeout(r, 200));
            }}
          }}

          exportStatusText.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Finalizing video export...';

          await new Promise(resolve => {{
            let completed = false;
            function finish() {{
              if (!completed) {{
                completed = true;
                resolve();
              }}
            }}

            const timeoutId = setTimeout(() => {{
              console.warn("MediaRecorder onstop timeout reached; forcing finish.");
              finish();
            }}, 2500);

            recorder.onstop = () => {{
              clearTimeout(timeoutId);
              finish();
            }};

            recorder.onerror = err => {{
              console.error("MediaRecorder onerror:", err);
              clearTimeout(timeoutId);
              finish();
            }};

            try {{
              if (recorder.state === "inactive") {{
                clearTimeout(timeoutId);
                finish();
              }} else {{
                try {{ recorder.requestData(); }} catch (e) {{}}
                recorder.stop();
              }}
            }} catch (e) {{
              console.warn("Exception during recorder.stop():", e);
              clearTimeout(timeoutId);
              finish();
            }}
          }});

          try {{
            stream.getTracks().forEach(track => track.stop());
          }} catch (e) {{}}

          if (!isExportCancelled) {{
            const recordedMime = recorder.mimeType || codecInfo.mime || (codecInfo.isNativeMp4 ? "video/mp4" : "video/webm");
            const isActuallyMp4 = recordedMime.indexOf("mp4") !== -1;
            const ext = isActuallyMp4 ? "mp4" : "webm";
            const blob = new Blob(chunks, {{ type: recordedMime }});
            const fname = `llm_race_${{xMetric}}_vs_${{yMetric}}.${{ext}}`;
            downloadBlob(blob, fname);
            if (fmt === "mp4" && !isActuallyMp4) {{
              showExportSuccess("Browser does not support native MP4 recording. Exported high-quality WebM video instead!");
            }} else {{
              showExportSuccess(`${{ext.toUpperCase()}} video exported successfully!`);
            }}
          }}
        }}

      }} catch (err) {{
        console.error("Export error:", err);
        exportStatusText.innerHTML = `<span class="text-rose-600 font-bold"><i class="fa-solid fa-circle-exclamation"></i> Export failed: ${{err.message}}</span>`;
      }} finally {{
        isExportRunning = false;
        btnCancelExport.classList.add("hidden");
        btnStartExport.disabled = false;
        btnStartExport.innerHTML = '<i class="fa-solid fa-circle-play"></i><span>Start Export</span>';
        currentMonthIdx = originalMonth;
        updateTimelineDisplay();
        await updateChart();
      }}
    }});

    function drawExportHeader(ctx, W, H, monthStr) {{
      const bannerW = Math.min(520, W * 0.45);
      const bannerH = 40;
      const x = 24;
      const y = 18;

      ctx.save();
      ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
      ctx.beginPath();
      if (ctx.roundRect) ctx.roundRect(x, y, bannerW, bannerH, 8);
      else ctx.rect(x, y, bannerW, bannerH);
      ctx.fill();

      ctx.fillStyle = "#FFFFFF";
      ctx.font = "bold 13px Inter, sans-serif";
      ctx.fillText("The Great LLM Race", x + 14, y + 25);

      ctx.fillStyle = "#94A3B8";
      ctx.font = "500 12px Inter, sans-serif";
      ctx.fillText(" •  " + monthStr, x + 155, y + 25);
      ctx.restore();
    }}

    function downloadBlob(blob, filename) {{
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => {{
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }}, 2000);
    }}

    function showExportSuccess(msg) {{
      exportProgressBar.style.width = "100%";
      exportPercentText.innerText = "100%";
      exportStatusText.innerHTML = `<span class="text-emerald-600 font-bold"><i class="fa-solid fa-circle-check"></i> ${{msg}}</span>`;
      setTimeout(() => {{
        if (!isExportRunning) exportModal.classList.add("hidden");
      }}, 2500);
    }}

    // Initial Render
    updateTimelineDisplay();
    updateChart();
  </script>
</body>
</html>
"""

html_content = html_content.replace("/*OMGGIF_CODE_PLACEHOLDER*/", omggif_js)

for out_path in ("interactive_dashboard.html", "index.html"):
    with open(out_path, "w") as f:
        f.write(html_content)

print("Generated interactive_dashboard.html and index.html successfully!")
