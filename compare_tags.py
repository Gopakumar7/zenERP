import re
with open('po_add.html', 'r', encoding='utf-8') as f: po = f.read()
with open('inv_add.html', 'r', encoding='utf-8') as f: inv = f.read()

po_match = re.search(r'<tr[^>]*id="[^"]*empty"[^>]*>.*?</tr>', po, re.DOTALL)
inv_match = re.search(r'<tr[^>]*id="[^"]*empty"[^>]*>.*?</tr>', inv, re.DOTALL)

po_tags = re.findall(r'<([a-zA-Z0-9]+)[^>]*>', po_match.group(0))
inv_tags = re.findall(r'<([a-zA-Z0-9]+)[^>]*>', inv_match.group(0))

print('PO unique tags:', set(po_tags) - set(inv_tags))
print('INV unique tags:', set(inv_tags) - set(po_tags))
