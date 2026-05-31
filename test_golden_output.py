"""Golden test: produces best-possible output using fallback mocks + improved engine."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))
from agents import SkeletonAgent, StructureAgent, DesignAgent, EnrichmentAgent
from engine import ExcelStyleEngine

engine = ExcelStyleEngine()
data_file = os.path.join(os.path.dirname(__file__), "sample_data.csv")

print("=== Stage 1: Skeleton ===")
agent = SkeletonAgent(model_name="tinyllama")
result1 = agent.run("Create a product sales spreadsheet with sample_data.csv columns")
engine.build_skeleton(
    title=result1.get("mainTitle", "Test"),
    columns_def=result1.get("columns", []),
    data_file=data_file,
)
print(f"Title: {result1.get('mainTitle')}")
print(f"Columns ({len(result1.get('columns',[]))}): {[c['name'] for c in result1.get('columns',[])]}")

print("\n=== Stage 2: Structure ===")
agent2 = StructureAgent(model_name="tinyllama")
result2 = agent2.run("Adjust widths and heights")
engine.apply_structure(
    heights=result2.get("rowHeights", {"header": 36, "standard": 28, "total": 30}),
    freeze_header=result2.get("freezeHeader", True),
)

print("\n=== Stage 3: Design ===")
agent3 = DesignAgent(model_name="tinyllama")
result3 = agent3.run("Apply warm professional design")
engine.apply_design(result3)
print(f"Theme: {result3.get('themeName')}, Font: {result3.get('fontFamily')}")

print("\n=== Stage 4: Enrichment ===")
agent4 = EnrichmentAgent(model_name="tinyllama")
result4 = agent4.run("Add charts")
engine.apply_enrichment(
    result4.get("charts", []),
    image_tags=result4.get("productImageTags", {}),
)

print("\n=== Stage 5: Export ===")
out_dir = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, "SheetAgent_Golden_Output.xlsx")
engine.export_to_file(out_path)
print(f"Exported to: {out_path}")

print("\n=== Preview ===")
preview = engine.serialize_preview()
print(f"Headers ({len(preview['headers'])}): {preview['headers']}")
for i, row in enumerate(preview['rows']):
    vals = [c['value'] for c in row]
    print(f"  Row {i}: {vals}")

if preview['rows']:
    print("\n=== Style Check (first data row) ===")
    for j, cell in enumerate(preview['rows'][0]):
        s = cell['style']
        print(f"  Col {j}: bg={s['background']}, color={s['color']}, bold={s['fontWeight']}, align={s['align']}")

print("\nDONE")
