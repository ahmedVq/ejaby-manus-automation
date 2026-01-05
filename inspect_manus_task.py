
import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()

api_key = os.environ.get("MANUS_API_KEY")
task_id = "S8WF78YwqcLanaQBF5L25E"
base_url = "https://api.manus.ai/v1"

headers = {
    "API_KEY": api_key,
    "Content-Type": "application/json"
}

url = f"{base_url}/tasks/{task_id}"

print(f"Checking task {task_id}...")
response = requests.get(url, headers=headers)

if response.status_code == 200:
    data = response.json()
    print(json.dumps(data, indent=2))
else:
    print(f"Error: {response.status_code}")
    print(response.text)
