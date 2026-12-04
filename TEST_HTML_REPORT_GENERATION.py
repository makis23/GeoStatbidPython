"""
Test script to verify HTML report generation and directory creation.
"""
import sys
from pathlib import Path

# Add the current directory to the path
sys.path.insert(0, str(Path(__file__).parent))

from COS_OVERSEND_UNDERSPEND_ANALYZER import RESULTS_DIR

def test_report_directory():
    """Test if the Reports directory can be created and files written."""
    print("="*80)
    print("TESTING HTML REPORT DIRECTORY CREATION")
    print("="*80)
    
    # Test directory creation
    report_dir = RESULTS_DIR / "Reports"
    print(f"\n1. Testing directory creation...")
    print(f"   RESULTS_DIR: {RESULTS_DIR}")
    print(f"   report_dir: {report_dir}")
    print(f"   RESULTS_DIR exists: {RESULTS_DIR.exists()}")
    
    try:
        report_dir.mkdir(parents=True, exist_ok=True)
        print(f"   ✅ Directory created/exists: {report_dir.exists()}")
        print(f"   ✅ Full path: {report_dir.absolute()}")
    except Exception as e:
        print(f"   ❌ Error creating directory: {e}")
        return False
    
    # Test file writing
    print(f"\n2. Testing file writing...")
    test_file = report_dir / "test_report.html"
    test_content = "<html><body><h1>Test Report</h1></body></html>"
    
    try:
        test_file.write_text(test_content, encoding='utf-8')
        print(f"   ✅ Test file written: {test_file}")
        print(f"   ✅ File exists: {test_file.exists()}")
        print(f"   ✅ File size: {test_file.stat().st_size} bytes")
        
        # Clean up
        test_file.unlink()
        print(f"   ✅ Test file deleted")
        return True
    except Exception as e:
        print(f"   ❌ Error writing file: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_report_directory()
    if success:
        print("\n✅ All tests passed! HTML report generation should work.")
    else:
        print("\n❌ Tests failed! Check errors above.")
    sys.exit(0 if success else 1)
