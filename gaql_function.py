"""
Google Ads GAQL Query Function (Python Version)

Provides a wrapper around the Google Ads API for executing GAQL queries.
Handles OAuth token refresh and API communication.

Original R function: gaql_function.R
"""

import json
import requests
from typing import Optional, Dict, List, Any
import pandas as pd


def GAQL(
    account_id: str,
    query: str,
    google_auth: Optional[Dict[str, Any]] = None,
    api_version: str = "v19",
    raw_data: bool = False,
    convert_micros: float = 1e6
) -> Optional[pd.DataFrame]:
    """
    Execute a GAQL query against the Google Ads API.
    
    Parameters:
    -----------
    account_id : str
        Google Ads customer ID (with or without dashes)
        Example: "123-456-7890" or "1234567890"
    
    query : str
        GAQL query string
        Example: "SELECT campaign.name, metrics.impressions FROM campaign"
    
    google_auth : dict, optional
        Authentication object containing:
        - access: dict with refresh_token
        - credentials: dict with c.id, c.secret, auth.developerToken
        If None, uses global google_auth variable
    
    api_version : str
        Google Ads API version (default: "v19")
    
    raw_data : bool
        If True, return raw API response. If False, parse to DataFrame.
    
    convert_micros : float
        Conversion factor for micro amounts (default: 1e6)
        Google Ads API returns amounts in micros (1e6 = $1)
    
    Returns:
    --------
    pd.DataFrame or None
        Parsed query results as DataFrame, or None if no data/error
    
    Example:
    --------
    >>> query = 'SELECT campaign.name, metrics.impressions FROM campaign'
    >>> data = GAQL("123-456-7890", query)
    >>> print(data.head())
    """
    
    # Use global google_auth if not provided
    if google_auth is None:
        global _google_auth
        try:
            google_auth = _google_auth
        except NameError:
            raise ValueError("google_auth not provided and no global google_auth found")
    
    # Remove dashes from account ID
    account_id = account_id.replace("-", "")
    
    # =========================================================================
    # STEP 1: Refresh OAuth Token
    # =========================================================================
    
    try:
        # Prepare token refresh request
        token_url = "https://accounts.google.com/o/oauth2/token"
        token_payload = {
            "refresh_token": google_auth["access"]["refresh_token"],
            "client_id": google_auth["credentials"]["c.id"],
            "client_secret": google_auth["credentials"]["c.secret"],
            "grant_type": "refresh_token",
        }
        
        # Get fresh access token
        token_response = requests.post(token_url, data=token_payload)
        token_response.raise_for_status()
        
        token_data = token_response.json()
        access_token = token_data["access_token"]
        token_type = token_data.get("token_type", "Bearer")
        
    except requests.exceptions.RequestException as e:
        print(f"--------------------------------------------------")
        print(f"Failed to refresh OAuth token")
        print(f"Error: {str(e)}")
        print(f"--------------------------------------------------")
        return None
    
    # =========================================================================
    # STEP 2: Prepare API Request
    # =========================================================================
    
    # Get manager account ID (MCC)
    mcc_id = "392-878-4989".replace("-", "")
    
    # Build API URL
    api_url = f"https://googleads.googleapis.com/{api_version}/customers/{account_id}/googleAds:searchStream"
    
    # Prepare headers
    headers = {
        "Host": "googleads.googleapis.com",
        "User-Agent": "python-requests",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"{token_type} {access_token}",
        "developer-token": google_auth["credentials"]["auth.developerToken"],
        "login-customer-id": mcc_id,
    }
    
    # Prepare request body
    request_body = json.dumps({"query": query})
    
    # =========================================================================
    # STEP 3: Execute Query
    # =========================================================================
    
    try:
        response = requests.post(api_url, data=request_body, headers=headers)
        
    except requests.exceptions.RequestException as e:
        print(f"--------------------------------------------------")
        print(f"Google Ads API query FAILED for account: {account_id}")
        print(f"Error: {str(e)}")
        print(f"--------------------------------------------------")
        return None
    
    # =========================================================================
    # STEP 4: Handle Response
    # =========================================================================
    
    # Check for HTTP errors
    if response.status_code != 200:
        print(f"--------------------------------------------------")
        print(f"Google Ads API query FAILED for account: {account_id}")
        print(f"Status Code: {response.status_code}")
        print(f"Error Content from API:")
        try:
            error_content = response.json()
            print(json.dumps(error_content, indent=2))
        except:
            print(response.text)
        print(f"--------------------------------------------------")
        return None
    
    # Return raw data if requested
    if raw_data:
        return response
    
    # =========================================================================
    # STEP 5: Parse Response
    # =========================================================================
    
    try:
        api_response = response.json()
    except json.JSONDecodeError as e:
        print(f"--------------------------------------------------")
        print(f"Failed to parse API response as JSON")
        print(f"Error: {str(e)}")
        print(f"Response: {response.text[:500]}")
        print(f"--------------------------------------------------")
        return None
    
    # Handle case where no results are returned
    if not api_response or "results" not in str(api_response):
        return None
    
    # =========================================================================
    # STEP 6: Extract and Flatten Results
    # =========================================================================
    
    all_rows = []
    
    # Parse streaming response
    if isinstance(api_response, list):
        response_list = api_response
    else:
        response_list = [api_response]
    
    for item in response_list:
        if isinstance(item, dict) and "results" in item:
            results = item["results"]
            if isinstance(results, list):
                all_rows.extend(results)
        elif isinstance(item, dict):
            # Treat dict as single result
            all_rows.append(item)
    
    # If no rows found, return None
    if not all_rows:
        return None
    
    # =========================================================================
    # STEP 7: Convert to DataFrame
    # =========================================================================
    
    try:
        # Flatten nested structures
        flattened_rows = []
        for row in all_rows:
            flattened_row = _flatten_dict(row)
            flattened_rows.append(flattened_row)
        
        # Create DataFrame
        df = pd.DataFrame(flattened_rows)
        
        # =====================================================================
        # STEP 8: Convert Metrics to Numeric
        # =====================================================================
        
        # Identify metric columns
        metric_cols = [col for col in df.columns if "metrics." in col or "Micros" in col or "Cpc" in col]
        
        # Convert to numeric
        for col in metric_cols:
            try:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            except:
                pass
        
        # =====================================================================
        # STEP 9: Convert Micros to Standard Units
        # =====================================================================
        
        if convert_micros is not None:
            micros_cols = [col for col in df.columns if "Micros" in col or "Cpc" in col]
            for col in micros_cols:
                try:
                    df[col] = df[col] / convert_micros
                except:
                    pass
        
        return df
        
    except Exception as e:
        print(f"--------------------------------------------------")
        print(f"Failed to parse GAQL results into DataFrame")
        print(f"Error: {str(e)}")
        print(f"--------------------------------------------------")
        return None


def _flatten_dict(d: Dict, parent_key: str = "", sep: str = ".") -> Dict:
    """
    Flatten a nested dictionary.
    
    Parameters:
    -----------
    d : dict
        Dictionary to flatten
    
    parent_key : str
        Prefix for nested keys
    
    sep : str
        Separator between keys
    
    Returns:
    --------
    dict
        Flattened dictionary
    
    Example:
    --------
    >>> d = {"campaign": {"name": "Test"}, "metrics": {"impressions": 100}}
    >>> _flatten_dict(d)
    {'campaign.name': 'Test', 'metrics.impressions': 100}
    """
    items = []
    
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        
        if isinstance(v, dict):
            items.extend(_flatten_dict(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            # Skip lists - they're usually complex nested structures
            if not v or not isinstance(v[0], dict):
                items.append((new_key, v))
        else:
            items.append((new_key, v))
    
    return dict(items)


def set_global_auth(google_auth: Dict[str, Any]) -> None:
    """
    Set the global authentication object for GAQL queries.
    
    Parameters:
    -----------
    google_auth : dict
        Authentication object with structure:
        {
            "access": {"refresh_token": "..."},
            "credentials": {
                "c.id": "client_id",
                "c.secret": "client_secret",
                "auth.developerToken": "developer_token"
            }
        }
    
    Example:
    --------
    >>> auth = {
    ...     "access": {"refresh_token": "..."},
    ...     "credentials": {
    ...         "c.id": "...",
    ...         "c.secret": "...",
    ...         "auth.developerToken": "..."
    ...     }
    ... }
    >>> set_global_auth(auth)
    >>> data = GAQL("123-456-7890", query)
    """
    global _google_auth
    _google_auth = google_auth


# Initialize global auth object
_google_auth = None


if __name__ == "__main__":
    # Example usage
    print("Google Ads GAQL Query Function")
    print("==============================")
    print()
    print("Usage:")
    print("  from gaql_function import GAQL, set_global_auth")
    print()
    print("  # Set up authentication")
    print("  auth = { ... }")
    print("  set_global_auth(auth)")
    print()
    print("  # Execute query")
    print("  query = 'SELECT campaign.name, metrics.impressions FROM campaign'")
    print("  data = GAQL('123-456-7890', query)")
    print()
    print("  # Or pass auth directly")
    print("  data = GAQL('123-456-7890', query, google_auth=auth)")









































