import logging
import os
import sys
from datetime import datetime

import pyodbc
from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv

BACKUP_DIR_IN_CONTAINER = "/var/opt/mssql/backup"  
BACKUP_DIR = "backups"                             
BLOB_CONTAINER = "sql-backups"

# Adding logging to file and console, with timestamps
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler("backup.log"), logging.StreamHandler()],
)
log = logging.getLogger(__name__)
logging.getLogger("azure").setLevel(logging.WARNING) 


def run_backup(bak_name):
    conn = pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.getenv('SQL_SERVER')};"
        "UID=sa;"
        f"PWD={os.getenv('SA_PASSWORD')};"
        "TrustServerCertificate=yes;",
        autocommit=True,  # BACKUP can't run inside a transaction
    )
    cur = conn.cursor()
    # path inside the container, same folder as ./backups
    cur.execute(f"BACKUP DATABASE ZorgDB TO DISK = '{BACKUP_DIR_IN_CONTAINER}/{bak_name}' WITH CHECKSUM")
    # read all progress messages so code only continues when the backup is done
    while cur.nextset():
        pass
    conn.close()

def upload(bak_path, bak_name):
    blob_service = BlobServiceClient.from_connection_string(os.getenv("AZURE_STORAGE_CONNECTION_STRING"))
    container = blob_service.get_container_client(BLOB_CONTAINER)
    try:
        container.create_container()
    except ResourceExistsError:
        pass  # container already exists, fine

    with open(bak_path, "rb") as f:
        container.upload_blob(name=bak_name, data=f, overwrite=False)  # Not replacing an old backup


def main():
    load_dotenv()
    # date and time in the name so file names never repeat
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_name = f"ZorgDB_{timestamp}.bak"
    bak_path = os.path.join(BACKUP_DIR, bak_name)
    log.info("Backup started: %s", bak_name)
    try:
        run_backup(bak_name)
        size = os.path.getsize(bak_path)
        upload(bak_path, bak_name)
    except Exception as e:
        log.error("Backup FAILED: %s", e)
        sys.exit(1) 

    log.info("Backup finished: %s/%s, %d bytes", BLOB_CONTAINER, bak_name, size)

if __name__ == "__main__":
    main()