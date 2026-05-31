# SheetAgent — Deep Project Analysis

> This document captures insights, constraints, and decisions gathered from the full project conversation history with Antigravity. It serves as a permanent record of why things are the way they are.

---

## 1. Core Motivation

The user needs a **privacy-first, offline, production-grade Excel builder** that runs as a native `.exe`. They explicitly reject:
- SaaS subscriptions for spreadsheet creation
- Data leaving their device
- Chatbot-like UIs (no chat bubbles, avatars, sparkles)

The reference standard is **Claude for Excel** / professional human-made spreadsheets (McKinsey, Apple, financial dashboards). This is not a school project — it needs to be polished enough for real business use.

---

## 2. The 5-Stage Pipeline (Strictly Sequential)

| Stage | Agent | What It Does |
|-------|-------|-------------|
| 1 | SkeletonAgent | Reads user prompt + CSV headers, decides title, columns, formulas |
| 2 | StructureAgent | Column widths, row heights, freeze panes, cell padding |
| 3 | DesignAgent | Color theme, fonts, zebra stripes, profit/loss coloring, borders |
| 4 | EnrichmentAgent | Charts (bar/column), product image matching |
| 5 | Export | Serializes to .xlsx with native Excel formulas |

**Critical rule:** Stages must be sequential. No skipping. Each requires human approval before the next runs.

---

## 3. Design Philosophy

### What the UI MUST look like:
- **Layout:** Antigravity Agent Manager (sidebar agent list + stage cards + artifact preview pane)
- **Colors:** Warm Claude aesthetic — #F3F1EC background, white cards, soft borders
- **Typography:** Inter for UI, Merriweather/Georgia for AI replies (serif = AI content)
- **Spacing:** Generous whitespace, clean, minimal — Notion/Linear inspired
- **No dark mode.** No dark purple/black/neon colors anywhere.

### What the Spreadsheet MUST look like:
- Dark header (#121214), white/cream zebra stripes (#FDFDFB)
- Outfit font (or similar clean sans-serif)
- Green (#2B8A3E) for profit margins above 50%, orange (#E67E22) for warning margins
- Up arrow (↑) for profits, down arrow (↓) for losses
- Totals row with distinct background
- Clean thin borders, generous column widths
- Native Excel formulas (SUM, multiply, subtract) — NOT hardcoded values

---

## 4. Technical Architecture Decisions

### Why Tauri over Electron?
- Tauri produces much smaller `.exe` files (MBs vs 100s of MBs)
- Uses system webview instead of bundling Chromium
- The user wants a lightweight, professional app

### Why FastAPI sidecar over direct IPC?
- Python-Tauri IPC is immature
- HTTP localhost is clean, debuggable, and works cross-platform
- Port 8000 is standard and unlikely to conflict

### Why AI doesn't touch Excel files directly:
- AI (Ollama) reads intent and decides structure/design
- Python/prop openpyxl is the "hands" that executes all file operations
- This enforces structured output (JSON) and prevents AI from generating malformed Excel

### Why file-first flow?
- User uploads CSV/XLSX first, then describes what to build
- Not "describe first, upload later" — the data shapes the conversation

---

## 5. Critical Bugs Fixed

1. **Color ARGB prefix** — openpyxl requires full `FFRRGGBB` format; engine now strips alpha on read and writes `FF` prefix
2. **Font color crash** — ThemeColor objects (from openpyxl default styles) have no `.rgb`; wrapped in try/except
3. **Gross Profit currency format** — was plain number, now `$#,##0.00`
4. **SUM formula evaluation** — `SUM()` ranges (e.g. `E2:E6`) were being treated as individual cell references; ordering fixed to process ranges before single cells

---

## 6. Known Limitations / Risks

| Issue | Risk Level | Details |
|-------|-----------|---------|
| Tinyllama quality | HIGH | 637MB model may produce poor JSON or irrelevant columns. Fallback mocks work but are hardcoded. May need `gemma2:2b` (1.6GB) or even `qwen2.5:7b` |
| Ollama speed | MEDIUM | ~10-30s per response on this hardware. Timeout set to 120s. |
| OCR pipeline untested | MEDIUM | `ocr_pipeline.py` and `data_processor.py` are written but never run. Require vision model (llama3.2-vision or minicpm-v) |
| Frontend disconnected | LOW | React app builds but is not wired to backend. User wants to design UI mockup themselves first |
| No Tauri packaging | LOW | Requires Rust toolchain. Not started yet |
| Image library missing | MEDIUM | Stage 4 maps product names to image tags (e.g. "clothing_tshirt") but no actual images exist in the project |
| Sheet DNA not wired | LOW | Color extraction from uploaded screenshot is imported in main.py but not connected to any endpoint |

---

## 7. Design Anti-Patterns to Avoid

Based on the user's strong reactions:
- ❌ **Do NOT** use dark purple or black backgrounds
- ❌ **Do NOT** use neon/glowing colors
- ❌ **Do NOT** add AI-stereotypical sparkle/dot/star icons
- ❌ **Do NOT** make it look like a generic chatbot
- ❌ **Do NOT** use chat bubbles or floating avatars
- ❌ **Do NOT** use heavy/thick borders in the spreadsheet
- ✅ **DO** use warm beige, cream, white cards, thin borders
- ✅ **DO** use clean sans-serif for UI, serif for AI content
- ✅ **DO** make it spacious and minimal like Notion/Linear

---

## 8. User's Personality & Working Style

- **Direct and impatient** — they want results, not explanations
- **Quality-conscious** — cares deeply about aesthetics and professional standards
- **Clear about what they DON'T want** (dark themes, chatbot look, AI clichés)
- **Prefers file-first over prompt-first** interaction
- **Doesn't want to read long explanations** — keep responses short
- **Has high standards** — references "McKinsey-level" quality
- **May not respond for days** between sessions
- **Will have strong opinions if you do something they don't like**

---

## 9. What the Other Agent Already Built

The 3 files the user told me not to delete (`ocr_pipeline.py`, `data_processor.py`, `prompts.py`) contain a **receipt/bill OCR pipeline**:
- **ocr_pipeline.py**: `ReceiptOCR` class with async Ollama vision API calls, `ImagePreprocessor` for optimization
- **data_processor.py**: `DataProcessor` class for cleaning extracted data (phone, dates, amounts), `get_column_config` helper, and `export_styled_receipt_excel` (not yet called anywhere)
- **prompts.py**: System prompts for GLM-OCR receipt extraction and batch merging

These are separate from the 5-stage pipeline. They need their own route/endpoint and are not integrated into the main flow.

---

## 10. Immediate Blockers

1. **Tinyllama AI quality is unknown** — the 120s timeout fix may help, but even if it works, the JSON structure/AI decisions may be poor
2. **No way to test without the session** — the test script needs to be run from the terminal
3. **No UI wire-up** — the whole app is backend-only until the user shares their UI mockup
