import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from backend.engine import ExcelStyleEngine
from backend.agents import SkeletonAgent, StructureAgent, DesignAgent, EnrichmentAgent
import openpyxl
from openpyxl.utils import get_column_letter

engine = ExcelStyleEngine()

print("Running full 5-stage pipeline...")

a1 = SkeletonAgent(model_name='gemma2:2b')
r1 = a1.run('Build a professional Q2 sales report with product categories, units sold, unit price, revenue, production cost, gross profit and margin percentage')
engine.build_skeleton(r1['mainTitle'], r1['columns'], data_file='sample_data.csv')
print(f"Stage 1 OK: {r1['mainTitle']} | {len(r1['columns'])} columns")

a2 = StructureAgent(model_name='gemma2:2b')
r2 = a2.run('optimize column widths and row heights for professional readability')
engine.apply_structure(r2['rowHeights'], freeze_header=r2['freezeHeader'])
print(f"Stage 2 OK: freeze={r2['freezeHeader']}")

a3 = DesignAgent(model_name='gemma2:2b')
r3 = a3.run('warm minimalist professional design')
engine.apply_design(r3)
print(f"Stage 3 OK: theme={r3['themeName']}, font={r3['fontFamily']}")

a4 = EnrichmentAgent(model_name='gemma2:2b')
r4 = a4.run('add revenue vs cost bar chart')
engine.apply_enrichment(r4['charts'], r4['productImageTags'])
print(f"Stage 4 OK: {len(r4['charts'])} chart(s)")

out = 'quality_check_output.xlsx'
engine.export_to_file(out)
print(f"Stage 5 OK: {out} ({os.path.getsize(out)} bytes)\n")

# --- Deep Inspection ---
wb = openpyxl.load_workbook(out)
ws = wb.active
issues = []
passes = []

print("=" * 55)
print("   PROFESSIONAL QUALITY INSPECTION REPORT")
print("=" * 55)

# 1. Title
print("\n[1] TITLE")
cell = ws.cell(1, 2)
print(f"    Value    : {cell.value}")
print(f"    Font     : {cell.font.name}, {cell.font.size}pt, bold={cell.font.bold}")
if cell.font.bold and cell.font.size and cell.font.size >= 14:
    passes.append("Title is bold and large enough")
else:
    issues.append("Title font too small or not bold")

# 2. Header row
print("\n[2] HEADER ROW (Row 3)")
all_headers_bold = True
all_headers_filled = True
for c in range(1, ws.max_column + 1):
    cell = ws.cell(3, c)
    fill_rgb = cell.fill.fgColor.rgb if cell.fill and cell.fill.fgColor else "none"
    print(f"    Col {c}: '{cell.value}' | fill={fill_rgb} | bold={cell.font.bold} | align={cell.alignment.horizontal}")
    if not cell.font.bold:
        all_headers_bold = False
    if fill_rgb in ["none", "00000000", "FFFFFFFF"]:
        all_headers_filled = False

if all_headers_bold:
    passes.append("All headers are bold")
else:
    issues.append("Some headers are NOT bold")
if all_headers_filled:
    passes.append("All headers have background color")
else:
    issues.append("Headers missing background color fill")

# 3. Formulas
print("\n[3] FORMULAS")
formula_count = 0
for r in range(4, ws.max_row + 1):
    for c in range(1, ws.max_column + 1):
        v = ws.cell(r, c).value
        if isinstance(v, str) and v.startswith('='):
            print(f"    {get_column_letter(c)}{r}: {v}")
            formula_count += 1

if formula_count > 0:
    passes.append(f"Formulas present ({formula_count} cells)")
else:
    issues.append("NO formulas found in spreadsheet")

# 4. Number formats
print("\n[4] NUMBER FORMATS")
currency_fmt = False
percent_fmt = False
integer_fmt = False
for r in range(4, ws.max_row + 1):
    for c in range(1, ws.max_column + 1):
        fmt = ws.cell(r, c).number_format
        if fmt == '$#,##0.00':
            currency_fmt = True
        if fmt == '0.0%':
            percent_fmt = True
        if fmt == '#,##0':
            integer_fmt = True

print(f"    Currency ($#,##0.00): {currency_fmt}")
print(f"    Percentage (0.0%)   : {percent_fmt}")
print(f"    Integer (#,##0)     : {integer_fmt}")
for f, name in [(currency_fmt, "Currency format"), (percent_fmt, "Percentage format"), (integer_fmt, "Integer format")]:
    if f:
        passes.append(f"{name} applied")
    else:
        issues.append(f"{name} MISSING")

# 5. Row heights
print("\n[5] ROW HEIGHTS")
for r in [1, 2, 3, 4, ws.max_row]:
    h = ws.row_dimensions[r].height
    label = {1: "Title", 2: "Spacer", 3: "Headers", 4: "First data", ws.max_row: "Totals"}.get(r, f"Row {r}")
    print(f"    {label} (row {r}): {h}pt")
if ws.row_dimensions[3].height and ws.row_dimensions[3].height >= 28:
    passes.append("Header row has proper height")
else:
    issues.append("Header row height too small")

# 6. Column widths
print("\n[6] COLUMN WIDTHS")
narrow_cols = []
for c in range(1, ws.max_column + 1):
    w = ws.column_dimensions[get_column_letter(c)].width
    header_val = ws.cell(3, c).value or ""
    too_narrow = w and w < len(str(header_val)) * 1.1
    print(f"    Col {get_column_letter(c)}: {w:.1f} chars | header='{header_val}' | {'⚠ TOO NARROW' if too_narrow else 'OK'}")
    if too_narrow:
        narrow_cols.append(get_column_letter(c))

if not narrow_cols:
    passes.append("All columns wide enough to show content")
else:
    issues.append(f"Columns too narrow (header text clipped): {narrow_cols}")

# 7. Freeze panes
print("\n[7] FREEZE PANES")
print(f"    Freeze at: {ws.freeze_panes}")
if ws.freeze_panes:
    passes.append("Freeze panes active (header always visible)")
else:
    issues.append("Freeze panes NOT set")

# 8. Alignment (numbers right, text left)
print("\n[8] ALIGNMENT CHECK")
align_ok = True
for r in range(4, min(6, ws.max_row + 1)):
    for c in range(1, ws.max_column + 1):
        cell = ws.cell(r, c)
        val = cell.value
        align = cell.alignment.horizontal
        if isinstance(val, (int, float)) and align not in ['right', 'general']:
            print(f"    ⚠ Numeric {get_column_letter(c)}{r}={val} has align='{align}' (should be right)")
            align_ok = False
if align_ok:
    passes.append("Numbers right-aligned, text left-aligned")

# 9. Totals row
print("\n[9] TOTALS ROW")
total_row = ws.max_row
label_col1 = ws.cell(total_row, 1).value
label_col2 = ws.cell(total_row, 2).value
print(f"    Col 1 (A) value: '{label_col1}'")
print(f"    Col 2 (B) value: '{label_col2}'")

# Ensure "Total" is present and no SUM in S.No (Col A)
if label_col1 == "Total" or label_col2 == "Total":
    passes.append("Totals row has 'Total' label")
else:
    issues.append("Totals row is missing 'Total' label")

if isinstance(label_col1, str) and "SUM" in label_col1:
    issues.append("Index/S.No column A has invalid SUM formula in totals row")
else:
    passes.append("Index/S.No column A does not have invalid SUM formula")

total_has_sum = False
for c in range(1, ws.max_column + 1):
    v = ws.cell(total_row, c).value
    if isinstance(v, str) and 'SUM' in v:
        total_has_sum = True
        print(f"    SUM formula in col {get_column_letter(c)}: {v}")
if total_has_sum:
    passes.append("Totals row has SUM formulas")
else:
    issues.append("Totals row missing SUM formulas")

# 10. Charts
print("\n[10] CHARTS")
print(f"    Chart count: {len(ws._charts)}")
if ws._charts:
    chart = ws._charts[0]
    print(f"    Type: {type(chart).__name__}")
    print(f"    Title: {chart.title}")
    passes.append("Chart embedded in sheet")
else:
    issues.append("No charts found in sheet")

# 11. Zebra striping
print("\n[11] ZEBRA STRIPING (alternating row colors)")
zebra_ok = False
for r in range(4, min(ws.max_row, 8)):
    fill = ws.cell(r, 2).fill
    rgb = fill.fgColor.rgb if fill and fill.fgColor else "none"
    print(f"    Row {r}: bg={rgb}")
    if rgb not in ["none", "00000000"]:
        zebra_ok = True
if zebra_ok:
    passes.append("Zebra row striping applied")
else:
    issues.append("Zebra striping MISSING (all rows same background)")

# === SUMMARY ===
print("\n" + "=" * 55)
print("   FINAL VERDICT")
print("=" * 55)
score = len(passes) / (len(passes) + len(issues)) * 100
print(f"\nPASSES ({len(passes)}):")
for p in passes:
    print(f"   [OK] {p}")
print(f"\nISSUES ({len(issues)}):")
for i in issues:
    print(f"   [FAIL] {i}")
print(f"\nSCORE: {score:.0f}% professional quality")
