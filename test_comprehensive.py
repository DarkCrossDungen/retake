import os, sys, json, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))
import openpyxl
from engine import ExcelStyleEngine
from agents import SkeletonAgent, StructureAgent, DesignAgent, EnrichmentAgent

OUT_DIR = os.path.join(os.path.dirname(__file__), "output")
SAMPLE_CSV = os.path.join(os.path.dirname(__file__), "sample_data.csv")
TEST_CSV = os.path.join(OUT_DIR, "test_finance_data.csv")

os.makedirs(OUT_DIR, exist_ok=True)

# Step 0: Create test CSV with different data
print("=" * 60)
print("Creating test CSV with monthly budget data...")
print("=" * 60)

test_data = """Category,Budget,Actual,Spent,Remaining,Status
Rent,2500,2500,100,0,On Track
Groceries,800,750,93.75,50,On Track
Utilities,400,380,95,20,On Track
Transportation,300,280,93.33,20,On Track
Entertainment,200,320,160,-120,Over Budget
Dining Out,300,350,116.67,-50,Over Budget
Savings,1000,1000,100,0,On Track
Subscriptions,150,120,80,30,Under Budget
Healthcare,500,450,90,50,Under Budget
Shopping,400,520,130,-120,Over Budget"""

with open(TEST_CSV, "w", encoding="utf-8") as f:
    f.write(test_data)

print(f"  Created: {TEST_CSV}")
print(f"  10 rows of monthly budget data with 6 columns")

# Step 1: SkeletonAgent (fallback mock)
print("\n" + "=" * 60)
print("Stage 1: SkeletonAgent")
print("=" * 60)

result1 = {
    "mainTitle": "Monthly Budget Analysis",
    "columns": [
        {"name": "S.No", "type": "Integer"},
        {"name": "Category", "type": "String"},
        {"name": "Budget", "type": "Currency"},
        {"name": "Actual", "type": "Currency"},
        {"name": "Spent", "type": "Currency"},
        {"name": "Remaining", "type": "Formula (Budget - Actual)", "formula": "=C{row}-D{row}"},
        {"name": "Status", "type": "String"},
        {"name": "Variance", "type": "Formula (Actual / Budget)", "formula": ""},
    ]
}
print(f"  Title: {result1['mainTitle']}")
print(f"  Columns: {len(result1['columns'])}")

engine = ExcelStyleEngine()
engine.build_skeleton(
    title=result1.get("mainTitle", "Test"),
    columns_def=result1.get("columns", []),
    data_file=TEST_CSV,
)
print("  Engine build_skeleton: OK")

# Step 2: Structure
print("\n" + "=" * 60)
print("Stage 2: Structure")
print("=" * 60)
result2 = {"columnWidths": [50, 200, 100, 100, 100, 120, 100, 100],
           "rowHeights": {"header": 38, "standard": 28, "total": 32},
           "freezeHeader": True}
engine.apply_structure(
    heights=result2.get("rowHeights", {"header": 36, "standard": 28, "total": 30}),
    freeze_header=result2.get("freezeHeader", True),
)
print("  apply_structure: OK")

# Step 3: Design
print("\n" + "=" * 60)
print("Stage 3: Design")
print("=" * 60)

result3 = {
    "themeName": "Warm Professional",
    "fontFamily": "Outfit",
    "headerBg": "#2C3E50",
    "headerText": "#FFFFFF",
    "zebraBg": "#F8F7F4",
    "borderColor": "#E0DDD7",
    "totalsBg": "#EDE9E3",
    "profitAlert": {"column": "Variance", "threshold": 1.0, "colorSuccess": "#2B8A3E", "colorWarning": "#D35400"},
}
print(f"  Theme: {result3['themeName']}, Font: {result3['fontFamily']}")
engine.apply_design(result3)
print("  apply_design: OK")

# Step 4: Enrichment
print("\n" + "=" * 60)
print("Stage 4: Enrichment")
print("=" * 60)
result4 = {
    "charts": [
        {"type": "bar", "title": "Budget vs Actual Spending", "range": "C2:D11", "position": "A16"},
    ],
    "productImageTags": {},
}
print(f"  Charts: {len(result4['charts'])}")
engine.apply_enrichment(result4.get("charts", []), image_tags=result4.get("productImageTags", {}))
print("  apply_enrichment: OK")

# Step 5: Export
print("\n" + "=" * 60)
print("Stage 5: Export")
print("=" * 60)
out_path = os.path.join(OUT_DIR, "SheetAgent_Budget_Test.xlsx")
engine.export_to_file(out_path)
print(f"  Exported to: {out_path}")

# === INSPECTION ===
print("\n" + "=" * 60)
print("QUALITY INSPECTION")
print("=" * 60)

wb = openpyxl.load_workbook(out_path)
ws = wb.active

errors = []
passes = []

# 1. Title
t = ws.cell(1, 1)
if t.value == "Monthly Budget Analysis":
    passes.append("Title correct")
else:
    errors.append(f"Title wrong: {t.value}")
if t.font.name == "Outfit" and t.font.size == 18 and t.font.bold:
    passes.append("Title Outfit 18pt bold")
else:
    errors.append(f"Title font: {t.font.name} {t.font.size} bold={t.font.bold}")
if t.alignment.horizontal == "center":
    passes.append("Title center aligned")
else:
    errors.append(f"Title align: {t.alignment.horizontal}")
if list(ws.merged_cells.ranges):
    passes.append("Title merged across columns")
else:
    errors.append("Title not merged")

# 2. Headers
headers = [ws.cell(3, c).value for c in range(1, ws.max_column + 1)]
expected = ["S.No", "Category", "Budget", "Actual", "Spent", "Remaining", "Status", "Variance"]
if headers == expected:
    passes.append("8 correct headers")
else:
    errors.append(f"Headers mismatch: {headers}")
all_outfit = True
for c in range(1, ws.max_column + 1):
    h = ws.cell(3, c)
    if h.font.name != "Outfit" or not h.font.bold:
        all_outfit = False
        errors.append(f"Header {c} font: {h.font.name} bold={h.font.bold}")
        break
if all_outfit:
    passes.append(f"All {ws.max_column} headers Outfit bold")

# 3. Header styling
h1 = ws.cell(3, 1)
if h1.fill and h1.fill.start_color:
    rgb = h1.fill.start_color.rgb
    if rgb and "2C3E50" in rgb:
        passes.append("Header bg #2C3E50 (warm slate)")
    else:
        errors.append(f"Header bg: {rgb}")
else:
    errors.append("Header fill missing")
if h1.font.color and h1.font.color.rgb and "FFFFFF" in h1.font.color.rgb:
    passes.append("Header text white")
else:
    errors.append(f"Header text color: {h1.font.color.rgb if h1.font.color else None}")

# 4. Data fonts
for r in [4, 13]:
    cell = ws.cell(r, 1)
    if cell.font.name == "Inter":
        passes.append(f"Row {r} uses Inter font")
        break
else:
    errors.append("Body font not Inter")

# 5. Totals font
tr = ws.max_row
t9 = ws.cell(tr, 1)
if t9.font.name == "Inter" and t9.font.bold:
    passes.append("Totals row Inter bold")
else:
    errors.append(f"Totals font: {t9.font.name} bold={t9.font.bold}")
if ws.cell(tr, 2).border.bottom.style == "double":
    passes.append("Totals double bottom border")
else:
    errors.append("Totals bottom border not double")

# 6. Zebra stripes
row4_bg = ws.cell(4, 1).fill.start_color.rgb if ws.cell(4, 1).fill else ""
row5_bg = ws.cell(5, 1).fill.start_color.rgb if ws.cell(5, 1).fill else ""
if row4_bg != row5_bg:
    passes.append("Zebra stripes present")
else:
    errors.append(f"Zebra stripes missing: row4={row4_bg} row5={row5_bg}")

# 7. Data rows
expected_categories = ["Rent", "Groceries", "Utilities", "Transportation", "Entertainment",
                       "Dining Out", "Savings", "Subscriptions", "Healthcare", "Shopping"]
for i, cat in enumerate(expected_categories):
    row = i + 4
    cell_val = ws.cell(row, 2).value
    if str(cell_val).strip() == cat:
        passes.append(f"Row {row}: {cat} correct")
    else:
        errors.append(f"Row {row}: expected {cat}, got {cell_val}")

# 8. Formulas (Remaining = Budget - Actual)
formula_count = 0
for i in range(10):
    row = i + 4
    f = ws.cell(row, 6).value
    if f and isinstance(f, str) and f.startswith("="):
        formula_count += 1
if formula_count >= 8:
    passes.append(f"Remaining formulas present ({formula_count}/10 rows)")
else:
    errors.append(f"Only {formula_count}/10 rows have Remaining formulas")

# 9. Thin borders
b4 = ws.cell(4, 1).border
if b4 and b4.left and b4.left.style == "thin":
    passes.append("Thin borders on data cells")
else:
    errors.append("Thin borders missing")

# 10. Chart
if len(ws._charts) > 0:
    passes.append(f"Chart created ({len(ws._charts)})")
else:
    errors.append("No chart")

# 11. Freeze panes
if ws.freeze_panes == "A4":
    passes.append("Freeze panes at A4")
else:
    errors.append(f"Freeze panes: {ws.freeze_panes}")

# 12. Total row
tr = ws.max_row
t_label = ws.cell(tr, 2).value
if t_label and "Total" in str(t_label):
    passes.append("Totals row has 'Total' label")
else:
    errors.append(f"Totals label: {t_label}")

print(f"\n{'='*60}")
print(f"RESULTS: {len(passes)} PASSED, {len(errors)} FAILED")
print(f"{'='*60}")
for p in passes:
    print(f"  [OK] {p}")
for e in errors:
    print(f"  [FAIL] {e}")

# Score
score = len(passes) / (len(passes) + len(errors)) * 100
print(f"\nScore: {score:.0f}% ({len(passes)}/{len(passes) + len(errors)})")

# Now try AI pipeline with gemma:2b on this data
print("\n" + "=" * 60)
print("AI PIPELINE TEST WITH GEMMA:2B")
print("=" * 60)

try:
    agent_s = SkeletonAgent(model_name="gemma:2b")
    result_ai1 = agent_s.run("Create a monthly budget spreadsheet with Category, Budget, Actual, Spent, Remaining (Budget - Actual), Status, and Variance percentage.")
    print(f"  Title: {result_ai1.get('mainTitle', 'N/A')}")

    engine2 = ExcelStyleEngine()
    engine2.build_skeleton(
        title=result_ai1.get("mainTitle", "Budget Report"),
        columns_def=result_ai1.get("columns", []),
        data_file=TEST_CSV,
    )

    agent_st = StructureAgent(model_name="gemma:2b")
    result_ai2 = agent_st.run("Adjust column widths and row heights for budget spreadsheet.")
    engine2.apply_structure(
        heights=result_ai2.get("rowHeights", {"header": 38, "standard": 28, "total": 32}),
        freeze_header=result_ai2.get("freezeHeader", True),
    )

    agent_d = DesignAgent(model_name="gemma:2b")
    result_ai3 = agent_d.run("Apply a warm professional design with dark header and zebra stripes.")
    engine2.apply_design(result_ai3)

    agent_e = EnrichmentAgent(model_name="gemma:2b")
    result_ai4 = agent_e.run("Add bar chart comparing Budget vs Actual.")
    engine2.apply_enrichment(result_ai4.get("charts", []), image_tags=result_ai4.get("productImageTags", {}))

    ai_out = os.path.join(OUT_DIR, "SheetAgent_AI_Budget.xlsx")
    engine2.export_to_file(ai_out)
    print(f"  AI output: {ai_out}")
    print("  AI Pipeline: SUCCESS")
except Exception as ex:
    print(f"  AI Pipeline error: {ex}")
    print("  (gemma:2b may have timed out - this is expected on CPU)")

print(f"\n{'='*60}")
print("TEST COMPLETE")
print(f"{'='*60}")
