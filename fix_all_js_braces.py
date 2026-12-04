#!/usr/bin/env python3
"""Fix ALL JavaScript braces in COS_OVERSEND_UNDERSPEND_ANALYZER.py"""

file_path = 'COS_OVERSEND_UNDERSPEND_ANALYZER.py'

with open(file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the JavaScript section (starts after "Close f-string before script tag" comment)
in_js_section = False
js_start_line = None
js_end_line = None

for i, line in enumerate(lines):
    if '# Close f-string before script tag' in line:
        # Find the next html_content += """ line
        for j in range(i, min(i + 10, len(lines))):
            if 'html_content += """' in lines[j]:
                js_start_line = j
                in_js_section = True
                break
        break

if js_start_line is None:
    print("Could not find JavaScript section start")
    exit(1)

# Find the end of the JavaScript section (closing """ before </html>)
for i in range(js_start_line, len(lines)):
    if '</html>' in lines[i]:
        # The closing """ should be before </html>
        for j in range(i, max(i - 5, js_start_line), -1):
            if '"""' in lines[j] and j > js_start_line:
                js_end_line = j
                break
        break

if js_end_line is None:
    print("Could not find JavaScript section end")
    exit(1)

print(f"JavaScript section: lines {js_start_line + 1} to {js_end_line + 1}")

# Count and fix doubled braces in the JavaScript section
total_fixed = 0
for i in range(js_start_line, js_end_line + 1):
    original = lines[i]
    # Replace doubled braces with single braces
    # But preserve Python string concatenation (""" + ... + """)
    if '""" +' in original or '+ """' in original:
        # Skip lines with Python string concatenation - they're already correct
        continue
    
    fixed = original.replace('{{', '{').replace('}}', '}')
    if fixed != original:
        count = original.count('{{') + original.count('}}')
        total_fixed += count
        lines[i] = fixed

# Write back
with open(file_path, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print(f"Fixed {total_fixed} instances of doubled braces in JavaScript section")
print(f"Lines fixed: {js_start_line + 1} to {js_end_line + 1}")
