# Python Geo Split Setup Instructions

## Step 1: Install Required Packages

You need to install the Google Analytics libraries before running the script.

### Option A: Using Anaconda Prompt (Recommended for Spyder)

1. **Open Anaconda Prompt** (search for it in Windows Start menu)

2. **Run this command:**
   ```bash
   pip install google-analytics-data google-auth google-auth-oauthlib pandas numpy matplotlib scipy python-dateutil
   ```

3. **Wait for installation** (takes 1-2 minutes)

4. **Restart Spyder** after installation completes

---

### Option B: Install from Spyder's IPython Console

1. **Open Spyder**

2. **In the IPython console** (bottom right), type:
   ```python
   !pip install google-analytics-data google-auth google-auth-oauthlib
   ```

3. **Press Enter** and wait for installation

4. **Restart Spyder** after installation completes

---

### Option C: Using requirements.txt (Advanced)

1. **Open Anaconda Prompt**

2. **Navigate to the folder:**
   ```bash
   cd C:\Users\User\Documents\GeoStatbidPython
   ```

3. **Install all requirements:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Restart Spyder**

---

## Step 2: Verify Installation

In Spyder's IPython console, test if the packages are installed:

```python
import google.analytics.data_v1beta
print("✓ Google Analytics libraries installed successfully!")
```

If you see the success message, you're ready to run the script!

---

## Step 3: Run the Script

1. **Open the script in Spyder:**
   - File → Open... → `C:\Users\User\Documents\GeoStatbidPython\geo_split_generation_monkeysports.py`

2. **Press F5** or click the green **Run** button

3. **First run will:**
   - Open your browser for GA4 authentication
   - Ask you to log in with `efthymios@statbid.com`
   - Create `token_ga4.pickle` for future runs
   - Generate the geo split (~5-10 minutes)

---

## Troubleshooting

### If you get "ModuleNotFoundError"
- Make sure you installed the packages in the correct Python environment
- Restart Spyder after installation
- Try installing again with `!pip install --upgrade google-analytics-data`

### If browser doesn't open for authentication
- Check that the client secrets file exists at:
  `C:\Users\User\Documents\GeoStatbid\client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json`

### If script is slow
- This is normal! The optimization runs 10,000+ simulations
- Progress updates will show in the console
- Expect 5-10 minutes for full execution

---

## Quick Start Command

**Copy-paste this into Anaconda Prompt:**

```bash
pip install google-analytics-data google-auth google-auth-oauthlib pandas numpy matplotlib scipy python-dateutil
```

Then open Spyder and run the script!








