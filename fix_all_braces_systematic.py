#!/usr/bin/env python3
"""Fix ALL doubled braces in JavaScript section"""

file_path = 'COS_OVERSEND_UNDERSPEND_ANALYZER.py'

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Find JavaScript section boundaries
js_start_marker = '# Close f-string before script tag'
js_start = content.find(js_start_marker)
if js_start == -1:
    print("Could not find JavaScript section start marker")
    exit(1)

# Find the html_content += """ line after the marker
script_string_start = content.find('html_content += """', js_start)
if script_string_start == -1:
    print("Could not find script string start")
    exit(1)

# Find the closing """ for the JavaScript section (before </html>)
script_content_start = script_string_start + len('html_content += """')
script_content_end = content.find('</html>', script_content_start)
if script_content_end == -1:
    print("Could not find </html> tag")
    exit(1)

# Find the closing """ before </html>
closing_quote_pos = content.rfind('"""', script_content_start, script_content_end)
if closing_quote_pos == -1:
    print("Could not find closing triple quote")
    exit(1)

# Extract JavaScript section
before_js = content[:script_content_start]
js_section = content[script_content_start:closing_quote_pos]
after_js = content[closing_quote_pos:]

# Replace doubled braces, but preserve Python string concatenation lines
lines = js_section.split('\n')
fixed_lines = []
for line in lines:
    # Skip lines with Python string concatenation - they're already correct
    if '""" +' in line or '+ """' in line or 'json.dumps' in line:
        fixed_lines.append(line)
    else:
        # Replace doubled braces with single braces
        fixed_line = line.replace('{{', '{').replace('}}', '}')
        fixed_lines.append(fixed_line)

fixed_js = '\n'.join(fixed_lines)

# Count changes
original_braces = js_section.count('{{') + js_section.count('}}')
fixed_braces = fixed_js.count('{{') + fixed_js.count('}}')
changed = original_braces - fixed_braces

# Reconstruct file
fixed_content = before_js + fixed_js + after_js

# Write back
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(fixed_content)

print(f"Fixed {changed} doubled braces in JavaScript section")
print(f"Section: lines approximately {content[:script_content_start].count(chr(10)) + 1} to {content[:closing_quote_pos].count(chr(10)) + 1}")
