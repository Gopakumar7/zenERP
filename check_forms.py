import re
with open('po_add.html', 'r', encoding='utf-8') as f: po = f.read()

match = re.search(r'<input[^>]*name="([^"]*TOTAL_FORMS)"[^>]*>', po)
if match:
    # also print the value
    match2 = re.search(r'value="([^"]*)"', match.group(0))
    val = match2.group(1) if match2 else 'NO VALUE'
    print('PO TOTAL_FORMS:', match.group(0), 'VALUE:', val)
else:
    print('PO TOTAL_FORMS NOT FOUND')
    
with open('inv_add.html', 'r', encoding='utf-8') as f: inv = f.read()
match = re.search(r'<input[^>]*name="([^"]*TOTAL_FORMS)"[^>]*>', inv)
if match:
    match2 = re.search(r'value="([^"]*)"', match.group(0))
    val = match2.group(1) if match2 else 'NO VALUE'
    print('INV TOTAL_FORMS:', match.group(0), 'VALUE:', val)
else:
    print('INV TOTAL_FORMS NOT FOUND')
