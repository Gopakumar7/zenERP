
import os
import sys
import requests

# We need to run the server first, but assuming it's running on port 8000
URL = "http://127.0.0.1:8000/chatbot/api/"

try:
    # Need session for CSRF?
    # Simple post first to see what we get.
    response = requests.post(URL, json={'query': 'test'})
    
    print(f"Status Code: {response.status_code}")
    print(f"Content-Type: {response.headers.get('Content-Type')}")
    print("--- Body Start ---")
    print(response.text[:1000])
    print("--- Body End ---")

except Exception as e:
    print(f"Error: {e}")
