import os

file_path = r'c:\Users\krgop\Documents\ERP-Modules\src\sales\templates\admin\sales\invoice\invoice_change_form_v2.html'

if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Target exact string with spaces
    target = '{{ erp_tax_data |default: "{}" | safe }}'
    # Replacement string without spaces
    replacement = '{{ erp_tax_data|default:"{}"|safe }}'
    
    if target in content:
        new_content = content.replace(target, replacement)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Successfully fixed {file_path}")
    else:
        # Check for variations
        print("Target string not found exactly. Current line 9 is likely:")
        lines = content.splitlines()
        if len(lines) >= 9:
            print(f"'{lines[8]}'")
else:
    print(f"File not found: {file_path}")
