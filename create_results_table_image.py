"""
Create an image of the control chart results table (all clients, Nelson/CUSUM/EWMA, selected method).
Run from GeoStatbidPython: python create_results_table_image.py
"""
from pathlib import Path
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent
OUT_PATH = BASE_DIR / "results" / "control_charts" / "ALL_CLIENTS_RESULTS_TABLE.png"

# Table data: Client, Nelson R, Nelson Y, CUSUM R, CUSUM Y, EWMA R, EWMA Y, Selected method
DATA = [
    ("123Inkjets.com", "36", "43", "11", "10", "3", "3", "CUSUM"),
    ("BaseballMonkey", "54", "35", "10", "7", "2", "5", "CUSUM"),
    ("Chantelle US", "27", "37", "12", "23", "3", "9", "CUSUM"),
    ("Daniel House Club", "27", "51", "7", "11", "3", "2", "CUSUM"),
    ("Dungarees", "51", "25", "9", "14", "2", "5", "CUSUM"),
    ("GoalieMonkey", "33", "23", "9", "9", "2", "5", "CUSUM"),
    ("Grovemade", "44", "37", "8", "10", "2", "4", "CUSUM"),
    ("HockeyMonkey", "36", "48", "12", "14", "3", "7", "CUSUM"),
    ("HockeyMonkey CA", "27", "45", "10", "6", "2", "3", "CUSUM"),
    ("LacrosseMonkey", "36", "49", "10", "15", "4", "4", "CUSUM"),
    ("LocalMonkey", "18", "51", "9", "7", "2", "5", "CUSUM"),
    ("Microscope", "35", "44", "12", "10", "2", "4", "CUSUM"),
    ("MojoMotoSport", "36", "45", "10", "6", "2", "3", "CUSUM"),
    ("Outdoor Research", "36", "36", "10", "7", "3", "3", "CUSUM"),
    ("People's Choice Beef Jerky", "35", "28", "10", "5", "3", "4", "CUSUM"),
    ("QuickShipToner.com", "27", "57", "9", "6", "3", "3", "CUSUM"),
    ("Revo", "49", "36", "11", "10", "3", "4", "CUSUM"),
    ("RoyalSwimmingPools.com", "27", "49", "10", "8", "2", "4", "CUSUM"),
    ("ScaffoldMart", "36", "39", "11", "3", "2", "3", "CUSUM"),
    ("Simply Seattle", "41", "36", "8", "5", "2", "4", "CUSUM"),
    ("Skid Steer Solutions", "18", "56", "9", "9", "2", "5", "CUSUM"),
    ("TackleDirect", "39", "34", "10", "18", "2", "6", "CUSUM"),
    ("Taylor Toolworks", "33", "47", "8", "10", "2", "6", "CUSUM"),
    ("Weaver Equine", "43", "37", "9", "9", "2", "4", "CUSUM"),
    ("Weaver Leather Supply", "47", "30", "7", "15", "2", "5", "CUSUM"),
    ("Weaver Livestock", "45", "36", "8", "8", "2", "5", "CUSUM"),
    ("orchardvalleysupply.com", "27", "44", "10", "6", "2", "3", "CUSUM"),
]

HEADERS = ("Client", "Nelson R", "Nelson Y", "CUSUM R", "CUSUM Y", "EWMA R", "EWMA Y", "Selected method")


def main():
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(14, 12))
    ax.axis("off")

    # Build cell text: header + data rows
    cell_text = [[h] for h in HEADERS]
    for row in DATA:
        for j, val in enumerate(row):
            cell_text[j].append(val)

    nrows = len(DATA) + 1
    ncols = len(HEADERS)
    table = ax.table(
        cellText=[[cell_text[c][r] for c in range(ncols)] for r in range(nrows)],
        colLabels=None,
        cellLoc="center",
        loc="center",
        colWidths=[0.22, 0.08, 0.08, 0.08, 0.08, 0.08, 0.08, 0.12],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.0, 1.8)

    # Header row style
    for j in range(ncols):
        table[(0, j)].set_facecolor("#4472C4")
        table[(0, j)].set_text_props(color="white", fontweight="bold", fontsize=10)
    # CUSUM column highlight (last column)
    for r in range(1, nrows):
        table[(r, ncols - 1)].set_facecolor("#E2EFDA")
    # Zebra striping (data columns only; last column stays green)
    for r in range(1, nrows):
        for j in range(ncols - 1):
            if r % 2 == 0:
                table[(r, j)].set_facecolor("#F2F2F2")

    plt.title("Weekly Organic Revenue Control Chart — Results by Client\n(red = out of control, yellow = warning). Selected method: CUSUM for all.", fontsize=12, pad=20)
    plt.tight_layout()
    plt.savefig(OUT_PATH, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close()
    print(f"Table image saved: {OUT_PATH}")


if __name__ == "__main__":
    main()
