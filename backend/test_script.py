import os
import sys
import json

from agents import SkeletonAgent, StructureAgent, DesignAgent, EnrichmentAgent
from engine import ExcelStyleEngine

print('Testing agents...')
s = SkeletonAgent(model_name='gemma2:2b')
res1 = s.run('Build me a sales report')
columns = res1.get('columns', [])
print('Skeleton ok:', len(columns), 'columns')

e = ExcelStyleEngine()
e.build_skeleton(res1.get('mainTitle'), columns, data_file='../sample_data.csv')
print('build_skeleton ok. Max row:', e.ws.max_row)

st = StructureAgent(model_name='gemma2:2b')
res2 = st.run('Structure')
e.apply_structure(res2.get('rowHeights', {}))
print('apply_structure ok.')

d = DesignAgent(model_name='gemma2:2b')
res3 = d.run('Design')
e.apply_design(res3)
print('apply_design ok.')

en = EnrichmentAgent(model_name='gemma2:2b')
res4 = en.run('Enrich')
e.apply_enrichment(res4.get('charts', []), res4.get('productImageTags', {}))
print('apply_enrichment ok.')

preview = e.serialize_preview()
print('serialize_preview ok. First row value for Revenue:', preview['rows'][0][4]['value'])

e.export_to_file('../test_output_phase1.xlsx')
print('SUCCESS! test_output_phase1.xlsx created.')
