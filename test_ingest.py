import requests
import json
import time

def test_ingest():
    url = "http://localhost:8000/api/v1/signals/ingest"
    payload = {
        "source_type": "SOCIAL",
        "raw_data": {"text": "Massive fire reported near downtown metro station. Multiple fire engines arriving."},
        "location": {"lat": 34.0522, "lon": -118.2437},
        "received_at": None
    }
    
    print("Sending signal for ingestion...")
    response = requests.post(url, json=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 202:
        trace_id = response.json()["trace_id"]
        print(f"\nMonitoring pipeline for Trace ID: {trace_id}")
        
        # In a real scenario, we'd check the audit trace in the DB, 
        # but for now, we'll just wait and see if logs show success.
        # Let's wait a bit for the background task to run.
        time.sleep(15)
        print("\nCheck backend logs for pipeline progress.")

if __name__ == "__main__":
    test_ingest()
