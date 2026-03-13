import re
with open('pr_add.html', 'r', encoding='utf-8') as f:
    html = f.read()

# find tr id=lines-empty
match = re.search(r'<tr[^>]*id="lines-empty"[^>]*>.*?</tr>', html, re.DOTALL)
if match:
    row_html = match.group(0)
    print('Found lines-empty row!')
    print('Includes select elements:', 'select' in row_html)
    selects = re.findall(r'<select[^>]*id="([^"]*)"[^>]*>', row_html)
    print('Select IDs:', selects)
else:
    print('NO lines-empty row found!')
