import os
import re
from pathlib import Path

def replace_fontawesome_links(directory):
    pattern = re.compile(r'https://cdnjs\.cloudflare\.com/ajax/libs/font-awesome/[0-9\.]+/css/all\.min\.css')
    replacement = '/static/css/fontawesome.min.css'
    
    count = 0
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith('.html'):
                filepath = os.path.join(root, file)
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                new_content, subs = pattern.subn(replacement, content)
                if subs > 0:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.write(new_content)
                    print(f"Updated {filepath} ({subs} replacements)")
                    count += 1
    
    return count

if __name__ == "__main__":
    src_dir = Path(__file__).resolve().parent
    total = replace_fontawesome_links(src_dir)
    print(f"Total files updated: {total}")
