import os
import requests
from pathlib import Path

# Define paths
BASE_DIR = Path(__file__).resolve().parent / "mindzen_erp"
STATIC_DIR = BASE_DIR / "static"
JS_DIR = STATIC_DIR / "js"
CSS_DIR = STATIC_DIR / "css"

FONTS_DIR = STATIC_DIR / "webfonts"

# Ensure directories exist
JS_DIR.mkdir(parents=True, exist_ok=True)
CSS_DIR.mkdir(parents=True, exist_ok=True)
FONTS_DIR.mkdir(parents=True, exist_ok=True)

resources = [
    {
        "url": "https://cdnjs.cloudflare.com/ajax/libs/tailwindcss/2.2.19/tailwind.min.css",
        "path": CSS_DIR / "tailwind.min.css",
        "name": "Tailwind CSS (Static v2)"
    },
    {
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css",
        "path": CSS_DIR / "fontawesome.min.css",
        "name": "FontAwesome CSS"
    },
    # Webfonts required by FontAwesome
    {
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/webfonts/fa-solid-900.woff2",
        "path": FONTS_DIR / "fa-solid-900.woff2",
        "name": "FontAwesome Solid WOFF2"
    },
    {
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/webfonts/fa-solid-900.ttf",
        "path": FONTS_DIR / "fa-solid-900.ttf",
        "name": "FontAwesome Solid TTF"
    },
    {
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/webfonts/fa-brands-400.woff2",
        "path": FONTS_DIR / "fa-brands-400.woff2",
        "name": "FontAwesome Brands WOFF2"
    },
    {
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/webfonts/fa-brands-400.ttf",
        "path": FONTS_DIR / "fa-brands-400.ttf",
        "name": "FontAwesome Brands TTF"
    },
    {
        "url": "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/3.9.1/chart.min.js",
        "path": JS_DIR / "chart.min.js",
        "name": "Chart.js v3"
    }
]

def download_file(url, path, name):
    print(f"Downloading {name}...")
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        with open(path, "wb") as f:
            f.write(response.content)
        print(f"✅ Saved to {path}")
        return True
    except Exception as e:
        print(f"❌ Failed to download {name}: {e}")
        return False

def main():
    print("Starting download of static assets...")
    success_count = 0
    for res in resources:
        if download_file(res["url"], res["path"], res["name"]):
            success_count += 1
    
    if success_count == len(resources):
        print("\nAll assets downloaded successfully!")
        print("Please tell the AI agent: 'Assets downloaded successfully'")
    else:
        print("\nSome downloads failed. Check your internet connection.")

if __name__ == "__main__":
    main()
