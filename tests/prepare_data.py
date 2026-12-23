"""Rebuild a working JSON file using the original supplied CSV and cross-check JSON."""
import csv
import json
from pathlib import Path
from collections import Counter
from datetime import time
ROOT = Path(__file__).resolve().parents[1]
FIELDS = ['service_id', 'name', 'duration_min', 'price', 'available_slot']
with (ROOT / 'inputs/practice-data(3).csv').open(newline='', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    assert reader.fieldnames == FIELDS
    rows = []
    for row in reader:
        assert all(row[key] != '' for key in FIELDS), 'Missing field; no imputation'
        row['duration_min'] = int(row['duration_min'])
        row['price'] = int(row['price'])
        assert row['duration_min'] > 0 and row['price'] >= 0
        assert time.fromisoformat(row['available_slot']).strftime('%H:%M') == row['available_slot']
        rows.append(row)
assert len(rows) == 24 and all(n == 1 for n in Counter(r['service_id'] for r in rows).values())
assert rows == json.loads((ROOT / 'inputs/mock-input(3).json').read_text()), 'CSV and mock JSON mismatch'
(ROOT / 'data/services.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
print('24 records, 5 fields, unique IDs; supplied CSV and mock JSON match exactly. Working JSON generated.')
