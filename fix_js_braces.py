#!/usr/bin/env python3
"""Fix JavaScript braces in COS_OVERSEND_UNDERSPEND_ANALYZER.py"""

import re

file_path = 'COS_OVERSEND_UNDERSPEND_ANALYZER.py'

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Find the JavaScript section (starts after "Close f-string before script tag" comment)
start_marker = '# Close f-string before script tag'
start_idx = content.find(start_marker)
if start_idx == -1:
    print("Could not find start marker")
    exit(1)

# Find the script tag start
script_start = content.find('html_content += """', start_idx)
if script_start == -1:
    print("Could not find script start")
    exit(1)

# Find the closing triple quote for the JavaScript section
script_content_start = script_start + len('html_content += """')
script_content_end = content.find('"""', script_content_start)
if script_content_end == -1:
    print("Could not find script end")
    exit(1)

# Extract the JavaScript section
before_js = content[:script_content_start]
js_section = content[script_content_start:script_content_end]
after_js = content[script_content_end:]

# Replace doubled braces with single braces in JavaScript
# But be careful - we need to avoid replacing the actual Python string interpolation
# Since this is a regular string (not f-string), all {{ should become {
fixed_js = js_section.replace('{{', '{').replace('}}', '}')

# But we need to preserve the Python variable interpolation:
# """ + json.dumps(brand_data_json_escaped) + """
# So if there's a line like: const brandDataJsonString = """ + json.dumps(...) + """;
# We need to make sure it stays as is (it's already correct)

# Reconstruct the file
fixed_content = before_js + fixed_js + after_js

# Write back
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(fixed_content)

print(f"Fixed braces in JavaScript section (lines approximately {content[:script_content_start].count(chr(10))} to {content[:script_content_end].count(chr(10))})")
print(f"Replaced {js_section.count('{{')} instances of '{{' with '{'")
print(f"Replaced {js_section.count('}}')} instances of '}}' with '}'")
