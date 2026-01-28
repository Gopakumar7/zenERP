import sqlite3
import os

db_path = r'c:\Users\krgop\Documents\MindZen\mindzenerp\src\db_v2.sqlite3'

if not os.path.exists(db_path):
    print(f"Error: Database not found at {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'django_%' AND name NOT LIKE 'auth_%' AND name NOT LIKE 'sqlite_%';")
tables = cursor.fetchall()

print(f"Database: {os.path.basename(db_path)}")
print("-" * 30)

for table in tables:
    table_name = table[0]
    print(f"\nTable: {table_name}")
    
    # Get columns for each table
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    
    # Print columns (cid, name, type, notnull, dflt_value, pk)
    # We just want name and type usually
    for col in columns:
        print(f"  - {col[1]} ({col[2]})")

conn.close()
