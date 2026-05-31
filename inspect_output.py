import requests, json, sys

api = 'http://localhost:8000'
r = requests.get(f'{api}/api/preview')
preview = r.json()

print('=== PREVIEW INSPECTION ===')
print(f'Title: {preview.get("title")}')
print(f'Headers ({len(preview.get("headers",[]))}): {preview.get("headers")}')
print(f'Column Widths: {preview.get("columnWidths")}')
print(f'Row Heights: {preview.get("rowHeights")}')
print()

print('=== ALL ROWS (values only) ===')
for i, row in enumerate(preview.get('rows', [])):
    vals = []
    for c in row:
        v = c['value']
        # Replace problematic unicode chars for console output
        v = v.replace('\u2191', '^').replace('\u2193', 'v')
        vals.append(v)
    print(f'  Row {i}: {vals}')
    for j, cell in enumerate(row):
        if cell.get('formula'):
            print(f'    Formula col {j}: {cell["formula"]}')
    print()

print('=== STYLE CHECK (first data row) ===')
rows = preview.get('rows', [])
if rows:
    first_row = rows[0]
    for j, cell in enumerate(first_row):
        s = cell.get('style', {})
        print(f'  Col {j}: bg={s.get("background")}, color={s.get("color")}, bold={s.get("fontWeight")}, align={s.get("align")}')

print()
print('=== LAST ROW (totals) ===')
if rows:
    last = rows[-1]
    for j, cell in enumerate(last):
        s = cell.get('style', {})
        v = cell['value'].replace('\u2191', '^').replace('\u2193', 'v')
        print(f'  Col {j}: value={v} bg={s.get("background")} bold={s.get("fontWeight")}')
