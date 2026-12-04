# One-time script to add (No price band) skip and Action column to both group tables
path = r"COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py"
with open(path, "r", encoding="utf-8") as f:
    s = f.read()

# 1) Price band: add skip for (No price band)
old_skip = """            if name in ("nan", "None", "none", ""):
                name = "(No price band)"
            try:
                n_prod = int(pd.to_numeric(row.get("n_products", 0), errors="coerce") or 0)"""
new_skip = """            if name in ("nan", "None", "none", ""):
                name = "(No price band)"
            cid = str(row.get("Cluster") or "").strip()
            if name == "(No price band)" or name.startswith("(No price band)-") or cid == "_no_price_band_" or cid.startswith("_no_price_band_-"):
                continue
            try:
                n_prod = int(pd.to_numeric(row.get("n_products", 0), errors="coerce") or 0)"""
if old_skip in s:
    s = s.replace(old_skip, new_skip, 1)
    print("OK: applied (No price band) skip")
else:
    print("SKIP: (No price band) block not found - may already be applied")

# 2) Price band: add Action column
old_c = """            rev_range_s = _range_s(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            c_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td></tr>')
        c_body = "\\n".join(c_rows) if c_rows else '<tr><td colspan="10" style="text-align: center; padding: 20px; color: #999;">No clusters</td></tr>'
        cluster_table_html = (
            f'<h4 style="margin: 24px 0 12px 0;">📊 Group summary by price band (K-Means)</h4>'
            f'<div style="max-height: 480px; overflow-y: auto; margin-bottom: 16px;">'
            f'<table class="brands-main-table"><thead><tr><th>Group ↕</th><th>n products ↕</th><th>Actual COS ↕</th><th>Expected COS ↕</th><th>Headroom ↕</th><th>Scale Conf. ↕</th><th>Total Spend ↕</th><th>Total Revenue ↕</th><th>Spend range (min–max) ↕</th><th>Revenue range (min–max) ↕</th></tr></thead><tbody>{c_body}</tbody></table>'"""
new_c = """            rev_range_s = _range_s(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            _ac = pd.to_numeric(row.get("Actual_COS"), errors="coerce")
            _ec = pd.to_numeric(row.get("Expected_COS"), errors="coerce")
            _tr = float(pd.to_numeric(row.get("Total_Revenue"), errors="coerce") or 0)
            act = html.escape(str(_group_row_action_text(_ac, _ec, _tr)))
            c_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td><td style="max-width:320px;">{act}</td></tr>')
        c_body = "\\n".join(c_rows) if c_rows else '<tr><td colspan="11" style="text-align: center; padding: 20px; color: #999;">No clusters</td></tr>'
        cluster_table_html = (
            f'<h4 style="margin: 24px 0 12px 0;">📊 Group summary by price band (K-Means)</h4>'
            f'<div style="max-height: 480px; overflow-y: auto; margin-bottom: 16px;">'
            f'<table class="brands-main-table"><thead><tr><th>Group ↕</th><th>n products ↕</th><th>Actual COS ↕</th><th>Expected COS ↕</th><th>Headroom ↕</th><th>Scale Conf. ↕</th><th>Total Spend ↕</th><th>Total Revenue ↕</th><th>Spend range (min–max) ↕</th><th>Revenue range (min–max) ↕</th><th>Action ↕</th></tr></thead><tbody>{c_body}</tbody></table>'"""
if old_c in s:
    s = s.replace(old_c, new_c, 1)
    print("OK: applied price band Action column")
else:
    print("SKIP: price band Action block not found")

# 3) PT1: add Action column (if still 10 cols)
old_p = """            rev_range_s = _range_pt1(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            p_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td></tr>')
        p_body = "\\n".join(p_rows) if p_rows else '<tr><td colspan="10" style="text-align: center; padding: 20px; color: #999;">No product types</td></tr>'
        pt1_table_html = (
            f'<h4 style="margin: 24px 0 12px 0;">📊 Group summary by product type (PT1)</h4>'
            f'<div style="max-height: 480px; overflow-y: auto; margin-bottom: 16px;">'
            f'<table class="brands-main-table"><thead><tr><th>Product type ↕</th><th>n products ↕</th><th>Actual COS ↕</th><th>Expected COS ↕</th><th>Headroom ↕</th><th>Scale Conf. ↕</th><th>Total Spend ↕</th><th>Total Revenue ↕</th><th>Spend range (min–max) ↕</th><th>Revenue range (min–max) ↕</th></tr></thead><tbody>{p_body}</tbody></table>'"""
new_p = """            rev_range_s = _range_pt1(row.get("Min_Revenue"), row.get("Max_Revenue")) or "—"
            _ac = pd.to_numeric(row.get("Actual_COS"), errors="coerce")
            _ec = pd.to_numeric(row.get("Expected_COS"), errors="coerce")
            _tr = float(pd.to_numeric(row.get("Total_Revenue"), errors="coerce") or 0)
            act = html.escape(str(_group_row_action_text(_ac, _ec, _tr)))
            p_rows.append(f'<tr><td>{html.escape(name)}</td><td>{n_prod}</td><td>{actual_s}</td><td>{exp_s}</td><td>{headroom_s}</td><td>{conf_s}</td><td>{spend_s}</td><td>{rev_s}</td><td>{spend_range_s}</td><td>{rev_range_s}</td><td style="max-width:320px;">{act}</td></tr>')
        p_body = "\\n".join(p_rows) if p_rows else '<tr><td colspan="11" style="text-align: center; padding: 20px; color: #999;">No product types</td></tr>'
        pt1_table_html = (
            f'<h4 style="margin: 24px 0 12px 0;">📊 Group summary by product type (PT1)</h4>'
            f'<div style="max-height: 480px; overflow-y: auto; margin-bottom: 16px;">'
            f'<table class="brands-main-table"><thead><tr><th>Product type ↕</th><th>n products ↕</th><th>Actual COS ↕</th><th>Expected COS ↕</th><th>Headroom ↕</th><th>Scale Conf. ↕</th><th>Total Spend ↕</th><th>Total Revenue ↕</th><th>Spend range (min–max) ↕</th><th>Revenue range (min–max) ↕</th><th>Action ↕</th></tr></thead><tbody>{p_body}</tbody></table>'"""
if old_p in s:
    s = s.replace(old_p, new_p, 1)
    print("OK: applied PT1 Action column")
else:
    print("SKIP: PT1 Action block not found (may already be applied)")

with open(path, "w", encoding="utf-8") as f:
    f.write(s)
print("File saved. Run your analyzer again with 'Run new' (not Load existing).")
