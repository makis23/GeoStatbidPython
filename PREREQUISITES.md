# Prerequisites & Setup Guide

## 📋 Required Files

### 1. **credentials.json** (CRITICAL)
**Purpose:** OAuth 2.0 credentials for Google APIs

**File Name:** `client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json`

**Location:** `C:\Users\User\Documents\GeoStatbid\`

**How to Get:**
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Select your project
3. Go to "Credentials" → "Create Credentials" → "OAuth 2.0 Client ID"
4. Choose "Desktop application"
5. Download the JSON file
6. Rename and move to the location above

**⚠️ IMPORTANT:**
- Never commit this file to version control
- Add to `.gitignore`
- Keep permissions restrictive (read-only)

---

### 2. **gaql_function.py** (REQUIRED)
**Purpose:** Google Ads Query Language (GAQL) utility function for API queries

**Location:** `C:\Users\User\Documents\GeoStatbidPython\`

**What It Does:**
- Handles Google Ads API authentication
- Executes GAQL queries (Google Ads Query Language)
- Parses API responses
- Manages rate limiting and retries
- Handles token refresh automatically

**Usage in Scripts:**
```python
from gaql_function import GAQL
data = GAQL(account_id, query_string)
```

**⚠️ IMPORTANT:**
- Must be in same directory as scripts or in Python path
- Requires proper Google Ads API setup (see below)

---

## 🔧 Python Packages

### Required Packages
```
pandas>=1.3.0           # Data manipulation
numpy>=1.21.0           # Numerical computing
scipy>=1.7.0            # Statistical testing
matplotlib>=3.4.0       # Visualization
google-analytics-data   # GA4 API client
google-auth-oauthlib    # OAuth 2.0 authentication
google-auth             # Google authentication
python-dateutil>=2.8.0  # Date utilities
pytz                    # Timezone handling
```

### Installation
```bash
pip install -r requirements.txt
```

Or individual installation:
```bash
pip install pandas numpy scipy matplotlib google-analytics-data google-auth-oauthlib python-dateutil pytz
```

---

## 🌐 Google Cloud Setup

### 1. Create Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click "Create Project"
3. Name: "MonkeySports A/B Testing" (or your preference)
4. Click "Create"

### 2. Enable Required APIs

Enable these APIs in your project:

**Required:**
- ✅ Google Analytics Data API
- ✅ Google Ads API

**Optional:**
- ⚠️ Google Sheets API (if using sheet-based reporting)

**How to Enable:**
1. Go to "APIs & Services" → "Library"
2. Search for each API
3. Click the API
4. Click "Enable"

### 3. Create OAuth 2.0 Credentials

1. Go to "APIs & Services" → "Credentials"
2. Click "Create Credentials" → "OAuth 2.0 Client ID"
3. If prompted, configure the OAuth consent screen first:
   - User Type: Internal
   - Add required scopes:
     - `https://www.googleapis.com/auth/analytics.readonly`
     - `https://www.googleapis.com/auth/adwords`
4. Choose "Desktop application"
5. Download JSON file
6. Save as `client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json`
7. Move to: `C:\Users\User\Documents\GeoStatbid\`

### 4. Configure Scopes

Required OAuth scopes:
```
https://www.googleapis.com/auth/analytics.readonly
https://www.googleapis.com/auth/adwords
```

---

## 📁 Directory Structure

Create these directories before running scripts:

```
C:\Users\User\Documents\GeoStatbidPython\
├── csvs/              # Split files will be saved here
├── reports/           # Reports will be saved here
├── plots/             # Visualizations will be saved here
├── 01_MONKEYSPORTS_CATEGORY3_SPLIT_GA4.py
├── 02_MONKEYSPORTS_CATEGORY3_MONITORING_GA4.py
├── 03_MONKEYSPORTS_CATEGORY3_MONITORING_GOOGLEADS.py
├── 04_MONKEYSPORTS_GENERATE_EXECUTIVE_REPORT.py
├── gaql_function.py   # ⚠️ REQUIRED
├── requirements.txt
└── token_ga4.pickle   # Auto-created after first auth
```

Scripts auto-create `csvs/`, `reports/`, and `plots/` directories if they don't exist.

**Create token cache directory (optional):**
```bash
mkdir .secrets
```

---

## 🔐 Authentication Files

### First Run Setup

1. Run any script for the first time
2. Browser will open for Google authentication
3. Complete OAuth flow:
   - Click "Allow" to grant permissions
   - Authenticate with your Google account
   - Grant access to Analytics and Ads APIs
4. Browser will show "You may close this window"
5. Token is cached automatically

### Token Caching

**Cache Location:** `token_ga4.pickle` (in script directory)

**Automatic Refresh:**
- Tokens automatically refresh when expired
- No re-authentication needed
- Subsequent runs use cached credentials

**Manual Reset:**
```bash
# To force re-authentication, delete cache file:
rm token_ga4.pickle
```

---

## ✅ Verification Checklist

Before running scripts, verify all prerequisites:

- [ ] Python 3.8+ installed: `python --version`
- [ ] All packages installed: `pip list | grep -E "pandas|numpy|scipy|matplotlib"`
- [ ] `credentials.json` in `C:\Users\User\Documents\GeoStatbid\`
- [ ] `gaql_function.py` in script directory
- [ ] Directories created: `csvs/`, `reports/`, `plots/`
- [ ] Google Cloud project created
- [ ] Google Analytics Data API enabled
- [ ] Google Ads API enabled
- [ ] OAuth 2.0 credentials created and downloaded
- [ ] OAuth consent screen configured

---

## 🚨 Common Setup Errors

### Error: "ModuleNotFoundError: No module named 'google'"
**Solution:** Install required packages: `pip install -r requirements.txt`

### Error: "FileNotFoundError: credentials.json not found"
**Solution:** Ensure `client_secret_*.json` is in `C:\Users\User\Documents\GeoStatbid\`

### Error: "ImportError: No module named 'gaql_function'"
**Solution:** Ensure `gaql_function.py` is in same directory as scripts

### Error: "The caller does not have permission"
**Solution:** 
1. Verify OAuth scopes are correctly configured
2. Re-authenticate by deleting `token_ga4.pickle`
3. Check Google Cloud project permissions

### Error: "API has not been used in project"
**Solution:** Enable the API in Google Cloud Console (see section above)

### Error: "Invalid OAuth client"
**Solution:** Ensure credentials.json is valid and not corrupted

---

## 📚 Additional Resources

- [Google Analytics Data API Documentation](https://developers.google.com/analytics/devguides/reporting/data/v1)
- [Google Ads API Documentation](https://developers.google.com/google-ads/api/docs/start)
- [OAuth 2.0 Authentication Guide](https://developers.google.com/identity/protocols/oauth2)
- [GAQL Query Language Reference](https://developers.google.com/google-ads/api/fields/v13/overview)

---

## 🎯 Next Steps

Once all prerequisites are installed:

1. Run Script 1: `python 01_MONKEYSPORTS_CATEGORY3_SPLIT_GA4.py`
2. Review the split report
3. Run Scripts 2 & 3 for monitoring
4. Generate executive report with Script 4

See `README.md` for detailed usage instructions.

---

**Setup Complete! Ready to run the A/B testing suite. 🚀**









































