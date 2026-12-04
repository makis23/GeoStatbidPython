# HTML Report Error Logging Enhancement

## Date: 2026-01-16

## Summary
Added comprehensive error logging for HTML report generation to help diagnose why HTML reports may not be generated or why status shows "NOT YET GENERATED".

## Changes Made

### 1. Enhanced Error Logging in `generate_manager_report()`
- Added detailed logging at the start of HTML report generation attempt
- Logs report directory, comparison/tier analysis shapes, figure paths count
- Enhanced exception handling with specific error types:
  - `FileNotFoundError`: Missing files or directories
  - `PermissionError`: Insufficient write permissions
  - `MemoryError`: Insufficient system memory
  - Generic `Exception`: All other errors
- Each error type now logs:
  - Error message and type
  - Report directory path and permissions
  - DataFrame shapes (if available)
  - Full Python traceback

### 2. Enhanced Error Logging in `generate_html_report()`
- Added input validation logging at function start
- Validates comparison DataFrame is not empty
- Checks tier_analysis and fig_paths
- Enhanced directory creation with specific error handling
- Added detailed logging for file writing:
  - HTML content length
  - File path
  - File existence and size after writing
- Specific exception handling for:
  - `ValueError`: Empty DataFrames or invalid inputs
  - `PermissionError`: Write permission issues
  - `MemoryError`: Memory constraints
  - `OSError`: File system errors
  - Generic `Exception`: All other errors

### 3. Enhanced Statistical Report Error Display
- Updated "NOT YET GENERATED" section with:
  - Diagnostic information explaining why status may be unknown
  - Troubleshooting steps
  - Common issues and solutions
  - Instructions to check console logs
- Enhanced "FAILED" status display with:
  - Detailed error message
  - Diagnostic information
  - Troubleshooting steps
- Enhanced "ERROR" status display with:
  - Error type and message
  - Full error details (truncated if >2000 chars)
  - Common error types explanation
  - Comprehensive troubleshooting guide

## Error Logging Flow

1. **Before HTML Generation:**
   ```
   📄 Starting HTML report generation for {client_name}...
     - Report directory: {path}
     - Directory exists: {bool}
     - Comparison rows: {count}
     - Tier analysis rows: {count}
     - Figure paths: {count}
   ```

2. **During HTML Generation:**
   ```
   📄 generate_html_report() called for {client_name}
     📁 Report directory: {path}
     📊 Comparison DataFrame shape: {shape}
     📊 Tier analysis DataFrame shape: {shape}
     🖼️  Figure paths count: {count}
     ✅ Report directory created/verified
     📁 Directory exists: {bool}
     📁 Directory is writable: {bool}
   ```

3. **On Success:**
   ```
   ✅ Manager report generated: {path}
     - Open in browser to view comprehensive analysis
     - Includes visualizations, tier grouping, and key recommendations
     - Full path: {absolute_path}
     - File exists: {bool}
     - File size: {size} bytes
   ```

4. **On Failure:**
   ```
   ❌ HTML report generation failed for {client_name}
     - Error type: {ExceptionType}
     - Error message: {message}
     - Report directory: {path}
     - Directory exists: {bool}
     - Full traceback: {traceback}
   ```

## Error Types Handled

### FileNotFoundError
- **Cause:** Missing files or directories
- **Logs:** Directory path, existence check
- **Solution:** Verify directory structure exists

### PermissionError
- **Cause:** Insufficient write permissions
- **Logs:** Directory path, writability check
- **Solution:** Check file system permissions

### MemoryError
- **Cause:** Insufficient system memory
- **Logs:** HTML content length
- **Solution:** Reduce data size or close other applications

### ValueError
- **Cause:** Empty DataFrames or invalid inputs
- **Logs:** DataFrame shapes
- **Solution:** Verify data is loaded correctly

### OSError
- **Cause:** File system errors
- **Logs:** Directory path, existence
- **Solution:** Check file system health

## Statistical Report Error Display

### When Status is "NOT YET GENERATED"
The report now shows:
- Diagnostic information explaining the timing issue
- Troubleshooting steps
- Common issues and solutions
- Instructions to check console logs

### When Status is "FAILED"
The report now shows:
- Detailed error message
- Report path and file existence
- Diagnostic information
- Troubleshooting steps

### When Status is "ERROR"
The report now shows:
- Error type and message
- Full error details (truncated if too long)
- Common error types explanation
- Comprehensive troubleshooting guide

## Benefits

1. **Better Diagnostics:** Detailed error messages help identify root causes
2. **Actionable Information:** Troubleshooting steps guide resolution
3. **Comprehensive Logging:** All errors are logged with context
4. **User-Friendly Reports:** Statistical reports explain what went wrong
5. **Easier Debugging:** Full tracebacks available in logs

## Next Steps

1. Re-run analysis to see detailed error logging
2. Check console logs for HTML generation status
3. Review statistical reports for error details
4. Use troubleshooting steps to resolve any issues
