# Quick-Commerce Delivery SLA Diagnostic (Part A)

Program: Applied AI & Data Intelligence · Vishlesan i-hub - IIT Patna · Batch: WE-DA-EN-II-2608

Note: All data is synthetic (`make_data.py`, seed `2608`). Money values are in INR.

## A1. Clean the data

Script: `clean.py`

Steps performed:
1. Remove exact duplicate rows (`raw.drop_duplicates()`).
2. Remove test records (`customer_id == 'test_01'`).
3. Replace `city` with the canonical `city` from `dark_stores.csv` via a merge on `store_id`, and bring in `cluster`.
4. Save the cleaned dataset to `orders_clean.csv`.

What would go wrong if each step were skipped:
- **Exact duplicate rows:** Order counts and totals would be double-counted, distorting city, cluster, and hour-level SLA compliance wherever duplicates happen to cluster.
- **Test records (`test_01`):** Thirty synthetic 1.0-minute orders (`city = 'test'`) would inflate delivered volume and artificially raise SLA compliance while pulling down mean delivery time.
- **City spelling standardization (`dark_stores.csv` merge):** City-level metrics would fragment across seven values (`Bangalore`, `Bengaluru`, `Mumbai`, `Mumbai `, `bengaluru`, `mumbai`, `test`) instead of two canonical cities (`Bengaluru`, `Mumbai`).

Pasted run output (`python3 make_data.py && python3 clean.py`):

```text
20702 rows written
=== Reconciliation Table ===
Raw rows              : 20,702
Duplicates removed    : 240
Test records removed  : 30
Clean rows            : 20,432
Cancelled             : 660
Delivered             : 19,772
Distinct cities after : ['Bengaluru', 'Mumbai']
```

Checkpoint check: Raw rows (20,702), duplicates (240), test records (30), clean rows (20,432), cancelled (660), and delivered (19,772) all match the brief exactly.

## A2. KPI card

| Field | Value |
| --- | --- |
| Name | 10-Minute Delivery SLA Compliance |
| Definition | Share of delivered orders reaching the doorstep in 10.0 minutes or less from order timestamp. |
| Question Answered | What percentage of fulfilled orders met the 10-minute delivery promise? |
| Formula | `(Delivered orders with delivery_minutes <= 10.0 / Delivered orders) × 100` |
| Counted On | Delivered orders only (`status = 'delivered'`, n = 19,772); cancelled orders (n = 660) excluded. |
| Cut By | City, week, day-part, dark-store cluster, and product category. |
| Target | 90.00% in every city. |
| Starting Point | 86.51% overall in Week 1 (2–8 Nov 2026); 84.26% overall across all 4 weeks. |
| Owner | Regional Operations Director |
| Source | `orders_clean.csv` (joined with `dark_stores.csv` on `store_id`), synthetic data for 2–29 Nov 2026. |

Boundary test (`<= 10` vs `< 10`):
- `delivery_minutes <= 10`: **16,659** / 19,772 = **84.26%**
- `delivery_minutes < 10`: **16,486** / 19,772 = **83.38%**
- Delivered orders at exactly `10.0` minutes: **173**
- Difference between rounded figures: **0.88 percentage points** (exact unrounded: 173 / 19,772 = 0.87%)

**Published version:** `delivery_minutes <= 10` (84.26%). The brief defines an order as on time when `delivery_minutes <= 10`. Changing one symbol (`<=` to `<`) flips 173 valid on-time orders to late and understates SLA compliance by nearly 0.9 percentage points, which misstates how far the network sits from the 90% target.

## A3. Baseline in SQL

SQL files in `sql/` (loaded into SQLite `qc.db` via `analysis.py`):
- `sql/a3_overall_compliance.sql`
- `sql/a3_compliance_by_city.sql`
- `sql/a3_compliance_by_week.sql` (`STRFTIME('%W', order_ts)` maps weeks 44–47 to Weeks 1–4)

Pasted run output (`python3 analysis.py`):

```text
=== A2: SLA Compliance (<= 10 vs < 10) ===
Delivered orders : 19,772
<= 10.0 min      : 16,659 (84.26%)
<  10.0 min      : 16,486 (83.38%)
Exactly 10.0 min : 173
Difference (pp)  : 0.88

=== A3: SQL Overall Compliance ===
 delivered_orders  on_time_orders  late_orders  compliance_pct
            19772           16659         3113           84.26

=== A3: SQL Compliance by City ===
     city  delivered_orders  on_time_orders  late_orders  compliance_pct
Bengaluru              9825            8343         1482           84.92
   Mumbai              9947            8316         1631           83.60

=== A3: SQL Compliance by Week ===
 week_num iso_week  delivered_orders  on_time_orders  late_orders  compliance_pct
        1       44              4936            4270          666           86.51
        2       45              4960            4242          718           85.52
        3       46              4935            4132          803           83.73
        4       47              4941            4015          926           81.26

=== A3: Pandas Overall Compliance ===
 delivered_orders  on_time_orders  late_orders  compliance_pct
            19772           16659         3113           84.26

=== A3: Pandas Compliance by City ===
     city  delivered_orders  on_time_orders  late_orders  compliance_pct
Bengaluru              9825            8343         1482           84.92
   Mumbai              9947            8316         1631           83.60

=== A3: SQL vs Pandas Agreement ===
Overall exact match : True
By-city exact match : True
```

Both SQL and pandas agree exactly on overall compliance (84.26%) and city-level compliance (Bengaluru 84.92%, Mumbai 83.60%).

## A4. Stakeholders

| Quadrant | Role(s) | Action |
| --- | --- | --- |
| High Influence, High Interest | Regional Operations Director, City Operations Heads | Manage closely: run a weekly SLA review, highlight top bottleneck segments, and assign action owners and due dates. |
| Low Influence, High Interest | Dark-Store Managers | Keep informed: share concise, jargon-free cluster scorecards and shift-level alerts. |
| High Influence, Low Interest | Finance | Keep satisfied: share executive exception notes and dashboard cost/refresh trade-offs. |
| Low Influence, Low Interest | Data Team | Monitor: keep data pipeline, canonical mappings, and reconciliation checks reliable. |

| Ask | Need | Build |
| --- | --- | --- |
| Identify where the 10-minute delivery misses come from in Mumbai and Bengaluru. | Prioritize operational fixes at the highest-impact day-parts, clusters, and categories. | Clean dataset and pipeline, SQL/pandas diagnostic breakdown, dashboard spec, and a 400-word decision memo. |

Need sentence: "The Regional Operations Director needs to review the top 3 SLA bottleneck segments weekly so that Mumbai and Bengaluru can progress toward the 90% 10-minute delivery compliance target."
