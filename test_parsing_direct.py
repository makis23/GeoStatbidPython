import re

# Test with actual GA4 report content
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

print("Testing GA4 Parsing:")
print("="*60)

# Test Control Revenue
match = re.search(r'\*Control Group\*[\s\S]*?Revenue:\s*\$?([\d,]+)', ga4_content, re.IGNORECASE)
if match:
    print(f"✓ Control Revenue: {match.group(1)}")
else:
    print("✗ Control Revenue: NOT FOUND")

# Test Control Purchases
match = re.search(r'\*Control Group\*[\s\S]*?Purchases:\s*([\d,]+)', ga4_content, re.IGNORECASE)
if match:
    print(f"✓ Control Purchases: {match.group(1)}")
else:
    print("✗ Control Purchases: NOT FOUND")

# Test Control Changes
match = re.search(r'\*Control Group\*[\s\S]*?Purchases Lift:\s*([+-]?[\d.]+)%\s*\|\s*Revenue Lift:\s*([+-]?[\d.]+)%', ga4_content)
if match:
    print(f"✓ Control Changes: Purchases {match.group(1)}%, Revenue {match.group(2)}%")
else:
    print("✗ Control Changes: NOT FOUND")

# Test Test Group Changes
match = re.search(r'\*Test Group 1\*[\s\S]*?Purchases Lift:\s*([+-]?[\d.]+)%\s*\|\s*Revenue Lift:\s*([+-]?[\d.]+)%', ga4_content)
if match:
    print(f"✓ Test Changes: Purchases {match.group(1)}%, Revenue {match.group(2)}%")
else:
    print("✗ Test Changes: NOT FOUND")

# Test Adjusted Lift
match = re.search(r'Adjusted Lift[\s\S]*?Revenue:\s*([+-]?[\d.]+)%', ga4_content, re.IGNORECASE)
if match:
    print(f"✓ Relative Revenue Gap: {match.group(1)}%")
else:
    print("✗ Relative Revenue Gap: NOT FOUND")

print("\n" + "="*60)
print("Testing Google Ads Parsing:")
print("="*60)

gads_content = """Test Period:
  Control Group:
    • Total Cost: $1,156,745
    • Change from Baseline: +3.16%
    • Total Conversions: 15,036
    • Change from Baseline: -7.87%
    • Conversion Value: $5,230,795
    • ROAS: 5.24x

  Test Group 1:
    • Total Cost: $1,135,283
    • Change from Baseline: +2.18%
    • Total Conversions: 19,053
    • Change from Baseline: +13.98%
    • Conversion Value: $5,192,481
    • ROAS: 5.27x
"""

match = re.search(r'Test Period:[\s\S]*?Control Group:[\s\S]*?Total Cost:[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', gads_content)
if match:
    print(f"✓ Control Cost Change: {match.group(1)}%")
else:
    print("✗ Control Cost Change: NOT FOUND")

match = re.search(r'Test Period:[\s\S]*?Control Group:[\s\S]*?Total Conversions:[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', gads_content)
if match:
    print(f"✓ Control Conversions Change: {match.group(1)}%")
else:
    print("✗ Control Conversions Change: NOT FOUND")

match = re.search(r'Test Period:[\s\S]*?Test Group 1:[\s\S]*?Total Cost:[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', gads_content)
if match:
    print(f"✓ Test Cost Change: {match.group(1)}%")
else:
    print("✗ Test Cost Change: NOT FOUND")

match = re.search(r'Test Period:[\s\S]*?Test Group 1:[\s\S]*?Total Conversions:[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', gads_content)
if match:
    print(f"✓ Test Conversions Change: {match.group(1)}%")
else:
    print("✗ Test Conversions Change: NOT FOUND")

# Test ROAS
baseline_match = re.search(r'Baseline Period:[\s\S]*?Control Group:[\s\S]*?ROAS:\s*([\d.]+)x', "Baseline Period:\n  Control Group:\n    • ROAS: 5.00x", re.IGNORECASE)
test_match = re.search(r'Test Period:[\s\S]*?Control Group:[\s\S]*?ROAS:\s*([\d.]+)x', gads_content, re.IGNORECASE)
if baseline_match and test_match:
    baseline_roas = float(baseline_match.group(1))
    test_roas = float(test_match.group(1))
    roas_change = ((test_roas - baseline_roas) / baseline_roas) * 100
    print(f"✓ Control ROAS Change: {roas_change:.2f}%")
else:
    print("✗ Control ROAS Change: NOT FOUND")





































