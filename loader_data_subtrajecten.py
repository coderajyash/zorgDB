import csv
import os
import re
import sys
from collections import Counter
from datetime import datetime

from dotenv import load_dotenv
import pyodbc

COLUMNS = [
    "subtraject_id", "patient_pseudo_id", "patient_leeftijd", "patient_geslacht", "agb_code", "zorginstelling", "zorginstelling_city", "zorginstelling_type",
    "specialisme_code", "diagnose_code", "zorgproduct_code", "begindatum", "einddatum", "declaratiebedrag",
]

HOSPITAL_TYPES = ["General hospital", "University hospital", "Clinic"]
MAX_BIGINT = 2**63 - 1

FIND_ROW = "SELECT 1 FROM dbo.Subtrajecten WHERE subtraject_id = ?"

# inserts a new row
INSERT_ROW = """
INSERT INTO dbo.Subtrajecten (
    subtraject_id, patient_pseudo_id, patient_leeftijd, patient_geslacht,
    agb_code, zorginstelling, zorginstelling_city, zorginstelling_type,
    specialisme_code, diagnose_code, zorgproduct_code,
    begindatum, einddatum, declaratiebedrag, source_file)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""
# updates an existing row if any of the values are different, otherwise does nothing
UPDATE_ROW = """
UPDATE t
SET t.patient_pseudo_id = s.patient_pseudo_id, t.patient_leeftijd = s.patient_leeftijd,
    t.patient_geslacht = s.patient_geslacht, t.agb_code = s.agb_code,
    t.zorginstelling = s.zorginstelling, t.zorginstelling_city = s.zorginstelling_city,
    t.zorginstelling_type = s.zorginstelling_type, t.specialisme_code = s.specialisme_code,
    t.diagnose_code = s.diagnose_code, t.zorgproduct_code = s.zorgproduct_code,
    t.begindatum = s.begindatum, t.einddatum = s.einddatum,
    t.declaratiebedrag = s.declaratiebedrag, t.source_file = s.source_file,
    t.updated_at = SYSUTCDATETIME()
FROM dbo.Subtrajecten AS t
JOIN (SELECT ? AS subtraject_id, ? AS patient_pseudo_id, ? AS patient_leeftijd, ? AS patient_geslacht,
             ? AS agb_code, ? AS zorginstelling, ? AS zorginstelling_city, ? AS zorginstelling_type,
             ? AS specialisme_code, ? AS diagnose_code, ? AS zorgproduct_code,
             ? AS begindatum, ? AS einddatum, ? AS declaratiebedrag, ? AS source_file) AS s
    ON t.subtraject_id = s.subtraject_id
WHERE t.patient_pseudo_id <> s.patient_pseudo_id OR t.patient_leeftijd <> s.patient_leeftijd
   OR t.patient_geslacht <> s.patient_geslacht OR t.agb_code <> s.agb_code
   OR t.zorginstelling <> s.zorginstelling OR t.zorginstelling_city <> s.zorginstelling_city
   OR t.zorginstelling_type <> s.zorginstelling_type OR t.specialisme_code <> s.specialisme_code
   OR t.diagnose_code <> s.diagnose_code OR t.zorgproduct_code <> s.zorgproduct_code
   OR t.begindatum <> s.begindatum OR t.einddatum <> s.einddatum
   OR t.declaratiebedrag <> s.declaratiebedrag
"""

# inserts a row into the reject table with the reason why it was rejected
INSERT_REJECT = """
INSERT INTO dbo.Subtrajecten_Rejected (source_file, line_number, raw_line, reason)
VALUES (?, ?, ?, ?)
"""

def connect():
    load_dotenv()
    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.getenv('SQL_SERVER')};"
        "DATABASE=ZorgDB;"
        "UID=sa;"
        f"PWD={os.getenv('SA_PASSWORD')};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str)

# must be YYYY-MM-DD and a real date (eg: no 30 Feb)
def is_date(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False

# returns a list of problems, empty list = valid row
def check_row(row):
    errors = []
    for col in COLUMNS:
        if row[col] == "":
            errors.append(f"{col} is empty")
    # stop here if something is empty, the other checks would fail anyway (eg: regex on empty string)
    if errors:
        return errors
    # check each column's format and value range against the requirements in the column constraionts
    if not re.fullmatch(r"[0-9]+", row["subtraject_id"]) or int(row["subtraject_id"]) > MAX_BIGINT:
        errors.append("subtraject_id is not a valid whole number")
    if not re.fullmatch(r"P[0-9]{7}", row["patient_pseudo_id"]):
        errors.append("patient_pseudo_id must be P followed by 7 digits")
    if not re.fullmatch(r"[0-9]{1,3}", row["patient_leeftijd"]) or int(row["patient_leeftijd"]) > 120:
        errors.append("patient_leeftijd must be between 0 and 120")
    if row["patient_geslacht"] not in ["M", "V", "X"]:
        errors.append("patient_geslacht must be M, V or X")
    if not re.fullmatch(r"[0-9]{8}", row["agb_code"]):
        errors.append("agb_code must be exactly 8 digits")
    if len(row["zorginstelling"]) > 100:
        errors.append("zorginstelling is longer than 100 characters")
    if len(row["zorginstelling_city"]) > 60:
        errors.append("zorginstelling_city is longer than 60 characters")
    if row["zorginstelling_type"] not in HOSPITAL_TYPES:
        errors.append("zorginstelling_type is not one of the allowed types")
    if not re.fullmatch(r"[0-9]{4}", row["specialisme_code"]):
        errors.append("specialisme_code must be 4 digits")
    if len(row["diagnose_code"]) > 4:
        errors.append("diagnose_code is longer than 4 characters")
    if not re.fullmatch(r"[0-9]{9}", row["zorgproduct_code"]):
        errors.append("zorgproduct_code must be 9 digits")
    begin_date = is_date(row["begindatum"])
    end_date = is_date(row["einddatum"])
    if not begin_date:
        errors.append("begindatum is not a valid YYYY-MM-DD date")
    if not end_date:
        errors.append("einddatum is not a valid YYYY-MM-DD date")
    if begin_date and end_date and row["einddatum"] < row["begindatum"]:
        errors.append("einddatum is before begindatum")
    if not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,2})?", row["declaratiebedrag"]):
        errors.append("declaratiebedrag must be 0 or more with a dot as decimal separator")
    return errors

def main():
    if len(sys.argv) != 2:
        print("Usage: python loader_data_subtrajecten.py data/subtrajecten.csv")
        sys.exit(1)
    path = sys.argv[1]
    good_rows = [] 
    bad_rows = []    
    file_name = os.path.basename(path)
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = [name.replace("\\", "").strip() for name in next(reader)]
        if header != COLUMNS:
            print("The header does not match the expected columns:", header)
            sys.exit(1)

        for values in reader:
            line_number = reader.line_num
            # skip empty lines
            if not any(value.strip() for value in values):
                continue

            raw_line = ",".join(values)
            if len(values) != len(COLUMNS):
                bad_rows.append((line_number, raw_line, f"expected 14 values, found {len(values)}"))
                continue

            row = dict(zip(COLUMNS, [value.strip() for value in values]))
            errors = check_row(row)
            if errors:
                bad_rows.append((line_number, raw_line, "; ".join(errors)))
            else:
                good_rows.append((line_number, raw_line, row))
    # same ID twice with different data: can't tell which is right, so reject both
    id_counts = Counter(row["subtraject_id"] for _, _, row in good_rows)
    rows_to_load = []
    for line_number, raw_line, row in good_rows:
        if id_counts[row["subtraject_id"]] > 1:
            bad_rows.append((line_number, raw_line, "subtraject_id appears more than once in the file"))
        else:
            rows_to_load.append(row)

    conn = connect()
    cursor = conn.cursor()
    # insert the valid rows into the table, and the rejected rows into the reject table
    inserted = updated = unchanged = 0
    for row in rows_to_load:
        values = [row[col] for col in COLUMNS] + [file_name] 
        cursor.execute(FIND_ROW, row["subtraject_id"])
        if cursor.fetchone() is None:
            cursor.execute(INSERT_ROW, values)
            inserted += 1
        else:
            cursor.execute(UPDATE_ROW, values)
            if cursor.rowcount == 1:   # 1 if a value changed, 0 if the row was already the same
                updated += 1
            else:
                unchanged += 1

    for line_number, raw_line, reason in bad_rows:
        cursor.execute(INSERT_REJECT, file_name, line_number, raw_line, reason)

    conn.commit()   # rows and rejects are saved together, or not at all
    conn.close()


    print(f"Valid rows: {len(rows_to_load)} (inserted: {inserted}, updated: {updated}, unchanged: {unchanged})")
    print(f"Rejected: {len(bad_rows)}")
    for line_number, _, reason in sorted(bad_rows):
        print(f"line {line_number}: {reason}")


if __name__ == "__main__":
    main()