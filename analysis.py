import math
import sqlite3
from pathlib import Path
import pandas as pd


def day_part_label(hour: int) -> str:
    if 7 <= hour <= 10:
        return "Morning (07-10)"
    if 11 <= hour <= 14:
        return "Midday (11-14)"
    if 15 <= hour <= 18:
        return "Afternoon (15-18)"
    if 19 <= hour <= 21:
        return "Evening (19-21)"
    return "Night (22-23)"


def welch_ci(seg: pd.Series, comp: pd.Series) -> dict:
    n1, n2 = len(seg), len(comp)
    m1, m2 = seg.mean(), comp.mean()
    s1, s2 = seg.std(ddof=1), comp.std(ddof=1)
    gap = m1 - m2
    se = math.sqrt((s1 ** 2) / n1 + (s2 ** 2) / n2)
    lo = gap - 1.96 * se
    hi = gap + 1.96 * se
    includes_zero = (lo <= 0 <= hi)
    return {
        "n_seg": n1,
        "mean_seg": round(m1, 2),
        "n_comp": n2,
        "mean_comp": round(m2, 2),
        "gap": round(gap, 2),
        "se": round(se, 4),
        "ci_low": round(lo, 2),
        "ci_high": round(hi, 2),
        "includes_zero": includes_zero,
    }


def main():
    clean_path = Path("orders_clean.csv")
    db_path = Path("qc.db")
    sql_dir = Path("sql")

    clean = pd.read_csv(clean_path)
    delivered = clean[clean["status"] == "delivered"].copy()
    delivered["is_late"] = delivered["delivery_minutes"] > 10
    delivered["on_time"] = delivered["delivery_minutes"] <= 10
    delivered["hour"] = pd.to_datetime(delivered["order_ts"]).dt.hour
    delivered["day_part"] = delivered["hour"].apply(day_part_label)
    delivered["is_evening"] = delivered["day_part"].eq("Evening (19-21)").map(
        {True: "Evening (19-21)", False: "Other hours"}
    )

    overall_late_rate = delivered["is_late"].mean()

    with sqlite3.connect(db_path) as con:
        clean.to_sql("orders_clean", con, if_exists="replace", index=False)

        sql_overall = pd.read_sql(
            (sql_dir / "a3_overall_compliance.sql").read_text(encoding="utf-8"), con
        )
        sql_city = pd.read_sql(
            (sql_dir / "a3_compliance_by_city.sql").read_text(encoding="utf-8"), con
        )
        sql_week = pd.read_sql(
            (sql_dir / "a3_compliance_by_week.sql").read_text(encoding="utf-8"), con
        )
        sql_b1 = pd.read_sql(
            (sql_dir / "b1_by_daypart.sql").read_text(encoding="utf-8"), con
        )
        sql_b2 = pd.read_sql(
            (sql_dir / "b2_by_cluster.sql").read_text(encoding="utf-8"), con
        )

    # ---------------- PART A ----------------
    n_delivered = len(delivered)
    n_le10 = int(delivered["on_time"].sum())
    n_lt10 = int((delivered["delivery_minutes"] < 10).sum())
    n_eq10 = int((delivered["delivery_minutes"] == 10.0).sum())
    pct_le10 = round(100.0 * n_le10 / n_delivered, 2)
    pct_lt10 = round(100.0 * n_lt10 / n_delivered, 2)

    print("=== A2: SLA Compliance (<= 10 vs < 10) ===")
    print(f"Delivered orders : {n_delivered:,}")
    print(f"<= 10.0 min      : {n_le10:,} ({pct_le10:.2f}%)")
    print(f"<  10.0 min      : {n_lt10:,} ({pct_lt10:.2f}%)")
    print(f"Exactly 10.0 min : {n_eq10:,}")
    print(f"Difference (pp)  : {pct_le10 - pct_lt10:.2f}")

    print("\n=== A3: SQL Overall Compliance ===")
    print(sql_overall.to_string(index=False))

    print("\n=== A3: SQL Compliance by City ===")
    print(sql_city.to_string(index=False))

    print("\n=== A3: SQL Compliance by Week ===")
    print(sql_week.to_string(index=False))

    pd_overall = pd.DataFrame([{
        "delivered_orders": n_delivered,
        "on_time_orders": n_le10,
        "late_orders": n_delivered - n_le10,
        "compliance_pct": pct_le10,
    }])
    pd_city = (
        delivered.groupby("city", as_index=False)
        .agg(delivered_orders=("order_id", "count"), on_time_orders=("on_time", "sum"))
        .sort_values("city")
        .reset_index(drop=True)
    )
    pd_city["late_orders"] = pd_city["delivered_orders"] - pd_city["on_time_orders"]
    pd_city["compliance_pct"] = (
        100.0 * pd_city["on_time_orders"] / pd_city["delivered_orders"]
    ).round(2)

    print("\n=== A3: Pandas Overall Compliance ===")
    print(pd_overall.to_string(index=False))
    print("\n=== A3: Pandas Compliance by City ===")
    print(pd_city.to_string(index=False))
    print("\n=== A3: SQL vs Pandas Agreement ===")
    print(f"Overall exact match : {sql_overall.equals(pd_overall)}")
    print(f"By-city exact match : {sql_city.equals(pd_city)}")

    # ---------------- PART B ----------------
    print("\n=== B1: SQL Compliance by Day-Part ===")
    print(sql_b1.to_string(index=False))

    print("\n=== B2: SQL Compliance by Dark-Store Cluster (Ranked per City) ===")
    print(sql_b2.to_string(index=False))

    print("\n=== B3: Pandas Compliance by Category ===")
    cat_summary = (
        delivered.groupby("category", as_index=False)
        .agg(orders=("order_id", "count"), late_orders=("is_late", "sum"), on_time=("on_time", "sum"))
    )
    cat_summary["compliance_pct"] = (100.0 * cat_summary["on_time"] / cat_summary["orders"]).round(2)
    cat_summary = cat_summary.sort_values("compliance_pct").reset_index(drop=True)
    print(cat_summary[["category", "orders", "late_orders", "compliance_pct"]].to_string(index=False))

    weakest_two = cat_summary["category"].head(2).tolist()
    print(f"\nTwo weakest categories: {weakest_two}")

    print("\n=== B3: Split by City (All categories, focus on weakest two) ===")
    piv_city = (
        delivered.pivot_table(index="category", columns="city", values="on_time", aggfunc="mean")
        .mul(100)
        .round(2)
    )
    print(piv_city.to_string())

    print("\n=== B3: Split by Evening vs Other Hours (All categories, focus on weakest two) ===")
    piv_ev = (
        delivered.pivot_table(index="category", columns="is_evening", values="on_time", aggfunc="mean")
        .mul(100)
        .round(2)
    )
    print(piv_ev.to_string())

    # B4: Excess late orders across 3 families
    def family_excess(df, group_cols, family_name):
        g = (
            df.groupby(group_cols, as_index=False)
            .agg(orders=("order_id", "count"), late_orders=("is_late", "sum"), on_time=("on_time", "sum"))
        )
        g["compliance_pct"] = (100.0 * g["on_time"] / g["orders"]).round(2)
        g["excess_late"] = (g["late_orders"] - g["orders"] * overall_late_rate).round(1)
        g["family"] = family_name
        return g.sort_values("excess_late", ascending=False).reset_index(drop=True)

    b4_daypart = family_excess(delivered, ["day_part"], "Day-part")
    b4_cluster = family_excess(delivered, ["city", "cluster"], "Cluster")
    b4_city_cat = family_excess(delivered, ["city", "category"], "City x Category")

    print(f"\n=== B4: Excess Late Orders (overall late rate = {overall_late_rate:.4%}) ===")
    print("-- Day-parts --")
    print(b4_daypart[["day_part", "orders", "late_orders", "compliance_pct", "excess_late"]].to_string(index=False))
    print("\n-- Clusters --")
    print(b4_cluster[["city", "cluster", "orders", "late_orders", "compliance_pct", "excess_late"]].to_string(index=False))
    print("\n-- City x Category (top 6) --")
    print(b4_city_cat[["city", "category", "orders", "late_orders", "compliance_pct", "excess_late"]].head(6).to_string(index=False))

    top3 = pd.DataFrame([
        {
            "family": "Day-part",
            "segment": b4_daypart.loc[0, "day_part"],
            "orders": int(b4_daypart.loc[0, "orders"]),
            "late_orders": int(b4_daypart.loc[0, "late_orders"]),
            "compliance_pct": b4_daypart.loc[0, "compliance_pct"],
            "excess_late": b4_daypart.loc[0, "excess_late"],
        },
        {
            "family": "Cluster",
            "segment": f"{b4_cluster.loc[0, 'cluster']} ({b4_cluster.loc[0, 'city']})",
            "orders": int(b4_cluster.loc[0, "orders"]),
            "late_orders": int(b4_cluster.loc[0, "late_orders"]),
            "compliance_pct": b4_cluster.loc[0, "compliance_pct"],
            "excess_late": b4_cluster.loc[0, "excess_late"],
        },
        {
            "family": "City x Category",
            "segment": f"{b4_city_cat.loc[0, 'city']} - {b4_city_cat.loc[0, 'category']}",
            "orders": int(b4_city_cat.loc[0, "orders"]),
            "late_orders": int(b4_city_cat.loc[0, "late_orders"]),
            "compliance_pct": b4_city_cat.loc[0, "compliance_pct"],
            "excess_late": b4_city_cat.loc[0, "excess_late"],
        },
    ]).sort_values("excess_late", ascending=False).reset_index(drop=True)
    top3.insert(0, "rank", [1, 2, 3])
    print("\n=== B4: Top 3 Bottleneck Patterns Ranked ===")
    print(top3.to_string(index=False))

    # B5: Welch 95% Confidence Intervals
    top_dp = b4_daypart.loc[0, "day_part"]
    top_cl = b4_cluster.loc[0, "cluster"]
    top_cc_city = b4_city_cat.loc[0, "city"]
    top_cc_cat = b4_city_cat.loc[0, "category"]

    ci_rows = []
    # 1. Top day-part vs all other day-parts
    res1 = welch_ci(
        delivered.loc[delivered["day_part"] == top_dp, "delivery_minutes"],
        delivered.loc[delivered["day_part"] != top_dp, "delivery_minutes"],
    )
    ci_rows.append({"comparison": f"{top_dp} vs all other day-parts", **res1})

    # 2. Top cluster vs all other clusters
    res2 = welch_ci(
        delivered.loc[delivered["cluster"] == top_cl, "delivery_minutes"],
        delivered.loc[delivered["cluster"] != top_cl, "delivery_minutes"],
    )
    ci_rows.append({"comparison": f"{top_cl} vs all other clusters", **res2})

    # 3. Top city x category vs all other categories in the same city
    same_city = delivered[delivered["city"] == top_cc_city]
    res3 = welch_ci(
        same_city.loc[same_city["category"] == top_cc_cat, "delivery_minutes"],
        same_city.loc[same_city["category"] != top_cc_cat, "delivery_minutes"],
    )
    ci_rows.append({"comparison": f"{top_cc_city} {top_cc_cat} vs other cats in {top_cc_city}", **res3})

    # 4. Ice Cream & Frozen vs Grocery & Staples (all hours)
    res4 = welch_ci(
        delivered.loc[delivered["category"] == "Ice Cream & Frozen", "delivery_minutes"],
        delivered.loc[delivered["category"] == "Grocery & Staples", "delivery_minutes"],
    )
    ci_rows.append({"comparison": "Ice Cream & Frozen vs Grocery & Staples (All hours)", **res4})

    # 5. Ice Cream & Frozen vs Grocery & Staples (outside Evening)
    non_ev = delivered[delivered["day_part"] != "Evening (19-21)"]
    res5 = welch_ci(
        non_ev.loc[non_ev["category"] == "Ice Cream & Frozen", "delivery_minutes"],
        non_ev.loc[non_ev["category"] == "Grocery & Staples", "delivery_minutes"],
    )
    ci_rows.append({"comparison": "Ice Cream & Frozen vs Grocery & Staples (Outside Evening)", **res5})

    print("\n=== B5: 95% Confidence Intervals (Mean Delivery Minutes Gap) ===")
    print(pd.DataFrame(ci_rows).to_string(index=False))


    # ---------------- PART E (X1: Distance) ----------------
    with sqlite3.connect(db_path) as con:
        sql_x1 = pd.read_sql(
            (sql_dir / "e3_x1_distance.sql").read_text(encoding="utf-8"), con
        )
    print("\n=== E3 (X1): SQL Compliance by Distance Bucket ===")
    print(sql_x1.to_string(index=False))


if __name__ == "__main__":
    main()
