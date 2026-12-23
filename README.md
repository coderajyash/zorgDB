# ZorgDB Backup and Load Flow

Local backup-and-load workflow for a healthcare dataset. SQL Server and Azurite run in Docker.
The load script loads subtrajecten.csv into ZorgDB (Part C). The backup script takes a full
backup and uploads it to Blob Storage (Part B).

## Requirements

- Docker Desktop
- Python 3+
- Microsoft ODBC Driver 18 for SQL Server and sqlcmd

## How to run

1. Copy .env.example to .env and set your own SA_PASSWORD.
2. Start the containers: docker compose up -d
3. Wait until SQL Server is ready: docker compose logs sqlserver | grep "ready for client"
4. Create the database and tables: sqlcmd -S 127.0.0.1 -U sa -C -i sql/create_tables.sql
5. Set up Python: python3 -m venv .venv, then source .venv/bin/activate, then pip install -r requirements.txt
6. Load the data: python loader_data_subtrajecten.py data/subtrajecten.csv
7. Take the backup: python backup_zorgdbTable.py

Use 127.0.0.1, not localhost: on my Mac localhost went to IPv6 and timed out.

The load prints 40 valid rows and 10 rejected, with the line and reason for each reject.
A second run adds no new rows (SELECT COUNT(*) FROM dbo.Subtrajecten stays at 40).
The rejects table grows by 10 on every run. That's intended: each run logs its own rejects.

The backup writes a file like backups/ZorgDB_20261218_171749.bak, uploads it to the sql-backups
container and logs start, end and size to backup.log. It exits with code 1 if anything fails.

## Decisions

- Fixed image versions, ports bound to 127.0.0.1, password only in .env (not in Git).
- Every column rule from the brief is checked in Python, so each reject gets a clear reason.
  The table also has a primary key and CHECK constraints as a safety net.
- Rejects go to dbo.Subtrajecten_Rejected with file, line, raw line, reason and time.
- INSERT ... WHERE NOT EXISTS on subtraject_id keeps a second run free of duplicates.
  Rows and rejects are committed together at the end.
- Backup names contain date and time and the upload uses overwrite=False, so backups never
  replace each other.
- SQL Server can only back up to disk here, so it writes to the backups folder and Python uploads the file.

## Assumptions

- ID 100003 appears twice with different data, so both rows are rejected.
- - A row whose ID is already in the table is updated if any value differs, and left as it is otherwise. An update must pass the same checks as a new row; a rejected row never changes the table. The latest file loaded wins.
- Future dates are accepted; the brief has no rule against them.
- Empty lines are skipped and the backslashes in the CSV header are removed.

## Possible Next Steps

- Separate SQL logins with only the rights each script needs, instead of sa.
- A health check so the database is created automatically on startup.
- Unit tests for the row checks, and a test against a real database in CI.
- In Azure: Key Vault for secrets, a real TLS certificate and BACKUP TO URL.

## Use of AI

I used an AI assistant for boilerplate codes: the compose file, connection strings, the Azure upload
calls and some of the regex patterns for the column checks.
