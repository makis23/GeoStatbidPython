"""
Grovemade Unified Analysis - Baseline Forecast & Incrementality Analysis

This unified script handles BOTH:
1. PRE-TEST: Baseline forecast and test design (always runs)
2. POST-TEST: Incrementality analysis (runs automatically if test period data is available)

The script automatically detects whether ads have launched and runs the appropriate analysis.

Core Question: Do branded Shopping ads on mobile capture incremental clicks,
or just shift clicks from organic to paid?

USAGE:
    - Before ads launch: Run this script → Gets baseline forecast
    - After ads launch: Update TEST_PERIOD_START, run this script → Gets both baseline + incrementality analysis
"""

import sys
from pathlib import Path
from datetime import datetime, date, timedelta

# Add current directory to path for imports
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir))

# Import both scripts as modules
try:
    import grovemade_branded_shopping_test_design as test_design
    import grovemade_incrementality_analysis_complete as incrementality
except ImportError as e:
    print(f"❌ Error importing modules: {e}")
    print("   Make sure both scripts are in the same directory.")
    sys.exit(1)

# ============================================================================
# CONFIGURATION
# ============================================================================

# IMPORTANT: Update TEST_PERIOD_START when mobile shopping ads launched
# If ads haven't launched yet, set to None or a future date
TEST_PERIOD_START = date(2026, 5, 13)  # Branded Mobile Shopping test launch
TEST_PERIOD_END = date(2026, 7, 5)  # test window end (extended to Jul 5)

# ============================================================================
# DETECT MODE: Pre-Test vs Post-Test
# ============================================================================

def detect_analysis_mode():
    """
    Detects whether to run pre-test (baseline only) or post-test (baseline + incrementality).
    
    Returns:
        'pre_test' if ads haven't launched (no test period)
        'post_test' if ads have launched (test period exists)
    """
    if TEST_PERIOD_START is None:
        return 'pre_test'
    
    if TEST_PERIOD_START > datetime.now().date():
        return 'pre_test'  # Future date = ads haven't launched yet
    
    # Check if test period has enough data (at least 7 days)
    test_days = (TEST_PERIOD_END - TEST_PERIOD_START).days + 1
    if test_days < 7:
        return 'pre_test'  # Not enough test data yet
    
    return 'post_test'

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    print("=" * 80)
    print("GROVEMADE - UNIFIED ANALYSIS")
    print("Baseline Forecast + Incrementality Analysis")
    print("=" * 80)
    
    # Detect mode
    mode = detect_analysis_mode()
    
    if mode == 'pre_test':
        print("\n📊 MODE: PRE-TEST (Baseline Forecast & Test Design)")
        print("   Ads haven't launched yet - running baseline forecast only.")
        print(f"   Current TEST_PERIOD_START: {TEST_PERIOD_START}")
        print(f"   To run incrementality analysis, set TEST_PERIOD_START in this script.\n")
    else:
        print("\n📊 MODE: POST-TEST (Baseline Forecast + Incrementality Analysis)")
        print(f"   Test period detected: {TEST_PERIOD_START} to {TEST_PERIOD_END}")
        print("   Running both baseline forecast AND incrementality analysis.\n")
    
    # ========================================================================
    # STEP 1: ALWAYS RUN BASELINE FORECAST & TEST DESIGN
    # ========================================================================
    print("=" * 80)
    print("STEP 1: BASELINE FORECAST & TEST DESIGN")
    print("=" * 80)
    print()
    
    try:
        # Update the test_design script's TEST_PERIOD_START if we have one
        if TEST_PERIOD_START:
            # We need to set it in the incrementality script too
            incrementality.TEST_PERIOD_START = TEST_PERIOD_START
            incrementality.TEST_PERIOD_END = TEST_PERIOD_END
        
        # Run baseline forecast
        print("Running baseline forecast and test design...")
        test_design.main()
        print("\n✅ Baseline forecast completed.\n")
        
    except Exception as e:
        print(f"❌ Error running baseline forecast: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # ========================================================================
    # STEP 2: CONDITIONALLY RUN INCREMENTALITY ANALYSIS
    # ========================================================================
    if mode == 'post_test':
        print("=" * 80)
        print("STEP 2: INCREMENTALITY ANALYSIS")
        print("=" * 80)
        print()
        
        try:
            # Update incrementality script dates
            incrementality.TEST_PERIOD_START = TEST_PERIOD_START
            incrementality.TEST_PERIOD_END = TEST_PERIOD_END
            
            print("Running incrementality analysis...")
            incrementality.main()
            print("\n✅ Incrementality analysis completed.\n")
            
        except Exception as e:
            print(f"❌ Error running incrementality analysis: {e}")
            import traceback
            traceback.print_exc()
            print("\n⚠️  Note: Baseline forecast completed successfully.")
            print("   You can run incrementality analysis separately later.")
    else:
        print("=" * 80)
        print("STEP 2: SKIPPED (Ads Not Launched)")
        print("=" * 80)
        print()
        print("⏳ Incrementality analysis will run automatically once TEST_PERIOD_START is set.")
        print("   Update TEST_PERIOD_START in this script when ads launch.")
        print()
        print("   Example:")
        print("     TEST_PERIOD_START = date(2025, 12, 20)  # When ads launched")
        print()
    
    # ========================================================================
    # SUMMARY
    # ========================================================================
    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)
    
    if mode == 'pre_test':
        print("\n✅ Baseline forecast report generated.")
        print("   Location: Grovemade_GSC_Analysis/")
        print("\n📋 Next Steps:")
        print("   1. Review baseline forecast")
        print("   2. Launch mobile shopping ads")
        print("   3. Update TEST_PERIOD_START in this script")
        print("   4. Re-run this script for incrementality analysis")
    else:
        print("\n✅ Both analyses completed:")
        print("   - Baseline forecast report")
        print("   - Incrementality analysis report")
        print("\n   Location: Grovemade_GSC_Analysis/")
    
    print()

if __name__ == "__main__":
    main()
