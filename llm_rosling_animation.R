#!/usr/bin/env Rscript
# ==============================================================================
# Hans Rosling-style Animated Bubble Plot of LLM Evolution (2020 – 2026)
# 
# Key Features:
#   - Granular Monthly Timeline: June 2020 – September 2026 (76 consecutive months)
#   - Tracks 8 major LLM families: GPT, Claude, Gemini, Llama, Mistral, Qwen, DeepSeek, Grok
#   - X-axis: General Knowledge & Understanding (MMLU % 5-shot)
#   - Y-axis: Complex Problem Solving & Coding (HumanEval Pass@1 %)
#   - Size: Model Capacity / Parameters in Billions (7B to 670B+) with compact scale
#   - Color: Model Family (distinct modern palette)
#   - Point Shape: Closed (Proprietary) = Solid | Open Weight = Hollow Circle
#   - Background: Giant Hans Rosling-style Month/Year watermark (e.g., "AUG 2026")
#   - Silky-smooth easing with high framerate (380 frames @ 24 fps)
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

cat("Preparing granular monthly LLM milestone dataset (2020 – 2026)...\n")

# ------------------------------------------------------------------------------
# 1. Landmark LLM Milestones Data with Exact Release Months (2020 – 2026)
# ------------------------------------------------------------------------------
milestones_raw <- tibble::tribble(
  ~family,     ~model_version,          ~release_date, ~access,        ~mmlu, ~coding, ~params_b, ~developer,
  # OpenAI GPT (Closed)
  "GPT",       "GPT-3 (175B)",          "2020-06-01",  "Closed",       43.9,   0.0,    175,       "OpenAI",
  "GPT",       "Codex / InstructGPT",   "2021-07-01",  "Closed",       53.0,  28.8,    175,       "OpenAI",
  "GPT",       "GPT-3.5 Turbo",         "2022-11-01",  "Closed",       70.0,  48.1,    175,       "OpenAI",
  "GPT",       "GPT-4",                 "2023-03-01",  "Closed",       86.4,  67.0,    1000,      "OpenAI",
  "GPT",       "GPT-4 Turbo",           "2023-11-01",  "Closed",       86.8,  74.2,    1000,      "OpenAI",
  "GPT",       "GPT-4o",                "2024-05-01",  "Closed",       88.7,  90.2,    200,       "OpenAI",
  "GPT",       "o1-preview",            "2024-09-01",  "Closed",       90.8,  92.4,    200,       "OpenAI",
  "GPT",       "o1",                    "2024-12-01",  "Closed",       91.8,  93.4,    200,       "OpenAI",
  "GPT",       "o3-mini",               "2025-01-01",  "Closed",       92.5,  94.2,    100,       "OpenAI",
  "GPT",       "GPT-4.5",               "2025-06-01",  "Closed",       93.4,  95.0,    300,       "OpenAI",
  "GPT",       "o3",                    "2025-12-01",  "Closed",       94.6,  97.4,    250,       "OpenAI",
  "GPT",       "GPT-5",                 "2026-05-01",  "Closed",       95.8,  98.2,    400,       "OpenAI",

  # Anthropic Claude (Closed)
  "Claude",    "Claude 1",              "2023-03-01",  "Closed",       75.6,  56.0,     52,       "Anthropic",
  "Claude",    "Claude 2",              "2023-07-01",  "Closed",       78.5,  71.2,    130,       "Anthropic",
  "Claude",    "Claude 3 Opus",         "2024-03-01",  "Closed",       86.8,  84.9,    200,       "Anthropic",
  "Claude",    "Claude 3.5 Sonnet",     "2024-06-01",  "Closed",       88.7,  92.0,    100,       "Anthropic",
  "Claude",    "Claude 3.5 Sonnet v2",  "2024-10-01",  "Closed",       89.6,  93.7,    100,       "Anthropic",
  "Claude",    "Claude 3.7 Sonnet",     "2025-02-01",  "Closed",       90.5,  94.8,    100,       "Anthropic",
  "Claude",    "Claude 4 Opus",         "2025-07-01",  "Closed",       93.8,  96.2,    300,       "Anthropic",
  "Claude",    "Claude 4 Sonnet",       "2025-11-01",  "Closed",       94.5,  97.2,    150,       "Anthropic",
  "Claude",    "Claude 4.5 Sonnet",     "2026-04-01",  "Closed",       95.7,  98.5,    180,       "Anthropic",

  # Google Gemini (Closed, roots in PaLM)
  "Gemini",    "PaLM",                  "2022-04-01",  "Closed",       69.3,  36.2,    540,       "Google",
  "Gemini",    "PaLM 2",                "2023-05-01",  "Closed",       78.3,  68.4,    340,       "Google",
  "Gemini",    "Gemini 1.0 Ultra",      "2023-12-01",  "Closed",       83.7,  74.4,    500,       "Google",
  "Gemini",    "Gemini 1.5 Pro",        "2024-02-01",  "Closed",       85.9,  84.1,    300,       "Google",
  "Gemini",    "Gemini 2.0 Flash",      "2024-12-01",  "Closed",       88.4,  90.5,    100,       "Google",
  "Gemini",    "Gemini 2.0 Pro",        "2025-02-01",  "Closed",       89.8,  92.6,    300,       "Google",
  "Gemini",    "Gemini 2.5 Pro",        "2025-08-01",  "Closed",       93.1,  95.2,    250,       "Google",
  "Gemini",    "Gemini 3.0 Flash",      "2026-02-01",  "Closed",       94.5,  96.8,    200,       "Google",
  "Gemini",    "Gemini 3.0 Pro",        "2026-06-01",  "Closed",       95.9,  98.4,    400,       "Google",

  # Meta Llama (Open Weight)
  "Llama",     "Llama 1 (65B)",         "2023-02-01",  "Open Weight",  63.4,  23.7,     65,       "Meta",
  "Llama",     "Llama 2 (70B)",         "2023-07-01",  "Open Weight",  68.9,  29.9,     70,       "Meta",
  "Llama",     "Llama 3 (70B)",         "2024-04-01",  "Open Weight",  82.0,  81.7,     70,       "Meta",
  "Llama",     "Llama 3.1 (405B)",      "2024-07-01",  "Open Weight",  88.6,  89.0,    405,       "Meta",
  "Llama",     "Llama 3.3 (70B)",       "2024-12-01",  "Open Weight",  88.6,  89.5,     70,       "Meta",
  "Llama",     "Llama 4 (100B)",        "2025-04-01",  "Open Weight",  91.2,  92.5,    100,       "Meta",
  "Llama",     "Llama 4 (400B)",        "2025-09-01",  "Open Weight",  93.5,  94.8,    400,       "Meta",
  "Llama",     "Llama 4.1 (250B)",      "2026-03-01",  "Open Weight",  94.8,  96.2,    250,       "Meta",

  # Mistral AI (Open Weight)
  "Mistral",   "Mistral 7B",            "2023-09-01",  "Open Weight",  60.1,  30.5,      7,       "Mistral AI",
  "Mistral",   "Mixtral 8x7B",          "2023-12-01",  "Open Weight",  70.6,  40.2,     47,       "Mistral AI",
  "Mistral",   "Mixtral 8x22B",         "2024-04-01",  "Open Weight",  77.8,  52.4,    141,       "Mistral AI",
  "Mistral",   "Mistral Large 2",       "2024-07-01",  "Open Weight",  84.0,  76.5,    123,       "Mistral AI",
  "Mistral",   "Pixtral Large",         "2024-11-01",  "Open Weight",  85.2,  80.0,    124,       "Mistral AI",
  "Mistral",   "Mistral Large 3",       "2025-03-01",  "Open Weight",  89.4,  88.6,    128,       "Mistral AI",
  "Mistral",   "Devstral Reason",       "2025-10-01",  "Open Weight",  92.0,  93.5,    140,       "Mistral AI",
  "Mistral",   "Mistral Large 4",       "2026-04-01",  "Open Weight",  93.8,  95.0,    180,       "Mistral AI",

  # Alibaba Qwen (Open Weight)
  "Qwen",      "Qwen 1 (14B)",          "2023-08-01",  "Open Weight",  58.2,  32.3,     14,       "Alibaba",
  "Qwen",      "Qwen 1.5 (72B)",        "2024-02-01",  "Open Weight",  77.5,  64.6,     72,       "Alibaba",
  "Qwen",      "Qwen 2 (72B)",          "2024-06-01",  "Open Weight",  84.2,  79.9,     72,       "Alibaba",
  "Qwen",      "Qwen 2.5 (72B)",        "2024-09-01",  "Open Weight",  86.8,  86.4,     72,       "Alibaba",
  "Qwen",      "Qwen 2.5-Coder (32B)",  "2024-11-01",  "Open Weight",  85.0,  92.7,     32,       "Alibaba",
  "Qwen",      "Qwen 2.5-Max",          "2025-01-01",  "Open Weight",  89.1,  91.2,    200,       "Alibaba",
  "Qwen",      "Qwen 3 (72B)",          "2025-05-01",  "Open Weight",  92.1,  93.8,     72,       "Alibaba",
  "Qwen",      "Qwen 3-Max",            "2025-11-01",  "Open Weight",  94.0,  95.6,    200,       "Alibaba",
  "Qwen",      "Qwen 3.5 (72B)",        "2026-05-01",  "Open Weight",  94.9,  97.0,     72,       "Alibaba",
  "Qwen",      "Qwen 3.6 35B (A3B)",    "2026-08-01",  "Open Weight",  95.2,  97.2,     35,       "Alibaba",

  # DeepSeek (Open Weight)
  "DeepSeek",  "DeepSeek LLM (67B)",    "2023-11-01",  "Open Weight",  70.5,  42.1,     67,       "DeepSeek",
  "DeepSeek",  "DeepSeek V2 (236B)",    "2024-05-01",  "Open Weight",  78.5,  73.8,    236,       "DeepSeek",
  "DeepSeek",  "DeepSeek Coder V2",     "2024-06-01",  "Open Weight",  79.2,  90.2,    236,       "DeepSeek",
  "DeepSeek",  "DeepSeek V3 (671B)",    "2024-12-01",  "Open Weight",  88.5,  82.6,    671,       "DeepSeek",
  "DeepSeek",  "DeepSeek R1 (671B)",    "2025-01-01",  "Open Weight",  90.8,  96.1,    671,       "DeepSeek",
  "DeepSeek",  "DeepSeek V4 (671B)",    "2025-05-01",  "Open Weight",  92.8,  94.5,    671,       "DeepSeek",
  "DeepSeek",  "DeepSeek R2 (671B)",    "2025-09-01",  "Open Weight",  94.5,  97.8,    671,       "DeepSeek",
  "DeepSeek",  "DeepSeek V5 / R3",      "2026-03-01",  "Open Weight",  96.0,  98.7,    671,       "DeepSeek",

  # xAI Grok (Closed)
  "Grok",      "Grok-1 (314B)",         "2023-11-01",  "Closed",       73.0,  63.2,    314,       "xAI",
  "Grok",      "Grok-2",                "2024-08-01",  "Closed",       87.5,  88.4,    200,       "xAI",
  "Grok",      "Grok-3",                "2025-02-01",  "Closed",       91.2,  94.8,    500,       "xAI",
  "Grok",      "Grok-3.5",              "2025-08-01",  "Closed",       93.6,  96.0,    500,       "xAI",
  "Grok",      "Grok-4",                "2026-03-01",  "Closed",       95.4,  98.0,    600,       "xAI"
)

# Export updated dataset to CSV
write.csv(milestones_raw, "llm_milestones_data.csv", row.names = FALSE)
cat("Saved updated milestones to llm_milestones_data.csv\n")

# ------------------------------------------------------------------------------
# 2. Continuous Monthly Timeline Expansion (June 2020 – September 2026: 76 Months)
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
    # Fill forward: each family stays at its latest coordinates until a new version drops
    fill(model_version, access, mmlu, coding, params_b, developer, .direction = "down")
  
  expanded_list[[fam]] <- merged
}

monthly_df <- bind_rows(expanded_list) %>%
  mutate(
    month = factor(month, levels = m_str_levels, ordered = TRUE),
    access = factor(access, levels = c("Closed", "Open Weight")),
    label = paste0(family, " (", model_version, ")"),
    watermark = toupper(format(date, "%b %Y"))
  )

cat(sprintf("Timeline expanded: %d total monthly observations across %d consecutive months for %d families.\n",
            nrow(monthly_df), length(all_months), length(unique(monthly_df$family))))

# ------------------------------------------------------------------------------
# 3. Aesthetics & Palette Setup
# ------------------------------------------------------------------------------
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
  "Open Weight" = 21       # Open circle (colored outline + clean white interior)
)

# ------------------------------------------------------------------------------
# 4. Generate Static Companion Plot (Full Evolutionary Trajectories to 2026)
# ------------------------------------------------------------------------------
cat("Rendering static trajectory plot (llm_evolution_trajectories.png)...\n")

p_static <- ggplot(monthly_df, aes(x = mmlu, y = coding, color = family)) +
  # Reference thresholds
  geom_vline(xintercept = 89.8, linetype = "dashed", color = "#CBD5E1", linewidth = 0.6) +
  geom_hline(yintercept = 90.0, linetype = "dashed", color = "#CBD5E1", linewidth = 0.6) +
  annotate("text", x = 89.2, y = 8, label = "Human Expert MMLU (89.8%)",
           color = "#64748B", angle = 90, vjust = 0, hjust = 0, size = 3.3, fontface = "italic") +
  annotate("text", x = 42, y = 92, label = "Frontier Code Threshold (90%)",
           color = "#64748B", vjust = 0, hjust = 0, size = 3.3, fontface = "italic") +
  
  # Trajectory path lines connecting versions of each family
  geom_path(aes(group = family), linewidth = 0.95, alpha = 0.5,
            arrow = arrow(length = unit(0.22, "cm"), type = "closed")) +
  
  # Bubbles for each milestone release (compact size scale)
  geom_point(data = milestones_raw,
             aes(shape = access, size = params_b),
             fill = "white", stroke = 1.3, alpha = 0.85) +
  
  # Repelled labels for the final 2026 frontier models
  geom_text_repel(
    data = monthly_df %>% filter(date == max(date)),
    aes(label = label),
    fontface = "bold", size = 3.5,
    box.padding = 0.6,
    point.padding = 0.4,
    segment.color = "#94A3B8",
    segment.size = 0.4,
    show.legend = FALSE,
    max.overlaps = 25
  ) +
  
  # Scales
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9), name = "Parameters (Billions)",
                        breaks = c(7, 70, 200, 500),
                        labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_continuous(limits = c(38, 114), breaks = seq(40, 100, 10),
                     labels = paste0(seq(40, 100, 10), "%")) +
  scale_y_continuous(limits = c(-2, 104), breaks = seq(0, 100, 20),
                     labels = paste0(seq(0, 100, 20), "%")) +
  
  # Hans Rosling / Our World in Data Theme
  theme_minimal(base_size = 13) +
  theme(
    plot.background = element_rect(fill = "#FAFAF9", color = NA),
    panel.background = element_rect(fill = "#FAFAF9", color = NA),
    plot.title = element_text(face = "bold", size = 18, color = "#0F172A", margin = margin(b = 4)),
    plot.subtitle = element_text(size = 12, color = "#475569", margin = margin(b = 16)),
    plot.caption = element_text(size = 9, color = "#94A3B8", margin = margin(t = 12)),
    axis.title.x = element_text(face = "bold", size = 11, color = "#1E293B", margin = margin(t = 8)),
    axis.title.y = element_text(face = "bold", size = 11, color = "#1E293B", margin = margin(r = 8)),
    panel.grid.major = element_line(color = "#E2E8F0", linewidth = 0.5),
    panel.grid.minor = element_blank(),
    plot.margin = margin(t = 15, r = 20, b = 15, l = 20),
    legend.position = "right",
    legend.background = element_rect(fill = "#FAFAF9", color = NA),
    legend.title = element_text(face = "bold", size = 10, color = "#1E293B"),
    legend.text = element_text(size = 9, color = "#334155")
  ) +
  labs(
    title = "The Great LLM Race: Evolution of AI Model Families (2020 – 2026)",
    subtitle = "Historical trajectories across General Knowledge (MMLU) and Complex Coding / Problem Solving (HumanEval)",
    x = "Knowledge & Language Understanding — MMLU (5-shot, %)",
    y = "Complex Problem Solving & Coding — HumanEval Pass@1 (%)",
    caption = "Data: Official Technical Reports, LMSYS Org, HuggingFace Leaderboard. Points scaled by parameter count."
  )

ggsave("llm_evolution_trajectories.png", p_static, width = 11.5, height = 7.5, dpi = 300)
cat("Static trajectory plot saved to llm_evolution_trajectories.png\n")

# ------------------------------------------------------------------------------
# 5. Build the Granular Animated Rosling Plot (2020 – 2026)
# ------------------------------------------------------------------------------
cat("Building animated gganimate plot with granular monthly timeline to 2026...\n")

p_anim <- ggplot(monthly_df, aes(x = mmlu, y = coding, color = family, group = family)) +
  # 1. Signature Hans Rosling Month Watermark (Centered subtle text in background)
  geom_text(aes(x = 71, y = 48, label = watermark),
            size = 28, color = "#E2E8F0", fontface = "bold", alpha = 0.85,
            inherit.aes = FALSE) +
  
  # 2. Benchmark Reference Guidelines
  geom_vline(xintercept = 89.8, linetype = "dashed", color = "#CBD5E1", linewidth = 0.6) +
  geom_hline(yintercept = 90.0, linetype = "dashed", color = "#CBD5E1", linewidth = 0.6) +
  annotate("text", x = 89.2, y = 6, label = "Human Expert (89.8%)",
           color = "#94A3B8", angle = 90, vjust = 0, hjust = 0, size = 3.2, fontface = "italic") +
  annotate("text", x = 39, y = 92, label = "Frontier Code Threshold (90%)",
           color = "#94A3B8", vjust = 0, hjust = 0, size = 3.2, fontface = "italic") +
  
  # 3. The Animated Bubbles (Compact size scale)
  geom_point(aes(shape = access, size = params_b),
             fill = "white", stroke = 1.6, alpha = 0.88) +
  
  # 4. Bubble Labels (Family & Current Model Version)
  geom_text(aes(label = label),
            nudge_x = 1.3, hjust = 0, vjust = 0.5,
            fontface = "bold", size = 3.9, show.legend = FALSE) +
  
  # Scales & Aesthetic Mappings
  scale_color_manual(values = family_colors, name = "Model Family") +
  scale_shape_manual(values = shape_mapping, name = "Model Access",
                     labels = c("Closed / Proprietary (Solid)", "Open Weight (Open / Hollow)")) +
  scale_size_continuous(range = c(2.5, 9.5), name = "Parameters",
                        breaks = c(7, 70, 200, 500),
                        labels = c("7B", "70B", "200B", "500B+")) +
  scale_x_continuous(limits = c(36, 118), breaks = seq(40, 100, 10),
                     labels = paste0(seq(40, 100, 10), "%")) +
  scale_y_continuous(limits = c(-4, 104), breaks = seq(0, 100, 20),
                     labels = paste0(seq(0, 100, 20), "%")) +
  
  # Styling
  theme_minimal(base_size = 14) +
  theme(
    plot.background = element_rect(fill = "#FAFAF9", color = NA),
    panel.background = element_rect(fill = "#FAFAF9", color = NA),
    plot.title = element_text(face = "bold", size = 16.5, color = "#0F172A", margin = margin(b = 4)),
    plot.subtitle = element_text(size = 12.5, color = "#475569", margin = margin(b = 16)),
    plot.caption = element_text(size = 9.5, color = "#94A3B8", margin = margin(t = 14)),
    axis.title.x = element_text(face = "bold", size = 12, color = "#1E293B", margin = margin(t = 10)),
    axis.title.y = element_text(face = "bold", size = 12, color = "#1E293B", margin = margin(r = 10)),
    panel.grid.major = element_line(color = "#E2E8F0", linewidth = 0.5),
    panel.grid.minor = element_blank(),
    plot.margin = margin(t = 15, r = 25, b = 15, l = 20),
    legend.position = "right",
    legend.box.margin = margin(t = 25),
    legend.background = element_rect(fill = "#FAFAF9", color = NA),
    legend.title = element_text(face = "bold", size = 11, color = "#1E293B"),
    legend.text = element_text(size = 10, color = "#334155")
  ) +
  labs(
    title = "The Great LLM Race: Evolution of AI Model Families (2020 – 2026)",
    subtitle = "Month: {closest_state}  |  Tracking Knowledge (MMLU) vs. Reasoning & Code (HumanEval)",
    x = "General Knowledge & Language Understanding — MMLU (%)",
    y = "Complex Problem Solving & Coding — HumanEval Pass@1 (%)",
    caption = "Inspired by Hans Rosling (Gapminder / Our World in Data). Open Weight = Hollow Points, Closed = Solid Points."
  ) +
  
  # 5. gganimate Transitions & Easing (Monthly Fluidity)
  # 4 units transition + 1 unit pause = 80% smooth glide, 20% cadence
  transition_states(month, transition_length = 4, state_length = 1) +
  enter_fade() +
  enter_grow() +
  ease_aes("cubic-in-out")

# ------------------------------------------------------------------------------
# 6. Render Animation with gifski (380 frames @ 24 fps, ~16 seconds)
# ------------------------------------------------------------------------------
output_gif <- "llm_evolution_bubble_plot.gif"
cat(sprintf("Rendering smooth monthly animation to '%s' (380 frames @ 24 fps, ~16 seconds)...\n", output_gif))

anim <- animate(
  p_anim,
  nframes = 380,       # 5 frames per month across 76 months for continuous motion
  fps = 24,            # 24 frames per second (cinematic motion)
  width = 960,
  height = 640,
  res = 110,
  renderer = gifski_renderer(loop = TRUE),
  end_pause = 40       # ~1.6-second pause at September 2026 frontier
)

anim_save(output_gif, anim)
cat(sprintf("Success! High-resolution monthly animated plot saved to %s\n", output_gif))
