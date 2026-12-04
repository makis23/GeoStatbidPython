#!/usr/bin/env python3
"""Final fix for ALL doubled braces in JavaScript section"""

file_path = 'COS_OVERSEND_UNDERSPEND_ANALYZER.py'

print("Reading file...")
with open(file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find JavaScript section boundaries
js_start_line = None
js_end_line = None

for i, line in enumerate(lines):
    if '# Close f-string before script tag' in line:
        # Find the next html_content += """ line (JavaScript section)
        for j in range(i, min(i + 5, len(lines))):
            if 'html_content += """' in lines[j] and j > i:
                js_start_line = j + 1  # Start after the """ line
                break
        if js_start_line:
            break

if js_start_line is None:
    print("ERROR: Could not find JavaScript section start")
    exit(1)

# Find end (closing """ before </html>)
for i in range(js_start_line, len(lines)):
    if '</html>' in lines[i]:
        # Find the closing """ before </html>
        for j in range(i, max(i - 5, js_start_line), -1):
            if '"""' in lines[j] and j > js_start_line:
                js_end_line = j
                break
        break

if js_end_line is None:
    print("ERROR: Could not find JavaScript section end")
    exit(1)

print(f"JavaScript section: lines {js_start_line + 1} to {js_end_line + 1}")

# Fix all doubled braces in JavaScript section
fixed_count = 0
for i in range(js_start_line, js_end_line):
    original = lines[i]
    # Skip lines with Python string concatenation
    if '""" +' in original or '+ """' in original or 'json.dumps' in original:
        continue
    
    # Replace doubled braces with single braces
    # First fix JavaScript template literals: ${{var}} -> ${var}
    fixed = original.replace('${{', '${')
    # Then fix any remaining doubled braces
    fixed = fixed.replace('{{', '{').replace('}}', '}')
    
    if fixed != original:
        count = (original.count('{{') + original.count('}}')) - (fixed.count('{{') + fixed.count('}}'))
        fixed_count += count
        lines[i] = fixed

# Write back
print(f"Fixed {fixed_count} doubled braces")
print("Writing file...")
with open(file_path, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print("Done!")
