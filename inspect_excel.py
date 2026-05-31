import openpyxl

file_path = r'C:\Users\darkk\OneDrive\Desktop\excel redesgin\output\SheetAgent_AI_Output.xlsx'

try:
    wb = openpyxl.load_workbook(file_path, data_only=False)
    sheet = wb.active
    
    print(f"--- Inspection: {file_path} ---")
    print(f"Dimensions: {sheet.dimensions}")
    
    # Check for formulas in a specific column (assuming Net Profit is column D based on Stage 1 log)
    # The pipeline log mentioned 4 columns: S.No, Item Class, Total Cost, Net Profit
    print("\n--- Formula Check (Column D) ---")
    for row in range(2, sheet.max_row + 1):
        cell = sheet.cell(row=row, column=4)
        print(f"Row {row}: Value={cell.value}, Formula={cell.data_type}, Has Formula={cell.data_type == 'f'}")

    # Check for styling (fill/font)
    print("\n--- Style Check (Cell A1) ---")
    header_cell = sheet.cell(row=1, column=1)
    print(f"Font: {header_cell.font.name}, Color: {header_cell.font.color}")
    print(f"Fill: {header_cell.fill.start_color.index}")

except Exception as e:
    print(f"Error inspecting file: {e}")
