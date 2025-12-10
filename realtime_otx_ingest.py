import os
import time
import json
import requests
import psycopg2
from psycopg2.extras import Json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

OTX_KEY = os.getenv("OTX_KEY")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

API_URL = "https://otx.alienvault.com/api/v1/pulses/subscribed"
HEADERS = {"X-OTX-API-KEY": OTX_KEY}

# ---------------- DATABASE CONNECTION ----------------
conn = psycopg2.connect(
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASS,
    host=DB_HOST,
    port=DB_PORT
)
cursor = conn.cursor()


# ---------------- INSERT INDICATORS ----------------
def save_indicators(pulse):
    indicators = pulse.get("indicators", [])

    for ind in indicators:
        try:
            cursor.execute("""
                INSERT INTO otx_indicators
                (pulse_id, pulse_name, indicator, indicator_type,
                description, tags, malware_families, created, raw_json)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (indicator, pulse_id) DO NOTHING
            """, (
                pulse.get("id"),
                pulse.get("name"),
                ind.get("indicator"),
                ind.get("type"),
                ind.get("description"),
                ",".join(pulse.get("tags", [])),
                ",".join(pulse.get("malware_families", [])),
                pulse.get("created"),
                Json(ind)
            ))
        except Exception as e:
            print("Insert error:", e)
            conn.rollback()  # IMPORTANT: Reset failed transaction


# ---------------- FETCH OTX DATA ----------------
def fetch_otx():
    print("Fetching OTX real-time updates...")

    next_url = API_URL
    total_inserted = 0

    while next_url:
        response = requests.get(next_url, headers=HEADERS)
        print("Status:", response.status_code)

        if response.status_code != 200:
            print("API Error:", response.text)
            return total_inserted

        data = response.json()
        pulses = data.get("results", [])

        # Insert all pulses
        for pulse in pulses:
            save_indicators(pulse)
            total_inserted += 1

        conn.commit()
        print(f"Inserted so far: {total_inserted}")

        # Pagination
        next_url = data.get("next")

    return total_inserted


# ---------------- MAIN LOOP ----------------
if __name__ == "__main__":
    while True:
        try:
            count = fetch_otx()
            print(f"Batch inserted: {count}")
            print("Waiting 60 seconds...\n")
            time.sleep(60)

        except KeyboardInterrupt:
            print("Stopped by user.")
            break

        except Exception as e:
            print("Runtime Error:", e)
            conn.rollback()
            time.sleep(10)

