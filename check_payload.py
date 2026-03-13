import re
with open('pr_add.html', 'r', encoding='utf-8') as f:
    html = f.read()

match = re.search(r'data-inline-formset=\'(.*?)\'', html)
if not match:
    match = re.search(r'data-inline-formset=\"(.*?)\"', html)

if match:
    # use html unescape
    import html as html_lib
    import json
    data = html_lib.unescape(match.group(1))
    print('Payload:', data)
    print('Is valid JSON?', json.loads(data) is not None)
else:
    print('NOT FOUND')
