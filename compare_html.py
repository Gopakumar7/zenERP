import re
with open('po_add.html', 'r', encoding='utf-8') as f: po = f.read()
with open('inv_add.html', 'r', encoding='utf-8') as f: inv = f.read()

po_match = re.search(r'<tr[^>]*id="[^"]*empty"[^>]*>.*?</tr>', po, re.DOTALL)
inv_match = re.search(r'<tr[^>]*id="[^"]*empty"[^>]*>.*?</tr>', inv, re.DOTALL)

print('PO Empty ID:', re.search(r'id="([^"]*)"', po_match.group(0)).group(1))
print('PO Prefix in Select:', re.search(r'name="([^"]*product[^"]*)"', po_match.group(0)).group(1))

print('---------')
print('INV Empty ID:', re.search(r'id="([^"]*)"', inv_match.group(0)).group(1))
print('INV Prefix in Select:', re.search(r'name="([^"]*product[^"]*)"', inv_match.group(0)).group(1))
