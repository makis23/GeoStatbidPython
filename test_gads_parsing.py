import re

content = """Test Period:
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
    • ROAS: 5.27x"""

print("Testing Control Group parsing:")
print("="*60)

# Control Cost
cost_match = re.search(r'Test Period:[\s\S]*?Control Group:[\s\S]*?Total Cost:[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', content)
if cost_match:
    print(f"✓ Control Cost Change: {cost_match.group(1)}%")
else:
    print("✗ Control Cost Change: NOT FOUND")

# Control Conversions - need to skip past the first "Change from Baseline"
# Use a more specific pattern that stops at the next metric
conv_match = re.search(r'Control Group:[\s\S]*?Total Conversions:[^\d]*([\d,]+)[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', content)
if conv_match:
    print(f"✓ Control Conversions Change: {conv_match.group(2)}%")
else:
    print("✗ Control Conversions Change: NOT FOUND")

print("\nTesting Test Group parsing:")
print("="*60)

# Test Cost
test_cost_match = re.search(r'Test Period:[\s\S]*?Test Group 1:[\s\S]*?Total Cost:[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', content)
if test_cost_match:
    print(f"✓ Test Cost Change: {test_cost_match.group(1)}%")
else:
    print("✗ Test Cost Change: NOT FOUND")

# Test Conversions
test_conv_match = re.search(r'Test Group 1:[\s\S]*?Total Conversions:[^\d]*([\d,]+)[\s\S]*?Change from Baseline:\s*([+-]?[\d.]+)%', content)
if test_conv_match:
    print(f"✓ Test Conversions Change: {test_conv_match.group(2)}%")
else:
    print("✗ Test Conversions Change: NOT FOUND")

print("\nTesting ROAS:")
print("="*60)

baseline_content = """Baseline Period:
  Control Group:
    • Total Cost: $1,121,268
    • Total Conversions: 16,320
    • Conversion Value: $4,911,200
    • ROAS: 5.00x"""

baseline_roas_match = re.search(r'Baseline Period:[\s\S]*?Control Group:[\s\S]*?ROAS:\s*([\d.]+)x', baseline_content, re.IGNORECASE)
test_roas_match = re.search(r'Test Period:[\s\S]*?Control Group:[\s\S]*?ROAS:\s*([\d.]+)x', content, re.IGNORECASE)

if baseline_roas_match and test_roas_match:
    baseline_roas = float(baseline_roas_match.group(1))
    test_roas = float(test_roas_match.group(1))
    roas_change = ((test_roas - baseline_roas) / baseline_roas) * 100
    print(f"✓ Control ROAS Change: {roas_change:.2f}% (Baseline: {baseline_roas}x, Test: {test_roas}x)")
else:
    print(f"✗ Control ROAS: Baseline={baseline_roas_match.group(1) if baseline_roas_match else 'NOT FOUND'}, Test={test_roas_match.group(1) if test_roas_match else 'NOT FOUND'}")





































