import os

root_dir = r"c:\Users\krgop\Documents\ERP-Modules\src"
search_term = "Pagination"

print(f"Searching for '{search_term}' in {root_dir}...")

for root, dirs, files in os.walk(root_dir):
    for file in files:
        if file.endswith(('.py', '.html', '.css', '.js')):
            path = os.path.join(root, file)
            try:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    for i, line in enumerate(f):
                        if search_term.lower() in line.lower():
                            print(f"Found in {path}:{i+1}")
                            print(line.strip()[:200])
            except Exception as e:
                print(f"Could not read {path}: {e}")
print("Done.")
