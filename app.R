library(shiny)
library(bslib)
library(plotly)
library(dplyr)
library(tidyr)
library(DT)

options(shiny.maxRequestSize = 100 * 1024^2)

# Automatically anchor working directory to this app folder
app_dir <- tryCatch({
  frame_files <- sapply(sys.frames(), function(f) f$ofile)
  frame_files <- frame_files[!sapply(frame_files, is.null)]
  if (length(frame_files) > 0) dirname(normalizePath(frame_files[1])) else getwd()
}, error = function(e) getwd())

if (!file.exists(file.path(getwd(), "llm_comprehensive_metrics.csv"))) {
  fallback_dirs <- c(app_dir, "/Users/danielbeiting/AI_work/model_tests")
  for (d in fallback_dirs) {
    if (file.exists(file.path(d, "llm_comprehensive_metrics.csv"))) {
      setwd(d)
      break
    }
  }
}

# ------------------------------------------------------------------------------
# 1. Load & Expand Master Dataset
# ------------------------------------------------------------------------------
csv_path <- if (file.exists("llm_comprehensive_metrics.csv")) "llm_comprehensive_metrics.csv" else file.path(app_dir, "llm_comprehensive_metrics.csv")
if (!file.exists(csv_path)) {
  stop("Dataset llm_comprehensive_metrics.csv not found in working directory or app directory.")
}

raw_data <- read.csv(csv_path, stringsAsFactors = FALSE)
raw_data$release_date <- as.Date(raw_data$release_date)

# Dynamic monthly sequence (June 2020 through max of Sep 2026 or latest model release)
end_month <- max(as.Date("2026-09-01"), as.Date(format(max(raw_data$release_date), "%Y-%m-01")))
all_months <- seq(as.Date("2020-06-01"), end_month, by = "month")
m_str_levels <- format(all_months, "%b %Y")

# List of numeric metrics for smooth interpolation
num_metrics <- c("gpqa", "swe_bench", "arena_elo", "cost_per_m", "tokens_per_dollar",
                 "tokens_per_sec", "mmlu_pro", "mmlu", "coding", "params_b",
                 "aime_2024", "context_k", "active_params_b", "math_500", "genebench_pro",
                 "hle", "frontier_math", "terminal_bench", "aa_index", "biobench")
nullable_metrics <- c("genebench_pro", "hle", "frontier_math", "terminal_bench", "aa_index", "biobench")

# Expand each family forward across all months from its inception
expanded_list <- list()
for (fam in unique(raw_data$family)) {
  fam_df <- raw_data %>% filter(family == fam) %>% arrange(release_date)
  first_date <- min(fam_df$release_date)
  active_dates <- all_months[all_months >= first_date]
  
  grid <- data.frame(
    family = fam,
    date = active_dates,
    month = format(active_dates, "%b %Y"),
    month_idx = match(format(active_dates, "%b %Y"), m_str_levels),
    stringsAsFactors = FALSE
  )
  
  non_null_metrics <- setdiff(num_metrics, nullable_metrics)
  merged <- left_join(grid, fam_df, by = c("family", "date" = "release_date")) %>%
    arrange(date) %>%
    fill(model_version, access, params_b, developer,
         all_of(non_null_metrics),
         .direction = "down")
  # For nullable metrics, carry forward each active milestone's exact measured/NA value
  for (ncol_name in nullable_metrics) {
    active_map <- setNames(fam_df[[ncol_name]], fam_df$model_version)
    merged[[ncol_name]] <- unname(active_map[merged$model_version])
  }
  
  # 1. Discrete step-wise mode
  merged_discrete <- merged
  merged_discrete$motion_type <- "discrete"
  
  # 2. Smoothly interpolated mode (NA-safe for sparse modern benchmarks)
  merged_smooth <- merged
  for (col in num_metrics) {
    valid_idx <- which(!is.na(fam_df[[col]]))
    if (length(valid_idx) == 0) {
      merged_smooth[[col]] <- NA_real_
    } else if (length(valid_idx) == 1) {
      first_vdate <- fam_df$release_date[valid_idx[1]]
      merged_smooth[[col]] <- ifelse(active_dates < first_vdate, NA_real_, fam_df[[col]][valid_idx[1]])
    } else {
      first_vdate <- min(fam_df$release_date[valid_idx])
      interp_vals <- approx(x = fam_df$release_date[valid_idx], y = fam_df[[col]][valid_idx], xout = active_dates, rule = 2)$y
      interp_vals[active_dates < first_vdate] <- NA_real_
      merged_smooth[[col]] <- interp_vals
    }
  }
  merged_smooth$motion_type <- "smooth"
  
  expanded_list[[paste0(fam, "_disc")]] <- merged_discrete
  expanded_list[[paste0(fam, "_smooth")]] <- merged_smooth
}

monthly_df <- bind_rows(expanded_list)

# Distinct signature colors per family
family_colors <- c(
  "GPT"      = "#10A37F",  # OpenAI Emerald
  "Claude"   = "#D97706",  # Anthropic Amber
  "Gemini"   = "#2563EB",  # Google Royal Blue
  "Llama"    = "#7C3AED",  # Meta Electric Violet
  "Mistral"  = "#EA580C",  # Mistral Vermilion
  "Qwen"     = "#059669",  # Alibaba Jade Green
  "DeepSeek" = "#0284C7",  # DeepSeek Deep Cyan
  "Grok"     = "#E11D48"   # xAI Crimson Rose
)

all_families <- names(family_colors)

family_developers <- c(
  "GPT"      = "OpenAI",
  "Claude"   = "Anthropic",
  "Gemini"   = "Google",
  "Llama"    = "Meta",
  "Mistral"  = "Mistral AI",
  "Qwen"     = "Alibaba",
  "DeepSeek" = "DeepSeek",
  "Grok"     = "xAI"
)

family_legend_labels <- paste0(names(family_developers), " (", family_developers, ")")
names(family_legend_labels) <- names(family_developers)

# Precompute initial milestone per family for trace-constancy parking
initial_milestones <- raw_data %>%
  group_by(family) %>%
  arrange(release_date) %>%
  slice(1) %>%
  ungroup()

metric_defs <- list(
  "gpqa" = list(
    label = "PhD-Level Science Reasoning (GPQA Diamond %)",
    short = "GPQA Diamond (%)",
    unit = "%",
    default_log = FALSE,
    min = 10, max = 100
  ),
  "swe_bench" = list(
    label = "Autonomous Software Engineering (SWE-bench Verified %)",
    short = "SWE-bench Verified (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 90
  ),
  "genebench_pro" = list(
    label = "Genomics & Quantitative Biology (GeneBench-Pro %)",
    short = "GeneBench-Pro (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 55
  ),
  "biobench" = list(
    label = "Agentic Experimental Biology (LatchBio BioBench %)",
    short = "BioBench (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 75
  ),
  "hle" = list(
    label = "Expert Frontier Knowledge (Humanity's Last Exam %)",
    short = "HLE (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 70
  ),
  "frontier_math" = list(
    label = "Research-Level Math (FrontierMath %)",
    short = "FrontierMath (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 70
  ),
  "terminal_bench" = list(
    label = "Autonomous CLI & Systems Engineering (Terminal-Bench %)",
    short = "Terminal-Bench (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 90
  ),
  "aa_index" = list(
    label = "Composite Intelligence (AA Intelligence Index)",
    short = "AA Index",
    unit = "",
    default_log = FALSE,
    min = 0, max = 105
  ),
  "aime_2024" = list(
    label = "Olympiad Math Reasoning (AIME 2024 pass@1 %)",
    short = "AIME 2024 (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 100
  ),
  "context_k" = list(
    label = "Context Window Capacity (Kilotokens, Log Scale)",
    short = "Context Window (k-tok)",
    unit = "k",
    default_log = TRUE,
    min = 2, max = 4000
  ),
  "active_params_b" = list(
    label = "Active Inference Parameters (MoE Sparse Compute, Billions)",
    short = "Active Params (B)",
    unit = "B",
    default_log = FALSE,
    min = 3, max = 540
  ),
  "math_500" = list(
    label = "Challenging Competition Math (MATH-500 %)",
    short = "MATH-500 (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 100
  ),
  "arena_elo" = list(
    label = "Human Preference (Chatbot Arena ELO Rating)",
    short = "Chatbot Arena ELO",
    unit = "Elo",
    default_log = FALSE,
    min = 950, max = 1480
  ),
  "tokens_per_dollar" = list(
    label = "Economic Efficiency (Tokens per $1)",
    short = "Tokens per Dollar",
    unit = "tok/$",
    default_log = TRUE,
    min = 1.5e4, max = 2.5e7
  ),
  "tokens_per_sec" = list(
    label = "Generation Throughput (Tokens per Second)",
    short = "Generation Speed (tok/s)",
    unit = "t/s",
    default_log = FALSE,
    min = 15, max = 220
  ),
  "mmlu_pro" = list(
    label = "Challenging Multi-Task Reasoning (MMLU-Pro %)",
    short = "MMLU-Pro (%)",
    unit = "%",
    default_log = FALSE,
    min = 15, max = 100
  ),
  "mmlu" = list(
    label = "General Knowledge (Classic MMLU 5-Shot %)",
    short = "MMLU (%)",
    unit = "%",
    default_log = FALSE,
    min = 40, max = 100
  ),
  "coding" = list(
    label = "Python Code Generation (HumanEval pass@1 %)",
    short = "HumanEval (%)",
    unit = "%",
    default_log = FALSE,
    min = 0, max = 100
  ),
  "cost_per_m" = list(
    label = "Inference Cost ($ per 1M Output Tokens)",
    short = "Cost / 1M Tokens ($)",
    unit = "$",
    default_log = TRUE,
    min = 0.15, max = 50
  ),
  "params_b" = list(
    label = "Model Parameter Capacity (Total Billions)",
    short = "Total Params (Billions)",
    unit = "B",
    default_log = FALSE,
    min = 7, max = 1000
  )
)

metric_choices <- setNames(names(metric_defs), sapply(metric_defs, function(x) x$label))
all_families <- names(family_colors)

# Fixed Global Axis Ranges (Hans Rosling Constant Domain)
get_metric_range <- function(metric_name, is_log = FALSE) {
  switch(
    metric_name,
    "gpqa" = if (is_log) c(log10(10), log10(105)) else c(10, 105),
    "swe_bench" = if (is_log) c(log10(1), log10(95)) else c(-3, 90),
    "genebench_pro" = if (is_log) c(log10(1), log10(100)) else c(-2, 55),
    "biobench" = if (is_log) c(log10(1), log10(100)) else c(-2, 75),
    "hle" = if (is_log) c(log10(1), log10(100)) else c(-2, 70),
    "frontier_math" = if (is_log) c(log10(1), log10(100)) else c(-2, 70),
    "terminal_bench" = if (is_log) c(log10(1), log10(100)) else c(-2, 90),
    "aa_index" = if (is_log) c(log10(5), log10(120)) else c(0, 105),
    "aime_2024" = if (is_log) c(log10(0.5), log10(105)) else c(-2, 102),
    "context_k" = if (is_log) c(log10(1.5), log10(5000)) else c(0, 4200),
    "active_params_b" = if (is_log) c(log10(1), log10(600)) else c(0, 560),
    "math_500" = if (is_log) c(log10(1), log10(105)) else c(0, 105),
    "arena_elo" = if (is_log) c(log10(900), log10(1550)) else c(950, 1500),
    "tokens_per_dollar" = if (is_log) c(log10(1.5e4), log10(1.5e7)) else c(0, 6e6),
    "tokens_per_sec" = if (is_log) c(log10(15), log10(240)) else c(10, 220),
    "mmlu_pro" = if (is_log) c(log10(15), log10(105)) else c(10, 102),
    "mmlu" = if (is_log) c(log10(35), log10(105)) else c(38, 102),
    "coding" = if (is_log) c(log10(1), log10(105)) else c(-3, 102),
    "cost_per_m" = if (is_log) c(log10(0.12), log10(55)) else c(0, 48),
    "params_b" = if (is_log) c(log10(5), log10(1200)) else c(0, 1050),
    NULL
  )
}

# ------------------------------------------------------------------------------
# Story Mode Landmark Chapters
# ------------------------------------------------------------------------------
story_chapters <- list(
  list(
    id = 1,
    chapter = "Chapter 1 of 7",
    title = "The Dawn of Scale: Emergent In-Context Learning",
    date = "June 2020",
    month_idx = 1,
    badge = "Emergence",
    badge_bg = "#ECFDF5", badge_col = "#065F46",
    headline = "OpenAI releases GPT-3 (175B)",
    description = "Scaling autoregressive transformers up to 175 billion parameters unlocks emergent zero-shot and few-shot in-context learning. For the first time, a single general-purpose foundation model performs translation, summarization, and reasoning without task-specific fine-tuning.",
    key_models = c("GPT-3 (175B)"),
    preset = "preset_d",
    preset_label = "Classic: MMLU vs HumanEval"
  ),
  list(
    id = 2,
    chapter = "Chapter 2 of 7",
    title = "The ChatGPT Moment: Alignment & Mass Adoption",
    date = "November 2022",
    month_idx = 30,
    badge = "Alignment",
    badge_bg = "#EFF6FF", badge_col = "#1E40AF",
    headline = "GPT-3.5 Turbo brings RLHF to 100M users",
    description = "Reinforcement Learning from Human Feedback (RLHF) transforms raw text predictors into helpful, steerable conversational assistants. Combined with 10x cost reduction ($2/1M tokens) and 65 tok/s throughput, ChatGPT becomes the fastest-growing consumer app in history.",
    key_models = c("GPT-3.5 Turbo", "PaLM"),
    preset = "preset_b",
    preset_label = "Capability vs Economics: Tokens/$ vs Elo"
  ),
  list(
    id = 3,
    chapter = "Chapter 3 of 7",
    title = "The GPT-4 Shockwave & Frontier Leap",
    date = "March 2023",
    month_idx = 34,
    badge = "Frontier Leap",
    badge_bg = "#FEF3C7", badge_col = "#92400E",
    headline = "GPT-4 and Claude 1 set unprecedented cognitive standards",
    description = "OpenAI releases GPT-4, demonstrating human-level performance across academic benchmarks, the Uniform Bar Exam, and complex coding. Anthropic launches Claude 1. The industry enters an intense multi-lab race towards artificial general intelligence.",
    key_models = c("GPT-4", "Claude 1", "Llama 1 (65B)"),
    preset = "preset_a",
    preset_label = "Frontier Reasoning: GPQA vs SWE-bench"
  ),
  list(
    id = 4,
    chapter = "Chapter 4 of 7",
    title = "The Open-Source Rebellion & MoE Revolution",
    date = "April 2024",
    month_idx = 47,
    badge = "Open Weights",
    badge_bg = "#F5F3FF", badge_col = "#5B21B6",
    headline = "Llama 3 & Mixtral prove open models can rival closed APIs",
    description = "Meta releases Llama 3 (70B) while Mistral champions sparse Mixture-of-Experts (Mixtral 8x7B/8x22B). Open-weight models match GPT-4-class reasoning while running on local developer workstations and self-hosted inference clusters at near-zero marginal cost.",
    key_models = c("Llama 3 (70B)", "Mixtral 8x22B", "Qwen 1.5 (72B)", "Claude 3 Opus"),
    preset = "preset_moe",
    preset_label = "Sparse MoE Efficiency: Active Params vs Speed"
  ),
  list(
    id = 5,
    chapter = "Chapter 5 of 7",
    title = "The Million-Token Window & Coding Mastery",
    date = "June 2024",
    month_idx = 49,
    badge = "Context & Agents",
    badge_bg = "#ECFEFF", badge_col = "#155E75",
    headline = "Gemini 1.5 Pro & Claude 3.5 Sonnet redefine software engineering",
    description = "Google breaks the context barrier with native 1M–2M token windows in Gemini 1.5 Pro. Simultaneously, Anthropic's Claude 3.5 Sonnet surges past 49% on SWE-bench Verified, kicking off the era of autonomous software agents and multi-file code refactoring.",
    key_models = c("Claude 3.5 Sonnet", "Gemini 1.5 Pro", "GPT-4o", "DeepSeek Coder V2"),
    preset = "preset_context",
    preset_label = "Long-Context Frontier: Context Window vs GPQA"
  ),
  list(
    id = 6,
    chapter = "Chapter 6 of 7",
    title = "The Reasoning Era: Test-Time Compute & Pure RL",
    date = "January 2025",
    month_idx = 56,
    badge = "Test-Time Compute",
    badge_bg = "#FFE4E6", badge_col = "#9F1239",
    headline = "OpenAI o1 & DeepSeek-R1 break Olympiad Math",
    description = "Pretraining scaling hits data walls, pivoting the frontier to test-time search and reasoning tokens. OpenAI o1 and the open-weights DeepSeek-R1 (trained with pure RL) rocket AIME 2024 scores from 15% to 80%+, unlocking PhD-level science and verified autonomous SWE-bench solving.",
    key_models = c("DeepSeek R1 (671B)", "o1", "o3-mini", "Claude 3.7 Sonnet"),
    preset = "preset_reasoning",
    preset_label = "Reasoning Paradigm: Olympiad Math vs SWE-bench"
  ),
  list(
    id = 7,
    chapter = "Chapter 7 of 7",
    title = "Frontier Convergence: The 2026 Horizon",
    date = "September 2026",
    month_idx = 76,
    badge = "Present Frontier",
    badge_bg = "#ECFDF5", badge_col = "#065F46",
    headline = "Ubiquitous reasoning, 4M context, and open-weight parity",
    description = "The frontier converges with GPT-5, Claude 4.5 Sonnet, DeepSeek V5/R3, and Gemini 3.0 Pro exceeding 92% on GPQA Diamond and 80%+ on autonomous software engineering. Open-weight sparse MoE models like Qwen 3.6 A3B deliver frontier intelligence at blazing speeds on consumer silicon.",
    key_models = c("GPT-5", "Claude 4.5 Sonnet", "DeepSeek V5 / R3", "Gemini 3.0 Pro", "Qwen 3.6 35B"),
    preset = "preset_reasoning",
    preset_label = "Reasoning Paradigm: Olympiad Math vs SWE-bench"
  )
)

# ------------------------------------------------------------------------------
# Video & Animated GIF Export Engine Assets
# ------------------------------------------------------------------------------
omggif_file <- if (file.exists("omggif.min.js")) "omggif.min.js" else file.path(app_dir, "omggif.min.js")
omggif_js_code <- if (file.exists(omggif_file)) paste(readLines(omggif_file, warn = FALSE), collapse = "\n") else ""

video_export_file <- if (file.exists("video_export.js")) "video_export.js" else file.path(app_dir, "video_export.js")
video_export_js <- if (file.exists(video_export_file)) paste(readLines(video_export_file, warn = FALSE), collapse = "\n") else ""

# Export directory for serving transcoded video files directly over HTTP
export_dir <- file.path(tempdir(), "llm_exports")
if (!dir.exists(export_dir)) dir.create(export_dir, recursive = TRUE)
shiny::addResourcePath("llm_exports", export_dir)

# ------------------------------------------------------------------------------
# 2. Shiny UI Definition
# ------------------------------------------------------------------------------
ui <- page_sidebar(
  title = div(
    style = "display: flex; align-items: center; justify-content: space-between; width: 100%;",
    div(
      span("The Great LLM Race", style = "font-weight: 800; font-size: 1.25rem; color: #0F172A;"),
      span(" | Interactive Hans Rosling Bubble Explorer", style = "font-size: 1rem; color: #64748B; font-weight: 500;")
    ),
    div(
      class = "d-flex align-items-center gap-2",
      div(class = "form-check form-switch mb-0 me-2", checkboxInput("story_mode", "📖 Milestones", value = TRUE)),
      div(class = "form-check form-switch mb-0 me-2", checkboxInput("positive_trends", "🌱 Positive Trends", value = FALSE)),
      actionButton(
        "btn_export_video",
        "🎥 Export Video / GIF",
        class = "btn-sm btn-primary fw-bold text-white shadow-sm border-0",
        style = "background: linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%); padding: 5px 12px; font-size: 0.82rem;"
      ),
      span("2020 – 2026", class = "badge bg-primary", style = "font-size: 0.85rem; padding: 6px 12px;")
    )
  ),
  tags$head(
    tags$script(HTML(paste0(omggif_js_code, "\n", video_export_js))),
    tags$style(HTML("
      /* High-density, professional UI optimizations */
      .navbar { min-height: 48px !important; padding-top: 4px !important; padding-bottom: 4px !important; }
      .nav-tabs .nav-link { padding: 5px 14px !important; font-size: 0.84rem !important; font-weight: 600 !important; }
      .card { margin-bottom: 6px !important; }
      .card-header { padding: 5px 12px !important; font-size: 0.84rem !important; }
      .card-body { padding: 6px 10px !important; }
      
      /* KPI Metric Ribbon */
      .kpi-chip {
        background: #FFFFFF;
        border-radius: 6px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 1px 2px rgba(0,0,0,0.03);
        height: 46px;
        padding: 4px 10px;
        display: flex;
        align-items: center;
        gap: 8px;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
      }
      .kpi-chip:hover {
        transform: translateY(-1px);
        box-shadow: 0 2px 5px rgba(0,0,0,0.06);
      }
      .kpi-chip-label {
        font-size: 0.65rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #64748B;
        line-height: 1;
      }
      .kpi-chip-value {
        font-size: 0.92rem;
        font-weight: 800;
        color: #0F172A;
        line-height: 1.15;
      }
      
      /* Compact Timeline Scrubber */
      .timeline-box {
        background: #FFFFFF;
        border-radius: 8px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 1px 3px rgba(0,0,0,0.04);
        padding: 5px 12px;
        margin-bottom: 6px;
      }
      .timeline-box .form-group {
        margin-bottom: 0 !important;
      }
      .timeline-box .irs--shiny {
        height: 30px !important;
        margin-top: -6px !important;
        margin-bottom: -2px !important;
      }
      .timeline-box .irs--shiny .irs-line {
        top: 12px !important;
        height: 6px !important;
        border-radius: 3px !important;
        background: #E2E8F0 !important;
      }
      .timeline-box .irs--shiny .irs-bar {
        top: 12px !important;
        height: 6px !important;
        border-radius: 3px !important;
        background: linear-gradient(90deg, #3B82F6, #2563EB) !important;
      }
      .timeline-box .irs--shiny .irs-handle {
        top: 7px !important;
        width: 16px !important;
        height: 16px !important;
        border-radius: 50% !important;
        background: #1D4ED8 !important;
        border: 2px solid #FFFFFF !important;
        box-shadow: 0 1px 3px rgba(0,0,0,0.25) !important;
        cursor: grab !important;
      }
      .timeline-box .irs--shiny .irs-single {
        font-size: 11px !important;
        font-weight: 700 !important;
        padding: 1px 6px !important;
        top: -10px !important;
        border-radius: 4px !important;
        background: #0F172A !important;
      }
      .timeline-box .irs--shiny .irs-min, 
      .timeline-box .irs--shiny .irs-max {
        display: none !important;
      }
      .timeline-box .shiny-input-container {
        display: flex !important;
        align-items: center !important;
        flex-direction: row-reverse !important;
        gap: 10px !important;
        width: 100% !important;
        margin-bottom: 0 !important;
      }
      .timeline-box .slider-animate-container {
        flex-shrink: 0 !important;
        margin: 0 !important;
        text-align: left !important;
      }
      .timeline-box .irs--shiny {
        flex-grow: 1 !important;
        width: 100% !important;
      }

      /* Compact Sidebar Controls */
      .sidebar .form-label {
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        margin-bottom: 2px !important;
      }
      .sidebar .form-check-label {
        font-size: 0.75rem !important;
      }
      .sidebar .selectize-input {
        min-height: 30px !important;
        padding: 3px 8px !important;
        font-size: 0.80rem !important;
      }
      .sidebar .irs--shiny {
        margin-top: -6px !important;
        margin-bottom: -2px !important;
      }
    "))
  ),
  theme = bs_theme(
    version = 5,
    bootswatch = "flatly",
    primary = "#2563EB",
    "card-border-radius" = "0.6rem",
    "btn-border-radius" = "0.4rem"
  ),
  sidebar = sidebar(
    width = 320,
    
    div(
      class = "mb-3",
      tags$label("Curated 2D Presets", class = "form-label fw-bold text-dark"),
      selectInput(
        "preset",
        label = NULL,
        choices = c(
          "Custom Selection" = "custom",
          "Frontier Reasoning: GPQA vs SWE-bench" = "preset_a",
          "Unsaturated Frontier: HLE vs Terminal-Bench" = "preset_frontier_2026",
          "Biomedical & Genomics Frontier: GPQA vs GeneBench-Pro" = "preset_bio",
          "Agentic Biology Frontier: GPQA vs LatchBio BioBench" = "preset_biobench",
          "Intelligence vs Cost: Tokens/$ vs AA Intelligence Index" = "preset_aa_econ",
          "Reasoning Paradigm: Olympiad Math (AIME) vs SWE-bench" = "preset_reasoning",
          "Long-Context Frontier: Context Window (Log) vs GPQA" = "preset_context",
          "Sparse MoE Efficiency: Active Params vs Speed" = "preset_moe",
          "Competition Math vs Code: MATH-500 vs HumanEval" = "preset_math_code",
          "Economics vs Elo: Tokens/$ vs Chatbot Arena Elo" = "preset_b",
          "Quality vs Throughput: Generation Speed vs MMLU-Pro" = "preset_c",
          "Classic: General Knowledge vs Code (MMLU vs HumanEval)" = "preset_d",
          "Cost vs Speed: Cost/1M vs Generation Speed" = "preset_e"
        ),
        selected = "preset_a"
      )
    ),
    
    tags$hr(style = "margin: 12px 0; border-color: #E2E8F0;"),
    
    div(
      class = "mb-2",
      tags$label("X-Axis Metric", class = "form-label fw-bold text-dark"),
      selectInput("x_metric", label = NULL, choices = metric_choices, selected = "gpqa"),
      div(
        class = "form-check form-switch",
        checkboxInput("x_log", "Log Scale X-Axis", value = FALSE)
      )
    ),
    
    div(
      class = "mb-3",
      tags$label("Y-Axis Metric", class = "form-label fw-bold text-dark"),
      selectInput("y_metric", label = NULL, choices = metric_choices, selected = "swe_bench"),
      div(
        class = "form-check form-switch",
        checkboxInput("y_log", "Log Scale Y-Axis", value = FALSE)
      ),
      div(
        class = "form-check form-switch mt-2",
        checkboxInput("lock_axes", "Lock Fixed Axes (Hans Rosling)", value = TRUE)
      ),
      tags$div(
        style = "font-size: 11px; color: #64748B; margin-top: 2px;",
        "Keeps global bounds fixed across 2020–2026 to reveal true motion without rescaling."
      )
    ),
    
    tags$hr(style = "margin: 12px 0; border-color: #E2E8F0;"),
    
    div(
      class = "mb-3",
      tags$label("Bubble Sizing & Display", class = "form-label fw-bold text-dark"),
      selectInput(
        "size_metric",
        label = NULL,
        choices = c(
          "Total Parameters (Billions)" = "params_b",
          "Active Parameters (Sparse MoE Billions)" = "active_params_b",
          "Context Window Size (Kilotokens)" = "context_k",
          "Inference Cost ($/1M Tokens)" = "cost_per_m",
          "Fixed Size (Uniform)" = "fixed"
        ),
        selected = "params_b"
      ),
      sliderInput("bubble_scale", "Bubble Size Scaling", min = 15, max = 50, value = 30, step = 1),
      div(
        class = "mt-2 mb-2",
        tags$label("Trajectory Trails", class = "form-label fw-bold text-dark", style = "font-size: 12px; margin-bottom: 4px;"),
        radioButtons(
          "trail_style",
          label = NULL,
          choices = c("☄️ Comet Tail (Fade)" = "comet", "Full History (Solid)" = "full", "Off" = "off"),
          selected = "comet",
          inline = FALSE
        ),
        conditionalPanel(
          condition = "input.trail_style == 'comet'",
          div(
            style = "background: #EFF6FF; border: 1px solid #DBEAFE; border-radius: 8px; padding: 10px 12px; margin-top: 4px; margin-bottom: 8px;",
            sliderInput("comet_len", "Comet Tail Length (Months)", min = 3, max = 36, value = 12, step = 1),
            tags$div(style = "font-size: 11px; color: #1E40AF;", "Recent momentum trail with decaying opacity beads behind active models.")
          )
        )
      ),
      div(class = "form-check", checkboxInput("show_labels", "Show Model Name Labels", value = TRUE)),
      div(class = "form-check form-switch mt-2", checkboxInput("smooth_motion", "Smooth Continuous Motion (Interpolate)", value = TRUE)),
      tags$div(style = "font-size: 11px; color: #64748B; margin-top: 2px;", "Glides points continuously between milestones instead of jumping abruptly.")
    ),
    
    tags$hr(style = "margin: 12px 0; border-color: #E2E8F0;"),
    
    div(
      class = "mb-2",
      tags$label("Model Access Filter", class = "form-label fw-bold text-dark"),
      radioButtons(
        "access_filter",
        label = NULL,
        choices = c("All" = "All", "Closed Only" = "Closed", "Open Weight Only" = "Open Weight"),
        selected = "All",
        inline = TRUE
      )
    ),
    
    div(
      class = "mb-2",
      div(
        style = "display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;",
        tags$label("Model Families", class = "form-label fw-bold text-dark mb-0"),
        div(
          actionLink("select_all_fam", "All", style = "font-size: 11px; margin-right: 6px;"),
          actionLink("clear_fam", "None", style = "font-size: 11px; color: #64748B;")
        )
      ),
      checkboxGroupInput(
        "families",
        label = NULL,
        choices = all_families,
        selected = all_families,
        inline = TRUE
      )
    )
  ),
  
  # Main Content Panels
  navset_card_pill(
    id = "main_tabs",
    nav_panel(
      title = "Interactive Explorer",
      icon = icon("chart-line"),
      
      # Compact KPI Metric Ribbon (Height: 46px)
      div(
        class = "row g-2 mb-2",
        div(
          class = "col-6 col-md-3",
          div(
            class = "kpi-chip",
            style = "border-left: 4px solid #2563EB !important;",
            icon("calendar-day", class = "text-primary fs-5 flex-shrink-0"),
            div(
              class = "text-truncate",
              div("Timeline Month", class = "kpi-chip-label"),
              div(textOutput("kpi_month", inline = TRUE), class = "kpi-chip-value text-truncate")
            )
          )
        ),
        div(
          class = "col-6 col-md-3",
          div(
            class = "kpi-chip",
            style = "border-left: 4px solid #10B981 !important;",
            icon("trophy", class = "text-success fs-5 flex-shrink-0"),
            div(
              class = "text-truncate",
              div("Frontier Leader (Y)", class = "kpi-chip-label"),
              div(textOutput("kpi_y_leader", inline = TRUE), class = "kpi-chip-value text-truncate")
            )
          )
        ),
        div(
          class = "col-6 col-md-3",
          div(
            class = "kpi-chip",
            style = "border-left: 4px solid #06B6D4 !important;",
            icon("bolt", class = "text-info fs-5 flex-shrink-0"),
            div(
              class = "text-truncate",
              div("Throughput Leader", class = "kpi-chip-label"),
              div(textOutput("kpi_speed_leader", inline = TRUE), class = "kpi-chip-value text-truncate")
            )
          )
        ),
        div(
          class = "col-6 col-md-3",
          div(
            class = "kpi-chip",
            style = "border-left: 4px solid #F59E0B !important;",
            icon("coins", class = "text-warning fs-5 flex-shrink-0"),
            div(
              class = "text-truncate",
              div("Cost Leader", class = "kpi-chip-label"),
              div(textOutput("kpi_cost_leader", inline = TRUE), class = "kpi-chip-value text-truncate")
            )
          )
        )
      ),
      
      # Sleek Compact Timeline Scrubber Box
      div(
        class = "timeline-box",
        div(
          class = "d-flex align-items-center justify-content-between flex-wrap gap-1 mb-1",
          div(
            class = "d-flex align-items-center gap-2",
            icon("clock-rotate-left", class = "text-primary small"),
            span("Timeline Scrubber", class = "fw-bold small text-dark", style = "font-size: 0.80rem;"),
            span("(Jun 2020 – Sep 2026)", class = "text-muted", style = "font-size: 0.72rem;")
          ),
          div(
            class = "d-flex align-items-center flex-wrap gap-1",
            span("Milestones:", class = "text-muted small me-1", style = "font-size: 0.70rem; font-weight: 600;"),
            actionButton("btn_ch1", "1: '20", class = "btn btn-xs btn-outline-secondary py-0 px-2", style = "font-size: 0.70rem; height: 22px;"),
            actionButton("btn_ch2", "2: ChatGPT", class = "btn btn-xs btn-outline-secondary py-0 px-2", style = "font-size: 0.70rem; height: 22px;"),
            actionButton("btn_ch3", "3: GPT-4", class = "btn btn-xs btn-outline-secondary py-0 px-2", style = "font-size: 0.70rem; height: 22px;"),
            actionButton("btn_ch4", "4: MoE", class = "btn btn-xs btn-outline-secondary py-0 px-2", style = "font-size: 0.70rem; height: 22px;"),
            actionButton("btn_ch5", "5: 1M", class = "btn btn-xs btn-outline-secondary py-0 px-2", style = "font-size: 0.70rem; height: 22px;"),
            actionButton("btn_ch6", "6: Reason", class = "btn btn-xs btn-outline-secondary py-0 px-2", style = "font-size: 0.70rem; height: 22px;"),
            actionButton("btn_ch7", "7: '26", class = "btn btn-xs btn-outline-primary py-0 px-2", style = "font-size: 0.70rem; height: 22px;")
          )
        ),
        div(
          class = "d-flex align-items-center gap-2",
          div(
            style = "flex-grow: 1;",
            sliderInput(
              "month_idx",
              label = NULL,
              min = 1,
              max = length(m_str_levels),
              value = length(m_str_levels),
              step = 1,
              width = "100%",
              ticks = FALSE,
              animate = animationOptions(
                interval = 350,
                loop = TRUE,
                playButton = tags$button(class = "btn btn-xs btn-success me-1 py-0 px-2", icon("play"), " Play", style = "font-size: 0.75rem; height: 24px;"),
                pauseButton = tags$button(class = "btn btn-xs btn-outline-danger py-0 px-2", icon("pause"), " Pause", style = "font-size: 0.75rem; height: 24px;")
              )
            )
          )
        )
      ),
      
      # Story Mode Chapter Callout Card
      conditionalPanel(
        condition = "input.story_mode",
        uiOutput("story_card_ui")
      ),

      # Positive Trends (Factfulness / OWID Lens) Card
      conditionalPanel(
        condition = "input.positive_trends",
        uiOutput("positive_trends_ui")
      ),
      
      # Main Plotly Card
      card(
        full_screen = TRUE,
        class = "shadow-sm border",
        card_header(
          class = "py-1 px-3 d-flex justify-content-between align-items-center",
          div(
            icon("circle-nodes", class = "me-2 text-primary"),
            span(textOutput("plot_title_text", inline = TRUE), class = "fw-bold small fs-6")
          ),
          span("Solid Circle = Closed / Hollow Circle = Open Weight", class = "text-muted small", style = "font-size: 0.75rem;")
        ),
        card_body(
          class = "p-1",
          plotlyOutput("rosling_plot", height = "580px")
        )
      )
    ),
    
    nav_panel(
      title = "Data",
      icon = icon("table"),
      card(
        card_header(
          div(
            icon("database", class = "me-2 text-primary"),
            span("Landmark LLM Release Milestones (2020 – 2026)", class = "fw-bold")
          )
        ),
        card_body(
          div(
            class = "px-3 py-2 mb-2 rounded border bg-light small text-muted d-flex flex-wrap align-items-center gap-2",
            tags$b(class = "text-dark", icon("link", class = "text-primary me-1"), "Data Sources:"),
            tags$a(href = "https://benchmarks.bio", target = "_blank", class = "text-decoration-none", "LatchBio BioBench (benchmarks.bio)"),
            "•",
            tags$a(href = "https://www.biorxiv.org/content/10.64898/2026.06.29.735386v2", target = "_blank", class = "text-decoration-none", "GeneBench-Pro (OpenAI / bioRxiv)"),
            "•",
            tags$a(href = "https://epoch.ai/benchmarks", target = "_blank", class = "text-decoration-none", "Epoch AI Benchmark Hub"),
            "•",
            tags$a(href = "https://artificialanalysis.ai/", target = "_blank", class = "text-decoration-none", "Artificial Analysis"),
            "•",
            tags$a(href = "https://openrouter.ai/", target = "_blank", class = "text-decoration-none", "OpenRouter"),
            "•",
            tags$a(href = "https://lmarena.ai/", target = "_blank", class = "text-decoration-none", "LMArena"),
            tags$span(class = "ms-auto text-muted", "(Blank cells denote unevaluated true nulls)")
          ),
          DTOutput("table_milestones")
        )
      )
    ),
    
    nav_panel(
      title = "About",
      icon = icon("circle-info"),
      div(
        class = "container-fluid px-2 py-3",
        
        # 1. Project Overview & Methodology
        card(
          class = "shadow-sm mb-3 border",
          card_header(
            class = "bg-light d-flex align-items-center gap-2",
            icon("compass", class = "text-primary"),
            span("Overview & Visual Methodology", class = "fw-bold")
          ),
          card_body(
            p(
              "This interactive dashboard adapts the classic ",
              tags$b("Hans Rosling (Gapminder / Our World in Data)"),
              " visual paradigm to trace the exponential evolution of large language models from the release of GPT-3 in June 2020 through September 2026. Rather than relying on static snapshot leaderboards, it visualizes the dynamic, multidimensional trajectories of competing foundation model families across 76 consecutive months."
            ),
            div(
              class = "row g-3 mt-1",
              div(
                class = "col-md-3",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  div(class = "fw-bold text-primary mb-1", icon("timeline", class = "me-1"), "Family Trajectories"),
                  p(class = "small text-muted mb-0", "Each bubble tracks the current flagship state of a persistent model family (GPT, Claude, Gemini, Llama, Mistral, Qwen, DeepSeek, Grok) with optional fading comet dust trails.")
                )
              ),
              div(
                class = "col-md-3",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  div(class = "fw-bold text-success mb-1", icon("circle-dot", class = "me-1"), "Open vs. Closed Access"),
                  p(class = "small text-muted mb-0", "Solid filled discs represent proprietary commercial APIs. Hollow rings with vibrant colored borders represent open-weight model releases available for self-hosting.")
                )
              ),
              div(
                class = "col-md-3",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  div(class = "fw-bold text-info mb-1", icon("expand", class = "me-1"), "Dynamic Bubble Sizing"),
                  p(class = "small text-muted mb-0", "Map bubble radii to Total Parameters (7B–1000B+), Sparse MoE Active Parameters, Context Window Capacity (kilotokens), or standard API Inference Cost.")
                )
              ),
              div(
                class = "col-md-3",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  div(class = "fw-bold text-warning mb-1", icon("lock", class = "me-1"), "Fixed Rosling Coordinates"),
                  p(class = "small text-muted mb-0", "Maintains constant global coordinate bounds over the entire 6-year span to reveal genuine evolutionary velocity without deceptive visual auto-rescaling.")
                )
              )
            )
          )
        ),
        
        # 2. Benchmark Suite & Primary Data Sources
        card(
          class = "shadow-sm mb-3 border",
          card_header(
            class = "bg-light d-flex align-items-center gap-2",
            icon("database", class = "text-primary"),
            span("Benchmark Datasets & Evaluation Sources", class = "fw-bold")
          ),
          card_body(
            p(
              "All benchmark measurements are curated from peer-reviewed scientific publications, standardized public evaluation harnesses, official laboratory technical reports, and independent benchmarking authorities:"
            ),
            div(
              class = "table-responsive",
              tags$table(
                class = "table table-hover table-striped table-sm align-middle small mb-0",
                tags$thead(
                  class = "table-light text-uppercase",
                  tags$tr(
                    tags$th("Benchmark Metric"),
                    tags$th("Primary Research Source & Authors"),
                    tags$th("Evaluation Protocol"),
                    tags$th("Primary Data Source / Leaderboard")
                  )
                ),
                tags$tbody(
                  tags$tr(
                    tags$td(tags$b("GPQA Diamond (%)")),
                    tags$td(
                      "Rein et al. (2023), NYU & Anthropic", tags$br(),
                      tags$a(href = "https://arxiv.org/abs/2311.12022", target = "_blank", class = "text-decoration-none", "arXiv:2311.12022")
                    ),
                    tags$td("198 Google-proof, PhD-level questions in Biology, Chemistry, and Physics. Zero-shot / CoT evaluation on expert-validated diamond subset."),
                    tags$td("Official lab technical reports (OpenAI, Anthropic, Google DeepMind, DeepSeek, Meta AI).")
                  ),
                  tags$tr(
                    tags$td(tags$b("SWE-bench Verified (%)")),
                    tags$td(
                      "Jimenez et al. (2024), Princeton NLP & OpenAI", tags$br(),
                      tags$a(href = "https://arxiv.org/abs/2310.06770", target = "_blank", class = "text-decoration-none", "arXiv:2310.06770"),
                      " | ",
                      tags$a(href = "https://www.swebench.com/", target = "_blank", class = "text-decoration-none", "swebench.com")
                    ),
                    tags$td("Autonomous resolution of 500 human-verified real-world GitHub issues. Scored on passing complete repository regression test suites."),
                    tags$td("Princeton SWE-bench Official Leaderboard & developer verified evaluation submissions.")
                  ),
                  tags$tr(
                    tags$td(tags$b("GeneBench-Pro (%)")),
                    tags$td(
                      "OpenAI (2026)", tags$br(),
                      tags$a(href = "https://www.biorxiv.org/content/10.64898/2026.06.29.735386v2", target = "_blank", class = "text-decoration-none", "bioRxiv:735386v2"),
                      " | ",
                      tags$a(href = "https://openai.com/index/introducing-genebench-pro/", target = "_blank", class = "text-decoration-none", "OpenAI")
                    ),
                    tags$td("129 multi-stage computational biology, genomics, and translational biomedicine analysis tasks scored on strict end-to-end pass rate. Unevaluated models are stored as true nulls."),
                    tags$td("GeneBench-Pro preprint & third-party evaluations (Artificial Analysis / Mercor).")
                  ),
                  tags$tr(
                    tags$td(tags$b("LatchBio BioBench (%)")),
                    tags$td(
                      "LatchBio (2026)", tags$br(),
                      tags$a(href = "https://benchmarks.bio", target = "_blank", class = "text-decoration-none", "benchmarks.bio"),
                      " | ",
                      tags$a(href = "https://latch.bio/", target = "_blank", class = "text-decoration-none", "latch.bio")
                    ),
                    tags$td("1,200+ end-to-end experimental biology analyses in sandboxed bioinformatics environments (single-cell, spatial transcriptomics, variants, pharmacology, oncology). Evaluated with standardized agent harnesses; unevaluated models stored as true nulls."),
                    tags$td("LatchBio Benchmarks Leaderboard (benchmarks.bio) & Artificial Analysis partnership.")
                  ),
                  tags$tr(
                    tags$td(tags$b("Humanity's Last Exam (HLE %)")),
                    tags$td(
                      "Center for AI Safety & Scale AI (2025)", tags$br(),
                      tags$a(href = "https://agi.safe.ai/", target = "_blank", class = "text-decoration-none", "agi.safe.ai")
                    ),
                    tags$td("Search-resistant, expert-authored frontier questions across 100+ academic disciplines designed to remain unsaturated beyond GPQA and MMLU-Pro."),
                    tags$td("Artificial Analysis API v2 & Epoch AI Benchmark Hub.")
                  ),
                  tags$tr(
                    tags$td(tags$b("FrontierMath (%)")),
                    tags$td(
                      "Epoch AI (2024–2026)", tags$br(),
                      tags$a(href = "https://epoch.ai/frontiermath", target = "_blank", class = "text-decoration-none", "epoch.ai/frontiermath")
                    ),
                    tags$td("Unpublished, research-level mathematics problems authored by professional mathematicians to test deep reasoning beyond saturated AIME/MATH suites."),
                    tags$td("Epoch AI Benchmark Hub & Artificial Analysis API v2.")
                  ),
                  tags$tr(
                    tags$td(tags$b("Terminal-Bench (%)")),
                    tags$td(
                      "Stanford / Laude Institute (2025–2026)", tags$br(),
                      tags$a(href = "https://www.tbench.ai/", target = "_blank", class = "text-decoration-none", "tbench.ai")
                    ),
                    tags$td("End-to-end autonomous command-line, DevOps, and systems engineering tasks executed inside real container environments."),
                    tags$td("Artificial Analysis API v2 & Epoch AI Benchmark Hub.")
                  ),
                  tags$tr(
                    tags$td(tags$b("AA Intelligence Index")),
                    tags$td(
                      "Artificial Analysis", tags$br(),
                      tags$a(href = "https://artificialanalysis.ai/", target = "_blank", class = "text-decoration-none", "artificialanalysis.ai")
                    ),
                    tags$td("Composite non-saturating intelligence index aggregating reasoning, coding, math, and knowledge evaluations on a unified scale."),
                    tags$td("Artificial Analysis Data API v2.")
                  ),
                  tags$tr(
                    tags$td(tags$b("AIME 2024 (%)")),
                    tags$td(
                      "Mathematical Association of America (MAA)", tags$br(),
                      tags$span(class = "text-muted", "American Invitational Mathematics Exam (2024)")
                    ),
                    tags$td("30 competition-grade mathematics problems with integer solutions [000–999]. Pass@1 accuracy with reasoning/test-time compute."),
                    tags$td("OpenAI o1/o3 technical cards, DeepSeek-R1 evaluation report, Anthropic Claude 3.7 reports.")
                  ),
                  tags$tr(
                    tags$td(tags$b("MATH-500 (%)")),
                    tags$td(
                      "Hendrycks et al. (2021) / Lightman et al. (OpenAI, 2023)", tags$br(),
                      tags$a(href = "https://arxiv.org/abs/2103.03874", target = "_blank", class = "text-decoration-none", "arXiv:2103.03874"),
                      " & ",
                      tags$a(href = "https://arxiv.org/abs/2305.20050", target = "_blank", class = "text-decoration-none", "arXiv:2305.20050")
                    ),
                    tags$td("500 representative test-split problems spanning 7 mathematics domains. Graded via exact LaTeX mathematical answer parsing."),
                    tags$td("Standardized OpenAI MATH-500 test harness & official model cards.")
                  ),
                  tags$tr(
                    tags$td(tags$b("Chatbot Arena Elo")),
                    tags$td(
                      "Chiang et al. (2024), LMSYS Org / UC Berkeley", tags$br(),
                      tags$a(href = "https://arxiv.org/abs/2403.04132", target = "_blank", class = "text-decoration-none", "arXiv:2403.04132"),
                      " | ",
                      tags$a(href = "https://lmarena.ai/", target = "_blank", class = "text-decoration-none", "lmarena.ai")
                    ),
                    tags$td("Crowdsourced, blind pairwise human preference evaluations in wild conversational prompts. Computed via Bradley-Terry rating models."),
                    tags$td("LMSYS Chatbot Arena Leaderboard (lmarena.ai) aggregate ratings.")
                  ),
                  tags$tr(
                    tags$td(tags$b("MMLU-Pro (%)")),
                    tags$td(
                      "Wang et al. (2024), TIGER Lab, Univ. of Waterloo", tags$br(),
                      tags$a(href = "https://arxiv.org/abs/2406.01574", target = "_blank", class = "text-decoration-none", "arXiv:2406.01574")
                    ),
                    tags$td("12,032 rigorous questions across 14 subjects with 10 multiple-choice options (10% random guessing floor). Eliminates saturation noise."),
                    tags$td("TIGER Lab Official MMLU-Pro Leaderboard & model release cards.")
                  ),
                  tags$tr(
                    tags$td(tags$b("Classic MMLU (%)")),
                    tags$td(
                      "Hendrycks et al. (ICLR 2021), UC Berkeley", tags$br(),
                      tags$a(href = "https://arxiv.org/abs/2009.03300", target = "_blank", class = "text-decoration-none", "arXiv:2009.03300")
                    ),
                    tags$td("57 undergraduate-level subjects covering STEM, humanities, and social sciences. Evaluated under standard 5-shot prompt regime."),
                    tags$td("Hugging Face Open LLM Leaderboard & foundation model whitepapers.")
                  ),
                  tags$tr(
                    tags$td(tags$b("HumanEval (%)")),
                    tags$td(
                      "Chen et al. (2021), OpenAI", tags$br(),
                      tags$a(href = "https://arxiv.org/abs/2107.03374", target = "_blank", class = "text-decoration-none", "arXiv:2107.03374")
                    ),
                    tags$td("164 hand-written Python programming problems assessing functional correctness with unit test suites (pass@1)."),
                    tags$td("OpenAI Codex technical report & BigCode evaluation benchmark harness.")
                  )
                )
              )
            )
          )
        ),
        
        # 3. System, Economic & Architectural Sources
        card(
          class = "shadow-sm mb-3 border",
          card_header(
            class = "bg-light d-flex align-items-center gap-2",
            icon("microchip", class = "text-primary"),
            span("Computational, Economic & Architectural Sources", class = "fw-bold")
          ),
          card_body(
            div(
              class = "row g-3",
              div(
                class = "col-md-6",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  h6(class = "fw-bold text-dark mb-1", icon("bolt", class = "text-warning me-1"), "Generation Speed (Tokens / Second)"),
                  p(
                    class = "small text-muted mb-1",
                    "Throughput represents median output tokens per second generated under sustained production load on standard high-end serving infrastructure (e.g. NVIDIA H100/H200, Google TPU v5e/v6e) with standard FP8/BF16 tensor parallelism."
                  ),
                  p(class = "small text-muted mb-0", tags$b("Primary Source: "), tags$a(href = "https://artificialanalysis.ai/", target = "_blank", class = "text-decoration-none", "Artificial Analysis Independent LLM Observatory"), " & provider serving benchmarks.")
                )
              ),
              div(
                class = "col-md-6",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  h6(class = "fw-bold text-dark mb-1", icon("coins", class = "text-success me-1"), "API Cost & Tokens per Dollar"),
                  p(
                    class = "small text-muted mb-1",
                    "Cost is normalized to USD per 1,000,000 output tokens ($/1M) at standard developer API pricing. Economic efficiency is computed as the exact reciprocal: ",
                    tags$code("Tokens per $1 = 1,000,000 / Cost per 1M"),
                    "."
                  ),
                  p(class = "small text-muted mb-0", tags$b("Primary Source: "), "Published developer pricing from OpenAI, Anthropic, Google Cloud Vertex AI, DeepSeek Platform, Mistral AI, Together AI, and Fireworks AI.")
                )
              ),
              div(
                class = "col-md-6",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  h6(class = "fw-bold text-dark mb-1", icon("layer-group", class = "text-info me-1"), "Model Parameters & Sparse MoE Compute"),
                  p(
                    class = "small text-muted mb-1",
                    "Distinguishes between total model parameter capacity (weights stored in memory) and active parameters executed per token in Sparse Mixture-of-Experts (MoE) architectures (e.g., DeepSeek-V3: 671B total vs. 37B active; Mixtral 8x7B: 47B total vs. 12.9B active)."
                  ),
                  p(class = "small text-muted mb-0", tags$b("Primary Source: "), "Architectural disclosures in official lab technical whitepapers and open-source model repository cards.")
                )
              ),
              div(
                class = "col-md-6",
                div(
                  class = "p-3 rounded border bg-light h-100",
                  h6(class = "fw-bold text-dark mb-1", icon("arrows-left-right-to-line", class = "text-danger me-1"), "Effective Context Window (Kilotokens)"),
                  p(
                    class = "small text-muted mb-1",
                    "Native context attention window capacity expressed in kilotokens (k-tok) on a logarithmic scale, illustrating the leap from 2k tokens in 2020 (GPT-3) to 1,000k–2,000k+ tokens in Gemini 1.5/2.0 and Claude 3.5/3.7."
                  ),
                  p(class = "small text-muted mb-0", tags$b("Primary Source: "), "Official provider model API specifications and documentation.")
                )
              )
            )
          )
        ),
        
        # 4. Data Curation & Temporal Interpolation
        card(
          class = "shadow-sm border",
          card_header(
            class = "bg-light d-flex align-items-center gap-2",
            icon("gears", class = "text-primary"),
            span("Data Curation & Temporal Processing Pipeline", class = "fw-bold")
          ),
          card_body(
            p(
              "The underlying master dataset (", tags$code("llm_comprehensive_metrics.csv"), ") records ", nrow(raw_data), " verified frontier and open-weight release milestones across 8 flagship model families spanning ", length(all_months), " consecutive months (June 2020 through ", tail(m_str_levels, 1), ")."
            ),
            tags$ul(
              class = "small text-muted mb-0",
              tags$li(tags$b("Discrete Milestone Mode: "), "Preserves authentic step-function jumps, where each model family maintains its incumbent capabilities until a newer family version is formally released."),
              tags$li(tags$b("Continuous Smooth Mode: "), "Applies piece-wise linear spline interpolation across months to visualize the steady industry capability velocity and frontier progression."),
              tags$li(tags$b("True-Null Sparse Benchmarks: "), "Modern unsaturated benchmarks (GeneBench-Pro, LatchBio BioBench, HLE, FrontierMath, Terminal-Bench, AA Intelligence Index) store unevaluated historical models as true nulls rather than artificial zeros, cleanly hiding families on those axes until a real score exists."),
              tags$li(tags$b("Automated Weekly Sync: "), "GitHub Actions periodically syncs live pricing, throughput, benchmark scores, and newly released flagship models from OpenRouter, Epoch AI Benchmark Hub, and Artificial Analysis API v2.")
            )
          )
        )
      )
    )
  )
)

# ------------------------------------------------------------------------------
# 3. Shiny Server Logic
# ------------------------------------------------------------------------------
server <- function(input, output, session) {
  
  # Handle Preset Selection
  observeEvent(input$preset, {
    req(input$preset)
    if (input$preset == "preset_a") {
      updateSelectInput(session, "x_metric", selected = "gpqa")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "swe_bench")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_frontier_2026") {
      updateSelectInput(session, "x_metric", selected = "hle")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "terminal_bench")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_bio") {
      updateSelectInput(session, "x_metric", selected = "gpqa")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "genebench_pro")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_biobench") {
      updateSelectInput(session, "x_metric", selected = "gpqa")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "biobench")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_aa_econ") {
      updateSelectInput(session, "x_metric", selected = "tokens_per_dollar")
      updateCheckboxInput(session, "x_log", value = TRUE)
      updateSelectInput(session, "y_metric", selected = "aa_index")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_reasoning") {
      updateSelectInput(session, "x_metric", selected = "aime_2024")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "swe_bench")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_context") {
      updateSelectInput(session, "x_metric", selected = "context_k")
      updateCheckboxInput(session, "x_log", value = TRUE)
      updateSelectInput(session, "y_metric", selected = "gpqa")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_moe") {
      updateSelectInput(session, "x_metric", selected = "active_params_b")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "tokens_per_sec")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_math_code") {
      updateSelectInput(session, "x_metric", selected = "math_500")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "coding")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_b") {
      updateSelectInput(session, "x_metric", selected = "tokens_per_dollar")
      updateCheckboxInput(session, "x_log", value = TRUE)
      updateSelectInput(session, "y_metric", selected = "arena_elo")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_c") {
      updateSelectInput(session, "x_metric", selected = "tokens_per_sec")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "mmlu_pro")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_d") {
      updateSelectInput(session, "x_metric", selected = "mmlu")
      updateCheckboxInput(session, "x_log", value = FALSE)
      updateSelectInput(session, "y_metric", selected = "coding")
      updateCheckboxInput(session, "y_log", value = FALSE)
    } else if (input$preset == "preset_e") {
      updateSelectInput(session, "x_metric", selected = "cost_per_m")
      updateCheckboxInput(session, "x_log", value = TRUE)
      updateSelectInput(session, "y_metric", selected = "tokens_per_sec")
      updateCheckboxInput(session, "y_log", value = FALSE)
    }
  })
  
  # Family Select All / Clear All
  observeEvent(input$select_all_fam, {
    updateCheckboxGroupInput(session, "families", selected = all_families)
  })
  observeEvent(input$clear_fam, {
    updateCheckboxGroupInput(session, "families", selected = character(0))
  })
  
  # ----------------------------------------------------------------------------
  # Positive Trends (Factfulness / OWID Lens) Controller
  # ----------------------------------------------------------------------------
  positive_trends_list <- list(
    list(short = "1. Democratization", stat = "Hollow rings close the frontier gap",
         title = "The Great Democratization: Open-Weight Parity",
         description = "In 2020–2023, frontier intelligence lived exclusively behind closed commercial APIs (solid discs). Watch the hollow rings (Llama, Mistral, Qwen, DeepSeek) surge upward from 2024 onward—bringing PhD-level science and coding to universities and researchers on local hardware.",
         x = "gpqa", x_log = FALSE, y = "swe_bench", y_log = FALSE),
    list(short = "2. 100× Cost Collapse", stat = "22k -> 5M+ tokens per $1",
         title = "The 100× Collapse in the Cost of Expertise",
         description = "In 2023, GPT-4-class reasoning cost $45/1M tokens (~22k tokens/$). Within three years, far more capable models deliver millions of tokens per dollar—turning expert tutoring, coding, and data analysis into a global public utility.",
         x = "tokens_per_dollar", x_log = TRUE, y = "arena_elo", y_log = FALSE),
    list(short = "3. Doing More With Less", stat = "3B–37B active MoE params",
         title = "Efficiency Over Brute Force: Sparse MoE",
         description = "Sparse Mixture-of-Experts architectures (DeepSeek activating 37B of 671B params; Qwen 3.6 activating 3B) decouple intelligence from inference compute—delivering faster, greener AI on smaller silicon.",
         x = "active_params_b", x_log = FALSE, y = "tokens_per_sec", y_log = FALSE),
    list(short = "4. Scientific Discovery", stat = "129 multi-stage genomics tasks",
         title = "From Chatbots to Real Biomedical & Scientific Discovery",
         description = "Pairing PhD science (GPQA Diamond) with GeneBench-Pro shows AI crossing from Q&A trivia into multi-stage genomics, quantitative biology, and translational biomedicine.",
         x = "gpqa", x_log = FALSE, y = "genebench_pro", y_log = FALSE),
    list(short = "5. Global Pluralism", stat = "8 labs • 3 continents • no monopoly",
         title = "Global Competition Prevents a Single-Lab Monopoly",
         description = "Across US labs (OpenAI, Anthropic, Google, Meta, xAI), Europe (Mistral), and China (DeepSeek, Qwen), no single organization holds a permanent lead—keeping competition fierce, weights open, and prices falling.",
         x = "gpqa", x_log = FALSE, y = "swe_bench", y_log = FALSE)
  )

  selected_trend <- reactiveVal(1)

  apply_trend <- function(idx) {
    selected_trend(idx)
    t <- positive_trends_list[[idx]]
    updateSelectInput(session, "x_metric", selected = t$x)
    updateCheckboxInput(session, "x_log", value = t$x_log)
    updateSelectInput(session, "y_metric", selected = t$y)
    updateCheckboxInput(session, "y_log", value = t$y_log)
  }

  observeEvent(input$positive_trends, {
    if (isTRUE(input$positive_trends)) {
      updateCheckboxInput(session, "story_mode", value = FALSE)
      apply_trend(selected_trend())
    }
  }, ignoreInit = TRUE)

  observeEvent(input$story_mode, {
    if (isTRUE(input$story_mode)) {
      updateCheckboxInput(session, "positive_trends", value = FALSE)
    }
  }, ignoreInit = TRUE)

  observeEvent(input$btn_pt1, { apply_trend(1) })
  observeEvent(input$btn_pt2, { apply_trend(2) })
  observeEvent(input$btn_pt3, { apply_trend(3) })
  observeEvent(input$btn_pt4, { apply_trend(4) })
  observeEvent(input$btn_pt5, { apply_trend(5) })

  output$positive_trends_ui <- renderUI({
    idx <- selected_trend()
    t <- positive_trends_list[[idx]]
    pill_btns <- lapply(seq_along(positive_trends_list), function(i) {
      is_sel <- (i == idx)
      actionButton(
        paste0("btn_pt", i),
        positive_trends_list[[i]]$short,
        class = if (is_sel) "btn btn-xs btn-success fw-bold py-0 px-2" else "btn btn-xs btn-outline-light py-0 px-2",
        style = "font-size: 0.72rem; height: 24px;"
      )
    })
    tags$div(
      class = "mb-2 px-3 py-2 rounded-3 shadow-sm text-white",
      style = "background: linear-gradient(135deg, #064e3b 0%, #115e59 55%, #0f172a 100%); border: 1px solid #047857;",
      div(class = "d-flex flex-wrap align-items-center gap-1 pb-2 mb-1 border-bottom border-light border-opacity-25", pill_btns),
      div(
        class = "d-flex align-items-center flex-wrap gap-2 mb-1",
        tags$span(class = "badge", style = "background-color: rgba(16, 185, 129, 0.25); color: #a7f3d0; border: 1px solid rgba(52, 211, 153, 0.4); font-size: 0.68rem; text-transform: uppercase;", "🌱 Factfulness Lens"),
        tags$span(class = "badge", style = "background-color: rgba(20, 184, 166, 0.25); color: #99f6e4; font-size: 0.68rem;", t$stat),
        tags$span(t$title, class = "fw-bold text-white", style = "font-size: 0.90rem;")
      ),
      p(t$description, class = "small mb-0", style = "color: #d1fae5; font-size: 0.80rem;")
    )
  })

  # ----------------------------------------------------------------------------
  # Story Mode & Landmark Chapters Controller
  # ----------------------------------------------------------------------------
  current_chapter <- reactive({
    req(input$month_idx)
    m_idx <- input$month_idx
    matching_idx <- 1
    for (i in seq_along(story_chapters)) {
      if (story_chapters[[i]]$month_idx <= m_idx) {
        matching_idx <- i
      }
    }
    story_chapters[[matching_idx]]
  })
  
  output$story_card_ui <- renderUI({
    ch <- current_chapter()
    
    # Landmark Model Badges
    model_tags <- lapply(ch$key_models, function(m) {
      col <- "#6366F1"
      for (fam in names(family_colors)) {
        if (grepl(fam, m, ignore.case = TRUE)) {
          col <- family_colors[[fam]]
          break
        }
      }
      tags$span(
        class = "badge me-1 mb-1",
        style = paste0(
          "background-color: ", col, "22; color: ", col, 
          "; border: 1px solid ", col, "55; font-size: 0.76rem; font-weight: 600;"
        ),
        tags$span(
          style = paste0("display: inline-block; width: 6px; height: 6px; border-radius: 50%; background-color: ", col, "; margin-right: 5px;")
        ),
        m
      )
    })
    
    tags$div(
      class = "mb-2 px-3 py-1 rounded-3 shadow-sm text-white",
      style = "background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 55%, #0f172a 100%); border: 1px solid #3730a3;",
      div(
        class = "d-flex justify-content-between align-items-center flex-wrap gap-1 py-1 border-bottom border-secondary border-opacity-25 mb-1",
        div(
          class = "d-flex align-items-center flex-wrap gap-2",
          tags$span(class = "badge", style = "background-color: rgba(99, 102, 241, 0.3); color: #a5b4fc; border: 1px solid rgba(99, 102, 241, 0.5); font-size: 0.68rem; text-transform: uppercase;", ch$chapter),
          tags$span(class = "badge", style = paste0("background-color: ", ch$badge_bg, "; color: ", ch$badge_col, "; font-size: 0.68rem;"), ch$badge),
          tags$span(class = "small fw-semibold", style = "color: #94a3b8; font-size: 0.76rem;", ch$date),
          tags$span(ch$title, class = "fw-bold text-white ms-1", style = "font-size: 0.90rem; letter-spacing: -0.2px;")
        ),
        div(
          class = "d-flex align-items-center gap-1",
          actionButton(
            "btn_story_apply_preset",
            paste0("📐 ", ch$preset_label),
            class = "btn btn-xs btn-primary text-nowrap py-0 px-2",
            style = "background-color: #4f46e5; border-color: #6366f1; font-size: 0.72rem; height: 23px;"
          ),
          div(
            class = "btn-group btn-group-sm",
            actionButton("btn_story_prev", "◀", class = "btn btn-xs btn-dark border-secondary text-light py-0 px-2", style = "height: 23px; font-size: 0.72rem;"),
            actionButton("btn_story_next", "▶", class = "btn btn-xs btn-dark border-secondary text-light py-0 px-2", style = "height: 23px; font-size: 0.72rem;")
          )
        )
      ),
      div(
        class = "d-flex justify-content-between align-items-center flex-wrap gap-2 pb-1",
        tags$p(ch$description, class = "mb-0 text-truncate", style = "font-size: 0.78rem; line-height: 1.3; color: #cbd5e1; max-width: 650px;"),
        div(
          class = "d-flex flex-wrap align-items-center gap-1",
          tags$span("Models:", style = "color: #94a3b8; font-size: 0.65rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px;"),
          model_tags
        )
      )
    )
  })
  
  # Landmark Chapter Jump Buttons
  observeEvent(input$btn_ch1, { updateSliderInput(session, "month_idx", value = story_chapters[[1]]$month_idx) })
  observeEvent(input$btn_ch2, { updateSliderInput(session, "month_idx", value = story_chapters[[2]]$month_idx) })
  observeEvent(input$btn_ch3, { updateSliderInput(session, "month_idx", value = story_chapters[[3]]$month_idx) })
  observeEvent(input$btn_ch4, { updateSliderInput(session, "month_idx", value = story_chapters[[4]]$month_idx) })
  observeEvent(input$btn_ch5, { updateSliderInput(session, "month_idx", value = story_chapters[[5]]$month_idx) })
  observeEvent(input$btn_ch6, { updateSliderInput(session, "month_idx", value = story_chapters[[6]]$month_idx) })
  observeEvent(input$btn_ch7, { updateSliderInput(session, "month_idx", value = story_chapters[[7]]$month_idx) })
  
  # Story Card Controls
  observeEvent(input$btn_story_prev, {
    ch <- current_chapter()
    prev_id <- max(1, ch$id - 1)
    updateSliderInput(session, "month_idx", value = story_chapters[[prev_id]]$month_idx)
  })
  observeEvent(input$btn_story_next, {
    ch <- current_chapter()
    next_id <- min(length(story_chapters), ch$id + 1)
    updateSliderInput(session, "month_idx", value = story_chapters[[next_id]]$month_idx)
  })
  observeEvent(input$btn_story_apply_preset, {
    ch <- current_chapter()
    updateSelectInput(session, "preset", selected = ch$preset)
  })
  
  # ----------------------------------------------------------------------------
  # Video & GIF Export Modal Controller
  # ----------------------------------------------------------------------------
  show_export_modal <- function() {
    showModal(modalDialog(
      title = div(
        class = "d-flex align-items-center gap-2",
        icon("video", class = "text-primary"),
        span("Export Benchmark Animation", class = "fw-bold")
      ),
      size = "m",
      easyClose = TRUE,
      footer = tagList(
        actionButton("shiny_btn_cancel_export", "Cancel", class = "btn btn-sm btn-outline-secondary", style = "display: none;"),
        actionButton("shiny_btn_start_export", "Start Export", class = "btn btn-sm btn-primary fw-bold", icon = icon("play")),
        modalButton("Close")
      ),
      div(
        class = "p-1",
        tags$p(class = "text-muted small mb-3", "Record and export the full animation timeline (June 2020 – September 2026) directly to high-definition video or animated GIF."),
        radioButtons(
          "export_fmt",
          label = tags$span("Export Format:", class = "fw-bold small"),
          choices = c(
            "WebM Video (.webm) — Best Quality / VP9" = "webm",
            "MP4 Video (.mp4) — Universal Compatibility / H.264" = "mp4",
            "Animated GIF (.gif) — Looping & Embeddable" = "gif"
          ),
          selected = "webm"
        ),
        div(
          class = "row g-2 mb-3",
          div(
            class = "col-6",
            selectInput(
              "export_res",
              label = tags$span("Resolution:", class = "fw-bold small"),
              choices = c(
                "HD 720p (1280 × 720) - Balanced" = "1280x720",
                "Full HD 1080p (1920 × 1080) - Crisp" = "1920x1080",
                "Compact 540p (960 × 540) - Lightweight" = "960x540"
              ),
              selected = "1280x720"
            )
          ),
          div(
            class = "col-6",
            selectInput(
              "export_speed",
              label = tags$span("Animation Speed:", class = "fw-bold small"),
              choices = c(
                "Normal (~9s, 8 fps)" = "normal",
                "Detailed (~15s, 5 fps)" = "detailed",
                "Fast (~5s, 14 fps)" = "fast"
              ),
              selected = "normal"
            )
          )
        ),
        div(
          class = "p-2 rounded bg-light border mb-3",
          checkboxInput("export_include_header", "Include Dynamic Title & Metric Banner", value = TRUE),
          checkboxInput("export_hold_end", "Hold Final Frame (2s at Sep 2026)", value = TRUE)
        ),
        div(
          id = "shiny_export_progress_box",
          style = "display: none;",
          class = "pt-2 border-top",
          div(
            class = "d-flex justify-content-between align-items-center mb-1 small fw-semibold",
            span(id = "shiny_export_status_text", class = "text-primary", "Preparing export..."),
            span(id = "shiny_export_percent_text", class = "text-muted", "0%")
          ),
          div(
            class = "progress",
            style = "height: 8px;",
            div(
              id = "shiny_export_progress_bar",
              class = "progress-bar progress-bar-striped progress-bar-animated bg-primary",
              role = "progressbar",
              style = "width: 0%;"
            )
          )
        )
      )
    ))
  }

  observeEvent(input$btn_export_video, {
    req(input$btn_export_video > 0)
    show_export_modal()
  }, ignoreInit = TRUE)

  observeEvent(input$shiny_btn_start_export, {
    m_type <- if (isTRUE(input$smooth_motion)) "smooth" else "discrete"
    cur_motion_df <- monthly_df %>% filter(motion_type == m_type)
    if (!is.null(input$access_filter) && input$access_filter != "All") {
      cur_motion_df <- cur_motion_df %>% filter(access == input$access_filter)
    }
    if (!is.null(input$active_families)) {
      cur_motion_df <- cur_motion_df %>% filter(family %in% input$active_families)
    }

    session$sendCustomMessage("start_shiny_video_export", list(
      fmt = input$export_fmt,
      res = input$export_res,
      speed = input$export_speed,
      header = isTRUE(input$export_include_header),
      hold = isTRUE(input$export_hold_end),
      max_months = length(m_str_levels),
      month_strings = m_str_levels,
      current_month_idx = as.integer(input$month_idx),
      x_metric = input$x_metric,
      y_metric = input$y_metric,
      x_log = isTRUE(input$x_log),
      y_log = isTRUE(input$y_log),
      lock_axes = isTRUE(input$lock_axes),
      x_range = if (isTRUE(input$lock_axes)) get_metric_range(input$x_metric, input$x_log) else NULL,
      y_range = if (isTRUE(input$lock_axes)) get_metric_range(input$y_metric, input$y_log) else NULL,
      size_metric = if (!is.null(input$size_metric)) input$size_metric else "params_b",
      bubble_scale = if (!is.null(input$bubble_scale)) as.numeric(input$bubble_scale) else 24,
      show_labels = isTRUE(input$show_labels),
      trail_style = if (!is.null(input$trail_style)) input$trail_style else "comet",
      comet_len = if (!is.null(input$comet_len)) as.integer(input$comet_len) else 12L,
      all_families = all_families,
      active_families = if (!is.null(input$active_families)) input$active_families else all_families,
      family_colors = as.list(family_colors),
      family_developers = as.list(family_developers),
      family_legend_labels = as.list(family_legend_labels),
      initial_milestones = lapply(1:nrow(initial_milestones), function(i) as.list(initial_milestones[i, ])),
      metric_defs = metric_defs,
      records = lapply(1:nrow(cur_motion_df), function(i) as.list(cur_motion_df[i, ]))
    ))
  })

  # Server-side FFmpeg WebM -> MP4 Transcoder
  observeEvent(input$convert_webm_to_mp4, {
    req(input$convert_webm_to_mp4$base64)
    data <- input$convert_webm_to_mp4

    # Locate ffmpeg
    ffmpeg_bin <- Sys.which("ffmpeg")
    if (!nzchar(ffmpeg_bin) || !file.exists(ffmpeg_bin)) {
      candidates <- c(
        "/Users/danielbeiting/.local/bin/ffmpeg",
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/usr/bin/ffmpeg"
      )
      for (cand in candidates) {
        if (file.exists(cand)) {
          ffmpeg_bin <- cand
          break
        }
      }
    }

    message("[MP4 CONVERT] Received request for: ", data$filename)
    message("[MP4 CONVERT] Raw data$base64 length: ", nchar(data$base64))
    message("[MP4 CONVERT] First 60 chars: ", substr(data$base64, 1, 60))
    message("[MP4 CONVERT] Last 60 chars: ", substr(data$base64, max(1, nchar(data$base64) - 59), nchar(data$base64)))

    # Sanitize incoming base64 string thoroughly
    clean_b64 <- gsub("[\r\n \t]", "", data$base64)
    if (grepl(";base64,", clean_b64, fixed = TRUE)) {
      clean_b64 <- sub("^.*;base64,", "", clean_b64)
    } else if (grepl(",", clean_b64, fixed = TRUE)) {
      clean_b64 <- sub("^[^,]+,", "", clean_b64)
    }
    clean_b64 <- chartr("-_", "+/", clean_b64)
    pad_len <- nchar(clean_b64) %% 4
    if (pad_len == 2) {
      clean_b64 <- paste0(clean_b64, "==")
    } else if (pad_len == 3) {
      clean_b64 <- paste0(clean_b64, "=")
    }
    message("[MP4 CONVERT] Clean b64 length: ", nchar(clean_b64), " modulo 4: ", nchar(clean_b64) %% 4)

    raw_bytes <- tryCatch({
      jsonlite::base64_dec(clean_b64)
    }, error = function(e1) {
      message("[MP4 CONVERT] jsonlite error: ", e1$message)
      tryCatch({
        base64enc::base64decode(clean_b64)
      }, error = function(e2) {
        message("[MP4 CONVERT] base64enc error: ", e2$message)
        tryCatch({
          as.raw(openssl::base64_decode(clean_b64))
        }, error = function(e3) {
          message("[MP4 CONVERT] openssl error: ", e3$message)
          NULL
        })
      })
    })

    message("[MP4 CONVERT] Decoded raw_bytes is null: ", is.null(raw_bytes), " length: ", length(raw_bytes))

    if (is.null(raw_bytes) || length(raw_bytes) == 0) {
      err_detail <- if (is.null(data$base64) || nchar(data$base64) == 0) {
        "Base64 stream payload was empty."
      } else {
        sprintf("Base64 decoding failed (received %d chars, clean %d chars, modulo %d).",
                nchar(data$base64), nchar(clean_b64), nchar(clean_b64) %% 4)
      }
      session$sendCustomMessage("download_server_file", list(
        filename = sub("\\.mp4$", ".webm", data$filename),
        mimeType = "video/webm",
        success = FALSE,
        error = paste("Failed to decode recorded video stream for MP4 conversion:", err_detail)
      ))
      return()
    }

    x_slug <- if (!is.null(data$x_metric)) gsub("[^A-Za-z0-9_]", "", data$x_metric) else "x"
    y_slug <- if (!is.null(data$y_metric)) gsub("[^A-Za-z0-9_]", "", data$y_metric) else "y"
    time_tag <- format(Sys.time(), "%Y%m%d_%H%M%S")

    if (nzchar(ffmpeg_bin) && file.exists(ffmpeg_bin)) {
      in_tmp <- tempfile(fileext = ".webm")
      out_name <- sprintf("llm_race_%s_vs_%s_%s.mp4", x_slug, y_slug, time_tag)
      out_file <- file.path(export_dir, out_name)
      on.exit(unlink(in_tmp), add = TRUE)

      writeBin(raw_bytes, in_tmp)

      # Convert to universally playable H.264 MP4 with yuv420p and faststart
      cmd <- sprintf('%s -y -i "%s" -c:v libx264 -pix_fmt yuv420p -preset fast -crf 22 -movflags +faststart "%s"',
                     shQuote(ffmpeg_bin), in_tmp, out_file)
      exit_code <- system(cmd, ignore.stdout = TRUE, ignore.stderr = TRUE)

      if (exit_code == 0 && file.exists(out_file) && file.info(out_file)$size > 0) {
        session$sendCustomMessage("download_server_file", list(
          url = paste0("llm_exports/", basename(out_file)),
          filename = data$filename,
          mimeType = "video/mp4",
          success = TRUE
        ))
        return()
      }
    }

    # Fallback if ffmpeg is missing or transcoding failed: save WebM directly to export_dir
    fallback_name <- sprintf("llm_race_%s_vs_%s_%s.webm", x_slug, y_slug, time_tag)
    fallback_file <- file.path(export_dir, fallback_name)
    writeBin(raw_bytes, fallback_file)

    session$sendCustomMessage("download_server_file", list(
      url = paste0("llm_exports/", basename(fallback_file)),
      filename = sub("\\.mp4$", ".webm", data$filename),
      mimeType = "video/webm",
      success = FALSE,
      error = "Server FFmpeg transcoding unavailable; downloaded high-quality WebM video instead."
    ))
  })
  
  # Filtered Data for Current Month
  current_data <- reactive({
    req(input$month_idx, input$x_metric, input$y_metric)
    m_idx <- input$month_idx
    target_month_str <- m_str_levels[m_idx]
    m_type <- if (isTRUE(input$smooth_motion)) "smooth" else "discrete"
    
    df <- monthly_df %>% filter(month_idx == m_idx, motion_type == m_type)
    
    # Filter by access
    if (input$access_filter != "All") {
      df <- df %>% filter(access == input$access_filter)
    }
    
    # Filter by family
    if (length(input$families) > 0) {
      df <- df %>% filter(family %in% input$families)
    } else {
      df <- df[0, ]
    }
    
    df
  })
  
  # Historical Data up to Current Month (for Trajectory Trails)
  history_data <- reactive({
    req(input$month_idx, input$x_metric, input$y_metric)
    m_idx <- input$month_idx
    m_type <- if (isTRUE(input$smooth_motion)) "smooth" else "discrete"
    
    df <- monthly_df %>% filter(month_idx <= m_idx, motion_type == m_type)
    
    if (input$access_filter != "All") {
      df <- df %>% filter(access == input$access_filter)
    }
    if (length(input$families) > 0) {
      df <- df %>% filter(family %in% input$families)
    } else {
      df <- df[0, ]
    }
    
    df
  })
  
  # Dynamic Plot Title
  output$plot_title_text <- renderText({
    x_name <- metric_defs[[input$x_metric]]$short
    y_name <- metric_defs[[input$y_metric]]$short
    cur_m <- m_str_levels[input$month_idx]
    paste0(x_name, " vs. ", y_name, " (", cur_m, ")")
  })
  
  # KPI Outputs
  output$kpi_month <- renderText({
    req(input$month_idx)
    m_str_levels[input$month_idx]
  })
  
  output$kpi_y_leader <- renderText({
    df <- current_data()
    if (nrow(df) == 0) return("N/A")
    y_col <- input$y_metric
    df <- df %>% filter(!is.na(.data[[y_col]]))
    if (nrow(df) == 0) return("—")
    top_row <- df %>% arrange(desc(.data[[y_col]])) %>% slice(1)
    val <- top_row[[y_col]]
    unit <- metric_defs[[y_col]]$unit
    paste0(top_row$family, " (", round(val, 1), unit, ")")
  })
  
  output$kpi_speed_leader <- renderText({
    df <- current_data()
    if (nrow(df) == 0) return("N/A")
    top_row <- df %>% arrange(desc(tokens_per_sec)) %>% slice(1)
    paste0(top_row$family, " (", round(top_row$tokens_per_sec, 0), " t/s)")
  })
  
  output$kpi_cost_leader <- renderText({
    df <- current_data()
    if (nrow(df) == 0) return("N/A")
    top_row <- df %>% arrange(cost_per_m) %>% slice(1)
    paste0(top_row$family, " ($", round(top_row$cost_per_m, 2), "/1M)")
  })
  
  # ----------------------------------------------------------------------------
  # Interactive Plotly Render
  # ----------------------------------------------------------------------------
  output$rosling_plot <- renderPlotly({
    cur_df <- current_data()
    hist_df <- history_data()
    
    x_col <- input$x_metric
    y_col <- input$y_metric
    cur_m_str <- m_str_levels[input$month_idx]
    
    x_meta <- metric_defs[[x_col]]
    y_meta <- metric_defs[[y_col]]
    
    p <- plot_ly()
    
    # Calculate fixed ranges if locked (Hans Rosling constant domain)
    x_range <- if (isTRUE(input$lock_axes)) get_metric_range(x_col, input$x_log) else NULL
    y_range <- if (isTRUE(input$lock_axes)) get_metric_range(y_col, input$y_log) else NULL
    
    # 1. Background Hans Rosling Watermark
    p <- p %>% layout(
      annotations = list(
        list(
          x = 0.5,
          y = 0.5,
          xref = "paper",
          yref = "paper",
          text = toupper(cur_m_str),
          font = list(size = 85, color = "rgba(226, 232, 240, 0.7)", family = "sans-serif"),
          showarrow = FALSE
        )
      ),
      xaxis = list(
        title = list(text = paste0("<b>", x_meta$label, "</b>"), font = list(size = 13, color = "#1E293B")),
        type = if (input$x_log) "log" else "linear",
        range = x_range,
        gridcolor = "#F1F5F9",
        zerolinecolor = "#E2E8F0"
      ),
      yaxis = list(
        title = list(text = paste0("<b>", y_meta$label, "</b>"), font = list(size = 13, color = "#1E293B")),
        type = if (input$y_log) "log" else "linear",
        range = y_range,
        gridcolor = "#F1F5F9",
        zerolinecolor = "#E2E8F0"
      ),
      plot_bgcolor = "#FAFAF9",
      paper_bgcolor = "#FAFAF9",
      legend = list(
        title = list(text = "<b>Model Family</b>"),
        orientation = "v",
        x = 1.02,
        y = 0.95
      ),
      uirevision = "constant",
      transition = list(duration = 260, easing = "cubic-in-out", ordering = "traces first"),
      margin = list(t = 20, r = 175, b = 60, l = 75)
    )
    
    # 2. Historical Trajectory Line Trails (Fixed slots 0..7 for object constancy)
    for (fam in all_families) {
      col <- family_colors[[fam]]
      init_row <- initial_milestones %>% filter(family == fam)
      init_x <- init_row[[x_col]]
      init_y <- init_row[[y_col]]
      if (is.na(init_x)) init_x <- 1
      if (is.na(init_y)) init_y <- 1
      if (isTRUE(input$x_log) && init_x <= 0) init_x <- 0.1
      if (isTRUE(input$y_log) && init_y <= 0) init_y <- 0.1

      fam_hist <- hist_df %>% filter(family == fam, !is.na(.data[[x_col]]), !is.na(.data[[y_col]])) %>% arrange(date)
      if (nrow(fam_hist) > 0) {
        fam_hist <- fam_hist %>% distinct(.data[[x_col]], .data[[y_col]], .keep_all = TRUE)
      }
      
      trail_style <- if (!is.null(input$trail_style)) input$trail_style else "comet"

      if (trail_style == "off" || nrow(fam_hist) < 2) {
        # Parked invisible zero-length trail anchored at birth coordinates (mode: lines+markers preserves DOM constancy)
        p <- p %>% add_trace(
          x = c(init_x, init_x),
          y = c(init_y, init_y),
          type = "scatter",
          mode = "lines+markers",
          line = list(color = col, width = 0, dash = "solid"),
          marker = list(size = c(0.001, 0.001), color = col, opacity = c(0, 0)),
          opacity = 0,
          showlegend = FALSE,
          hoverinfo = "none"
        )
      } else if (trail_style == "full") {
        hist_x <- fam_hist[[x_col]]
        hist_y <- fam_hist[[y_col]]
        if (isTRUE(input$x_log)) hist_x <- pmax(0.1, hist_x)
        if (isTRUE(input$y_log)) hist_y <- pmax(0.1, hist_y)

        n_pts <- length(hist_x)
        p <- p %>% add_trace(
          x = hist_x,
          y = hist_y,
          type = "scatter",
          mode = "lines+markers",
          line = list(color = col, width = 1.6, dash = "solid"),
          marker = list(
            size = rep(0.001, n_pts),
            color = col,
            opacity = rep(0, n_pts)
          ),
          opacity = 0.35,
          showlegend = FALSE,
          hoverinfo = "none"
        )
      } else {
        # trail_style == "comet": Recent momentum trail with decaying opacity and tapering size
        comet_len <- if (!is.null(input$comet_len)) as.integer(input$comet_len) else 12L
        comet_slice <- tail(fam_hist, comet_len)
        if (nrow(comet_slice) < 2) {
          p <- p %>% add_trace(
            x = c(init_x, init_x),
            y = c(init_y, init_y),
            type = "scatter",
            mode = "lines+markers",
            line = list(color = col, width = 0, dash = "solid"),
            marker = list(size = c(0.001, 0.001), color = col, opacity = c(0, 0)),
            opacity = 0,
            showlegend = FALSE,
            hoverinfo = "none"
          )
        } else {
          hist_x <- comet_slice[[x_col]]
          hist_y <- comet_slice[[y_col]]
          if (isTRUE(input$x_log)) hist_x <- pmax(0.1, hist_x)
          if (isTRUE(input$y_log)) hist_y <- pmax(0.1, hist_y)

          K <- nrow(comet_slice)
          u <- if (K <= 1) 0 else (0:(K - 1)) / (K - 1)
          marker_sizes <- 2.5 + 5.0 * u
          marker_opacities <- 0.08 + 0.77 * (u^1.5)

          p <- p %>% add_trace(
            x = hist_x,
            y = hist_y,
            type = "scatter",
            mode = "lines+markers",
            line = list(color = col, width = 2.0, dash = "solid"),
            marker = list(
              size = marker_sizes,
              color = col,
              opacity = marker_opacities
            ),
            opacity = 0.85,
            showlegend = FALSE,
            hoverinfo = "none"
          )
        }
      }
    }
    
    # 3. Active Month Bubbles (Fixed slots 8..15 for object constancy)
    for (fam in all_families) {
      col <- family_colors[[fam]]
      fam_cur <- cur_df %>% filter(family == fam, !is.na(.data[[x_col]]), !is.na(.data[[y_col]]))
      init_row <- initial_milestones %>% filter(family == fam)
      init_x <- init_row[[x_col]]
      init_y <- init_row[[y_col]]
      if (is.na(init_x)) init_x <- 1
      if (is.na(init_y)) init_y <- 1
      if (isTRUE(input$x_log) && init_x <= 0) init_x <- 0.1
      if (isTRUE(input$y_log) && init_y <= 0) init_y <- 0.1

      mode_str <- if (input$show_labels) "markers+text" else "markers"

      if (nrow(fam_cur) > 0) {
        cur_x <- fam_cur[[x_col]]
        cur_y <- fam_cur[[y_col]]
        if (isTRUE(input$x_log)) cur_x <- pmax(0.1, cur_x)
        if (isTRUE(input$y_log)) cur_y <- pmax(0.1, cur_y)

        # Calculate marker size
        if (input$size_metric == "params_b") {
          sz <- pmax(14, pmin(48, (fam_cur$params_b / 1000) * (input$bubble_scale * 1.2) + 12))
        } else if (input$size_metric == "active_params_b") {
          sz <- pmax(14, pmin(48, (fam_cur$active_params_b / 400) * (input$bubble_scale * 1.2) + 12))
        } else if (input$size_metric == "context_k") {
          sz <- pmax(12, pmin(50, (log10(fam_cur$context_k) / log10(4000)) * (input$bubble_scale * 1.2) + 10))
        } else if (input$size_metric == "cost_per_m") {
          sz <- pmax(12, pmin(45, (fam_cur$cost_per_m / 45) * (input$bubble_scale * 1.1) + 12))
        } else {
          sz <- input$bubble_scale * 0.7
        }
        
        # Shape: Closed = solid circle, Open Weight = hollow circle
        is_closed <- fam_cur$access == "Closed"
        sym <- ifelse(is_closed, "circle", "circle-open")
        line_w <- ifelse(is_closed, 1.2, 3.2)
        marker_col <- col
        
        ctx_str <- ifelse(fam_cur$context_k >= 1000, paste0(round(fam_cur$context_k / 1000, 1), "M"), paste0(fam_cur$context_k, "k"))
        hover_text <- paste0(
          "<b style='font-size: 15px; color:", col, ";'>", fam_cur$family, " — ", fam_cur$model_version, "</b><br>",
          "<b>Developer:</b> ", fam_cur$developer, " (", fam_cur$access, ")<br>",
          "<b>Parameters:</b> ", fam_cur$params_b, "B total (", fam_cur$active_params_b, "B active)<br>",
          "<b>Context Window:</b> ", ctx_str, " tokens<br>",
          "<b>", x_meta$short, ":</b> ", round(fam_cur[[x_col]], 1), " ", x_meta$unit, "<br>",
          "<b>", y_meta$short, ":</b> ", round(fam_cur[[y_col]], 1), " ", y_meta$unit, "<br>",
          "<b>Olympiad Math (AIME):</b> ", round(fam_cur$aime_2024, 1), "%<br>",
          "<b>Throughput:</b> ", round(fam_cur$tokens_per_sec, 0), " tok/s | <b>Cost:</b> $", round(fam_cur$cost_per_m, 2), " / 1M tokens"
        )
        
        label_text <- paste0(fam_cur$family, " (", fam_cur$model_version, ")")
        
        p <- p %>% add_trace(
          x = cur_x,
          y = cur_y,
          type = "scatter",
          mode = mode_str,
          name = family_legend_labels[[fam]],
          text = label_text,
          textposition = "top right",
          textfont = list(size = 11, color = "#1E293B", family = "sans-serif"),
          hovertext = hover_text,
          hoverinfo = "text",
          opacity = 1,
          marker = list(
            size = sz,
            color = marker_col,
            symbol = sym,
            opacity = 0.88,
            line = list(width = line_w, color = col)
          ),
          showlegend = TRUE
        )
      } else {
        # Parked invisible bubble at birth coordinates with matching mode & showlegend: TRUE
        # (Preserves DOM text & marker node identity; opacity 0 hides entire trace)
        p <- p %>% add_trace(
          x = c(init_x),
          y = c(init_y),
          type = "scatter",
          mode = mode_str,
          name = family_legend_labels[[fam]],
          text = paste0(fam, " (", init_row$model_version, ")"),
          textposition = "top right",
          textfont = list(size = 11, color = "#1E293B", family = "sans-serif"),
          hoverinfo = "none",
          opacity = 0,
          marker = list(
            size = 0.001,
            color = col,
            symbol = "circle",
            opacity = 0,
            line = list(width = 0, color = col)
          ),
          showlegend = TRUE
        )
      }
    }
    
    p %>% config(displayModeBar = TRUE, responsive = TRUE, displaylogo = FALSE)
  })
  
  # ----------------------------------------------------------------------------
  # Data Table Render
  # ----------------------------------------------------------------------------
  output$table_milestones <- renderDT({
    disp_df <- raw_data %>%
      select(
        Family = family,
        Model = model_version,
        `Release Date` = release_date,
        Access = access,
        Developer = developer,
        `Params (B)` = params_b,
        `Active (B)` = active_params_b,
        `Context (k)` = context_k,
        `AIME 2024 (%)` = aime_2024,
        `MATH-500 (%)` = math_500,
        `GPQA (%)` = gpqa,
        `SWE-bench (%)` = swe_bench,
        `GeneBench-Pro (%)` = genebench_pro,
        `BioBench (%)` = biobench,
        `HLE (%)` = hle,
        `FrontierMath (%)` = frontier_math,
        `Terminal-Bench (%)` = terminal_bench,
        `AA Index` = aa_index,
        `Arena Elo` = arena_elo,
        `Tokens/sec` = tokens_per_sec,
        `MMLU-Pro (%)` = mmlu_pro,
        `MMLU (%)` = mmlu,
        `HumanEval (%)` = coding,
        `Cost / 1M ($)` = cost_per_m,
        `Tokens / $` = tokens_per_dollar
      )
    
    datatable(
      disp_df,
      filter = "top",
      rownames = FALSE,
      options = list(
        pageLength = 15,
        autoWidth = TRUE,
        scrollX = TRUE,
        dom = "Bfrtip"
      ),
      class = "compact stripe hover"
    ) %>%
      formatRound(columns = c("AIME 2024 (%)", "MATH-500 (%)", "GPQA (%)", "SWE-bench (%)", "GeneBench-Pro (%)", "BioBench (%)", "HLE (%)", "FrontierMath (%)", "Terminal-Bench (%)", "AA Index", "MMLU-Pro (%)", "MMLU (%)", "HumanEval (%)"), digits = 1) %>%
      formatRound(columns = c("Tokens / $"), digits = 0) %>%
      formatCurrency(columns = c("Cost / 1M ($)"), currency = "$", digits = 2)
  })
}

# ------------------------------------------------------------------------------
# 4. Launch App
# ------------------------------------------------------------------------------
shinyApp(ui = ui, server = server)
