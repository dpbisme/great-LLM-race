# 🏁 The Great LLM Race (2020 – 2026)
### *Interactive Hans Rosling Bubble Explorer for Frontier Artificial Intelligence*

An interactive, multidimensional data visualization system that adapts **Hans Rosling’s classic Gapminder paradigm** (*The Wealth and Health of Nations*) to trace the exponential evolution of large language models from the release of GPT-3 in June 2020 through September 2026.

Instead of static leaderboards, this explorer tracks **continuous family trajectories across 76 consecutive months**, capturing how frontier reasoning, code generation, parameter scale, speed, and economic efficiency have co-evolved across 8 flagship AI lineages.

---

## 🌟 Key Features

- **8 Tracked Model Families:** Trajectories for **OpenAI GPT**, **Anthropic Claude**, **Google Gemini**, **Meta Llama**, **Mistral AI**, **Alibaba Qwen**, **DeepSeek**, and **xAI Grok**.
- **Open-Weight vs. Proprietary Semantics:**
  - **Solid Circles:** Closed commercial API offerings (e.g., GPT-4o, Claude 3.7 Sonnet, Gemini 2.0 Pro, Grok-3).
  - **Hollow Rings:** Open-weight model releases (e.g., Llama 3.3 70B, DeepSeek-R1, Qwen 2.5, Mixtral 8x22B).
- **Dynamic Multi-Dimensional Bubble Sizing:**
  - Total Parameters (7B to 1000B+).
  - Active Parameters (Sparse Mixture-of-Experts inference compute per token, e.g. DeepSeek-V3: 671B total vs. 37B active).
  - Effective Context Window Capacity (kilotokens on a log scale, from 2k up to 4M tokens).
  - Inference Cost ($ per 1M output tokens).
  - Uniform fixed sizing.
- **Continuous Trajectory Trails & Comets:** Configurable fading dust beads showing recent velocity or full historical trajectories.
- **Fixed Rosling Coordinates:** Locked global coordinate bounds prevent misleading auto-rescaling over the 6-year timeline.
- **Milestones HUD:** Interactive historical chapters with synchronized preset axes for major AI inflection points:
  1. *Dawn of Scale (June 2020)* — GPT-3 emergent few-shot learning
  2. *ChatGPT Moment (Nov 2022)* — RLHF and mass conversational adoption
  3. *GPT-4 & The Commercial Frontier (March 2023)* — Multimodal reasoning
  4. *The Open-Source Surge (April 2024)* — Llama 3, Mixtral, and Qwen closing the gap
  5. *Long-Context & Efficiency (June 2024)* — 2M-token windows and lightweight flash architectures
  6. *The Reasoning Paradigm (Jan 2025)* — Test-time compute, o1, and DeepSeek-R1
  7. *Frontier Convergence (2026)* — High-speed reasoning models on consumer silicon
- **In-Browser Video & GIF Export:** High-definition animation recording (MP4, WebM, GIF) directly from the interface with frame-accurate step-by-step canvas capture.
- **Dual Interface Implementations:**
  - **R Shiny Application:** Full server-backed reactive app with Plotly, bslib, and DT data table.
  - **Standalone HTML Report:** Zero-dependency, single-file HTML5/Canvas dashboard (no web server, database, or R required).

---

## 📊 Benchmark Suite & Evaluated Dimensions

The application aggregates **10 standardized evaluation metrics** curated from peer-reviewed scientific literature and independent benchmarking authorities:

| Metric | Measurement Domain | Primary Citation / Source | Evaluation Protocol |
| :--- | :--- | :--- | :--- |
| **GPQA Diamond (%)** | PhD-Level Science Reasoning | Rein et al. (2023), NYU & Anthropic ([arXiv:2311.12022](https://arxiv.org/abs/2311.12022)) | 198 Google-proof questions in Biology, Chemistry, Physics (0-shot / CoT) |
| **SWE-bench Verified (%)** | Autonomous Software Engineering | Jimenez et al. (2024), Princeton NLP & OpenAI ([arXiv:2310.06770](https://arxiv.org/abs/2310.06770)) | 500 human-verified GitHub pull requests evaluated against full test suites |
| **GeneBench-Pro (%)** | Genomics & Quantitative Biology | OpenAI (2026) ([bioRxiv:735386v2](https://www.biorxiv.org/content/10.64898/2026.06.29.735386v2)) | 129 multi-stage computational biology & genomics tasks scored on strict end-to-end pass rate *(nullable)* |
| **LatchBio BioBench (%)** | Agentic Experimental Biology | LatchBio ([benchmarks.bio](https://benchmarks.bio) / [latch.bio](https://latch.bio/)) | 1,200+ end-to-end bioinformatics & experimental data analyses across omics, spatial, pharmacology, and oncology *(nullable)* |
| **Humanity's Last Exam (HLE %)** | Expert Frontier Knowledge | Center for AI Safety & Scale AI ([agi.safe.ai](https://agi.safe.ai/)) | Search-resistant PhD-level questions across 100+ academic disciplines *(nullable)* |
| **FrontierMath (%)** | Research-Level Mathematics | Epoch AI ([epoch.ai/frontiermath](https://epoch.ai/frontiermath)) | Unpublished research-grade mathematics problems authored by mathematicians *(nullable)* |
| **Terminal-Bench (%)** | Autonomous CLI & Systems Engineering | Stanford / Laude Institute ([tbench.ai](https://www.tbench.ai/)) | End-to-end multi-step command-line and DevOps tasks in live container environments *(nullable)* |
| **AA Intelligence Index** | Composite Non-Saturating Intelligence | Artificial Analysis ([artificialanalysis.ai](https://artificialanalysis.ai/)) | Unified composite index aggregating reasoning, coding, math, and knowledge evaluations *(nullable)* |
| **AIME 2024 (%)** | Olympiad Competition Math | Mathematical Association of America (MAA) (2024) | 30 American Invitational Mathematics Exam problems (integer answers 000–999) |
| **MATH-500 (%)** | Multi-Domain Competition Math | Hendrycks et al. (2021) / Lightman et al. (2023) ([arXiv:2103.03874](https://arxiv.org/abs/2103.03874)) | 500 challenging problems across 7 mathematics fields graded by exact LaTeX parsing |
| **Chatbot Arena Elo** | Crowdsourced Human Preference | Chiang et al. (2024), LMSYS Org / UC Berkeley ([arXiv:2403.04132](https://arxiv.org/abs/2403.04132)) | Bradley-Terry ratings computed from >2M blind pairwise human battles |
| **MMLU-Pro (%)** | Rigorous Multi-Task Reasoning | Wang et al. (2024), TIGER Lab, Univ. of Waterloo ([arXiv:2406.01574](https://arxiv.org/abs/2406.01574)) | 12,032 10-choice questions across 14 subjects eliminating guessing saturation |
| **Classic MMLU (%)** | General Knowledge | Hendrycks et al. (ICLR 2021), UC Berkeley ([arXiv:2009.03300](https://arxiv.org/abs/2009.03300)) | 57 undergraduate subjects evaluated under standard 5-shot prompts |
| **HumanEval (%)** | Python Code Generation | Chen et al. (2021), OpenAI ([arXiv:2107.03374](https://arxiv.org/abs/2107.03374)) | 164 hand-written algorithmic coding problems evaluated pass@1 |
| **Generation Speed** | Output Throughput (Tokens/s) | [Artificial Analysis Observatory](https://artificialanalysis.ai/) | Median sustained generation rate on FP8/BF16 tensor-parallel cloud clusters |
| **Tokens per Dollar** | Economic Efficiency | Provider Pricing Schedules (OpenAI, Anthropic, Google Cloud, DeepSeek) | Exact reciprocal output token efficiency: `1,000,000 / Cost per 1M tokens` |

---

## 📁 Repository Structure

```
model_tests/
├── app.R                             # Full R Shiny reactive application
├── interactive_dashboard.html        # Standalone, single-file HTML5 dashboard
├── build_dashboard.py                # Build script generating interactive_dashboard.html
├── llm_comprehensive_metrics.csv     # Master dataset (69 models × 19 benchmark attributes)
├── update_metrics.py                 # Automated harvester: checks APIs, pulls pricing, rebuilds
├── validate_metrics.py               # Data integrity validator enforcing boundary constraints
├── .github/
│   └── workflows/
│       └── update_llm_data.yml       # Weekly automated GitHub Action sync workflow
├── omggif.min.js                     # High-performance client-side animated GIF encoder
├── video_export.js                   # In-browser WebM/MP4 recording and download pipeline
├── milestones.json                   # JSON export of milestone releases
├── monthly.json                      # Pre-calculated 76-month discrete & smooth trajectories
└── README.md                         # Project documentation
```

---

## 🚀 Getting Started

### Option 1: Standalone HTML Dashboard (Zero Installation)
The standalone dashboard is self-contained in a single file:
- Simply double-click [`interactive_dashboard.html`](interactive_dashboard.html) to open it directly in any modern browser (Chrome, Firefox, Safari, Edge).
- Alternatively, serve it via any static local HTTP server:
  ```bash
  python3 -m http.server 8000
  # Open http://localhost:8000/interactive_dashboard.html
  ```

### Option 2: R Shiny Application
To run the full reactive R application:

1. **Install required R packages:**
   ```r
   install.packages(c("shiny", "bslib", "plotly", "dplyr", "tidyr", "DT"))
   ```

2. **Launch the application:**
   ```bash
   Rscript -e 'shiny::runApp("app.R", port = 8080, launch.browser = TRUE)'
   ```
   Or open [`app.R`](app.R) in RStudio / Positron and click **Run App**.

---

## 🔄 Automated Ingestion & Maintenance Pipeline

The repository includes tools to keep benchmark scores, pricing schedules, and model releases up to date as the AI landscape evolves.

### 1. Check Live Pricing Differentials (Dry Run)
Inspect current provider API prices from OpenRouter against [`llm_comprehensive_metrics.csv`](llm_comprehensive_metrics.csv) without modifying files:
```bash
python3 update_metrics.py --check
```

### 2. Apply Live Pricing Updates & Recalculate Efficiencies
Automatically updates output costs per million tokens and recalculates reciprocal `tokens_per_dollar`:
```bash
python3 update_metrics.py --update-pricing
```

### 3. Validate Dataset Integrity
Verifies column completeness, percentage ranges `[0, 100]`, Arena Elo bounds, date formatting, and pricing relationships:
```bash
python3 validate_metrics.py
```

### 4. Recompile Standalone Dashboard
Re-injects updated CSV data and generates fresh JSON trajectory matrices into [`interactive_dashboard.html`](interactive_dashboard.html):
```bash
python3 build_dashboard.py
```

### 5. Automated Weekly GitHub Action
The repository includes [`.github/workflows/update_llm_data.yml`](.github/workflows/update_llm_data.yml), which automatically:
- Runs every Monday at 04:00 UTC (or on-demand via the GitHub Actions UI).
- Fetches updated pricing and benchmark adjustments.
- Validates data health.
- Rebuilds [`interactive_dashboard.html`](interactive_dashboard.html).
- Opens an automated Pull Request with a diff summary for review.

---

## 🌐 Sharing & Deployment Options

| Platform | Recommended Format | Deployment Method |
| :--- | :--- | :--- |
| **GitHub Pages** | Static HTML | Push repository to GitHub, go to **Settings ➔ Pages**, and select `main` branch. |
| **Netlify / Vercel / Cloudflare** | Static HTML | Drag-and-drop or connect the repository; set publish directory to root (`interactive_dashboard.html`). |
| **Shinyapps.io** | R Shiny App | Deploy via RStudio `rsconnect::deployApp()` or Posit Connect. |
| **Hugging Face Spaces** | Static or Shiny | Create a Space with the **Static** or **Docker / Shiny** SDK. |

---

## 📜 Citations & Research Data Sources

If you reference this dashboard in research, reports, or articles, please cite the underlying benchmark creators:

- **GPQA:** Rein, D., Hou, B. L., et al. (2023). *GPQA: A Graduate-Level Google-Proof Q&A Benchmark.* arXiv:2311.12022.
- **SWE-bench:** Jimenez, C. E., Yang, J., et al. (2024). *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?* ICLR 2024.
- **Chatbot Arena:** Chiang, W.-L., Zheng, L., et al. (2024). *Chatbot Arena: An Open Platform for Evaluating LLMs.* arXiv:2403.04132.
- **MMLU-Pro:** Wang, Y., Ma, X., et al. (2024). *MMLU-Pro: A More Robust and Challenging Multi-Task Benchmark.* arXiv:2406.01574.
- **MMLU:** Hendrycks, D., Burns, C., et al. (2021). *Measuring Massive Multitask Language Understanding.* ICLR 2021.
- **HumanEval:** Chen, M., Tworek, J., et al. (2021). *Evaluating Large Language Models Trained on Code.* arXiv:2107.03374.
- **Throughput & Speed:** Independent benchmarking by [Artificial Analysis](https://artificialanalysis.ai/).

---

## ⚖️ License

This project is open-source and released under the [MIT License](https://opensource.org/licenses/MIT). Benchmark data points belong to their respective researchers and organizations.
