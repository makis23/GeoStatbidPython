##############################################################################
# CAMPAIGN FACTOR ANALYSIS - What Affects Campaign Success?
# Analyzes correlations and feature importance for revenue and purchases
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
from pathlib import Path
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
import warnings
warnings.filterwarnings('ignore')

##############################################################################
# CONFIGURATION
##############################################################################

# Client configuration - can process single client or all
CLIENTS = [
    {"name": "HockeyMonkey", "ga4": "338496321"},
    {"name": "GoalieMonkey", "ga4": "314709220"},
    {"name": "BaseballMonkey", "ga4": "314681190"},
    {"name": "LacrosseMonkey", "ga4": "314664061"},
    {"name": "HockeyMonkey CA", "ga4": "314721579"},
    {"name": "Dungarees", "ga4": "321286219"},
    {"name": "TackleDirect", "ga4": "306388981"},
    {"name": "Outdoor Research", "ga4": "359642707"},
    {"name": "RoyalSwimmingPools.com", "ga4": "333681847"},
    {"name": "Skid Steer Solutions", "ga4": "347386050"},
    {"name": "MojoMotoSport", "ga4": "385380170"},
    {"name": "Grovemade", "ga4": "316843262"},
    {"name": "People's Choice Beef Jerky", "ga4": "320579204"},
    {"name": "Weaver Leather Supply", "ga4": "316832699"},
    {"name": "123Inkjets.com", "ga4": "375678135"},
    {"name": "QuickShipToner.com", "ga4": "376174326"},
    {"name": "orchardvalleysupply.com", "ga4": "312463414"},
    {"name": "Chantelle US", "ga4": "330975747"},
    {"name": "Adventure Wagon", "ga4": "336199735"},
    {"name": "ScaffoldMart", "ga4": "378355568"},
    {"name": "Daniel House Club", "ga4": "341449667"},
    {"name": "Revo", "ga4": "325627509"},
    {"name": "Taylor Toolworks", "ga4": "343877510"},
    {"name": "Kangol", "ga4": "330702011"},
    {"name": "Simply Seattle", "ga4": "314888812"},
    {"name": "Weaver Livestock", "ga4": "316836036"},
    {"name": "Weaver Equine", "ga4": "316893385"},
    {"name": "Microscope.com", "ga4": "332946043"},
]

# Dimensions to analyze (factors that might affect success)
# CORE DIMENSIONS (always included)
CAMPAIGN_DIMENSIONS_CORE = [
    "sessionCampaignName",      # Campaign name
    "sessionSource",             # Traffic source (google, facebook, etc.)
    "sessionMedium",             # Traffic medium (cpc, organic, referral, etc.)
    "deviceCategory",            # Device type (desktop, mobile, tablet)
    "region",                    # State/province
    "country",                   # Country
    "dayOfWeek",                 # Day of week (Monday-Sunday)
    "hour",                      # Hour of day (0-23)
    "newVsReturning",            # New vs returning user
]

# ADDITIONAL DIMENSIONS - COMPREHENSIVE LIST (ALL POSSIBLE GA4 DIMENSIONS)
# Organized by category for reference. Feature selection will automatically filter out unusable ones.
CAMPAIGN_DIMENSIONS_ADDITIONAL = [
    # Geographic Dimensions
    "city",                      # City (more granular than region)
    "continent",                 # Continent
    "subContinent",              # Sub-continent
    "metro",                     # Metro area
    # Channel & Traffic Source Dimensions
    "sessionDefaultChannelGroup", # Channel grouping (Organic Search, Paid Search, etc.)
    "sessionSource",             # Session source (already in core)
    "sessionMedium",             # Session medium (already in core)
    "sessionCampaign",           # Session campaign (alternative to sessionCampaignName)
    "sessionGoogleAdsAccountName", # Google Ads account name (if linked)
    "sessionGoogleAdsCampaignId",  # Google Ads campaign ID (if linked)
    "sessionGoogleAdsCampaignName", # Google Ads campaign name (if linked)
    "sessionGoogleAdsAdGroupId",   # Google Ads ad group ID (if linked)
    "sessionGoogleAdsAdGroupName", # Google Ads ad group name (if linked)
    "sessionGoogleAdsQuery",       # Search query (if available)
    "sessionGoogleAdsCustomerId",  # Google Ads customer ID (if linked)
    "sessionGoogleAdsAdNetworkType", # Google Ads ad network type
    "firstUserSource",           # First user source (first touch attribution)
    "firstUserMedium",           # First user medium
    "firstUserDefaultChannelGroup", # First user channel grouping
    "firstUserCampaignName",     # First user campaign name
    "firstUserGoogleAdsAccountName", # First user Google Ads account
    "firstUserGoogleAdsCampaignId",  # First user Google Ads campaign ID
    "firstUserGoogleAdsCampaignName", # First user Google Ads campaign name
    "firstUserGoogleAdsAdGroupId",   # First user Google Ads ad group ID
    "firstUserGoogleAdsAdGroupName", # First user Google Ads ad group name
    # Technology Dimensions
    "browser",                   # Browser type (Chrome, Firefox, Safari, etc.)
    "operatingSystem",           # OS (Windows, Mac, iOS, Android, etc.)
    "operatingSystemVersion",    # OS version
    "browserVersion",            # Browser version
    "mobileDeviceInfo",          # Mobile device info
    "mobileDeviceMarketingName", # Mobile device marketing name
    "mobileDeviceModel",         # Mobile device model
    "mobileDeviceBranding",      # Mobile device branding
    "mobileDeviceBrandName",     # Mobile device brand name
    "mobileInputSelector",       # Mobile input selector
    "dataSource",                # Data source
    # Page & Content Dimensions
    "landingPage",               # First page visited
    "landingPagePlusQueryString", # Landing page with query string
    "pagePath",                  # Page path
    "pagePathPlusQueryString",   # Page path with query string
    "pageTitle",                 # Page title
    "pageLocation",              # Page URL
    "pageReferrer",              # Page referrer
    "unifiedPagePathScreen",     # Unified page path/screen
    "unifiedPageScreen",         # Unified page/screen
    "hostName",                  # Website hostname
    "unifiedScreenClass",        # Screen class (for mobile apps)
    "unifiedScreenName",         # Screen name (for mobile apps)
    "screenResolution",          # Screen resolution
    # Search Dimensions
    "unifiedSearchTerm",         # Search term (if available)
    "searchTerm",                # Search term (alternative)
    # Video Dimensions
    "videoProvider",             # Video provider (YouTube, etc.)
    "videoTitle",                # Video title (for video content)
    "videoUrl",                  # Video URL
    "youtubeVideoId",            # YouTube video ID
    "youtubeVideoTitle",         # YouTube video title
    "youtubeVideoDurationSeconds", # YouTube video duration
    # User & Demographic Dimensions
    "userAgeBracket",            # Age group (if available)
    "userGender",                # Gender (if available)
    "userId",                    # User ID (if configured)
    "clientId",                  # Client ID
    "streamId",                  # Stream ID
    "platform",                  # Platform (WEB, IOS, ANDROID, etc.)
    "appInfoId",                 # App info ID
    "appInfoVersion",            # App info version
    "appInfoInstallerId",        # App installer ID
    "appInfoFirebaseAppId",      # Firebase app ID
    "appInfoFirebaseAppInstanceId", # Firebase app instance ID
    # Event Dimensions
    "eventName",                 # Event name (for event-scoped data)
    "eventCategory",             # Event category (custom)
    "eventLabel",                # Event label (custom)
    "eventAction",               # Event action (custom)
    "eventValue",                # Event value (custom)
    # Ecommerce Dimensions
    "transactionId",             # Transaction ID (for purchase tracking)
    "itemName",                  # Item name (for ecommerce)
    "itemCategory",              # Item category
    "itemCategory2",             # Item category 2
    "itemCategory3",             # Item category 3
    "itemCategory4",             # Item category 4
    "itemCategory5",             # Item category 5
    "itemBrand",                 # Item brand
    "itemId",                    # Item ID
    "itemVariant",               # Item variant
    "itemSku",                   # Item SKU
    "itemListName",              # Item list name
    "itemListId",                # Item list ID
    "itemListPosition",          # Item list position
    "itemPromotionCreativeSlot", # Promotion creative slot
    "itemPromotionId",           # Promotion ID
    "itemPromotionName",         # Promotion name
    "productName",               # Product name (custom)
    "productCategory",           # Product category (custom)
    "productBrand",              # Product brand (custom)
    "productVariant",            # Product variant (custom)
    "productSku",                # Product SKU (custom)
    "productId",                 # Product ID (custom)
    # Ad & Campaign Dimensions
    "adFormat",                  # Ad format (if available)
    "campaignId",                # Campaign ID (if available)
    "campaignName",              # Campaign name (alternative)
    "adContent",                 # Ad content
    "adSource",                  # Ad source
    "adSlot",                    # Ad slot
    "adSlotPosition",            # Ad slot position
    "googleAdsAccountName",      # Google Ads account name
    "googleAdsAdGroupName",      # Google Ads ad group name
    "googleAdsAdNetworkType",    # Google Ads ad network type
    "googleAdsCampaignId",       # Google Ads campaign ID
    "googleAdsCampaignName",     # Google Ads campaign name
    "googleAdsCampaignType",     # Google Ads campaign type
    "googleAdsCustomerId",       # Google Ads customer ID
    "googleAdsQuery",            # Google Ads query
    # Time Dimensions (beyond core)
    "isoWeek",                   # ISO week
    "isoYear",                   # ISO year
    "yearMonth",                 # Year-month (YYYYMM)
    "yearWeek",                  # Year-week (YYYYWW)
    "nthDay",                    # Nth day
    "nthHour",                   # Nth hour
    "nthMinute",                 # Nth minute
    "nthMonth",                  # Nth month
    "nthWeek",                   # Nth week
    "nthYear",                   # Nth year
    # Custom Dimensions (Examples - actual ones depend on property configuration)
    # Note: Custom dimensions follow pattern "customEvent:dimensionName" or "customUser:dimensionName"
    # These would need to be added per property
]

# Dimension selection strategy
USE_ADDITIONAL_DIMENSIONS = True   # Enable additional dimensions by default
DIMENSION_STRATEGY = "adaptive"    # Options: "adaptive", "all", "selective", "core_only"

# Selective additional dimensions (most valuable ones)
SELECTIVE_ADDITIONAL_DIMENSIONS = [
    "city",                        # City (high impact)
    "sessionDefaultChannelGroup",  # Channel grouping (high impact)
    "firstUserSource",             # First touch attribution (valuable for understanding customer journey)
    "firstUserDefaultChannelGroup", # First user channel (attribution insights)
    "sessionGoogleAdsCampaignId",  # Google Ads campaign ID (if linked, provides auction context)
    "landingPage",                 # Landing page (important for conversion optimization)
]

# ============================================================================
# GOOGLE ADS API DIMENSIONS & METRICS (Complete List)
# ============================================================================
# Note: These require fetching from Google Ads API separately (not GA4)
# Google Ads uses GAQL (Google Ads Query Language) with resource-based fields
# Format: resource.field (e.g., campaign.name, metrics.impressions, segments.date)
# ============================================================================

# GOOGLE ADS API DIMENSIONS (Resource Fields)
# Organized by resource type - can be selected in GAQL queries
GOOGLE_ADS_DIMENSIONS = {
    # Campaign Resource Dimensions
    "campaign": [
        "campaign.id",                          # Campaign ID
        "campaign.name",                        # Campaign name
        "campaign.status",                      # Campaign status (ENABLED, PAUSED, REMOVED)
        "campaign.advertising_channel_type",    # Channel type (SEARCH, DISPLAY, SHOPPING, VIDEO, MULTI_CHANNEL)
        "campaign.advertising_channel_sub_type", # Channel sub-type (SEARCH_MOBILE_APP, DISPLAY_MOBILE_APP, etc.)
        "campaign.start_date",                  # Campaign start date
        "campaign.end_date",                    # Campaign end date
        "campaign.campaign_budget",             # Campaign budget resource name
        "campaign.base_campaign",               # Base campaign (for drafts/experiments)
        "campaign.experiment_type",             # Experiment type
        "campaign.labels",                      # Campaign labels
        "campaign.serving_status",              # Serving status
        "campaign.bidding_strategy_type",       # Bidding strategy (MANUAL_CPC, TARGET_CPA, etc.)
        "campaign.url_custom_parameters",       # URL custom parameters
        "campaign.tracking_url_template",       # Tracking URL template
        "campaign.final_url_suffix",            # Final URL suffix
        # Shopping Campaign Settings
        "campaign.shopping_setting.merchant_id", # Merchant Center ID
        "campaign.shopping_setting.sales_country", # Sales country
        "campaign.shopping_setting.campaign_priority", # Campaign priority
        "campaign.shopping_setting.enable_local", # Enable local inventory ads
        "campaign.shopping_setting.products_to_include", # Products to include
        # App Campaign Settings
        "campaign.app_campaign_setting.app_id", # App ID
        "campaign.app_campaign_setting.app_store", # App store
        "campaign.app_campaign_setting.bidding_strategy_goal_type", # Goal type
    ],
    
    # Ad Group Resource Dimensions
    "ad_group": [
        "ad_group.id",                          # Ad group ID
        "ad_group.name",                        # Ad group name
        "ad_group.status",                      # Ad group status (ENABLED, PAUSED, REMOVED)
        "ad_group.type",                        # Ad group type (SEARCH_STANDARD, DISPLAY_STANDARD, etc.)
        "ad_group.cpc_bid_micros",              # CPC bid (in micros)
        "ad_group.cpm_bid_micros",              # CPM bid (in micros)
        "ad_group.cpv_bid_micros",              # CPV bid (in micros)
        "ad_group.target_cpa_micros",           # Target CPA (in micros)
        "ad_group.target_roas",                 # Target ROAS
        "ad_group.labels",                      # Ad group labels
        "ad_group.base_ad_group",               # Base ad group (for drafts/experiments)
        "ad_group.tracking_url_template",       # Tracking URL template
        "ad_group.url_custom_parameters",       # URL custom parameters
        "ad_group.final_url_suffix",            # Final URL suffix
        "ad_group.effective_target_cpa_micros", # Effective target CPA
        "ad_group.effective_target_roas",       # Effective target ROAS
    ],
    
    # Ad Resource Dimensions
    "ad": [
        "ad_group_ad.ad.id",                    # Ad ID
        "ad_group_ad.ad.type",                  # Ad type (EXPANDED_TEXT_AD, RESPONSIVE_SEARCH_AD, etc.)
        "ad_group_ad.status",                   # Ad status
        "ad_group_ad.ad_strength",              # Ad strength (PENDING, NONE, LOW, GOOD, EXCELLENT)
        "ad_group_ad.labels",                   # Ad labels
        "ad_group_ad.policy_summary",           # Policy summary
        # Text Ad Fields
        "ad_group_ad.ad.expanded_text_ad.headline_part1",
        "ad_group_ad.ad.expanded_text_ad.headline_part2",
        "ad_group_ad.ad.expanded_text_ad.headline_part3",
        "ad_group_ad.ad.expanded_text_ad.description",
        "ad_group_ad.ad.expanded_text_ad.description2",
        "ad_group_ad.ad.expanded_text_ad.path1",
        "ad_group_ad.ad.expanded_text_ad.path2",
        # Responsive Search Ad Fields
        "ad_group_ad.ad.responsive_search_ad.headlines",
        "ad_group_ad.ad.responsive_search_ad.descriptions",
        "ad_group_ad.ad.responsive_search_ad.path1",
        "ad_group_ad.ad.responsive_search_ad.path2",
    ],
    
    # Keyword Resource Dimensions
    "keyword": [
        "ad_group_criterion.keyword.text",      # Keyword text
        "ad_group_criterion.keyword.match_type", # Match type (EXACT, PHRASE, BROAD, etc.)
        "ad_group_criterion.status",            # Keyword status
        "ad_group_criterion.quality_info.quality_score", # Quality score
        "ad_group_criterion.quality_info.creative_quality_score", # Creative quality score
        "ad_group_criterion.quality_info.post_click_quality_score", # Post-click quality score
        "ad_group_criterion.cpc_bid_micros",    # CPC bid (in micros)
        "ad_group_criterion.effective_cpc_bid_micros", # Effective CPC bid
        "ad_group_criterion.final_urls",        # Final URLs
        "ad_group_criterion.tracking_url_template", # Tracking URL template
    ],
    
    # Shopping Product Dimensions (from shopping_performance_view)
    "shopping_product": [
        "segments.product_item_id",             # Product ID
        "segments.product_channel",             # Product channel (ONLINE, LOCAL)
        "segments.product_channel_exclusivity", # Channel exclusivity (SINGLE_CHANNEL, MULTI_CHANNEL)
        "segments.product_condition",           # Product condition (NEW, REFURBISHED, USED, etc.)
        "segments.product_brand",               # Product brand
        "segments.product_category_l1",         # Product category level 1
        "segments.product_category_l2",         # Product category level 2
        "segments.product_category_l3",         # Product category level 3
        "segments.product_category_l4",         # Product category level 4
        "segments.product_category_l5",         # Product category level 5
        "segments.product_type_l1",             # Product type level 1
        "segments.product_type_l2",             # Product type level 2
        "segments.product_type_l3",             # Product type level 3
        "segments.product_type_l4",             # Product type level 4
        "segments.product_type_l5",             # Product type level 5
        "segments.product_custom_attribute0",   # Custom attribute 0
        "segments.product_custom_attribute1",   # Custom attribute 1
        "segments.product_custom_attribute2",   # Custom attribute 2
        "segments.product_custom_attribute3",   # Custom attribute 3
        "segments.product_custom_attribute4",   # Custom attribute 4
        "segments.product_grouping",            # Product grouping
        "segments.product_title",               # Product title
        "segments.product_type_full",           # Full product type
        "segments.product_offer_id",            # Product offer ID
    ],
    
    # Segment Dimensions (Time, Device, Location, Network)
    "segments": [
        "segments.date",                        # Date (YYYY-MM-DD)
        "segments.day_of_week",                 # Day of week (MONDAY, TUESDAY, etc.)
        "segments.hour",                        # Hour of day (0-23)
        "segments.week",                        # Week (YYYY-WW)
        "segments.month",                       # Month (YYYY-MM)
        "segments.quarter",                     # Quarter (YYYY-Q)
        "segments.year",                        # Year (YYYY)
        "segments.day",                         # Day of month (1-31)
        # Device Segments
        "segments.device",                      # Device type (DESKTOP, MOBILE, TABLET, CONNECTED_TV, OTHER)
        # Ad Network Segments
        "segments.ad_network_type",             # Ad network (SEARCH, CONTENT, MIXED, YOUTUBE_SEARCH, YOUTUBE_WATCH, PARTNER_SEARCH, PARTNER_SEARCH_MOBILE_APP, PARTNER_DISPLAY_MOBILE_APP, PARTNER_DISPLAY, etc.)
        "segments.ad_network_sub_type",         # Ad network sub-type
        "segments.click_type",                  # Click type (APP_DEEPLINK, BREADCRUMBS, BROADBAND_PLAN, CALL_TRACKING, CALLS, CLICK_ON_ENGAGEMENT_AD, GET_DIRECTIONS, LOCATION_EXPANSION, LOCATION_FORMAT_CALL, LOCATION_FORMAT_DIRECTIONS, LOCATION_FORMAT_IMAGE, LOCATION_FORMAT_INFO, LOCATION_FORMAT_LANDING_PAGE, LOCATION_FORMAT_MAP, LOCATION_FORMAT_STORE_INFO, LOCATION_FORMAT_TEXT, MOBILE_CALL_TRACKING, OFFER_PRINTS, OTHER, PRICE_EXTENSION, PRODUCT_EXTENSION_CLICKS, PRODUCT_LISTING_AD_CLICKS, PROMOTION_EXTENSION, SHOWCASE_AD_CATEGORY_LINK, SITELINKS, STORE_LOCATOR, SWIPEABLE_GALLERY_AD_HEADLINE, SWIPEABLE_GALLERY_AD_SEE_MORE, SWIPEABLE_GALLERY_AD_SITELINK_FIVE, SWIPEABLE_GALLERY_AD_SITELINK_FOUR, SWIPEABLE_GALLERY_AD_SITELINK_ONE, SWIPEABLE_GALLERY_AD_SITELINK_THREE, SWIPEABLE_GALLERY_AD_SITELINK_TWO, SWIPEABLE_GALLERY_AD_SWIPES, UNKNOWN, URL_CLICKS, VIDEO_APP_STORE_CLICKS, VIDEO_CALL_TO_ACTION_CLICKS, VIDEO_CARD_ACTION_HEADLINE_CLICKS, VIDEO_END_CAP_CLICKS, VIDEO_WEBSITE_CLICKS, VISUAL_SITELINKS, WIRELESS_PLAN)
        # Location Segments
        "segments.country",                     # Country code (ISO 3166-1 alpha-2)
        "segments.metro",                       # Metro area
        "segments.city",                        # City
        "segments.region",                      # Region (state/province)
        "segments.postal_code",                 # Postal code
        "segments.location_of_presence",        # Location of presence
        # Conversion Action Segments
        "segments.conversion_action",           # Conversion action name
        "segments.conversion_action_category",  # Conversion category (PURCHASE, SIGNUP, LEAD, PAGE_VIEW, ADD_TO_CART, BEGIN_CHECKOUT, SUBSCRIBE_PAID, PHONE_CALL_LEAD, IMPORTED_LEAD, SUBMIT_LEAD_FORM, BOOK_APPOINTMENT, REQUEST_QUOTE, GET_DIRECTIONS, OUTBOUND_CLICK, CONTACT, ENGAGE, CONVERSION_ADJUSTMENT, CONVERSION_OPTIMIZATION, OTHER)
        "segments.conversion_action_id",        # Conversion action ID
        "segments.conversion_action_name",      # Conversion action name
        # Other Segments
        "segments.slot",                        # Ad position (Below, Below_Fold, Above_Fold, Below_The_Fold, Above_The_Fold, Above, Unknown, Below_First_Fold, Below_Second_Fold, Above_First_Fold, Above_Second_Fold, Above_Third_Fold, Below_Third_Fold)
        "segments.recommendation_type",         # Recommendation type
        "segments.hotel_check_in_day_of_week",  # Hotel check-in day
        "segments.hotel_date_selection_type",   # Hotel date selection type
        "segments.hotel_price_bucket",          # Hotel price bucket
        "segments.hotel_rate_rule_id",          # Hotel rate rule ID
        "segments.month_of_year",               # Month of year (JANUARY, FEBRUARY, etc.)
    ],
    
    # Customer/Account Dimensions
    "customer": [
        "customer.id",                          # Customer ID
        "customer.descriptive_name",            # Account name
        "customer.currency_code",               # Currency code
        "customer.time_zone",                   # Time zone
        "customer.manager",                     # Manager status
        "customer.test_account",                # Test account flag
    ],
    
    # Asset Dimensions (for Performance Max, etc.)
    "asset": [
        "asset.id",                             # Asset ID
        "asset.name",                           # Asset name
        "asset.type",                           # Asset type
        "asset.text_asset.text",                # Text asset text
        "asset.image_asset.file_size",          # Image file size
        "asset.image_asset.full_size.url",      # Image URL
        "asset.youtube_video_asset.youtube_video_id", # YouTube video ID
    ],
}

# GOOGLE ADS API METRICS (Complete List)
# Organized by category - all start with "metrics."
GOOGLE_ADS_METRICS = {
    # Basic Performance Metrics
    "basic": [
        "metrics.impressions",                  # Number of impressions
        "metrics.clicks",                       # Number of clicks
        "metrics.cost_micros",                  # Cost in micros (divide by 1,000,000 for dollars)
        "metrics.ctr",                          # Click-through rate
        "metrics.average_cpc",                  # Average cost per click (in micros)
        "metrics.average_cpm",                  # Average cost per thousand impressions (in micros)
        "metrics.average_cpv",                  # Average cost per view (in micros)
    ],
    
    # Conversion Metrics
    "conversions": [
        "metrics.conversions",                  # Total conversions
        "metrics.conversions_value",            # Total conversion value
        "metrics.conversions_by_conversion_date", # Conversions by conversion date
        "metrics.conversions_value_by_conversion_date", # Conversion value by conversion date
        "metrics.conversions_from_interactions_rate", # Conversion rate from interactions
        "metrics.conversions_from_interactions_value_per_interaction", # Conversion value per interaction
        "metrics.all_conversions",              # All conversions (including cross-device)
        "metrics.all_conversions_value",        # All conversions value
        "metrics.all_conversions_by_conversion_date", # All conversions by conversion date
        "metrics.all_conversions_value_by_conversion_date", # All conversions value by conversion date
        "metrics.all_conversions_from_interactions_rate", # All conversions rate from interactions
        "metrics.all_conversions_value_per_cost", # All conversions value per cost (ROAS)
        "metrics.cost_per_all_conversions",     # Cost per all conversions
        "metrics.cost_per_conversion",          # Cost per conversion
        "metrics.cost_per_current_model_attributed_conversion", # Cost per attributed conversion
        "metrics.value_per_all_conversions",    # Value per all conversions
        "metrics.value_per_conversion",         # Value per conversion
        "metrics.value_per_current_model_attributed_conversion", # Value per attributed conversion
        "metrics.current_model_attributed_conversions", # Model-attributed conversions
        "metrics.current_model_attributed_conversions_value", # Model-attributed conversion value
        "metrics.view_through_conversions",     # View-through conversions
    ],
    
    # Impression Share & Auction Competition Metrics
    "competition": [
        "metrics.search_impression_share",      # Search impression share (%)
        "metrics.search_rank_lost_impression_share", # Impression share lost due to rank
        "metrics.search_budget_lost_impression_share", # Impression share lost due to budget
        "metrics.search_exact_match_impression_share", # Exact match impression share
        "metrics.search_absolute_top_impression_share", # Absolute top impression share
        "metrics.search_top_impression_share",  # Top impression share
        "metrics.display_impression_share",     # Display impression share
        "metrics.display_rank_lost_impression_share", # Display rank lost impression share
        "metrics.display_budget_lost_impression_share", # Display budget lost impression share
        "metrics.display_top_impression_share", # Display top impression share
        "metrics.display_absolute_top_impression_share", # Display absolute top impression share
        "metrics.impression_share_reach",       # Impression share reach
    ],
    
    # Position & Ranking Metrics
    "position": [
        "metrics.search_absolute_top_impression_percentage", # Absolute top impression percentage
        "metrics.search_top_impression_percentage", # Top impression percentage
        "metrics.average_page_views",           # Average page views
        "metrics.average_time_on_site",         # Average time on site (seconds)
        "metrics.bounce_rate",                  # Bounce rate
    ],
    
    # Engagement & Interaction Metrics
    "engagement": [
        "metrics.interactions",                 # Total interactions
        "metrics.interaction_rate",             # Interaction rate
        "metrics.interactions_value_per_interaction", # Value per interaction
        "metrics.video_views",                  # Video views
        "metrics.video_view_rate",              # Video view rate
        "metrics.video_quartile_p25_rate",      # Video 25% completion rate
        "metrics.video_quartile_p50_rate",      # Video 50% completion rate
        "metrics.video_quartile_p75_rate",      # Video 75% completion rate
        "metrics.video_quartile_p100_rate",     # Video 100% completion rate
        "metrics.video_play_actions",           # Video play actions
        "metrics.video_engaged_view_rate",      # Video engaged view rate
        "metrics.video_play_actions_per_viewer_rate", # Video plays per viewer rate
        "metrics.engagements",                  # Engagements
        "metrics.engagement_rate",              # Engagement rate
        "metrics.gmail_forwards",               # Gmail forwards
        "metrics.gmail_saves",                  # Gmail saves
        "metrics.gmail_secondary_clicks",       # Gmail secondary clicks
    ],
    
    # Shopping-Specific Metrics
    "shopping": [
        "metrics.shopping_impression_share",    # Shopping impression share
        "metrics.shopping_budget_lost_impression_share", # Shopping budget lost impression share
        "metrics.shopping_rank_lost_impression_share", # Shopping rank lost impression share
    ],
    
    # Quality & Performance Metrics
    "quality": [
        "metrics.quality_score",                # Quality score (1-10)
        "metrics.search_predicted_ctr",         # Predicted CTR (search)
        "metrics.search_expected_ctr",          # Expected CTR (search)
        "metrics.search_lost_abs_top_impression_share_budget", # Lost abs top impression share (budget)
        "metrics.search_lost_abs_top_impression_share_rank", # Lost abs top impression share (rank)
        "metrics.search_lost_top_impression_share_budget", # Lost top impression share (budget)
        "metrics.search_lost_top_impression_share_rank", # Lost top impression share (rank)
        "metrics.search_lost_impression_share_budget", # Lost impression share (budget)
        "metrics.search_lost_impression_share_rank", # Lost impression share (rank)
        "metrics.creative_quality_score",       # Creative quality score
        "metrics.post_click_quality_score",     # Post-click quality score
    ],
    
    # Bid & Budget Metrics
    "bidding": [
        "metrics.active_view_cpm",              # Active view CPM (in micros)
        "metrics.active_view_ctr",              # Active view CTR
        "metrics.active_view_impressions",      # Active view impressions
        "metrics.active_view_measurability",    # Active view measurability
        "metrics.active_view_measurable_cost_micros", # Active view measurable cost (in micros)
        "metrics.active_view_measurable_impressions", # Active view measurable impressions
        "metrics.active_view_viewability",      # Active view viewability
        "metrics.active_view_viewable_cost_micros", # Active view viewable cost (in micros)
        "metrics.active_view_viewable_impressions", # Active view viewable impressions
    ],
    
    # Call Metrics (if call tracking enabled)
    "calls": [
        "metrics.calls",                        # Total calls
        "metrics.calls_from_website",           # Calls from website
        "metrics.calls_from_call_only_ad",      # Calls from call-only ad
        "metrics.mobile_app_clicks",            # Mobile app clicks
        "metrics.call_to_action_clicks",        # Call-to-action clicks
    ],
    
    # Cross-Device & Attribution Metrics
    "attribution": [
        "metrics.cross_device_conversions",     # Cross-device conversions
        "metrics.cross_device_conversions_value", # Cross-device conversion value
        "metrics.all_conversions_from_location_asset_directions", # Conversions from directions
        "metrics.all_conversions_from_location_asset_click_to_call", # Conversions from click-to-call
        "metrics.all_conversions_from_location_asset_menu", # Conversions from menu clicks
        "metrics.all_conversions_from_location_asset_order", # Conversions from order clicks
        "metrics.all_conversions_from_location_asset_other_engagement", # Conversions from other engagement
        "metrics.all_conversions_from_location_asset_store_visits", # Conversions from store visits
        "metrics.all_conversions_from_location_asset_website", # Conversions from website clicks
    ],
    
    # App Install & Engagement Metrics
    "app": [
        "metrics.app_engagement_rate",          # App engagement rate
        "metrics.app_engagement_rate_ad_click", # App engagement rate (ad click)
        "metrics.app_engagement_rate_ad_view",  # App engagement rate (ad view)
        "metrics.app_engagement_rate_ad_click_ad_impression", # App engagement rate (click + impression)
        "metrics.app_promotion_clicks",         # App promotion clicks
        "metrics.app_promotion_impressions",    # App promotion impressions
        "metrics.app_store_clicks",             # App store clicks
        "metrics.app_store_impressions",        # App store impressions
    ],
    
    # Shopping Performance Metrics (from shopping_performance_view)
    "shopping_performance": [
        "metrics.shopping_impression_share",    # Shopping impression share
        "metrics.shopping_budget_lost_impression_share", # Shopping budget lost impression share
        "metrics.shopping_rank_lost_impression_share", # Shopping rank lost impression share
        "metrics.shopping_lost_impression_share_budget", # Shopping lost impression share (budget)
        "metrics.shopping_lost_impression_share_rank", # Shopping lost impression share (rank)
    ],
    
    # Publisher Metrics (if using Google Ads Manager)
    "publisher": [
        "metrics.publisher_clicks",             # Publisher clicks
        "metrics.publisher_impressions",        # Publisher impressions
        "metrics.publisher_ctr",                # Publisher CTR
        "metrics.publisher_cpc",                # Publisher CPC
    ],
    
    # Lead Form Metrics (if lead forms enabled)
    "lead_forms": [
        "metrics.lead_form_submissions",        # Lead form submissions
        "metrics.lead_form_submissions_value",  # Lead form submissions value
        "metrics.lead_form_submissions_cost_per_lead", # Cost per lead form submission
    ],
    
    # Discovery Campaign Metrics
    "discovery": [
        "metrics.discovery_carousel_clicks",    # Discovery carousel clicks
        "metrics.discovery_carousel_impressions", # Discovery carousel impressions
    ],
}

# Flatten Google Ads dimensions and metrics for easy reference
# Note: These would need to be fetched via Google Ads API separately from GA4 data
GOOGLE_ADS_ALL_DIMENSIONS = []
for resource_type, fields in GOOGLE_ADS_DIMENSIONS.items():
    GOOGLE_ADS_ALL_DIMENSIONS.extend(fields)

GOOGLE_ADS_ALL_METRICS = []
for category, metrics in GOOGLE_ADS_METRICS.items():
    GOOGLE_ADS_ALL_METRICS.extend(metrics)

# Example GAQL query structure for Google Ads API:
# SELECT campaign.name, segments.date, metrics.clicks, metrics.impressions
# FROM campaign  (or shopping_performance_view, ad_group, keyword, etc.)
# WHERE segments.date BETWEEN '2024-01-01' AND '2024-12-31'
#
# Note: To use Google Ads data in factor analysis, you would need to:
# 1. Fetch Google Ads data separately using Google Ads API
# 2. Merge with GA4 data on campaign name/ID or date
# 3. The merged dataset can then include both GA4 and Google Ads dimensions/metrics

# Feature selection to reduce overfitting
USE_FEATURE_SELECTION = True       # Remove low-importance features after first pass
FEATURE_SELECTION_THRESHOLD = 0.01  # Minimum importance to keep (1%)
MIN_FEATURES_TO_KEEP = 5          # Always keep at least this many features
MAX_FEATURES_TO_KEEP = 12         # Maximum features to keep

# Adaptive dimension selection based on data size
MIN_ROWS_PER_DIMENSION = 50       # Need at least this many rows per dimension
MIN_ROWS_FOR_ADDITIONAL = 500     # Minimum rows to use additional dimensions

# Combine dimensions based on strategy
if DIMENSION_STRATEGY == "core_only":
    CAMPAIGN_DIMENSIONS = CAMPAIGN_DIMENSIONS_CORE.copy()
elif DIMENSION_STRATEGY == "selective":
    CAMPAIGN_DIMENSIONS = CAMPAIGN_DIMENSIONS_CORE + SELECTIVE_ADDITIONAL_DIMENSIONS
elif DIMENSION_STRATEGY == "all":
    CAMPAIGN_DIMENSIONS = CAMPAIGN_DIMENSIONS_CORE + CAMPAIGN_DIMENSIONS_ADDITIONAL
else:  # adaptive
    # Will be adjusted per client based on data size
    CAMPAIGN_DIMENSIONS = CAMPAIGN_DIMENSIONS_CORE + SELECTIVE_ADDITIONAL_DIMENSIONS

# Metrics to predict (success metrics) - Using session-scoped metrics compatible with session dimensions
# CORE METRICS (always included)
SUCCESS_METRICS_CORE = [
    "purchaseRevenue",           # Total purchase revenue (session-scoped)
    "ecommercePurchases",        # Number of purchases (session-scoped)
    "sessions",                  # Number of sessions
    "totalRevenue",              # Total revenue (session-scoped)
]

# ADDITIONAL METRICS - COMPREHENSIVE LIST (ALL POSSIBLE GA4 METRICS)
# Organized by category. Feature selection will automatically filter out unusable ones.
SUCCESS_METRICS_ADDITIONAL = [
    # Session Metrics
    "bounceRate",                # Bounce rate (%)
    "averageSessionDuration",    # Average session duration (seconds)
    "engagedSessions",           # Engaged sessions count
    "engagementRate",            # Engagement rate (%)
    "sessionConversionRate",     # Session conversion rate
    "sessionsPerUser",           # Sessions per user
    # User Metrics
    "newUsers",                  # Number of new users
    "activeUsers",               # Active users count
    "active1DayUsers",           # Active users (1 day)
    "active7DayUsers",           # Active users (7 days)
    "active28DayUsers",          # Active users (28 days)
    "newUserConversionRate",     # New user conversion rate
    "returningUserConversionRate", # Returning user conversion rate
    # Page & Content Metrics
    "screenPageViews",           # Page views
    "screenPageViewsPerSession", # Page views per session
    "screenPageViewsPerUser",    # Page views per user
    "uniquePageViews",           # Unique page views
    "uniqueScreenPageViews",     # Unique screen page views
    # Event Metrics
    "eventCount",                # Total events
    "eventCountPerUser",         # Events per user
    "eventValue",                # Total event value
    "eventsPerSession",          # Events per session
    # Ecommerce/Item Metrics
    "itemRevenue",               # Item-level revenue (if available)
    "itemListClickEvents",       # Item list click events
    "itemListClickThroughRate",  # Item list click-through rate
    "itemListViewEvents",        # Item list view events
    "itemPromotionClickThroughRate", # Item promotion click-through rate
    "itemPromotionClickEvents",  # Item promotion click events
    "itemPromotionViewEvents",   # Item promotion view events
    "itemsPurchased",            # Items purchased
    "itemsViewed",               # Items viewed
    "itemsAddedToCart",          # Items added to cart
    "itemsRemovedFromCart",      # Items removed from cart
    # Purchase & Conversion Metrics
    "addToCarts",                # Add to cart events
    "checkouts",                 # Checkout events
    "purchases",                 # Purchases (alternative to ecommercePurchases)
    "purchaserRate",             # Purchaser rate (%)
    "purchasesPerUser",          # Purchases per user
    "averagePurchaseRevenue",    # Average purchase revenue
    "averageOrderValue",         # Average order value (AOV)
    "cartToViewRate",            # Cart to view rate
    "checkoutToCartRate",        # Checkout to cart rate
    "purchaseToViewRate",        # Purchase to view rate
    "cartToViewRatePerSession",  # Cart to view rate per session
    "checkoutToCartRatePerSession", # Checkout to cart rate per session
    "purchaseToViewRatePerSession", # Purchase to view rate per session
    # Engagement Metrics
    "userEngagementDuration",    # User engagement duration (seconds)
    "userEngagement",            # User engagement score
    "averageSessionDurationPerUser", # Average session duration per user
    # Conversion & Key Event Metrics
    "conversions",               # Conversions (if configured)
    "conversionRate",            # Conversion rate
    "conversionsPerUser",        # Conversions per user
    "keyEvents",                 # Key events count
    "keyEventRate",              # Key event rate
    "keyEventsPerUser",          # Key events per user
    "totalAdvertiserAdImpressionRevenue", # Total advertiser ad impression revenue
    # Scroll & Interaction Metrics
    "scrollDepth90",             # Scroll depth 90% events
    "scrollDepth75",             # Scroll depth 75% events
    "scrollDepth50",             # Scroll depth 50% events
    "scrollDepth25",             # Scroll depth 25% events
    "scrollDepth10",             # Scroll depth 10% events
    "scrollDepthThreshold",      # Scroll depth threshold
    # Video Metrics
    "videoStarts",               # Video start events
    "videoCompletions",          # Video completion events
    "videoProgress",             # Video progress
    "videoProgressRate",         # Video progress rate
    "videoSessions",             # Video sessions
    "videoSessionsPerUser",      # Video sessions per user
    "averageVideoViewDuration",  # Average video view duration
    "averageVideoViewPercentage", # Average video view percentage
    # File & Link Metrics
    "fileDownloads",             # File download events
    "linkClicks",                # Link click events
    "outboundLinkClicks",        # Outbound link clicks
    "outboundLinkClickRate",     # Outbound link click rate
    # Google Ads Metrics (if linked)
    "advertiserAdImpressions",   # Ad impressions (if Google Ads linked)
    "advertiserAdClicks",        # Ad clicks (if Google Ads linked)
    "advertiserAdCost",          # Ad cost (if Google Ads linked)
    "advertiserAdCostPerClick",  # Ad cost per click
    "advertiserAdCostPerConversion", # Ad cost per conversion
    "advertiserAdCostPerPurchase", # Ad cost per purchase
    "advertiserAdCostPerRevenue", # Ad cost per revenue
    "advertiserAdImpressionsPerSession", # Ad impressions per session
    "advertiserAdClicksPerSession", # Ad clicks per session
    "advertiserAdClickThroughRate", # Ad click-through rate
    "advertiserAdConversionRate", # Ad conversion rate
    "returnOnAdSpend",           # ROAS (if Google Ads linked)
    "advertiserAdRevenue",       # Ad revenue (if Google Ads linked)
    # Shopping Metrics (if Google Shopping enabled)
    "shoppingCartViewEvents",    # Shopping cart view events
    "shoppingCartAbandonRate",   # Shopping cart abandon rate
    "shoppingCartAddToCartRate", # Shopping cart add to cart rate
    "shoppingCartCheckoutRate",  # Shopping cart checkout rate
    # Publisher Metrics (if applicable)
    "publisherAdImpressions",    # Publisher ad impressions
    "publisherAdClicks",         # Publisher ad clicks
    "publisherAdRevenue",        # Publisher ad revenue
    "publisherAdClicksPerSession", # Publisher ad clicks per session
    "publisherAdImpressionsPerSession", # Publisher ad impressions per session
    # Search Metrics
    "organicGoogleSearchAveragePosition", # Organic Google search average position
    "organicGoogleSearchClicks", # Organic Google search clicks
    "organicGoogleSearchClickThroughRate", # Organic Google search click-through rate
    "organicGoogleSearchImpressions", # Organic Google search impressions
    "organicGoogleSearchQueryCount", # Organic Google search query count
    # Other Engagement Metrics
    "formStarts",                # Form start events
    "formSubmissions",           # Form submission events
    "formSubmissionRate",        # Form submission rate
    "searchEvents",              # Search events
    "searchResultViews",         # Search result views
    "searchResultClicks",        # Search result clicks
    "signUps",                   # Sign-up events
    "logins",                    # Login events
    # Time-Based Metrics
    "sessionDuration",           # Session duration (alternative)
    "totalUsers",                # Total users
    "firstTimePurchaserRate",    # First-time purchaser rate
    "firstTimePurchasers",       # First-time purchasers
    "returningPurchaserRate",    # Returning purchaser rate
    "returningPurchasers",       # Returning purchasers
    # Custom Metrics (Examples - actual ones depend on property configuration)
    # Note: Custom metrics follow pattern "customEvent:metricName" or "customUser:metricName"
    # These would need to be added per property
]

# Enable additional metrics? (Set to True to include them)
USE_ADDITIONAL_METRICS = False  # Start with False, can enable for deeper analysis

# Combine metrics based on setting
SUCCESS_METRICS = SUCCESS_METRICS_CORE + (SUCCESS_METRICS_ADDITIONAL if USE_ADDITIONAL_METRICS else [])

# Dimension sets to try (in order of preference - fewer dimensions = more compatible)
DIMENSION_SETS_TO_TRY = [
    CAMPAIGN_DIMENSIONS,                    # Try all dimensions first
    CAMPAIGN_DIMENSIONS[:7],                # First 7 dimensions
    CAMPAIGN_DIMENSIONS[:5],                # First 5 dimensions
    ["sessionCampaignName", "sessionSource", "sessionMedium", "deviceCategory", "region"],  # Core dimensions
    ["sessionCampaignName", "sessionSource", "sessionMedium"],  # Minimal set
]

# Outlier filtering configuration
FILTER_OUTLIERS = False  # Disabled - no outlier filtering applied
OUTLIER_SETTINGS = {
    "revenue_share_threshold": 0.30,      # Exclude campaigns with >30% of total revenue (relaxed from 15%)
    "purchase_share_threshold": 0.30,     # Exclude campaigns with >30% of total purchases (relaxed from 15%)
    "iqr_multiplier": 5.0,                # IQR method: exclude values beyond Q3 + (5.0 * IQR) (relaxed from 3.0)
    "min_campaigns_after_filter": 5,      # Minimum campaigns to keep after filtering
    "enable_keyword_rules": True,         # Filter campaigns with suspicious keywords
}

# Suspicious campaign keywords (test campaigns, internal, etc.)
SUSPICIOUS_CAMPAIGN_KEYWORDS = [
    "test",
    "internal",
    "placeholder",
    "sample",
    "not set",
    "untitled",
    "default",
    "staging",
    "dev ",
    "debug",
]

# Output directory
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\campaign_factor_analysis")
OUTPUT_DIR.mkdir(exist_ok=True)
CSVS_DIR = OUTPUT_DIR / "csvs"
REPORTS_DIR = OUTPUT_DIR / "reports"
PLOTS_DIR = OUTPUT_DIR / "plots"
for d in [CSVS_DIR, REPORTS_DIR, PLOTS_DIR]:
    d.mkdir(exist_ok=True)

##############################################################################
# AUTHENTICATION
##############################################################################

def ga4_authenticate():
    """Authenticate with GA4 API"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    secrets_dir = Path(r"C:\Users\User\Documents\GeoStatbid") / ".secrets"
    secrets_dir.mkdir(exist_ok=True)
    token_path = secrets_dir / "python_ga4_token.pickle"
    
    if token_path.exists():
        with token_path.open('rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_secrets_path = Path(r"C:\Users\User\Documents\GeoStatbid") / \
                "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets_path), SCOPES)
            creds = flow.run_local_server(port=0)
        
        with token_path.open('wb') as token:
            pickle.dump(creds, token)
    
    return BetaAnalyticsDataClient(credentials=creds)

##############################################################################
# DATA FETCHING
##############################################################################

def fetch_campaign_data(client, property_id, start_date, end_date, client_name):
    """Fetch campaign data - extracts with date + campaign, then combines with other dimensions"""
    print(f"\n  Fetching campaign data for {client_name}...")
    print(f"    Date range: {start_date} to {end_date}")
    
    # Step 1: Fetch base data (date + campaign + metrics)
    print(f"    Step 1: Fetching base campaign data (date + campaign + metrics)...")
    
    base_dimensions = ["date", "sessionCampaignName"]
    metric_sets_to_try = [
        ["sessions", "purchaseRevenue", "ecommercePurchases"],  # Core session metrics
        ["sessions", "purchaseRevenue"],
        ["sessions", "ecommercePurchases"],
        ["sessions", "totalRevenue"],
        ["sessions"],
    ]
    
    df_base = None
    successful_metrics = []
    
    for metric_set in metric_sets_to_try:
        try:
            request = RunReportRequest(
                property=f"properties/{property_id}",
                dimensions=[Dimension(name=d) for d in base_dimensions],
                metrics=[Metric(name=m) for m in metric_set],
                date_ranges=[DateRange(
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d")
                )],
                limit=50000
            )
            
            response = client.run_report(request)
            
            data = []
            for row in response.rows:
                row_data = {
                    'date': pd.to_datetime(row.dimension_values[0].value),
                    'sessionCampaignName': row.dimension_values[1].value if len(row.dimension_values) > 1 else "Unknown"
                }
                for idx, metric in enumerate(metric_set):
                    row_data[metric] = float(row.metric_values[idx].value) if idx < len(row.metric_values) else 0.0
                data.append(row_data)
            
            if data:
                df_base = pd.DataFrame(data)
                successful_metrics.extend(metric_set)
                print(f"      ✓ Fetched base data: {len(df_base):,} rows with {metric_set}")
                break
        except Exception as e:
            continue
    
    if df_base is None or df_base.empty:
        print(f"      ✗ Could not fetch base data")
        return pd.DataFrame()
    
    # Step 2: Fetch missing metrics individually if needed
    missing_metrics = [m for m in SUCCESS_METRICS if m not in df_base.columns and m not in successful_metrics]
    if missing_metrics:
        print(f"    Step 2: Fetching remaining metrics: {', '.join(missing_metrics)}...")
        
        for metric in missing_metrics:
            try:
                request = RunReportRequest(
                    property=f"properties/{property_id}",
                    dimensions=[Dimension(name="date"), Dimension(name="sessionCampaignName")],
                    metrics=[Metric(name=metric)],
                    date_ranges=[DateRange(
                        start_date=start_date.strftime("%Y-%m-%d"),
                        end_date=end_date.strftime("%Y-%m-%d")
                    )],
                    limit=50000
                )
                
                response = client.run_report(request)
                
                metric_data = {}
                for row in response.rows:
                    date_val = pd.to_datetime(row.dimension_values[0].value)
                    campaign = row.dimension_values[1].value if len(row.dimension_values) > 1 else "Unknown"
                    metric_value = float(row.metric_values[0].value) if row.metric_values else 0.0
                    
                    key = (date_val, campaign)
                    metric_data[key] = metric_value
                
                if metric_data:
                    df_base[metric] = df_base.apply(
                        lambda row: metric_data.get((row['date'], row['sessionCampaignName']), 0.0),
                        axis=1
                    )
                    print(f"      ✓ Fetched {metric}")
            except Exception as e:
                print(f"      ⚠️  Could not fetch {metric}: {str(e)[:100]}")
                df_base[metric] = 0.0
    
    # Step 3: Fetch additional dimensions separately and merge
    print(f"    Step 3: Fetching additional dimensions...")
    
    # Core campaign-level dimensions (always fetch)
    dimension_requests = [
        ("sessionSource", ["sessionCampaignName", "sessionSource"]),
        ("sessionMedium", ["sessionCampaignName", "sessionMedium"]),
        ("deviceCategory", ["sessionCampaignName", "deviceCategory"]),
        ("region", ["sessionCampaignName", "region"]),
        ("country", ["sessionCampaignName", "country"]),
        ("newVsReturning", ["sessionCampaignName", "newVsReturning"]),
    ]
    
    # Additional campaign-level dimensions (determined by strategy)
    # Check which additional dimensions are needed based on current CAMPAIGN_DIMENSIONS
    if "city" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("city", ["sessionCampaignName", "city"]))
    if "sessionDefaultChannelGroup" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("sessionDefaultChannelGroup", ["sessionCampaignName", "sessionDefaultChannelGroup"]))
    if "browser" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("browser", ["sessionCampaignName", "browser"]))
    if "operatingSystem" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("operatingSystem", ["sessionCampaignName", "operatingSystem"]))
    if "landingPage" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("landingPage", ["sessionCampaignName", "landingPage"]))
    if "hostName" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("hostName", ["sessionCampaignName", "hostName"]))
    if "userAgeBracket" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("userAgeBracket", ["sessionCampaignName", "userAgeBracket"]))
    if "userGender" in CAMPAIGN_DIMENSIONS:
        dimension_requests.append(("userGender", ["sessionCampaignName", "userGender"]))
    
    # Date-level dimensions (always fetch)
    date_dimension_requests = [
        ("dayOfWeek", ["date", "dayOfWeek"]),
        ("hour", ["date", "hour"]),
    ]
    
    dimension_dfs = {}
    
    # Fetch campaign-level dimensions
    for dim_name, dim_set in dimension_requests:
        try:
            request = RunReportRequest(
                property=f"properties/{property_id}",
                dimensions=[Dimension(name=d) for d in dim_set],
                metrics=[Metric(name="sessions")],
                date_ranges=[DateRange(
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d")
                )],
                limit=50000
            )
            
            response = client.run_report(request)
            dim_data = []
            
            for row in response.rows:
                campaign = row.dimension_values[0].value
                dim_value = row.dimension_values[1].value if len(row.dimension_values) > 1 else "Unknown"
                
                dim_data.append({
                    'key': campaign,
                    dim_name: dim_value.replace('(not set)', 'Unknown') if dim_value else 'Unknown'
                })
            
            if dim_data:
                dim_df = pd.DataFrame(dim_data)
                # Get most common value per campaign (since campaigns may have multiple values)
                dim_df = dim_df.groupby('key')[dim_name].agg(lambda x: x.mode()[0] if len(x.mode()) > 0 else 'Unknown').reset_index()
                dimension_dfs[dim_name] = dim_df
                print(f"      ✓ Fetched {len(dim_df):,} campaign mappings for {dim_name}")
        
        except Exception as e:
            print(f"      ⚠️  Could not fetch {dim_name}: {str(e)[:100]}")
            continue
    
    # Fetch date-based dimensions
    for dim_name, dim_set in date_dimension_requests:
        try:
            request = RunReportRequest(
                property=f"properties/{property_id}",
                dimensions=[Dimension(name=d) for d in dim_set],
                metrics=[Metric(name="sessions")],
                date_ranges=[DateRange(
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d")
                )],
                limit=50000
            )
            
            response = client.run_report(request)
            dim_data = []
            
            for row in response.rows:
                date_val = row.dimension_values[0].value
                dim_value = row.dimension_values[1].value if len(row.dimension_values) > 1 else "Unknown"
                
                dim_data.append({
                    'date': pd.to_datetime(date_val),
                    dim_name: dim_value.replace('(not set)', 'Unknown') if dim_value else 'Unknown'
                })
            
            if dim_data:
                dim_df = pd.DataFrame(dim_data)
                # Get most common value per date
                dim_df = dim_df.groupby('date')[dim_name].agg(lambda x: x.mode()[0] if len(x.mode()) > 0 else 'Unknown').reset_index()
                dimension_dfs[dim_name] = dim_df
                print(f"      ✓ Fetched {len(dim_df):,} date mappings for {dim_name}")
        
        except Exception as e:
            print(f"      ⚠️  Could not fetch {dim_name}: {str(e)[:100]}")
            continue
    
    # Merge all dimension data into base dataframe
    print(f"    Step 4: Combining all dimension data...")
    
    # Merge campaign-level dimensions
    for dim_name, dim_df in dimension_dfs.items():
        if dim_name in ["dayOfWeek", "hour"]:
            # Merge by date
            df_base = df_base.merge(
                dim_df[['date', dim_name]],
                on='date',
                how='left'
            )
        else:
            # Merge by campaign
            df_base = df_base.merge(
                dim_df.rename(columns={'key': 'sessionCampaignName'}),
                on='sessionCampaignName',
                how='left'
            )
        
        # Fill missing values
        if dim_name in df_base.columns:
            df_base[dim_name] = df_base[dim_name].fillna('Unknown')
    
    # Fill any remaining missing dimension columns with 'Unknown'
    for dim in CAMPAIGN_DIMENSIONS:
        if dim not in df_base.columns:
            df_base[dim] = 'Unknown'
    
    # Clean up data
    for dim in CAMPAIGN_DIMENSIONS:
        if dim in df_base.columns:
            df_base[dim] = df_base[dim].replace(['(not set)', '', None], 'Unknown').fillna('Unknown')
    
    # Calculate derived metrics
    if 'sessions' in df_base.columns and 'ecommercePurchases' in df_base.columns:
        df_base['conversion_rate'] = (df_base['ecommercePurchases'] / df_base['sessions'] * 100).replace([np.inf, -np.inf], 0).fillna(0)
    if 'sessions' in df_base.columns and 'purchaseRevenue' in df_base.columns:
        df_base['revenue_per_session'] = (df_base['purchaseRevenue'] / df_base['sessions']).replace([np.inf, -np.inf], 0).fillna(0)
    elif 'sessions' in df_base.columns and 'totalRevenue' in df_base.columns:
        df_base['revenue_per_session'] = (df_base['totalRevenue'] / df_base['sessions']).replace([np.inf, -np.inf], 0).fillna(0)
    
    # Additional derived metrics (if additional metrics are enabled)
    if USE_ADDITIONAL_METRICS:
        # Calculate engagement metrics if available
        if 'engagedSessions' in df_base.columns and 'sessions' in df_base.columns:
            df_base['engagement_rate_calc'] = (df_base['engagedSessions'] / df_base['sessions'] * 100).replace([np.inf, -np.inf], 0).fillna(0)
        
        # Calculate checkout rate if available
        if 'checkouts' in df_base.columns and 'sessions' in df_base.columns:
            df_base['checkout_rate'] = (df_base['checkouts'] / df_base['sessions'] * 100).replace([np.inf, -np.inf], 0).fillna(0)
        
        # Calculate add to cart rate if available
        if 'addToCarts' in df_base.columns and 'sessions' in df_base.columns:
            df_base['add_to_cart_rate'] = (df_base['addToCarts'] / df_base['sessions'] * 100).replace([np.inf, -np.inf], 0).fillna(0)
        
        # Calculate pages per session if available
        if 'screenPageViews' in df_base.columns and 'sessions' in df_base.columns:
            df_base['pages_per_session'] = (df_base['screenPageViews'] / df_base['sessions']).replace([np.inf, -np.inf], 0).fillna(0)
    
    print(f"    ✓ Combined data: {len(df_base):,} rows, {df_base['sessionCampaignName'].nunique() if 'sessionCampaignName' in df_base.columns else 0} unique campaigns")
    
    return df_base

##############################################################################
# OUTLIER DETECTION
##############################################################################

def detect_outlier_campaigns(df, client_name):
    """Detect and filter outlier campaigns that may skew analysis."""
    if not FILTER_OUTLIERS or df.empty or 'sessionCampaignName' not in df.columns:
        return df, []
    
    settings = OUTLIER_SETTINGS
    original_count = len(df)
    outlier_campaigns = []
    outlier_notes = []
    
    # Aggregate by campaign
    revenue_cols = [col for col in ['purchaseRevenue', 'totalRevenue'] if col in df.columns]
    purchase_cols = [col for col in ['ecommercePurchases'] if col in df.columns]
    
    if not revenue_cols and not purchase_cols:
        return df, []
    
    # Calculate campaign totals
    agg_dict = {}
    if revenue_cols:
        agg_dict[revenue_cols[0]] = 'sum'
    if purchase_cols:
        agg_dict[purchase_cols[0]] = 'sum'
    if 'sessions' in df.columns:
        agg_dict['sessions'] = 'sum'
    
    campaign_totals = df.groupby('sessionCampaignName').agg(agg_dict).reset_index()
    
    # Method 1: Share-based filtering (dominant campaigns)
    total_revenue = campaign_totals[revenue_cols[0]].sum() if revenue_cols else 0
    total_purchases = campaign_totals[purchase_cols[0]].sum() if purchase_cols else 0
    
    candidate_campaigns = set()
    
    # Revenue share threshold
    if total_revenue > 0 and settings.get("revenue_share_threshold", 0) > 0:
        campaign_totals['revenue_share'] = campaign_totals[revenue_cols[0]] / total_revenue
        high_revenue_mask = campaign_totals['revenue_share'] >= settings["revenue_share_threshold"]
        high_revenue_campaigns = campaign_totals.loc[high_revenue_mask, 'sessionCampaignName'].tolist()
        candidate_campaigns.update(high_revenue_campaigns)
        
        if high_revenue_campaigns:
            outlier_notes.append(f"High revenue share campaigns: {len(high_revenue_campaigns)}")
            for camp in high_revenue_campaigns[:5]:  # Show top 5
                share = campaign_totals.loc[campaign_totals['sessionCampaignName'] == camp, 'revenue_share'].iloc[0]
                outlier_notes.append(f"  - {camp}: {share*100:.1f}% of revenue")
    
    # Purchase share threshold
    if total_purchases > 0 and settings.get("purchase_share_threshold", 0) > 0:
        campaign_totals['purchase_share'] = campaign_totals[purchase_cols[0]] / total_purchases
        high_purchase_mask = campaign_totals['purchase_share'] >= settings["purchase_share_threshold"]
        high_purchase_campaigns = campaign_totals.loc[high_purchase_mask, 'sessionCampaignName'].tolist()
        candidate_campaigns.update(high_purchase_campaigns)
        
        if high_purchase_campaigns:
            outlier_notes.append(f"High purchase share campaigns: {len(high_purchase_campaigns)}")
            for camp in high_purchase_campaigns[:5]:  # Show top 5
                share = campaign_totals.loc[campaign_totals['sessionCampaignName'] == camp, 'purchase_share'].iloc[0]
                outlier_notes.append(f"  - {camp}: {share*100:.1f}% of purchases")
    
    # Method 2: Keyword-based filtering
    if settings.get("enable_keyword_rules", True):
        campaign_names_lower = campaign_totals['sessionCampaignName'].str.lower()
        for keyword in SUSPICIOUS_CAMPAIGN_KEYWORDS:
            mask = campaign_names_lower.str.contains(keyword, na=False, regex=False)
            keyword_campaigns = campaign_totals.loc[mask, 'sessionCampaignName'].tolist()
            if keyword_campaigns:
                candidate_campaigns.update(keyword_campaigns)
                outlier_notes.append(f"Keyword '{keyword}' matched: {len(keyword_campaigns)} campaigns")
    
    # Method 3: IQR-based statistical outliers (for revenue and purchases)
    iqr_multiplier = settings.get("iqr_multiplier", 3.0)
    
    for metric_col in revenue_cols + purchase_cols:
        if metric_col not in campaign_totals.columns:
            continue
        
        Q1 = campaign_totals[metric_col].quantile(0.25)
        Q3 = campaign_totals[metric_col].quantile(0.75)
        IQR = Q3 - Q1
        
        if IQR > 0:
            lower_bound = Q1 - (iqr_multiplier * IQR)
            upper_bound = Q3 + (iqr_multiplier * IQR)
            
            # Only filter upper outliers (very high values)
            upper_outliers = campaign_totals[
                campaign_totals[metric_col] > upper_bound
            ]['sessionCampaignName'].tolist()
            
            if upper_outliers:
                candidate_campaigns.update(upper_outliers)
                outlier_notes.append(f"IQR outliers for {metric_col}: {len(upper_outliers)} campaigns")
    
    # Remove candidate campaigns if we'll still have enough data
    if candidate_campaigns:
        unique_campaigns_remaining = len(campaign_totals) - len(candidate_campaigns)
        min_campaigns = settings.get("min_campaigns_after_filter", 5)
        
        if unique_campaigns_remaining >= min_campaigns:
            outlier_campaigns = list(candidate_campaigns)
            
            # Calculate impact before filtering
            outlier_revenue = 0
            outlier_purchases = 0
            outlier_rows = 0
            
            if outlier_campaigns:
                outlier_mask = df['sessionCampaignName'].isin(outlier_campaigns)
                outlier_rows = outlier_mask.sum()
                
                if revenue_cols:
                    outlier_revenue = df.loc[outlier_mask, revenue_cols[0]].sum()
                if purchase_cols:
                    outlier_purchases = df.loc[outlier_mask, purchase_cols[0]].sum()
                
                # Filter from dataframe
                df_filtered = df[~outlier_mask].copy()
                
                if len(df_filtered) >= 10:  # Ensure we have enough data after filtering
                    outlier_notes.append(f"\nFiltered: {len(outlier_campaigns)} campaigns")
                    outlier_notes.append(f"  Rows removed: {outlier_rows:,} / {len(df):,} ({outlier_rows/len(df)*100:.1f}%)")
                    if revenue_cols:
                        outlier_notes.append(f"  Revenue removed: ${outlier_revenue:,.2f} ({outlier_revenue/total_revenue*100:.1f}% of total)")
                    if purchase_cols:
                        outlier_notes.append(f"  Purchases removed: {outlier_purchases:,.0f} ({outlier_purchases/total_purchases*100:.1f}% of total)")
                    outlier_notes.append(f"  Remaining: {len(df_filtered):,} rows, {unique_campaigns_remaining} campaigns")
                    
                    return df_filtered, outlier_notes
                else:
                    outlier_notes.append(f"⚠️  Filtering would leave too few rows ({len(df_filtered)}). Skipping outlier removal.")
    
    return df, outlier_notes

##############################################################################
# CORRELATION ANALYSIS
##############################################################################

def calculate_correlations(df, target_metrics=['purchaseRevenue', 'ecommercePurchases'], dimensions=None):
    """Calculate correlations between categorical factors and target metrics"""
    correlations = {}
    
    # Use provided dimensions or default
    if dimensions is None:
        dimensions = CAMPAIGN_DIMENSIONS
    
    # Get categorical columns (dimensions)
    categorical_cols = [col for col in dimensions if col in df.columns]
    
    for target in target_metrics:
        if target not in df.columns:
            continue
        
        target_correlations = []
        
        for cat_col in categorical_cols:
            # For categorical variables, use point-biserial or Cramér's V
            # First, get mean target value per category
            category_means = df.groupby(cat_col)[target].mean()
            category_counts = df.groupby(cat_col)[target].count()
            
            # Calculate variance explained
            overall_mean = df[target].mean()
            ss_total = ((df[target] - overall_mean) ** 2).sum()
            
            ss_between = 0
            for cat_val in category_means.index:
                count = category_counts.get(cat_val, 0)
                mean_val = category_means[cat_val]
                ss_between += count * (mean_val - overall_mean) ** 2
            
            variance_explained = ss_between / ss_total if ss_total > 0 else 0
            
            # Calculate correlation using encoded values
            try:
                le = LabelEncoder()
                encoded = le.fit_transform(df[cat_col].astype(str))
                
                # Only calculate if we have variation
                if len(np.unique(encoded)) > 1 and df[target].std() > 0:
                    corr_coef, p_value = stats.pearsonr(encoded, df[target])
                else:
                    corr_coef, p_value = 0, 1
            except:
                corr_coef, p_value = 0, 1
            
            # Get top category
            top_category = category_means.idxmax() if len(category_means) > 0 else "Unknown"
            top_category_mean = category_means.max() if len(category_means) > 0 else 0
            
            target_correlations.append({
                'factor': cat_col,
                'variance_explained': variance_explained,
                'correlation': corr_coef,
                'p_value': p_value,
                'unique_values': len(category_means),
                'top_category': top_category,
                'top_category_mean': top_category_mean
            })
        
        # Sort by variance explained
        target_correlations.sort(key=lambda x: x['variance_explained'], reverse=True)
        correlations[target] = target_correlations
    
    return correlations

##############################################################################
# ADAPTIVE DIMENSION SELECTION
##############################################################################

def get_adaptive_dimensions(data_size, strategy=DIMENSION_STRATEGY):
    """Select dimensions adaptively based on data size and strategy"""
    if strategy == "core_only":
        return CAMPAIGN_DIMENSIONS_CORE.copy()
    elif strategy == "selective":
        return CAMPAIGN_DIMENSIONS_CORE + SELECTIVE_ADDITIONAL_DIMENSIONS
    elif strategy == "all":
        return CAMPAIGN_DIMENSIONS_CORE + CAMPAIGN_DIMENSIONS_ADDITIONAL
    else:  # adaptive
        # Use selective additional dimensions if enough data
        if data_size >= MIN_ROWS_FOR_ADDITIONAL:
            # Check if we have enough rows per dimension
            total_dims = len(CAMPAIGN_DIMENSIONS_CORE) + len(SELECTIVE_ADDITIONAL_DIMENSIONS)
            if data_size >= total_dims * MIN_ROWS_PER_DIMENSION:
                return CAMPAIGN_DIMENSIONS_CORE + SELECTIVE_ADDITIONAL_DIMENSIONS
            else:
                # Use fewer dimensions - keep only core
                return CAMPAIGN_DIMENSIONS_CORE.copy()
        else:
            # Not enough data for additional dimensions
            return CAMPAIGN_DIMENSIONS_CORE.copy()

##############################################################################
# FEATURE SELECTION
##############################################################################

def select_top_features(importance_dict, threshold=FEATURE_SELECTION_THRESHOLD, min_features=MIN_FEATURES_TO_KEEP, max_features=MAX_FEATURES_TO_KEEP):
    """Select top features based on importance threshold and limits"""
    # Sort by importance
    sorted_features = sorted(importance_dict.items(), key=lambda x: x[1]['importance'], reverse=True)
    
    # Filter by threshold
    filtered_features = [(feat, data) for feat, data in sorted_features if data['importance'] >= threshold]
    
    # Enforce min/max limits
    if len(filtered_features) < min_features:
        # Keep at least min_features (top N)
        filtered_features = sorted_features[:min_features]
    elif len(filtered_features) > max_features:
        # Keep only top max_features
        filtered_features = filtered_features[:max_features]
    
    # Return selected feature names
    return [feat for feat, data in filtered_features]

##############################################################################
# FEATURE IMPORTANCE (RANDOM FOREST) WITH FEATURE SELECTION
##############################################################################

def calculate_feature_importance(df, target_metrics=['purchaseRevenue', 'ecommercePurchases'], dimensions=None):
    """Calculate feature importance using Random Forest with optional feature selection"""
    feature_importance = {}
    
    # Use provided dimensions or default
    if dimensions is None:
        dimensions = CAMPAIGN_DIMENSIONS
    
    # Prepare categorical features
    categorical_cols = [col for col in dimensions if col in df.columns]
    
    if len(categorical_cols) == 0:
        return {}
    
    # Encode categorical variables
    encoded_df = df.copy()
    label_encoders = {}
    
    for col in categorical_cols:
        le = LabelEncoder()
        encoded_df[col] = le.fit_transform(encoded_df[col].astype(str))
        label_encoders[col] = le
    
    X = encoded_df[categorical_cols].fillna(0)
    
    for target in target_metrics:
        if target not in df.columns:
            continue
        
        y = df[target].fillna(0)
        
        # Only train if we have enough data and variation
        if len(df) < 10 or y.std() == 0:
            continue
        
        try:
            # Split data
            if len(df) > 100:
                X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            else:
                X_train, X_test, y_train, y_test = X, X, y, y
            
            # First pass: Get initial feature importance
            rf_first = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42, n_jobs=-1)
            rf_first.fit(X_train, y_train)
            first_importances = rf_first.feature_importances_
            
            # Build initial importance dict
            initial_importance_dict = {}
            for idx, col in enumerate(categorical_cols):
                initial_importance_dict[col] = {
                    'importance': float(first_importances[idx]),
                    'rank': 0
                }
            
            # Feature selection: select top features
            selected_features = categorical_cols.copy()
            if USE_FEATURE_SELECTION and len(categorical_cols) > MIN_FEATURES_TO_KEEP:
                selected_features = select_top_features(initial_importance_dict)
                print(f"      Feature selection: {len(categorical_cols)} → {len(selected_features)} features")
            
            # Second pass: Train with selected features only
            X_selected = encoded_df[selected_features].fillna(0)
            if len(df) > 100:
                X_train_sel, X_test_sel, y_train_sel, y_test_sel = train_test_split(
                    X_selected, y, test_size=0.2, random_state=42
                )
            else:
                X_train_sel, X_test_sel, y_train_sel, y_test_sel = X_selected, X_selected, y, y
            
            rf = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42, n_jobs=-1)
            rf.fit(X_train_sel, y_train_sel)
            
            # Get final feature importance
            importances = rf.feature_importances_
            
            # Calculate R² score
            y_pred = rf.predict(X_test_sel)
            r2 = r2_score(y_test_sel, y_pred)
            mae = mean_absolute_error(y_test_sel, y_pred)
            
            # Store results (only selected features)
            importance_dict = {}
            for idx, col in enumerate(selected_features):
                importance_dict[col] = {
                    'importance': float(importances[idx]),
                    'rank': 0
                }
            
            # Rank features
            sorted_features = sorted(importance_dict.items(), key=lambda x: x[1]['importance'], reverse=True)
            for rank, (feature, data) in enumerate(sorted_features, 1):
                importance_dict[feature]['rank'] = rank
            
            feature_importance[target] = {
                'importances': importance_dict,
                'r2_score': float(r2),
                'mae': float(mae),
                'model_performance': 'Good' if r2 > 0.3 else 'Moderate' if r2 > 0.1 else 'Poor',
                'features_used': len(selected_features),
                'features_original': len(categorical_cols)
            }
            
        except Exception as e:
            print(f"    ⚠️  Could not calculate feature importance for {target}: {e}")
            continue
    
    return feature_importance

##############################################################################
# TOP CATEGORY ANALYSIS
##############################################################################

def analyze_top_categories(df, target_metrics=['purchaseRevenue', 'ecommercePurchases'], dimensions=None):
    """Analyze top-performing categories for each factor"""
    top_categories = {}
    
    # Use provided dimensions or default
    if dimensions is None:
        dimensions = CAMPAIGN_DIMENSIONS
    
    categorical_cols = [col for col in dimensions if col in df.columns]
    
    for target in target_metrics:
        if target not in df.columns:
            continue
        
        target_top = {}
        
        for cat_col in categorical_cols:
            grouped = df.groupby(cat_col).agg({
                target: ['sum', 'mean', 'count']
            }).reset_index()
            grouped.columns = [cat_col, f'{target}_sum', f'{target}_mean', 'count']
            grouped = grouped.sort_values(f'{target}_sum', ascending=False)
            
            top_10 = grouped.head(10).to_dict('records')
            target_top[cat_col] = top_10
        
        top_categories[target] = target_top
    
    return top_categories

##############################################################################
# VISUALIZATION
##############################################################################

def create_visualizations(correlations, feature_importance, top_categories, client_name, output_dir):
    """Create visualization plots"""
    print(f"\n  Generating visualizations...")
    
    fig_size = (14, 10)
    
    # 1. Correlation Heatmap for Revenue
    if 'purchaseRevenue' in correlations or 'totalRevenue' in correlations:
        fig, axes = plt.subplots(2, 2, figsize=fig_size)
        fig.suptitle(f'{client_name} - Campaign Factor Analysis', fontsize=16, fontweight='bold')
        
        # Revenue correlations
        rev_corr = pd.DataFrame(correlations.get('purchaseRevenue', correlations.get('totalRevenue', {})))
        if len(rev_corr) > 0:
            axes[0, 0].barh(range(len(rev_corr)), rev_corr['variance_explained'], color='steelblue')
            axes[0, 0].set_yticks(range(len(rev_corr)))
            axes[0, 0].set_yticklabels(rev_corr['factor'], fontsize=9)
            axes[0, 0].set_xlabel('Variance Explained (%)', fontweight='bold')
            axes[0, 0].set_title('Revenue - Variance Explained by Factor', fontweight='bold')
            axes[0, 0].grid(axis='x', alpha=0.3)
        
        # Purchase correlations
        if 'ecommercePurchases' in correlations:
            purch_corr = pd.DataFrame(correlations.get('ecommercePurchases', {}))
            if len(purch_corr) > 0:
                axes[0, 1].barh(range(len(purch_corr)), purch_corr['variance_explained'], color='darkgreen')
                axes[0, 1].set_yticks(range(len(purch_corr)))
                axes[0, 1].set_yticklabels(purch_corr['factor'], fontsize=9)
                axes[0, 1].set_xlabel('Variance Explained (%)', fontweight='bold')
                axes[0, 1].set_title('Purchases - Variance Explained by Factor', fontweight='bold')
                axes[0, 1].grid(axis='x', alpha=0.3)
        
        # Feature importance - Revenue
        rev_targets = [t for t in ['purchaseRevenue', 'totalRevenue'] if t in feature_importance]
        if rev_targets:
            fi_rev = feature_importance[rev_targets[0]]['importances']
            fi_df_rev = pd.DataFrame([{'factor': k, 'importance': v['importance']} for k, v in fi_rev.items()])
            fi_df_rev = fi_df_rev.sort_values('importance', ascending=True)
            axes[1, 0].barh(range(len(fi_df_rev)), fi_df_rev['importance'], color='coral')
            axes[1, 0].set_yticks(range(len(fi_df_rev)))
            axes[1, 0].set_yticklabels(fi_df_rev['factor'], fontsize=9)
            axes[1, 0].set_xlabel('Feature Importance', fontweight='bold')
            axes[1, 0].set_title(f'{rev_targets[0]} - Random Forest Feature Importance\n(R² = {feature_importance[rev_targets[0]]["r2_score"]:.3f})', fontweight='bold')
            axes[1, 0].grid(axis='x', alpha=0.3)
        
        # Feature importance - Purchases
        purch_targets = [t for t in ['ecommercePurchases'] if t in feature_importance]
        if purch_targets:
            fi_purch = feature_importance[purch_targets[0]]['importances']
            fi_df_purch = pd.DataFrame([{'factor': k, 'importance': v['importance']} for k, v in fi_purch.items()])
            fi_df_purch = fi_df_purch.sort_values('importance', ascending=True)
            axes[1, 1].barh(range(len(fi_df_purch)), fi_df_purch['importance'], color='gold')
            axes[1, 1].set_yticks(range(len(fi_df_purch)))
            axes[1, 1].set_yticklabels(fi_df_purch['factor'], fontsize=9)
            axes[1, 1].set_xlabel('Feature Importance', fontweight='bold')
            axes[1, 1].set_title(f'{purch_targets[0]} - Random Forest Feature Importance\n(R² = {feature_importance[purch_targets[0]]["r2_score"]:.3f})', fontweight='bold')
            axes[1, 1].grid(axis='x', alpha=0.3)
        
        plt.tight_layout()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        plot_file = output_dir / f"{client_name.replace(' ', '_').replace('.', '')}_CAMPAIGN_FACTOR_ANALYSIS_{timestamp}.png"
        plt.savefig(plot_file, dpi=150, bbox_inches='tight')
        plt.close()
        print(f"    ✓ Saved visualization: {plot_file.name}")
        
        return str(plot_file)
    
    return None

##############################################################################
# REPORT GENERATION
##############################################################################

def generate_report(client_name, df, correlations, feature_importance, top_categories, plot_file, start_date, end_date, outlier_notes=None):
    """Generate comprehensive analysis report"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = REPORTS_DIR / f"{client_name.replace(' ', '_').replace('.', '')}_CAMPAIGN_FACTOR_ANALYSIS_{timestamp}.txt"
    
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write("="*100 + "\n")
        f.write(f"CAMPAIGN FACTOR ANALYSIS REPORT - {client_name}\n")
        f.write("="*100 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}\n")
        f.write(f"Total Rows Analyzed: {len(df):,}\n")
        f.write(f"Unique Campaigns: {df['sessionCampaignName'].nunique() if 'sessionCampaignName' in df.columns else 0}\n")
        
        # Add outlier filtering information
        if outlier_notes and len(outlier_notes) > 0:
            f.write(f"\nOUTLIER FILTERING:\n")
            f.write("-" * 100 + "\n")
            for note in outlier_notes:
                f.write(f"{note}\n")
            f.write("\n")
        elif FILTER_OUTLIERS:
            f.write(f"Outlier Filtering: Enabled but no outliers detected\n\n")
        else:
            f.write(f"Outlier Filtering: Disabled\n\n")
        
        # Summary Statistics
        f.write("="*100 + "\n")
        f.write("SUMMARY STATISTICS\n")
        f.write("="*100 + "\n\n")
        
        for metric in SUCCESS_METRICS:
            if metric in df.columns:
                f.write(f"{metric}:\n")
                f.write(f"  Total: {df[metric].sum():,.2f}\n")
                f.write(f"  Mean: {df[metric].mean():,.2f}\n")
                f.write(f"  Median: {df[metric].median():,.2f}\n")
                f.write(f"  Std Dev: {df[metric].std():,.2f}\n")
                f.write(f"  Min: {df[metric].min():,.2f}\n")
                f.write(f"  Max: {df[metric].max():,.2f}\n\n")
        
        # Correlation Analysis
        for target in ['purchaseRevenue', 'ecommercePurchases', 'totalRevenue']:
            if target not in correlations:
                continue
            
            f.write("="*100 + "\n")
            f.write(f"FACTORS AFFECTING {target.upper()} (Ranked by Variance Explained)\n")
            f.write("="*100 + "\n\n")
            
            for rank, corr_data in enumerate(correlations[target][:10], 1):
                f.write(f"{rank}. {corr_data['factor']}\n")
                f.write(f"   Variance Explained: {corr_data['variance_explained']*100:.2f}%\n")
                f.write(f"   Correlation: {corr_data['correlation']:.4f}\n")
                f.write(f"   P-value: {corr_data['p_value']:.4f} {'***' if corr_data['p_value'] < 0.001 else '**' if corr_data['p_value'] < 0.01 else '*' if corr_data['p_value'] < 0.05 else ''}\n")
                f.write(f"   Unique Values: {corr_data['unique_values']}\n")
                f.write(f"   Top Category: {corr_data['top_category']} (Mean: {corr_data['top_category_mean']:,.2f})\n\n")
            
            f.write("\n")
        
        # Feature Importance
        for target in ['purchaseRevenue', 'ecommercePurchases', 'totalRevenue']:
            if target not in feature_importance:
                continue
            
            f.write("="*100 + "\n")
            f.write(f"RANDOM FOREST FEATURE IMPORTANCE - {target.upper()}\n")
            f.write("="*100 + "\n\n")
            
            fi_data = feature_importance[target]
            f.write(f"Model Performance: {fi_data['model_performance']}\n")
            f.write(f"R² Score: {fi_data['r2_score']:.4f}\n")
            f.write(f"Mean Absolute Error: {fi_data['mae']:,.2f}\n")
            
            # Show feature selection info if available
            if 'features_used' in fi_data and 'features_original' in fi_data:
                if fi_data['features_original'] != fi_data['features_used']:
                    f.write(f"Features: {fi_data['features_used']} selected from {fi_data['features_original']} original (feature selection applied)\n")
            f.write("\n")
            
            sorted_fi = sorted(fi_data['importances'].items(), key=lambda x: x[1]['importance'], reverse=True)
            
            for rank, (factor, data) in enumerate(sorted_fi, 1):
                f.write(f"{rank}. {factor}\n")
                f.write(f"   Importance: {data['importance']:.4f}\n\n")
            
            f.write("\n")
        
        # Top Categories
        for target in ['purchaseRevenue', 'ecommercePurchases', 'totalRevenue']:
            if target not in top_categories:
                continue
            
            f.write("="*100 + "\n")
            f.write(f"TOP PERFORMING CATEGORIES - {target.upper()}\n")
            f.write("="*100 + "\n\n")
            
            for factor, top_list in top_categories[target].items():
                if len(top_list) == 0:
                    continue
                
                f.write(f"{factor}:\n")
                f.write(f"  Top 5 Categories:\n")
                for idx, cat_data in enumerate(top_list[:5], 1):
                    f.write(f"    {idx}. {cat_data[factor][:60]:60} | Total: {cat_data[f'{target}_sum']:,.2f} | Mean: {cat_data[f'{target}_mean']:,.2f} | Count: {cat_data['count']:,}\n")
                f.write("\n")
            
            f.write("\n")
        
        # Recommendations
        f.write("="*100 + "\n")
        f.write("KEY INSIGHTS & RECOMMENDATIONS\n")
        f.write("="*100 + "\n\n")
        
        if 'purchaseRevenue' in correlations or 'totalRevenue' in correlations and len(correlations.get('purchaseRevenue', correlations.get('totalRevenue', {}))) > 0:
            top_factor = correlations.get('purchaseRevenue', correlations.get('totalRevenue', {}))[0]
            f.write(f"1. STRONGEST FACTOR FOR REVENUE: {top_factor['factor']}\n")
            f.write(f"   - Explains {top_factor['variance_explained']*100:.2f}% of revenue variance\n")
            f.write(f"   - Top performing category: {top_factor['top_category']}\n")
            f.write(f"   - Recommendation: Focus optimization efforts on this factor\n\n")
        
        if 'ecommercePurchases' in correlations and len(correlations.get('ecommercePurchases', {})) > 0:
            top_factor = correlations.get('ecommercePurchases', {})[0]
            f.write(f"2. STRONGEST FACTOR FOR PURCHASES: {top_factor['factor']}\n")
            f.write(f"   - Explains {top_factor['variance_explained']*100:.2f}% of purchase variance\n")
            f.write(f"   - Top performing category: {top_factor['top_category']}\n")
            f.write(f"   - Recommendation: Allocate resources to maximize this factor's impact\n\n")
        
        if plot_file:
            f.write(f"3. Visualization saved: {plot_file}\n\n")
        
        f.write("="*100 + "\n")
    
    print(f"    ✓ Report saved: {report_file.name}")
    return str(report_file)

##############################################################################
# MAIN PROCESSING
##############################################################################

def analyze_client(client_info):
    """Analyze a single client"""
    client_name = client_info["name"]
    property_id = client_info["ga4"]
    
    print("\n" + "="*100)
    print(f"ANALYZING: {client_name}")
    print("="*100)
    
    try:
        # Authenticate
        client = ga4_authenticate()
        
        # Set date range (last 6 months)
        end_date = date.today() - timedelta(days=1)
        start_date = end_date - relativedelta(months=6)
        
        # Determine dimensions to use (adaptive based on strategy)
        global CAMPAIGN_DIMENSIONS
        if DIMENSION_STRATEGY == "adaptive":
            # Will adjust after fetching data based on actual data size
            dimensions_to_use = CAMPAIGN_DIMENSIONS_CORE + SELECTIVE_ADDITIONAL_DIMENSIONS
        else:
            dimensions_to_use = CAMPAIGN_DIMENSIONS
        
        # Temporarily set global dimensions for fetch_campaign_data
        original_dimensions = CAMPAIGN_DIMENSIONS
        CAMPAIGN_DIMENSIONS = dimensions_to_use
        
        # Fetch data
        df = fetch_campaign_data(client, property_id, start_date, end_date, client_name)
        
        # Restore original dimensions
        CAMPAIGN_DIMENSIONS = original_dimensions
        
        if df.empty or len(df) < 10:
            print(f"    ⚠️  Insufficient data for {client_name}")
            return False
        
        # Filter out rows with zero revenue and purchases (optional)
        revenue_cols = [col for col in ['purchaseRevenue', 'totalRevenue'] if col in df.columns]
        purchase_cols = [col for col in ['ecommercePurchases'] if col in df.columns]
        
        if revenue_cols and purchase_cols:
            mask = (df[revenue_cols[0]] > 0) | (df[purchase_cols[0]] > 0)
            if mask.sum() > 10:  # Only filter if we have enough data
                df = df[mask].copy()
        elif revenue_cols:
            mask = df[revenue_cols[0]] > 0
            if mask.sum() > 10:
                df = df[mask].copy()
        elif purchase_cols:
            mask = df[purchase_cols[0]] > 0
            if mask.sum() > 10:
                df = df[mask].copy()
        
        if len(df) < 10:
            print(f"    ⚠️  Insufficient data with conversions for {client_name}")
            return False
        
        # Filter outliers
        outlier_notes = []
        if FILTER_OUTLIERS:
            print(f"\n  Detecting and filtering outliers...")
            df_filtered, outlier_notes = detect_outlier_campaigns(df, client_name)
            
            if outlier_notes and len(outlier_notes) > 0:
                filtered_count = len(df) - len(df_filtered)
                if filtered_count > 0:
                    print(f"    ✓ Filtered {filtered_count:,} rows ({filtered_count/len(df)*100:.1f}%)")
                    for note in outlier_notes[:10]:  # Show first 10 notes
                        print(f"      {note}")
                    df = df_filtered
                else:
                    print(f"    ✓ No outliers detected")
            else:
                print(f"    ✓ No outliers detected")
            
            if len(df) < 10:
                print(f"    ⚠️  Insufficient data after outlier filtering for {client_name}")
                return False
        
        # Adaptive dimension selection based on final data size
        if DIMENSION_STRATEGY == "adaptive":
            final_dimensions = get_adaptive_dimensions(len(df))
            print(f"\n  Adaptive dimension selection:")
            print(f"    Data size: {len(df):,} rows")
            print(f"    Dimensions selected: {len(final_dimensions)} ({', '.join(final_dimensions[:5])}{'...' if len(final_dimensions) > 5 else ''})")
        else:
            final_dimensions = dimensions_to_use
        
        # Calculate correlations
        print(f"\n  Calculating correlations...")
        correlations = calculate_correlations(df, dimensions=final_dimensions)
        
        # Calculate feature importance
        print(f"  Calculating feature importance...")
        feature_importance = calculate_feature_importance(df, dimensions=final_dimensions)
        
        # Analyze top categories
        print(f"  Analyzing top categories...")
        top_categories = analyze_top_categories(df, dimensions=final_dimensions)
        
        # Create visualizations
        plot_file = create_visualizations(correlations, feature_importance, top_categories, client_name, PLOTS_DIR)
        
        # Generate report
        print(f"\n  Generating report...")
        report_file = generate_report(client_name, df, correlations, feature_importance, top_categories, plot_file, start_date, end_date, outlier_notes)
        
        # Save raw data
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_file = CSVS_DIR / f"{client_name.replace(' ', '_').replace('.', '')}_CAMPAIGN_DATA_{timestamp}.csv"
        df.to_csv(csv_file, index=False)
        print(f"    ✓ Data saved: {csv_file.name}")
        
        print(f"\n✓ Analysis complete for {client_name}\n")
        return True
        
    except Exception as e:
        print(f"\n✗ ERROR analyzing {client_name}: {e}\n")
        import traceback
        traceback.print_exc()
        return False

##############################################################################
# MAIN
##############################################################################

def main():
    """Main function to run analysis"""
    print("\n" + "="*100)
    print("CAMPAIGN FACTOR ANALYSIS - What Affects Campaign Success?")
    print("="*100)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total Clients: {len(CLIENTS)}\n")
    
    successful = []
    failed = []
    
    for idx, client_info in enumerate(CLIENTS, 1):
        print(f"\nCLIENT {idx}/{len(CLIENTS)} ({idx/len(CLIENTS)*100:.1f}% COMPLETE)")
        
        success = analyze_client(client_info)
        if success:
            successful.append(client_info["name"])
        else:
            failed.append(client_info["name"])
    
    print("\n" + "="*100)
    print("BATCH PROCESSING COMPLETE")
    print("="*100)
    print(f"Successful: {len(successful)}/{len(CLIENTS)}")
    print(f"Failed: {len(failed)}/{len(CLIENTS)}")
    
    if successful:
        print(f"\n✓ Successfully analyzed: {', '.join(successful)}")
    
    if failed:
        print(f"\n✗ Failed to analyze: {', '.join(failed)}")
    
    print(f"\nFinished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*100)

if __name__ == "__main__":
    main()
