"""One-time patch: add Action column to cluster and PT1 group summary tables in the COS analyzer."""
import sys

path = r"C:\Users\User\Documents\GeoStatbidPython\COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py"

with open(path, "r", encoding="utf-8") as f:
    text = f.read()

# Cluster table: add action computation + 11th cell, colspan 11, header Action
old_cluster_row = """            rev_range_s = _range_s(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            c_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td></tr>')"""
new_cluster_row = """            rev_range_s = _range_s(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            _ac = float(pd.to_numeric(row.get("Actual_COS"), errors="coerce")) if pd.notna(row.get("Actual_COS")) else None
            _ec = float(pd.to_numeric(row.get("Expected_COS"), errors="coerce")) if pd.notna(row.get("Expected_COS")) else None
            _tr = float(pd.to_numeric(row.get("Total_Revenue"), errors="coerce") or 0)
            _action = _group_row_action_text(_ac, _ec, _tr)
            c_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td><td style="max-width:320px;">{html.escape(str(_action))}</td></tr>')"""

old_cluster_body = """        c_body = "\\n".join(c_rows) if c_rows else '<tr><td colspan="10" style="text-align: center; padding: 20px; color: #999;">No clusters</td></tr>'"""
new_cluster_body = """        c_body = "\\n".join(c_rows) if c_rows else '<tr><td colspan="11" style="text-align: center; padding: 20px; color: #999;">No clusters</td></tr>'"""

old_cluster_header = """<th>Revenue range (min–max) ↕</th></tr></thead><tbody>{c_body}</tbody></table>'"""
new_cluster_header = """<th>Revenue range (min–max) ↕</th><th>Action</th></tr></thead><tbody>{c_body}</tbody></table>'"""

# PT1 table: same pattern
old_pt1_row = """            rev_range_s = _range_pt1(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            p_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td></tr>')"""
new_pt1_row = """            rev_range_s = _range_pt1(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            _ac = float(pd.to_numeric(row.get("Actual_COS"), errors="coerce")) if pd.notna(row.get("Actual_COS")) else None
            _ec = float(pd.to_numeric(row.get("Expected_COS"), errors="coerce")) if pd.notna(row.get("Expected_COS")) else None
            _tr = float(pd.to_numeric(row.get("Total_Revenue"), errors="coerce") or 0)
            _action = _group_row_action_text(_ac, _ec, _tr)
            p_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td><td style="max-width:320px;">{html.escape(str(_action))}</td></tr>')"""

old_pt1_body = """        p_body = "\\n".join(p_rows) if p_rows else '<tr><td colspan="10" style="text-align: center; padding: 20px; color: #999;">No product types</td></tr>'"""
new_pt1_body = """        p_body = "\\n".join(p_rows) if p_rows else '<tr><td colspan="11" style="text-align: center; padding: 20px; color: #999;">No product types</td></tr>'"""

old_pt1_header = """<th>Revenue range (min–max) ↕</th></tr></thead><tbody>{p_body}</tbody></table>'"""
new_pt1_header = """<th>Revenue range (min–max) ↕</th><th>Action</th></tr></thead><tbody>{p_body}</tbody></table>'"""

replacements = [
    (old_cluster_row, new_cluster_row),
    (old_cluster_body, new_cluster_body),
    (old_cluster_header, new_cluster_header),
    (old_pt1_row, new_pt1_row),
    (old_pt1_body, new_pt1_body),
    (old_pt1_header, new_pt1_header),
]

for i, (old, new) in enumerate(replacements):
    if old in text:
        text = text.replace(old, new, 1)
        print(f"Patch {i+1}/6 applied.")
    else:
        print(f"Patch {i+1}/6: pattern not found (already applied or file changed).")

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Done. Run the analyzer to regenerate the HTML report.")
