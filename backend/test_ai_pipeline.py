import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from agents import SkeletonAgent, StructureAgent, DesignAgent, EnrichmentAgent
from engine import ExcelStyleEngine

print("=== Stage 1: SkeletonAgent ===")
agent = SkeletonAgent(model_name="gemma:2b")
result1 = agent.run("Create a product sales spreadsheet with Item Class, Units, Unit Price, Revenue (Units*Price), Prod Cost, Gross Profit (Revenue-Cost), and Margin %. 5 sample rows.")
print(f"Title: {result1.get('mainTitle', 'N/A')}")
for c in result1.get("columns", []):
    print(f"  Column: {c['name']} ({c['type']})")

engine = ExcelStyleEngine()
data_file = os.path.join(os.path.dirname(__file__), "..", "sample_data.csv")
engine.build_skeleton(
    title=result1.get("mainTitle", "Test"),
    columns_def=result1.get("columns", []),
    data_file=data_file if os.path.exists(data_file) else None,
)

print("\n=== Stage 2: StructureAgent ===")
agent2 = StructureAgent(model_name="gemma:2b")
result2 = agent2.run("Adjust column widths and row heights for the product sales spreadsheet.")
print(f"Row heights: {result2.get('rowHeights', {})}")
print(f"Freeze: {result2.get('freezeHeader', False)}")
engine.apply_structure(
    heights=result2.get("rowHeights", {"header": 36, "standard": 28, "total": 30}),
    freeze_header=result2.get("freezeHeader", True),
)

print("\n=== Stage 3: DesignAgent ===")
agent3 = DesignAgent(model_name="gemma:2b")
result3 = agent3.run("Apply a warm, professional design theme. Use light backgrounds, dark header, zebra stripes.")
print(f"Theme: {result3.get('themeName', 'N/A')}")
print(f"Font: {result3.get('fontFamily', 'N/A')}")
engine.apply_design(result3)

print("\n=== Stage 4: EnrichmentAgent ===")
agent4 = EnrichmentAgent(model_name="gemma:2b")
result4 = agent4.run("Add bar charts comparing Revenue vs Cost, and map product images for clothing items.")
print(f"Charts: {len(result4.get('charts', []))}")
print(f"Images: {len(result4.get('productImageTags', {}))}")
engine.apply_enrichment(
    result4.get("charts", []),
    image_tags=result4.get("productImageTags", {}),
)

print("\n=== Stage 5: Export ===")
out_dir = os.path.join(os.path.dirname(__file__), "..", "output")
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, "SheetAgent_AI_Output.xlsx")
engine.export_to_file(out_path)
print(f"Exported to: {out_path}")

# Preview
preview = engine.serialize_preview()
print(f"\nPreview: {len(preview.get('headers', []))} columns, {len(preview.get('rows', []))} rows")
print("SUCCESS: Full 5-stage AI pipeline completed!")
