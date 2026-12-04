"""
MyBinding GA4 Test Script

Tests different GA4 dimension/metric combinations to find what works.
"""

import sys
from pathlib import Path
from datetime import date, timedelta
import pandas as pd

# Import GA4 functions
sys.path.insert(0, str(Path(__file__).parent))
from COS_OVERSEND_UNDERSPEND_ANALYZER import ga4_authenticate_standalone, GA4_AVAILABLE
from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest

# MyBinding GA4 ID
GA4_ID = "320154992"

# Test date range (last 30 days)
TEST_END_DATE = date.today()
TEST_START_DATE = TEST_END_DATE - timedelta(days=30)

print("="*80)
print("MYBINDING GA4 DIMENSION/METRIC COMPATIBILITY TEST")
print("="*80)
print(f"Property ID: {GA4_ID}")
print(f"Date Range: {TEST_START_DATE} to {TEST_END_DATE}")
print("\n" + "="*80)

if not GA4_AVAILABLE:
    print("❌ GA4 library not available")
    sys.exit(1)

# Authenticate
print("\nAuthenticating with GA4...")
client = ga4_authenticate_standalone()
if not client:
    print("❌ Failed to authenticate")
    sys.exit(1)
print("✅ Authenticated successfully")

# Test different combinations
test_cases = [
    {
        "name": "Test 1: Date + Revenue only",
        "dimensions": [Dimension(name="date")],
        "metrics": [Metric(name="purchaseRevenue")]
    },
    {
        "name": "Test 2: Date + Revenue + Purchases",
        "dimensions": [Dimension(name="date")],
        "metrics": [
            Metric(name="purchaseRevenue"),
            Metric(name="itemPurchaseQuantity")
        ]
    },
    {
        "name": "Test 3: Date + itemId",
        "dimensions": [
            Dimension(name="date"),
            Dimension(name="itemId")
        ],
        "metrics": [Metric(name="purchaseRevenue")]
    },
    {
        "name": "Test 4: Date + itemName",
        "dimensions": [
            Dimension(name="date"),
            Dimension(name="itemName")
        ],
        "metrics": [Metric(name="purchaseRevenue")]
    },
    {
        "name": "Test 5: Date + itemName + Revenue + Quantity",
        "dimensions": [
            Dimension(name="date"),
            Dimension(name="itemName")
        ],
        "metrics": [
            Metric(name="purchaseRevenue"),
            Metric(name="itemPurchaseQuantity")
        ]
    },
    {
        "name": "Test 6: Date + itemId + Revenue + Quantity",
        "dimensions": [
            Dimension(name="date"),
            Dimension(name="itemId")
        ],
        "metrics": [
            Metric(name="purchaseRevenue"),
            Metric(name="itemPurchaseQuantity")
        ]
    }
]

print("\n" + "="*80)
print("RUNNING TESTS")
print("="*80)

results = []

for i, test in enumerate(test_cases, 1):
    print(f"\n{test['name']}...")
    try:
        request = RunReportRequest(
            property=f"properties/{GA4_ID}",
            date_ranges=[DateRange(start_date=str(TEST_START_DATE), end_date=str(TEST_END_DATE))],
            dimensions=test["dimensions"],
            metrics=test["metrics"],
        )
        
        response = client.run_report(request)
        
        # Count rows
        row_count = sum(1 for _ in response.rows)
        
        if row_count > 0:
            print(f"  ✅ SUCCESS: {row_count} rows returned")
            results.append({
                "test": test["name"],
                "status": "✅ SUCCESS",
                "rows": row_count
            })
            
            # Show sample data
            sample_rows = []
            for row in list(response.rows)[:3]:
                row_dict = {}
                # Extract dimensions (use index since we know the order)
                for i, dim_val in enumerate(row.dimension_values):
                    dim_name = test["dimensions"][i].name if i < len(test["dimensions"]) else f"dim_{i}"
                    row_dict[dim_name] = dim_val.value
                # Extract metrics (use index since we know the order)
                for i, met_val in enumerate(row.metric_values):
                    met_name = test["metrics"][i].name if i < len(test["metrics"]) else f"met_{i}"
                    row_dict[met_name] = met_val.value
                sample_rows.append(row_dict)
            
            if sample_rows:
                print(f"  Sample data:")
                for row in sample_rows:
                    print(f"    {row}")
        else:
            print(f"  ⚠️  No rows returned (query worked but no data)")
            results.append({
                "test": test["name"],
                "status": "⚠️  NO DATA",
                "rows": 0
            })
            
    except Exception as e:
        error_msg = str(e)
        print(f"  ❌ FAILED: {error_msg[:100]}")
        results.append({
            "test": test["name"],
            "status": "❌ FAILED",
            "rows": 0,
            "error": error_msg[:200]
        })

# Summary
print("\n" + "="*80)
print("TEST SUMMARY")
print("="*80)

for result in results:
    print(f"\n{result['test']}")
    print(f"  Status: {result['status']}")
    print(f"  Rows: {result['rows']}")
    if 'error' in result:
        print(f"  Error: {result['error']}")

# Recommendations
print("\n" + "="*80)
print("RECOMMENDATIONS")
print("="*80)

successful_tests = [r for r in results if r['status'] == '✅ SUCCESS']
if successful_tests:
    print(f"\n✅ Found {len(successful_tests)} working combination(s):")
    for result in successful_tests:
        print(f"  - {result['test']}")
    print("\nUse the first successful combination for the main script.")
else:
    print("\n❌ No working combinations found.")
    print("\nPossible issues:")
    print("  1. E-commerce tracking not enabled in GA4")
    print("  2. No purchase data in the date range")
    print("  3. Property ID might be incorrect")
    print("  4. API permissions issue")

print("\n" + "="*80)
