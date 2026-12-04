import re
path = r'results\COS_Analysis\Reports\BaseballMonkey_Statistical_Methods_Report_20260205_165846.txt'
r2_vals = []
with open(path, 'r', encoding='utf-8', errors='replace') as f:
    for line in f:
        # Match "R²: 0.1234" (R can be unicode or ASCII)
        m = re.search(r'R.?2:\s*([\d.]+)', line)
        if m:
            v = float(m.group(1))
            if 0 <= v <= 1:
                r2_vals.append(v)
if r2_vals:
    r2_vals = sorted(r2_vals)
    print('Count:', len(r2_vals))
    print('Min:', min(r2_vals))
    print('Max:', max(r2_vals))
    print('Range:', max(r2_vals) - min(r2_vals))
    print('Mean:', round(sum(r2_vals)/len(r2_vals), 4))
else:
    print('No R² values found')
