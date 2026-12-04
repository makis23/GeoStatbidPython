#!/usr/bin/env python3
"""Bulk fix all doubled braces in JavaScript section"""

file_path = 'COS_OVERSEND_UNDERSPEND_ANALYZER.py'

with open(file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the JavaScript section
js_start = None
js_end = None

for i, line in enumerate(lines):
    if '# Close f-string before script tag' in line:
        # Find the next html_content += """ line (JavaScript section)
        for j in range(i, min(i + 5, len(lines))):
            if 'html_content += """' in lines[j]:
                js_start = j + 1  # Start after the html_content += """ line
                break
        break

if js_start is None:
    print("ERROR: Could not find JavaScript section start")
    exit(1)

# Find the end (closing """ before </html>)
for i in range(js_start, len(lines)):
    if '</html>' in lines[i]:
        # Find the closing """ before </html>
        for j in range(i, max(i - 5, js_start), -1):
            if '"""' in lines[j] and j > js_start:
                js_end = j
                break
        break

if js_end is None:
    print("ERROR: Could not find JavaScript section end")
    exit(1)

print(f"JavaScript section: lines {js_start} to {js_end}")

# Fix doubled braces in JavaScript section
fixed_count = 0
for i in range(js_start, js_end):
    original = lines[i]
    # Skip lines with Python string concatenation
    if '""" +' in original or '+ """' in original or 'json.dumps' in original:
        continue
    
    # Replace doubled braces with single braces
    fixed = original.replace('{{', '{').replace('}}', '}')
    if fixed != original:
        count = original.count('{{') + original.count('}}')
        fixed_count += count
        lines[i] = fixed

# Write back
with open(file_path, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print(f"Fixed {fixed_count} doubled braces")
print("Done!")
