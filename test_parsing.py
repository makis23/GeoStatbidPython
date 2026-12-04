import re

# Test GA4 parsing
ga4_content = """*Control Group*
Days: 93 | Purchases: 17,917 | Revenue: $1,765,901
Avg/Day: 192.7 purchases | $18988.2 revenue

*Test Group 1*
Days: 93 | Purchases: 17,932 | Revenue: $1,379,978
Avg/Day: 192.8 purchases | $14838.5 revenue

**Baseline vs Test Comparison**
*Control Group*
Purchases Lift: -67.2% | Revenue Lift: -49.9%

*Test Group 1*
Purchases Lift: +0.5% | Revenue Lift: +27.1%

**VALIDATION RESULTS - Pre-Test Balance**
Adjusted Lift - Purchases: +67.37% [95% CI: +63.14% to +71.60%] *** ⚠ WARNING
Adjusted Lift - Revenue: +47.35% [95% CI: +41.45% to +53.25%] *** ⚠ WARNING
"""

# Test parsing
match = re.search(r'\*Control Group\*.*?Revenue:\s*\$?([\d,]+)', ga4_content, re.DOTALL | re.IGNORECASE)
if match:
    print(f"Control Revenue: {match.group(1)}")
else:
    print("Control Revenue: NOT FOUND")

match = re.search(r'\*Control Group\*.*?Purchases:\s*([\d,]+)', ga4_content, re.DOTALL | re.IGNORECASE)
if match:
    print(f"Control Purchases: {match.group(1)}")
else:
    print("Control Purchases: NOT FOUND")

match = re.search(r'\*Control Group\*.*?Purchases Lift:\s*([+-]?[\d.]+)%\s*\|\s*Revenue Lift:\s*([+-]?[\d.]+)%', ga4_content, re.DOTALL)
if match:
    print(f"Control Changes: Purchases {match.group(1)}%, Revenue {match.group(2)}%")
else:
    print("Control Changes: NOT FOUND")

match = re.search(r'\*Test Group 1\*.*?Purchases Lift:\s*([+-]?[\d.]+)%\s*\|\s*Revenue Lift:\s*([+-]?[\d.]+)%', ga4_content, re.DOTALL)
if match:
    print(f"Test Changes: Purchases {match.group(1)}%, Revenue {match.group(2)}%")
else:
    print("Test Changes: NOT FOUND")

match = re.search(r'Adjusted Lift.*?Purchases:\s*([+-]?[\d.]+)%', ga4_content, re.DOTALL | re.IGNORECASE)
if match:
    print(f"Relative Purchase Gap: {match.group(1)}%")
else:
    print("Relative Purchase Gap: NOT FOUND")

match = re.search(r'Adjusted Lift.*?Revenue:\s*([+-]?[\d.]+)%', ga4_content, re.DOTALL | re.IGNORECASE)
if match:
    print(f"Relative Revenue Gap: {match.group(1)}%")
else:
    print("Relative Revenue Gap: NOT FOUND")





































