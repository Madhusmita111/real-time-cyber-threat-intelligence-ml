import os
import json
import requests
import psycopg2
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Load DB credentials --------------------
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

# Load OTX API key -----------------------
OTX_KEY = os.getenv("OTX_KEY")

API_URL = "https://otx.alienvault.com/api/v1/indicators/export"
headers = {"X-OTX-API-KEY": OTX_KEY}

print("Fetching OTX...")
response = requests.get(API_URL, headers=headers)
print("Status:", response.status_code)

if response.status_code != 200:
    print("Failed to fetch OTX data!")
    exit()

lines = response.text.split("\n")

entries = []
for line in lines:
    line = line.strip()
    if line:
        try:
            entries.append(json.loads(line))
        except Exception:
            pass  # skip malformed lines

print("Extracted:", len(entries))

# Connect to PostgreSQL -----------------------
conn = psycopg2.connect(
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASS,
    host=DB_HOST,
    port=DB_PORT
)
cursor = conn.cursor()

inserted = 0

for e in entries:

    indicator = e.get("indicator")
    indicator_type = e.get("type")
    threat = e.get("threat", None)
    tags = ",".join(e.get("tags", [])) if isinstance(e.get("tags"), list) else None

    cursor.execute(
        """
        INSERT INTO threat_data (source, indicator, indicator_type, threat, tags, raw_json, fetched_at)
        VALUES (%s, %s, %s, %s, %s, %s, NOW())
        """,
        (
            "OTX",
            indicator,
            indicator_type,
            threat,
            tags,
            json.dumps(e)
        )
    )

    inserted += 1

conn.commit()
cursor.close()
conn.close()

print("Inserted:", inserted)
