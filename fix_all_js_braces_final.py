#!/usr/bin/env python3
"""Fix ALL doubled braces in JavaScript section - FINAL VERSION"""

import re

file_path = 'COS_OVERSEND_UNDERSPEND_ANALYZER.py'

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Find JavaScript section boundaries
js_start_marker = '# Close f-string before script tag'
js_start = content.find(js_start_marker)
if js_start == -1:
    print("ERROR: Could not find JavaScript section start marker")
    exit(1)

# Find the html_content += """ line after the marker (JavaScript section)
script_string_start = content.find('html_content += """', js_start)
if script_string_start == -1:
    print("ERROR: Could not find script string start")
    exit(1)

# Find the closing """ for the JavaScript section (before </html>)
script_content_start = script_string_start + len('html_content += """')
script_content_end = content.find('</html>', script_content_start)
if script_content_end == -1:
    print("ERROR: Could not find </html> tag")
    exit(1)

# Find the closing """ before </html>
closing_quote_pos = content.rfind('"""', script_content_start, script_content_end)
if closing_quote_pos == -1:
    print("ERROR: Could not find closing triple quote")
    exit(1)

# Extract JavaScript section
before_js = content[:script_content_start]
js_section = content[script_content_start:closing_quote_pos]
after_js = content[closing_quote_pos:]

# Count original braces
original_double_open = js_section.count('{{')
original_double_close = js_section.count('}}')

# Replace doubled braces with single braces
# But preserve Python string concatenation lines (""" + ... + """)
# Also fix JavaScript template literals: ${{var}} -> ${var}
lines = js_section.split('\n')
fixed_lines = []
for line in lines:
    # Skip lines with Python string concatenation - they're already correct
    if '""" +' in line or '+ """' in line or 'json.dumps' in line:
        fixed_lines.append(line)
    else:
        # Replace doubled braces with single braces
        # First fix JavaScript template literals: ${{var}} -> ${var}
        fixed_line = line.replace('${{', '${').replace('}}', '}')
        # Then fix any remaining doubled braces
        fixed_line = fixed_line.replace('{{', '{')
        fixed_lines.append(fixed_line)

fixed_js = '\n'.join(fixed_lines)

# Count fixed braces
fixed_double_open = fixed_js.count('{{')
fixed_double_close = fixed_js.count('}}')
changed = (original_double_open + original_double_close) - (fixed_double_open + fixed_double_close)

# Reconstruct file
fixed_content = before_js + fixed_js + after_js

# Write back
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(fixed_content)

print(f"Fixed {changed} doubled braces in JavaScript section")
print(f"  Original: {original_double_open} {{ and {original_double_close} }}")
print(f"  Fixed: {fixed_double_open} {{ and {fixed_double_close} }}")
print("Done!")
