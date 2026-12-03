import os

# Configure Git credentials
!git config --global user.name "Colab Agent"
!git config --global user.email "agent@colab.google.com"

# Ensure we are in the repository directory
if os.path.basename(os.getcwd()) != 'civicpulse-phase1' and os.path.exists('civicpulse-phase1'):
    os.chdir('civicpulse-phase1')

print("Current Directory:", os.getcwd())

# Create tests directory inside repo
os.makedirs('tests', exist_ok=True)

test_code = """import pytest
import duckdb
from load_month import process_file

def test_repeat_load_idempotency():
    db_path = 'vuvl_warehouse.db'
    csv_file = '/content/extracted_dockets/VUVL_dockets_2025_11.csv'
    
    # Open the connection object and pass it to process_file with record_run=False
    con = duckdb.connect(db_path)
    process_file(csv_file, con, record_run=False)
    
    clean_count_1 = con.execute("SELECT COUNT(*) FROM clean_dockets").fetchone()[0]
    reject_count_1 = con.execute("SELECT COUNT(*) FROM rejects").fetchone()[0]
    print(f"First Run - clean_dockets: {clean_count_1}, rejects: {reject_count_1}")
    
    # Run process_file a second time on the same connection
    process_file(csv_file, con, record_run=False)
    
    clean_count_2 = con.execute("SELECT COUNT(*) FROM clean_dockets").fetchone()[0]
    reject_count_2 = con.execute("SELECT COUNT(*) FROM rejects").fetchone()[0]
    print(f"Second Run - clean_dockets: {clean_count_2}, rejects: {reject_count_2}")
    con.close()
    
    # Assert counts remain identical
    assert clean_count_1 == clean_count_2
    assert reject_count_1 == reject_count_2
"""

with open('tests/test_repeat_load.py', 'w') as f:
    f.write(test_code)

# Run pytest to confirm passing test
print("\nRunning pytest inside repository...")
!PYTHONPATH=. pytest tests/test_repeat_load.py -s

# Stage, commit, and push changes
print("\nStaging and pushing changes to GitHub...")
!git add tests/test_repeat_load.py
!git commit --allow-empty -m "Fix test_repeat_load.py to use record_run=False"
!git push origin main
