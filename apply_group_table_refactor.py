"""Apply the group-table refactor: both tables built by _build_group_summary_table_html so Action column is always in both."""
import re

path = r"C:\Users\User\Documents\GeoStatbidPython\COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py"

with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# Pattern 1: Replace cluster block. We look for the start and end.
cluster_start = '    # Cluster summary table (when clustering was run)\n    cluster_table_html = ""\n    if cluster_summary_df is not None and not cluster_summary_df.empty and "ClusterName" in cluster_summary_df.columns:'
cluster_end = '        )\n\n    # Business Metrics / COS Calculator section'

cluster_new = '''    # Cluster summary table (when clustering was run) — built by shared helper so Action column stays in sync with PT1
    cluster_table_html = _build_group_summary_table_html(
        cluster_summary_df,
        "📊 Group summary by price band (K-Means)",
        "Group ↕",
        "No clusters",
        no_name_label="(No price band)",
    )

    '''

# Find the cluster block: from cluster_start to cluster_end (inclusive of the line before Business Metrics)
if cluster_start in content and cluster_end in content:
    # Find position after cluster_start, then find cluster_end; replace everything between
    idx_start = content.find(cluster_start)
    idx_end = content.find(cluster_end, idx_start)
    if idx_end != -1:
        # Include the full cluster_end in the replacement (we're replacing with cluster_new which ends with Business Metrics line)
        end_len = len(cluster_end)
        before = content[:idx_start]
        after = content[idx_end + end_len:]
        content = before + cluster_new + after
        print("Cluster block replaced.")
    else:
        print("Cluster: could not find end marker.")
else:
    if cluster_start not in content:
        print("Cluster: start marker not found (maybe already applied?).")
    if cluster_end not in content:
        print("Cluster: end marker not found.")

# Pattern 2: Replace PT1 block
pt1_start = '    # Product type (PT1) summary table and evolution chart\n    pt1_table_html = ""\n    pt1_evolution_section = ""\n    if group_pt1_summary_df is not None and not group_pt1_summary_df.empty and "ClusterName" in group_pt1_summary_df.columns:'
pt1_end = '        )\n    if group_pt1_weekly_df is not None and not group_pt1_weekly_df.empty and "ClusterName" in group_pt1_weekly_df.columns and "WeekStr" in group_pt1_weekly_df.columns:'

pt1_new = '''    # Product type (PT1) summary table and evolution chart — built by same helper as price band so Action column always in sync
    pt1_table_html = _build_group_summary_table_html(
        group_pt1_summary_df,
        "📊 Group summary by product type (PT1)",
        "Product type ↕",
        "No product types",
        no_name_label=None,
    )
    pt1_evolution_section = ""
    if group_pt1_weekly_df is not None and not group_pt1_weekly_df.empty and "ClusterName" in group_pt1_weekly_df.columns and "WeekStr" in group_pt1_weekly_df.columns:'''

if pt1_start in content and pt1_end in content:
    idx_start = content.find(pt1_start)
    idx_end = content.find(pt1_end, idx_start)
    if idx_end != -1:
        end_len = len(pt1_end)
        before = content[:idx_start]
        after = content[idx_end + end_len:]
        content = before + pt1_new + after
        print("PT1 block replaced.")
    else:
        print("PT1: could not find end marker.")
else:
    if pt1_start not in content:
        print("PT1: start marker not found (maybe already applied?).")
    if pt1_end not in content:
        print("PT1: end marker not found.")

with open(path, "w", encoding="utf-8") as f:
    f.write(content)
print("Done. Run the analyzer script to generate the report.")
