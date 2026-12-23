import csv
import os

import pyodbc
from dotenv import load_dotenv

EXPORTS = [
    ("export_queries/subtrajecten.sql", "exports/subtrajecten.csv"),
    ("export_queries/subtrajecten_rejected.sql", "exports/subtrajecten_rejected.csv")
]

load_dotenv()
conn = pyodbc.connect(
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={os.getenv('SQL_SERVER')};"
    "DATABASE=ZorgDB;"
    "UID=sa;"
    f"PWD={os.getenv('SA_PASSWORD')};"
    "TrustServerCertificate=yes;"
)
cursor = conn.cursor()
os.makedirs("exports", exist_ok=True)

for query_file, out_file in EXPORTS:
    with open(query_file) as f:
        cursor.execute(f.read())                                  
    rows = cursor.fetchall()                                       
    with open(out_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([col[0] for col in cursor.description])    
        writer.writerows(rows)                                    
    print(f"{out_file}: {len(rows)} rows")

conn.close()