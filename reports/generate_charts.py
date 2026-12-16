from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Resolve repository root whether run from repo root, reports/, or another cwd
_script_dir = Path(__file__).resolve().parent
if (_script_dir / "data" / "warehouse" / "clean_dockets.parquet").exists():
    BASE_DIR = _script_dir
elif (_script_dir.parent / "data" / "warehouse" / "clean_dockets.parquet").exists():
    BASE_DIR = _script_dir.parent
else:
    BASE_DIR = Path.cwd()

PARQUET_PATH = BASE_DIR / "data" / "warehouse" / "clean_dockets.parquet"
TARGETS_PATH = BASE_DIR / "VUVL_dockets_targets.csv"
CHARTS_DIR = BASE_DIR / "reports" / "charts"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

RURAL_SUBDIVS = {"Hingna", "Kamptee", "Butibori"}
PROVISIONAL_OUTER = {"Umred", "Katol", "Saoner"}


def load_prepared_data() -> pd.DataFrame:
    df = pd.read_parquet(PARQUET_PATH)
    targets = pd.read_csv(TARGETS_PATH)

    # Exclude Unallocated subdivisions per dashboard.py / review_queries.sql
    sub_clean = df["subdivision_clean"].astype(str).str.strip()
    df = df[df["subdivision_clean"].notna() & (sub_clean.str.upper() != "UNALLOCATED")].copy()

    # CL-004 + CL-005: Hingna/Kamptee/Butibori + any AG consumer -> Rural
    df["area_ag"] = np.where(
        (df["CONS_CAT"].astype(str).str.strip().str.upper() == "AG")
        | (df["subdivision_clean"].isin(RURAL_SUBDIVS)),
        "Rural",
        "Urban",
    )

    t_map = {
        str(r["NATURE"]).strip().upper(): (float(r["URBAN_HRS"]), float(r["RURAL_HRS"]))
        for _, r in targets.iterrows()
    }

    df["logged_ts"] = pd.to_datetime(df["logged_ts"])
    df["closed_ts"] = pd.to_datetime(df["closed_ts"])
    df["hours_to_close"] = (df["closed_ts"] - df["logged_ts"]).dt.total_seconds() / 3600.0
    df["status_up"] = df["STATUS"].astype(str).str.strip().str.upper()
    df["nature_up"] = df["nature_clean"].astype(str).str.strip().str.upper()

    valid = (
        (df["status_up"] == "CLOSED")
        & df["logged_ts"].notna()
        & df["closed_ts"].notna()
        & (df["closed_ts"] >= df["logged_ts"])
    )
    df = df[valid].copy()

    df["target_hrs"] = [
        t_map[n][1] if a == "Rural" else t_map[n][0]
        for n, a in zip(df["nature_up"], df["area_ag"])
    ]
    df["within_std"] = df["hours_to_close"] <= df["target_hrs"]
    df["beyond_std"] = ~df["within_std"]
    df["month"] = df["logged_ts"].dt.to_period("M").astype(str)
    return df


def chart_1_urban_vs_rural(df: pd.DataFrame) -> None:
    summary = (
        df.groupby("area_ag")
        .agg(
            pct_within=("within_std", lambda s: 100.0 * s.mean()),
            p90_hrs=("hours_to_close", lambda s: s.quantile(0.90)),
        )
        .reindex(["Rural", "Urban"])
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5), dpi=150)
    colors = ["#D95F02", "#1B9E77"]

    bars1 = ax1.bar(summary.index, summary["pct_within"], color=colors, width=0.5)
    ax1.set_title("Share Closed Within Allowed SLA (%)", fontweight="bold")
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("% Within Standard")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for b in bars1:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 2, f"{b.get_height():.2f}%", ha="center", fontweight="bold")

    bars2 = ax2.bar(summary.index, summary["p90_hrs"], color=colors, width=0.5)
    ax2.set_title("P90 Restoration Time (Hours)", fontweight="bold")
    ax2.set_ylim(0, max(summary["p90_hrs"]) * 1.2)
    ax2.set_ylabel("Hours (90th Percentile)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    for b in bars2:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{b.get_height():.2f}h", ha="center", fontweight="bold")

    fig.suptitle("Urban vs. Rural SLA Compliance & P90 Restoration Hours", fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "01_urban_vs_rural_sla.png", bbox_inches="tight")
    plt.close()


def chart_2_category_performance(df: pd.DataFrame) -> None:
    order = ["No Supply", "Line Snapped", "Transformer", "Voltage", "Meter", "Street Light"]
    piv = (
        df.groupby(["nature_clean", "area_ag"])["within_std"]
        .mean()
        .mul(100)
        .unstack("area_ag")
        .reindex(order)
    )

    x = np.arange(len(order))
    width = 0.36
    fig, ax = plt.subplots(figsize=(10.5, 5), dpi=150)
    b_rural = ax.bar(x - width / 2, piv["Rural"], width, label="Rural", color="#D95F02")
    b_urban = ax.bar(x + width / 2, piv["Urban"], width, label="Urban", color="#1B9E77")

    ax.set_xticks(x)
    ax.set_xticklabels(order, rotation=15, ha="right")
    ax.set_ylim(0, 110)
    ax.set_ylabel("% Within Allowed Standard")
    ax.set_title("SLA Compliance (%) by Complaint Nature: Rural vs. Urban", fontsize=13, fontweight="bold")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    for bars in (b_rural, b_urban):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{b.get_height():.1f}%", ha="center", fontsize=8.5)

    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "02_category_performance.png", bbox_inches="tight")
    plt.close()


def chart_3_subdivision_ranked(df: pd.DataFrame) -> None:
    sub = (
        df.groupby("subdivision_clean")
        .agg(beyond=("beyond_std", "sum"), pct_within=("within_std", lambda s: 100.0 * s.mean()))
        .sort_values("beyond", ascending=True)
    )

    def bar_color(name: str) -> str:
        if name in RURAL_SUBDIVS:
            return "#D95F02"  # Confirmed Rural
        if name in PROVISIONAL_OUTER:
            return "#E6AB02"  # Outer-district provisional Urban
        return "#1B9E77"      # Core Urban

    colors = [bar_color(s) for s in sub.index]
    fig, ax = plt.subplots(figsize=(10.5, 6), dpi=150)
    bars = ax.barh(sub.index, sub["beyond"], color=colors)

    ax.set_xlabel("Dockets Closed Beyond Allowed Standard")
    ax.set_title("Subdivisions Ranked by Beyond-Standard Dockets (12 Months)", fontsize=13, fontweight="bold")
    ax.set_xlim(0, max(sub["beyond"]) * 1.2)
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    for b, pct in zip(bars, sub["pct_within"]):
        ax.text(b.get_width() + 20, b.get_y() + b.get_height() / 2, f"{int(b.get_width()):,} ({pct:.1f}% SLA)", va="center", fontsize=8.5)

    from matplotlib.patches import Patch
    legend_handles = [
        Patch(facecolor="#D95F02", label="Confirmed Rural (CL-004)"),
        Patch(facecolor="#E6AB02", label="Outer District (Provisional Urban)"),
        Patch(facecolor="#1B9E77", label="Core Urban"),
    ]
    ax.legend(handles=legend_handles, loc="lower right")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "03_subdivision_ranked.png", bbox_inches="tight")
    plt.close()


def chart_4_monthly_trend(df: pd.DataFrame) -> None:
    trend = (
        df.groupby(["month", "area_ag"])["within_std"]
        .mean()
        .mul(100)
        .unstack("area_ag")
        .sort_index()
    )

    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=150)
    ax.plot(trend.index, trend["Rural"], marker="o", linewidth=2.2, color="#D95F02", label="Rural")
    ax.plot(trend.index, trend["Urban"], marker="s", linewidth=2.2, color="#1B9E77", label="Urban")

    ax.set_ylim(30, 95)
    ax.set_ylabel("% Within Allowed Standard")
    ax.set_title("Monthly Trend of Rural vs. Urban SLA Compliance (Nov 2025 – Oct 2026)", fontsize=13, fontweight="bold")
    plt.xticks(rotation=30, ha="right")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()

    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "04_monthly_trend.png", bbox_inches="tight")
    plt.close()


def main() -> None:
    df = load_prepared_data()
    chart_1_urban_vs_rural(df)
    chart_2_category_performance(df)
    chart_3_subdivision_ranked(df)
    chart_4_monthly_trend(df)
    print(f"Generated 4 charts in {CHARTS_DIR}")


if __name__ == "__main__":
    main()
