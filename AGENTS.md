# SheetAgent — Project Status

## Goal
Production-grade desktop app (.exe) using local AI (Ollama) to build professional Excel spreadsheets through a 5-stage conversational pipeline, fully offline.

## Architecture
- **UI**: React + TypeScript + Vite (scaffolded, UI design paused)
- **Desktop shell**: Tauri (lightweight .exe)
- **Backend**: Python FastAPI on localhost:8000 (sidecar)
- **Excel engine**: openpyxl (`engine.py`)
- **AI orchestration**: Ollama with gemma:2b (local) or tinyllama fallback

## Constraints
- No dark purple/black/AI-cliché themes — warm Claude aesthetic (#F3F1EC bg, serif fonts, white cards)
- File-first flow: upload .csv/.xlsx, then describe what to build
- 5 stages strictly sequential (Skeleton → Structure → Design → Enrichment → Export), each needing human approval
- Notion/Linear layout with Antigravity Agent Manager sidebar structure
- Outfit font for UI, Merriweather/Georgia for AI replies

## Files & Their Roles
| File | Purpose |
|---|---|
| `backend/engine.py` | openpyxl engine — skeleton, structure, design, enrichment, serialize_preview, export |
| `backend/agents.py` | 4 agent classes with Ollama/Claude/GPT routing + fallback mocks |
| `backend/main.py` | FastAPI server — all endpoints (health, config, upload, run-stage, preview, download) |
| `backend/sidecar_main.py` | PyInstaller entry point for sidecar .exe |
| `frontend/src/App.tsx` | React orchestrator with Antigravity layout |
| `frontend/src/index.css` | Warm Claude theme CSS |
| `frontend/src/components/Header.tsx` | Top bar (logo, stage counter, status, buttons) |
| `frontend/src/components/Sidebar.tsx` | Left nav (5 stage badges) |
| `frontend/src/components/StageCard.tsx` | Agent card (status, log, approve/revise) |
| `frontend/src/components/SpreadsheetGrid.tsx` | Live table preview with drop zone |
| `frontend/src/types.ts` | TypeScript interfaces |
| `sample_data.csv` | Test data (5 product rows) |
| `test_comprehensive.py` | Full test with budget CSV + quality scoring |
| `test_golden_output.py` | Product sales golden test (fallback path) |
| `output/test_finance_data.csv` | Budget test data (10 rows, 6 columns) |

## Session Completed (May 30, 2026) — ALL improvements applied

### Design improvements to `engine.py`
- **Title centered via merged cells** — A1:H1 merged, Outfit 18pt bold, warm slate (#2C3E50)
- **Font hierarchy** — Outfit for title/headers, Inter for body/totals (clean, formal)
- **Theme-aware colors** — Warm Professional → #2C3E50 header, Cool Corporate → #1E2A35, Dark → #0D0D0D. Respects user theme preference from AI
- **Arrow indicators on margin cells** — Formulas changed to `=IF(G/F>=0.5,"▲ "&TEXT(...),IF(G/F<=0.4,"▼ "&TEXT(...),TEXT(...)))`. Green ▲ for high margin, orange ▼ for low margin
- **Chart auto-detection** — Finds Revenue/Cost/Profit columns automatically; creates fallback chart if AI returns none
- **Proper coloring** — `_compute_row_margin()` computes actual margin from row data to apply green/orange/neutral coloring

### Column derivation improvements
- **Wider keyword recognition**: Budget, Actual, Spent, Amount, Income, Expense, Payment, Rent → Currency type
- **Integer keywords**: Units, Quantity, Count, Hours, Score, Rank → Integer type
- **String keywords**: Category, Status, Description, Type, Notes → String type
- **Auto-formula generation** for budget data:
  - `Remaining = Budget - Actual` when both columns exist and no Remaining column
  - `Variance = Actual / Budget` when both columns exist and no Variance column
- **SUM totals** — Budget, Actual, Spent columns get SUM formulas in totals row

### CSV-driven column derivation
- Engine **always derives columns from CSV headers** when a data file is provided
- AI output is ignored for column structure — only used for title
- Immune to bad AI output (tinyllama, gemma:2b partial output, etc.)

### Agent improvements
- **Timeout increased**: 120s → 300s for Ollama calls (gemma:2b on CPU needs more time)
- JSON validation catches bad AI output and triggers fallback mocks

### Tests verified
| Test | File | Data | Score |
|---|---|---|---|
| Product Sales Golden | `output/SheetAgent_Golden_Output.xlsx` | 5 products, 8 cols | 100% |
| Budget Golden | `output/SheetAgent_Budget_Test.xlsx` | 10 budget rows, 8 cols | 27/27 = 100% |
| AI Pipeline (gemma:2b) | `output/SheetAgent_AI_Output.xlsx` | Same as golden | Runs successfully |
| AI Pipeline Budget (gemma:2b) | `output/SheetAgent_AI_Budget.xlsx` | 10 budget rows | Runs successfully |

### Known limitation
- gemma:2b (1.7GB) on CPU is slow — first AI call often times out at 120s, now increased to 300s
- gemma:2b SkeletonAgent produces valid output with 300s timeout; Structure/Design/Enrichment still fall back
- All 5-stage pipeline tests produce correct xlsx output regardless of AI quality (engine validation catches everything)

## Still Pending
- **gemma4:e2b model install** (user to run `ollama pull gemma4:2b`) — currently running `gemma:2b` (different model)
- **Frontend build** — `cd frontend && npm run build`
- **Tauri .exe build** — `cd frontend && npm run tauri build`
- **Wire frontend to backend** — Connect React UI to FastAPI
- **Full 5-stage pipeline with strong AI** — Currently gemma:2b times out on 3/4 stages; need gemma4:e2b for real AI contribution

## Next Steps
1. (Optional) `ollama pull gemma4:2b` for a better model (~1.7GB)
2. `cd backend && python test_ai_pipeline.py` — test all 5 stages with AI
3. `cd frontend && npm run build`
4. `cd frontend && npm run tauri build`
5. Test the .exe

## Known Issues
- Enrichment stage `apply_enrichment(charts_cfg, image_tags)` takes positional first arg, not keyword
- Server on port 8000 was running at session end — if stale, kill and restart
- gemma:2b is not gemma4:e2b — different models, gemma:2b is more limited
- PyInstaller built .exe includes pandas + numpy (~200MB+); first launch may be slow
- Windows cp1252 console encoding can't print ▲/▼ characters (works fine in xlsx)
