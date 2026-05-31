import openpyxl

file_path = r'C:\Users\darkk\OneDrive\Desktop\excel redesgin\output\SheetAgent_AI_Output.xlsx'

try:
    wb = openpyxl.load_workbook(file_path, data_only=False)
    sheet = wb.active
    
    print(f"--- Inspection: {file_path} ---")
    print(f"Dimensions: {sheet.dimensions}")
    
    # Check styles for first row (header)
    header_cell = sheet.cell(row=1, column=1)
    print(f"\n--- Style Check ---")
    print(f"Header Font: {header_cell.font.name}")
    print(f"Header Fill: {header_cell.fill.start_color.index}")

except Exception as e:
    print(f"Error inspecting file: {e}")
