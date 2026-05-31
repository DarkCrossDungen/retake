import requests, json, sys

api = 'http://localhost:8000'

# Upload file
print('Uploading...')
files = {'file': open('sample_data.csv', 'rb')}
r = requests.post(f'{api}/api/upload', files=files, timeout=10)
print('Upload:', r.json())

# Run all 5 stages with timeouts
for stage in range(1, 6):
    print(f'Stage {stage}...')
    r = requests.post(f'{api}/api/run-stage', json={'command': f'Auto-run stage {stage}', 'stage': stage}, timeout=30)
    d = r.json()
    print(f'  Status: {d["status"]}')
    for line in d.get('log', []):
        print(f'    {line}')

# Get final preview
print('\nFetching preview...')
r = requests.get(f'{api}/api/preview', timeout=10)
preview = r.json()

print(f'\n=== RESULTS ===')
print(f'Title: {preview["title"]}')
print(f'Headers: {preview["headers"]}')
print(f'Rows: {len(preview["rows"])}')
print(f'Column Widths: {preview["columnWidths"]}')
print(f'Row Heights: {preview["rowHeights"][:3]}... (showing first 3)')

# Check colors on first data row
row0 = preview['rows'][0]
print(f'\nStyle row 0 (first data row):')
errors = []
for i, cell in enumerate(row0):
    s = cell['style']
    val = cell['value'].replace('\u2191','^').replace('\u2193','v')
    print(f'  Col {i}: value={val} bg={s["background"]} color={s["color"]} bold={s["fontWeight"]}')
    if '00' in s.get('background','') and s['background'].startswith('#') and len(s['background']) > 7:
        errors.append(f'BUG1 bg={s["background"]}')
    if 'Values must be' in s.get('color',''):
        errors.append(f'BUG2 color={s["color"]}')

# Check totals row
last = preview['rows'][-1]
print(f'\nTotals row:')
for i, cell in enumerate(last):
    v = cell['value'].replace('\u2191','^').replace('\u2193','v')
    f = cell.get('formula','')
    print(f'  Col {i}: value={v} formula={f}')

# Verify download
r = requests.get(f'{api}/api/download', timeout=10)
print(f'\nDownload: {len(r.content)} bytes, Content-Type: {r.headers.get("content-type")}')

# Summary
print(f'\n=== SUMMARY ===')
if errors:
    print(f'ERRORS: {errors}')
else:
    print('All color bugs FIXED.')
print(f'Downloaded xlsx: {len(r.content)} bytes')
print(f'Total rows in preview: {len(preview["rows"])}')
