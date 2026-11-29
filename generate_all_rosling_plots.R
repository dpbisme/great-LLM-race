#!/usr/bin/env Rscript
# ==============================================================================
# Hans Rosling-style Animated Bubble Plots: 3 Distinct Evaluation Dimensions
# 
# Option A: The Frontier Reasoning Frontier (GPQA Diamond vs. SWE-bench Verified)
# Option B: The Pareto Frontier: Capability vs. Economics (Tokens/$ vs. Arena Elo)
# Option C: Quality vs. Speed / Throughput (Tokens/sec vs. MMLU-Pro Accuracy)
# 
# Covers June 2020 – September 2026 (76 consecutive months, 8 model families)
# ==============================================================================

suppressPackageStartupMessages({
  library(ggplot2)
  library(gganimate)
  library(dplyr)
  library(tidyr)
  library(scales)
  library(gifski)
  library(ggrepel)
})

cat("Preparing comprehensive multi-metric LLM dataset (2020 – 2026)...\n")

# ------------------------------------------------------------------------------
# 1. Landmark Milestones with Multiple Evaluation Metrics
# ------------------------------------------------------------------------------
milestones_raw <- tibble::tribble(
  ~family,   ~model_version,          ~release_date, ~access,        ~params_b, ~developer,  ~gpqa, ~swe_bench, ~arena_elo, ~cost_per_m, ~tokens_per_sec, ~mmlu_pro,
  # OpenAI GPT (Closed)
  "GPT",     "GPT-3 (175B)",          "2020-06-01",  "Closed",       175,       "OpenAI",     15.0,   0.0,       980,       20.00,       25,              18.0,
  "GPT",     "Codex / InstructGPT",   "2021-07-01",  "Closed",       175,       "OpenAI",     22.0,   2.0,      1080,       20.00,       30,              28.0,
  "GPT",     "GPT-3.5 Turbo",         "2022-11-01",  "Closed",       175,       "OpenAI",     28.0,   5.0,      1120,        2.00,       65,              42.0,
  "GPT",     "GPT-4",                 "2023-03-01",  "Closed",      1000,       "OpenAI",     39.0,  13.4,      1255,       45.00,       22,              64.0,
  "GPT",     "GPT-4 Turbo",           "2023-11-01",  "Closed",      1000,       "OpenAI",     44.0,  22.0,      1265,       20.00,       35,              68.0,
  "GPT",     "GPT-4o",                "2024-05-01",  "Closed",       200,       "OpenAI",     53.6,  38.8,      1285,        5.00,       95,              72.6,
  "GPT",     "o1-preview",            "2024-09-01",  "Closed",       200,       "OpenAI",     73.3,  45.0,      1335,       30.00,       28,              78.0,
  "GPT",     "o1",                    "2024-12-01",  "Closed",       200,       "OpenAI",     78.0,  48.9,      1360,       25.00,       32,              83.3,
  "GPT",     "o3-mini",               "2025-01-01",  "Closed",       100,       "OpenAI",     79.0,  54.2,      1370,        1.50,       85,              84.5,
  "GPT",     "GPT-4.5",               "2025-06-01",  "Closed",       300,       "OpenAI",     82.0,  60.0,      1385,       15.00,       40,              86.2,
  "GPT",     "o3",                    "2025-12-01",  "Closed",       250,       "OpenAI",     88.0,  71.7,      1420,       12.00,       45,              90.0,
  "GPT",     "GPT-5",                 "2026-05-01",  "Closed",       400,       "OpenAI",     92.0,  78.5,      1445,        8.00,       60,              92.4,

  # Anthropic Claude (Closed)
  "Claude",  "Claude 1",              "2023-03-01",  "Closed",        52,       "Anthropic",  32.0,   7.0,      1180,       11.00,       40,              48.0,
  "Claude",  "Claude 2",              "2023-07-01",  "Closed",       130,       "Anthropic",  37.0,  12.0,      1210,       11.00,       42,              55.0,
  "Claude",  "Claude 3 Opus",         "2024-03-01",  "Closed",       200,       "Anthropic",  50.4,  28.7,      1260,       30.00,       25,              68.4,
  "Claude",  "Claude 3.5 Sonnet",     "2024-06-01",  "Closed",       100,       "Anthropic",  59.4,  49.0,      1285,        6.00,       75,              75.2,
  "Claude",  "Claude 3.5 Sonnet v2",  "2024-10-01",  "Closed",       100,       "Anthropic",  65.0,  53.7,      1310,        6.00,       80,              78.0,
  "Claude",  "Claude 3.7 Sonnet",     "2025-02-01",  "Closed",       100,       "Anthropic",  79.2,  70.3,      1365,        6.00,       65,              85.0,
  "Claude",  "Claude 4 Opus",         "2025-07-01",  "Closed",       300,       "Anthropic",  86.0,  74.5,      1410,       20.00,       35,              89.0,
  "Claude",  "Claude 4 Sonnet",       "2025-11-01",  "Closed",       150,       "Anthropic",  89.0,  77.0,      1425,        5.00,       70,              91.2,
  "Claude",  "Claude 4.5 Sonnet",     "2026-04-01",  "Closed",       180,       "Anthropic",  92.5,  82.0,      1450,        4.00,       80,              93.5,

  # Google Gemini (Closed)
  "Gemini",  "PaLM",                  "2022-04-01",  "Closed",       540,       "Google",     25.0,   3.0,      1090,       10.00,       25,              36.0,
  "Gemini",  "PaLM 2",                "2023-05-01",  "Closed",       340,       "Google",     35.0,  10.0,      1200,        8.00,       35,              54.0,
  "Gemini",  "Gemini 1.0 Ultra",      "2023-12-01",  "Closed",       500,       "Google",     42.0,  20.0,      1240,       18.00,       30,              63.0,
  "Gemini",  "Gemini 1.5 Pro",        "2024-02-01",  "Closed",       300,       "Google",     52.0,  35.2,      1270,        5.00,       60,              71.0,
  "Gemini",  "Gemini 2.0 Flash",      "2024-12-01",  "Closed",       100,       "Google",     68.0,  45.0,      1330,        0.25,      160,              76.2,
  "Gemini",  "Gemini 2.0 Pro",        "2025-02-01",  "Closed",       300,       "Google",     76.0,  58.0,      1355,        3.00,       70,              82.0,
  "Gemini",  "Gemini 2.5 Pro",        "2025-08-01",  "Closed",       250,       "Google",     83.0,  68.0,      1395,        2.50,       80,              87.5,
  "Gemini",  "Gemini 3.0 Flash",      "2026-02-01",  "Closed",       200,       "Google",     87.0,  72.0,      1415,        0.20,      190,              89.5,
  "Gemini",  "Gemini 3.0 Pro",        "2026-06-01",  "Closed",       400,       "Google",     92.0,  80.5,      1448,        2.00,       90,              93.0,

  # Meta Llama (Open Weight)
  "Llama",   "Llama 1 (65B)",         "2023-02-01",  "Open Weight",   65,       "Meta",       22.0,   2.0,      1060,        0.80,       40,              34.0,
  "Llama",   "Llama 2 (70B)",         "2023-07-01",  "Open Weight",   70,       "Meta",       28.0,   5.0,      1115,        0.80,       45,              42.0,
  "Llama",   "Llama 3 (70B)",         "2024-04-01",  "Open Weight",   70,       "Meta",       45.0,  26.0,      1240,        0.60,       80,              65.0,
  "Llama",   "Llama 3.1 (405B)",      "2024-07-01",  "Open Weight",  405,       "Meta",       51.1,  40.0,      1290,        2.50,       35,              74.0,
  "Llama",   "Llama 3.3 (70B)",       "2024-12-01",  "Open Weight",   70,       "Meta",       55.0,  43.0,      1310,        0.50,       90,              76.0,
  "Llama",   "Llama 4 (100B)",        "2025-04-01",  "Open Weight",  100,       "Meta",       71.0,  55.0,      1350,        0.40,      110,              82.0,
  "Llama",   "Llama 4 (400B)",        "2025-09-01",  "Open Weight",  400,       "Meta",       81.0,  66.0,      1390,        1.80,       50,              87.0,
  "Llama",   "Llama 4.1 (250B)",      "2026-03-01",  "Open Weight",  250,       "Meta",       87.0,  74.0,      1420,        1.20,       75,              90.5,

  # Mistral AI (Open Weight)
  "Mistral", "Mistral 7B",            "2023-09-01",  "Open Weight",    7,       "Mistral AI", 24.0,   4.0,      1100,        0.20,      120,              38.0,
  "Mistral", "Mixtral 8x7B",          "2023-12-01",  "Open Weight",   47,       "Mistral AI", 33.0,  11.0,      1185,        0.50,       90,              50.0,
  "Mistral", "Mixtral 8x22B",         "2024-04-01",  "Open Weight",  141,       "Mistral AI", 40.0,  21.0,      1225,        0.90,       60,              59.0,
  "Mistral", "Mistral Large 2",       "2024-07-01",  "Open Weight",  123,       "Mistral AI", 49.0,  34.0,      1275,        2.00,       50,              69.0,
  "Mistral", "Pixtral Large",         "2024-11-01",  "Open Weight",  124,       "Mistral AI", 52.0,  38.0,      1290,        2.00,       50,              72.0,
  "Mistral", "Mistral Large 3",       "2025-03-01",  "Open Weight",  128,       "Mistral AI", 67.0,  50.0,      1335,        1.50,       70,              79.0,
  "Mistral", "Devstral Reason",       "2025-10-01",  "Open Weight",  140,       "Mistral AI", 79.0,  64.0,      1380,        1.20,       60,              85.0,
  "Mistral", "Mistral Large 4",       "2026-04-01",  "Open Weight",  180,       "Mistral AI", 85.0,  71.0,      1410,        1.00,       80,              89.0,

  # Alibaba Qwen (Open Weight)
  "Qwen",    "Qwen 1 (14B)",          "2023-08-01",  "Open Weight",   14,       "Alibaba",    23.0,   3.0,      1080,        0.30,      100,              36.0,
  "Qwen",    "Qwen 1.5 (72B)",        "2024-02-01",  "Open Weight",   72,       "Alibaba",    36.0,  14.0,      1190,        0.50,       80,              56.0,
  "Qwen",    "Qwen 2 (72B)",          "2024-06-01",  "Open Weight",   72,       "Alibaba",    47.0,  28.0,      1255,        0.50,       85,              68.0,
  "Qwen",    "Qwen 2.5 (72B)",        "2024-09-01",  "Open Weight",   72,       "Alibaba",    54.0,  39.0,      1290,        0.40,       95,              73.0,
  "Qwen",    "Qwen 2.5-Coder (32B)",  "2024-11-01",  "Open Weight",   32,       "Alibaba",    56.0,  48.0,      1315,        0.35,      110,              75.0,
  "Qwen",    "Qwen 2.5-Max",          "2025-01-01",  "Open Weight",  200,       "Alibaba",    73.0,  57.0,      1350,        1.20,       65,              82.0,
  "Qwen",    "Qwen 3 (72B)",          "2025-05-01",  "Open Weight",   72,       "Alibaba",    80.0,  65.0,      1380,        0.30,      120,              86.0,
  "Qwen",    "Qwen 3-Max",            "2025-11-01",  "Open Weight",  200,       "Alibaba",    87.0,  73.0,      1415,        0.80,       75,              90.0,
  "Qwen",    "Qwen 3.5 (72B)",        "2026-05-01",  "Open Weight",   72,       "Alibaba",    90.0,  77.0,      1430,        0.25,      130,              92.0,
  "Qwen",    "Qwen 3.6 35B (A3B)",    "2026-08-01",  "Open Weight",   35,       "Alibaba",    91.0,  79.0,      1438,        0.18,      145,              93.3,

  # DeepSeek (Open Weight)
  "DeepSeek","DeepSeek LLM (67B)",    "2023-11-01",  "Open Weight",   67,       "DeepSeek",   30.0,   7.0,      1160,        0.40,       60,              46.0,
  "DeepSeek","DeepSeek V2 (236B)",    "2024-05-01",  "Open Weight",  236,       "DeepSeek",   44.0,  25.0,      1245,        0.24,       70,              63.0,
  "DeepSeek","DeepSeek Coder V2",     "2024-06-01",  "Open Weight",  236,       "DeepSeek",   48.0,  35.0,      1265,        0.24,       70,              67.0,
  "DeepSeek","DeepSeek V3 (671B)",    "2024-12-01",  "Open Weight",  671,       "DeepSeek",   65.0,  49.2,      1340,        0.20,       80,              78.0,
  "DeepSeek","DeepSeek R1 (671B)",    "2025-01-01",  "Open Weight",  671,       "DeepSeek",   81.3,  66.0,      1375,        0.55,       40,              84.0,
  "DeepSeek","DeepSeek V4 (671B)",    "2025-05-01",  "Open Weight",  671,       "DeepSeek",   84.0,  69.0,      1395,        0.18,       85,              88.0,
  "DeepSeek","DeepSeek R2 (671B)",    "2025-09-01",  "Open Weight",  671,       "DeepSeek",   89.0,  76.0,      1425,        0.45,       50,              91.0,
  "DeepSeek","DeepSeek V5 / R3",      "2026-03-01",  "Open Weight",  671,       "DeepSeek",   93.0,  83.0,      1455,        0.35,       60,              94.0,

  # xAI Grok (Closed)
  "Grok",    "Grok-1 (314B)",         "2023-11-01",  "Closed",       314,       "xAI",        31.0,   8.0,      1170,       10.00,       35,              49.0,
  "Grok",    "Grok-2",                "2024-08-01",  "Closed",       200,       "xAI",        54.0,  36.0,      1285,        5.00,       60,              72.0,
  "Grok",    "Grok-3",                "2025-02-01",  "Closed",       500,       "xAI",        80.0,  63.0,      1370,        4.00,       50,              84.0,
  "Grok",    "Grok-3.5",              "2025-08-01",  "Closed",       500,       "xAI",        86.0,  71.0,      1405,        3.00,       60,              89.0,
  "Grok",    "Grok-4",                "2026-03-01",  "Closed",       600,       "xAI",        91.0,  79.0,      1440,        2.50,       70,              93.0
)

# Add derived metrics: Tokens per Dollar
milestones_raw <- milestones_raw %>%
  mutate(
    tokens_per_dollar = 1000000 / cost_per_m
  )

write.csv(milestones_raw, "llm_comprehensive_metrics.csv", row.names = FALSE)
cat("Saved full metrics dataset to llm_comprehensive_metrics.csv\n")

# ------------------------------------------------------------------------------
# 2. Timeline Expansion across 76 Months (June 2020 – September 2026)
# ------------------------------------------------------------------------------
all_months <- seq(as.Date("2020-06-01"), as.Date("2026-09-01"), by = "month")
m_str_levels <- format(all_months, "%b %Y")

expanded_list <- list()
for (fam in unique(milestones_raw$family)) {
  fam_df <- milestones_raw %>% filter(family == fam)
  first_date <- as.Date(fam_df$release_date[1])
  active_dates <- all_months[all_months >= first_date]
  
  grid <- data.frame(
    family = fam,
    date = active_dates,
    month = format(active_dates, "%b %Y"),
    stringsAsFactors = FALSE
  )
  
  fam_df$date <- as.Date(fam_df$release_date)
  merged <- left_join(grid, fam_df, by = c("family", "date")) %>%
    arrange(date) %>%
    fill(model_version, access, params_b, developer,
         gpqa, swe_bench, arena_elo, cost_per_m, tokens_per_dollar, tokens_per_sec, mmlu_pro,
         .direction = "down")
  
  expanded_list[[fam]] <- merged
}

monthly_df <- bind_rows(expanded_list) %>%
  mutate(
    month = factor(month, levels = m_str_levels, ordered = TRUE),
    access = factor(access, levels = c("Closed", "Open Weight")),
    label = paste0(family, " (", model_version, ")"),
    watermark = toupper(format(date, "%b %Y"))
  )

# Shared Palette & Shapes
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

shape_mapping <- c(
  "Closed"      = 19,      # Solid filled circle
  "Open Weight" = 21       # Open circle with crisp white fill
)

theme_rosling <- function() {
  theme_minimal(base_size = 14) +
    theme(
      plot.background = element_rect(fill = "#FAFAF9", color = NA),
      panel.background = element_rect(fill = "#FAFAF9", color = NA),
      plot.title = element_text(face = "bold", size = 16.5, color = "#0F172A", margin = margin(b = 4)),
      plot.subtitle = element_text(size = 12.5, color = "#475569", margin = margin(b = 16)),
      plot.caption = element_text(size = 9.5, color = "#94A3B8", margin = margin(t = 14)),
      axis.title.x = element_text(face = "bold", size = 12, color = "#1E293B", margin = margin(t = 10)),
      axis.title.y = element_text(face = "bold", size = 12, color = "#1E293B", angle = 90, margin = margin(r = 12)),
      panel.grid.major = element_line(color = "#E2E8F0", linewidth = 0.5),
      panel.grid.minor = element_blank(),
      plot.margin = margin(t = 15, r = 25, b = 15, l = 20),
      legend.position = "right",
      legend.box.margin = margin(t = 25),
      legend.background = element_rect(fill = "#FAFAF9", color = NA),
      legend.title = element_text(face = "bold", size = 11, color = "#1E293B"),
      legend.text = element_text(size = 10, color = "#334155")
    )
}

# ==============================================================================
# OPTION A: The Frontier Reasoning Frontier
# X: GPQA Diamond (%) | Y: SWE-bench Verified (%)
# ==============================================================================
cat("\n--- Rendering Option A: The Frontier Reasoning Frontier ---\n")

# Static
p_stat_a <- ggplot(monthly_df, aes(x = gpqa, y = swe_bench, color = family)) +
  geom_path(aes(group = family), linewidth = 0.95, alpha = 0.45,
            arrow = arrow(length = unit(0.22, "cm"), type = "closed")) +
  geom_point(data = milestones_raw, aes(shape = access, size = params_b),
             fill = "white", stroke = 1.3, alpha = 0.85) +
  geom_text_repel(data = monthly_df %>% filter(date == max(date)),
                  aes(label = label), fontface = "bold", size = 3.5,
                  box.padding = 0.6, point.padding = 0.4, max.overlaps = 25, show.legend = FALSE) +
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9), name = "Parameters (Billions)", breaks = c(7, 70, 200, 500), labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_continuous(limits = c(10, 102), breaks = seq(20, 100, 20), labels = paste0(seq(20, 100, 20), "%")) +
  scale_y_continuous(limits = c(-2, 92), breaks = seq(0, 80, 20), labels = paste0(seq(0, 80, 20), "%")) +
  theme_rosling() +
  labs(
    title = "Option A: The Frontier Reasoning Frontier (2020 – 2026)",
    subtitle = "PhD-Level Science Reasoning (GPQA Diamond) vs. Autonomous Software Engineering (SWE-bench Verified)",
    x = "PhD-Level Reasoning — GPQA Diamond (%)",
    y = "Autonomous Problem Solving — SWE-bench Verified (%)",
    caption = "High-difficulty benchmarks eliminate ceiling saturation. Open Weight = Hollow, Closed = Solid."
  )
ggsave("plot_option_a_reasoning.png", p_stat_a, width = 11.5, height = 7.5, dpi = 300)

# Animation
p_anim_a <- ggplot(monthly_df, aes(x = gpqa, y = swe_bench, color = family, group = family)) +
  geom_text(aes(x = 55, y = 42, label = watermark), size = 28, color = "#E2E8F0", fontface = "bold", alpha = 0.85, inherit.aes = FALSE) +
  geom_point(aes(shape = access, size = params_b), fill = "white", stroke = 1.6, alpha = 0.88) +
  geom_text(aes(label = label), nudge_x = 1.6, hjust = 0, fontface = "bold", size = 3.9, show.legend = FALSE) +
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9.5), name = "Parameters", breaks = c(7, 70, 200, 500), labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_continuous(limits = c(10, 108), breaks = seq(20, 100, 20), labels = paste0(seq(20, 100, 20), "%")) +
  scale_y_continuous(limits = c(-3, 92), breaks = seq(0, 80, 20), labels = paste0(seq(0, 80, 20), "%")) +
  theme_rosling() +
  labs(
    title = "The Great LLM Race: Frontier Reasoning vs. Agentic Code",
    subtitle = "Month: {closest_state}  |  GPQA Diamond (%) vs. SWE-bench Verified (%)",
    x = "PhD-Level Reasoning — GPQA Diamond (%)",
    y = "Autonomous Problem Solving — SWE-bench Verified (%)",
    caption = "Inspired by Hans Rosling. Open Weight = Hollow Points, Closed = Solid Points."
  ) +
  transition_states(month, transition_length = 4, state_length = 1) +
  enter_fade() + enter_grow() + ease_aes("cubic-in-out")

anim_a <- animate(p_anim_a, nframes = 380, fps = 24, width = 960, height = 640, res = 110,
                  renderer = gifski_renderer(loop = TRUE), end_pause = 40)
anim_save("plot_option_a_reasoning.gif", anim_a)
cat("Option A saved to plot_option_a_reasoning.gif and .png\n")

# ==============================================================================
# OPTION B: The Pareto Frontier: Capability vs. Economics
# X: Tokens per Dollar (Log10 scale) | Y: Chatbot Arena ELO Rating
# ==============================================================================
cat("\n--- Rendering Option B: Capability vs. Economics (Hans Rosling GDP Analogue) ---\n")

# Static
p_stat_b <- ggplot(monthly_df, aes(x = tokens_per_dollar, y = arena_elo, color = family)) +
  geom_path(aes(group = family), linewidth = 0.95, alpha = 0.45,
            arrow = arrow(length = unit(0.22, "cm"), type = "closed")) +
  geom_point(data = milestones_raw, aes(shape = access, size = params_b),
             fill = "white", stroke = 1.3, alpha = 0.85) +
  geom_text_repel(data = monthly_df %>% filter(date == max(date)),
                  aes(label = label), fontface = "bold", size = 3.5,
                  box.padding = 0.6, point.padding = 0.4, max.overlaps = 25, show.legend = FALSE) +
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9), name = "Parameters (Billions)", breaks = c(7, 70, 200, 500), labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_log10(limits = c(1.5e4, 1.8e7),
                breaks = c(2e4, 1e5, 5e5, 2e6, 1e7),
                labels = c("20K", "100K", "500K", "2M", "10M")) +
  scale_y_continuous(limits = c(950, 1480), breaks = seq(1000, 1450, 100)) +
  theme_rosling() +
  labs(
    title = "Option B: The Pareto Frontier — Capability vs. Economics (2020 – 2026)",
    subtitle = "Inference Cost Efficiency (Tokens per $ on Log Scale) vs. Chatbot Arena ELO Rating",
    x = "Economic Efficiency — Tokens per Dollar (Log Scale, Higher = Cheaper)",
    y = "Human Preference — Chatbot Arena ELO Rating",
    caption = "Exact analogue to Hans Rosling GDP vs. Life Expectancy. Models advance up and to the right."
  )
ggsave("plot_option_b_economics.png", p_stat_b, width = 11.5, height = 7.5, dpi = 300)

# Animation
p_anim_b <- ggplot(monthly_df, aes(x = tokens_per_dollar, y = arena_elo, color = family, group = family)) +
  geom_text(aes(x = 3e5, y = 1200, label = watermark), size = 28, color = "#E2E8F0", fontface = "bold", alpha = 0.85, inherit.aes = FALSE) +
  geom_point(aes(shape = access, size = params_b), fill = "white", stroke = 1.6, alpha = 0.88) +
  geom_text(aes(label = label), nudge_x = 0.06, hjust = 0, fontface = "bold", size = 3.9, show.legend = FALSE) +
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9.5), name = "Parameters", breaks = c(7, 70, 200, 500), labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_log10(limits = c(1.5e4, 2.5e7),
                breaks = c(2e4, 1e5, 5e5, 2e6, 1e7),
                labels = c("20K", "100K", "500K", "2M", "10M")) +
  scale_y_continuous(limits = c(950, 1490), breaks = seq(1000, 1450, 100)) +
  theme_rosling() +
  labs(
    title = "The Great LLM Race: Intelligence vs. Economics",
    subtitle = "Month: {closest_state}  |  Tokens per $ (Log Scale) vs. Chatbot Arena ELO",
    x = "Economic Efficiency — Tokens per Dollar (Log Scale, Higher = Cheaper)",
    y = "Human Preference — Chatbot Arena ELO Rating",
    caption = "Inspired by Hans Rosling. Open Weight = Hollow Points, Closed = Solid Points."
  ) +
  transition_states(month, transition_length = 4, state_length = 1) +
  enter_fade() + enter_grow() + ease_aes("cubic-in-out")

anim_b <- animate(p_anim_b, nframes = 380, fps = 24, width = 960, height = 640, res = 110,
                  renderer = gifski_renderer(loop = TRUE), end_pause = 40)
anim_save("plot_option_b_economics.gif", anim_b)
cat("Option B saved to plot_option_b_economics.gif and .png\n")

# ==============================================================================
# OPTION C: Quality vs. Speed / Throughput (Engineering Deployment)
# X: Generation Speed (Tokens / Second) | Y: MMLU-Pro Accuracy (%)
# ==============================================================================
cat("\n--- Rendering Option C: Quality vs. Speed / Throughput ---\n")

# Static
p_stat_c <- ggplot(monthly_df, aes(x = tokens_per_sec, y = mmlu_pro, color = family)) +
  geom_path(aes(group = family), linewidth = 0.95, alpha = 0.45,
            arrow = arrow(length = unit(0.22, "cm"), type = "closed")) +
  geom_point(data = milestones_raw, aes(shape = access, size = params_b),
             fill = "white", stroke = 1.3, alpha = 0.85) +
  geom_text_repel(data = monthly_df %>% filter(date == max(date)),
                  aes(label = label), fontface = "bold", size = 3.5,
                  box.padding = 0.6, point.padding = 0.4, max.overlaps = 25, show.legend = FALSE) +
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9), name = "Parameters (Billions)", breaks = c(7, 70, 200, 500), labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_continuous(limits = c(15, 220), breaks = seq(25, 200, 25), labels = paste0(seq(25, 200, 25), " t/s")) +
  scale_y_continuous(limits = c(12, 100), breaks = seq(20, 100, 20), labels = paste0(seq(20, 100, 20), "%")) +
  theme_rosling() +
  labs(
    title = "Option C: Quality vs. Speed / Throughput (2020 – 2026)",
    subtitle = "Inference Generation Speed (Tokens/sec) vs. MMLU-Pro Reasoning Accuracy (%)",
    x = "Throughput / Generation Speed — Tokens per Second (tok/s)",
    y = "Reasoning Quality — MMLU-Pro (%)",
    caption = "Directly matches local benchmarker metrics. Fast models push right; reasoning leaders push up."
  )
ggsave("plot_option_c_quality_vs_speed.png", p_stat_c, width = 11.5, height = 7.5, dpi = 300)

# Animation
p_anim_c <- ggplot(monthly_df, aes(x = tokens_per_sec, y = mmlu_pro, color = family, group = family)) +
  geom_text(aes(x = 110, y = 50, label = watermark), size = 28, color = "#E2E8F0", fontface = "bold", alpha = 0.85, inherit.aes = FALSE) +
  geom_point(aes(shape = access, size = params_b), fill = "white", stroke = 1.6, alpha = 0.88) +
  geom_text(aes(label = label), nudge_x = 3.5, hjust = 0, fontface = "bold", size = 3.9, show.legend = FALSE) +
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9.5), name = "Parameters", breaks = c(7, 70, 200, 500), labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_continuous(limits = c(15, 235), breaks = seq(25, 200, 25), labels = paste0(seq(25, 200, 25), " t/s")) +
  scale_y_continuous(limits = c(12, 100), breaks = seq(20, 100, 20), labels = paste0(seq(20, 100, 20), "%")) +
  theme_rosling() +
  labs(
    title = "The Great LLM Race: Reasoning Quality vs. Generation Speed",
    subtitle = "Month: {closest_state}  |  Tokens per Sec vs. MMLU-Pro (%)",
    x = "Throughput / Generation Speed — Tokens per Second (tok/s)",
    y = "Reasoning Quality — MMLU-Pro (%)",
    caption = "Inspired by Hans Rosling. Open Weight = Hollow Points, Closed = Solid Points."
  ) +
  transition_states(month, transition_length = 4, state_length = 1) +
  enter_fade() + enter_grow() + ease_aes("cubic-in-out")

anim_c <- animate(p_anim_c, nframes = 380, fps = 24, width = 960, height = 640, res = 110,
                  renderer = gifski_renderer(loop = TRUE), end_pause = 40)
anim_save("plot_option_c_quality_vs_speed.gif", anim_c)
cat("Option C saved to plot_option_c_quality_vs_speed.gif and .png\n")

cat("\nAll 3 options rendered successfully!\n")
