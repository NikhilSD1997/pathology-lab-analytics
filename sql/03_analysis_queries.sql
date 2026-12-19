/* =====================================================================
   Pathology Lab Analytics - business questions (T-SQL)
   Each query answers one question a lab owner or manager would ask.
   Skills shown: JOINs, GROUP BY, CTEs, CASE, window functions
   (SUM OVER, RANK, LAG, NTILE), date functions.
   ===================================================================== */
USE PathLabAnalytics;
GO

-- Q1: Monthly orders, revenue and average bill value
SELECT
    DATEFROMPARTS(YEAR(o.order_datetime), MONTH(o.order_datetime), 1) AS month_start,
    COUNT(*)                                         AS orders,
    SUM(o.net_amount)                                AS net_revenue,
    CAST(AVG(o.net_amount * 1.0) AS DECIMAL(10,0))   AS avg_bill_value
FROM dbo.orders AS o
GROUP BY DATEFROMPARTS(YEAR(o.order_datetime), MONTH(o.order_datetime), 1)
ORDER BY month_start;

-- Q2: Month-over-month revenue growth (LAG)
WITH monthly AS (
    SELECT DATEFROMPARTS(YEAR(order_datetime), MONTH(order_datetime), 1) AS month_start,
           SUM(net_amount) AS net_revenue
    FROM dbo.orders
    GROUP BY DATEFROMPARTS(YEAR(order_datetime), MONTH(order_datetime), 1)
)
SELECT month_start,
       net_revenue,
       LAG(net_revenue) OVER (ORDER BY month_start) AS prev_month_revenue,
       CAST(100.0 * (net_revenue - LAG(net_revenue) OVER (ORDER BY month_start))
            / NULLIF(LAG(net_revenue) OVER (ORDER BY month_start), 0) AS DECIMAL(6,1)) AS growth_pct
FROM monthly
ORDER BY month_start;

-- Q3: Top 10 tests by volume, with revenue at list price
SELECT TOP 10
    t.test_code,
    t.test_name,
    t.department,
    COUNT(*)            AS tests_done,
    COUNT(*) * t.price  AS revenue_at_list_price
FROM dbo.order_items AS i
JOIN dbo.tests AS t ON t.test_code = i.test_code
GROUP BY t.test_code, t.test_name, t.department, t.price
ORDER BY tests_done DESC;

-- Q4: Department share of revenue (window SUM over the whole result)
SELECT
    t.department,
    COUNT(*)                                   AS tests_done,
    SUM(t.price)                               AS revenue_at_list_price,
    CAST(100.0 * SUM(t.price) / SUM(SUM(t.price)) OVER () AS DECIMAL(5,1)) AS revenue_share_pct
FROM dbo.order_items AS i
JOIN dbo.tests AS t ON t.test_code = i.test_code
GROUP BY t.department
ORDER BY revenue_at_list_price DESC;

-- Q5: Turnaround time (collection -> approval) vs target, by department
SELECT
    t.department,
    COUNT(*) AS tests_done,
    CAST(AVG(DATEDIFF(MINUTE, i.sample_collected_at, i.approved_at) / 60.0) AS DECIMAL(6,1)) AS avg_tat_hours,
    CAST(AVG(t.tat_target_hours * 1.0) AS DECIMAL(6,1))                                       AS avg_target_hours,
    CAST(100.0 * SUM(CASE WHEN DATEDIFF(MINUTE, i.sample_collected_at, i.approved_at)
                               <= t.tat_target_hours * 60 THEN 1 ELSE 0 END)
         / COUNT(*) AS DECIMAL(5,1)) AS within_target_pct
FROM dbo.order_items AS i
JOIN dbo.tests AS t ON t.test_code = i.test_code
GROUP BY t.department
ORDER BY within_target_pct;

-- Q6: TAT breaches by day of week (where does the lab slip?)
SELECT
    DATENAME(WEEKDAY, i.sample_collected_at) AS day_name,
    COUNT(*) AS tests_done,
    SUM(CASE WHEN DATEDIFF(MINUTE, i.sample_collected_at, i.approved_at)
                  > t.tat_target_hours * 60 THEN 1 ELSE 0 END) AS breaches,
    CAST(100.0 * SUM(CASE WHEN DATEDIFF(MINUTE, i.sample_collected_at, i.approved_at)
                               > t.tat_target_hours * 60 THEN 1 ELSE 0 END)
         / COUNT(*) AS DECIMAL(5,1)) AS breach_pct
FROM dbo.order_items AS i
JOIN dbo.tests AS t ON t.test_code = i.test_code
GROUP BY DATENAME(WEEKDAY, i.sample_collected_at)
ORDER BY breach_pct DESC;

-- Q7: Busiest hours of the day (staffing the collection counter)
SELECT
    DATEPART(HOUR, order_datetime) AS hour_of_day,
    COUNT(*)                       AS orders,
    CAST(100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS DECIMAL(5,1)) AS share_pct
FROM dbo.orders
GROUP BY DATEPART(HOUR, order_datetime)
ORDER BY hour_of_day;

-- Q8: Top referring doctors by revenue, ranked (excluding walk-ins)
WITH doc_rev AS (
    SELECT d.doctor_id, d.doctor_name, d.specialty,
           COUNT(*)          AS orders,
           SUM(o.net_amount) AS net_revenue
    FROM dbo.orders AS o
    JOIN dbo.doctors AS d ON d.doctor_id = o.doctor_id
    WHERE d.specialty <> 'Walk-in'
    GROUP BY d.doctor_id, d.doctor_name, d.specialty
)
SELECT TOP 10
    RANK() OVER (ORDER BY net_revenue DESC) AS revenue_rank,
    doctor_name, specialty, orders, net_revenue,
    CAST(100.0 * SUM(net_revenue) OVER (ORDER BY net_revenue DESC
                                        ROWS UNBOUNDED PRECEDING)
         / SUM(net_revenue) OVER () AS DECIMAL(5,1)) AS cumulative_share_pct
FROM doc_rev
ORDER BY revenue_rank;

-- Q9: Repeat patients - how many came back more than once?
WITH visits AS (
    SELECT patient_id, COUNT(*) AS visit_count
    FROM dbo.orders
    GROUP BY patient_id
)
SELECT
    CASE WHEN visit_count = 1 THEN '1 visit'
         WHEN visit_count = 2 THEN '2 visits'
         WHEN visit_count BETWEEN 3 AND 5 THEN '3-5 visits'
         ELSE '6+ visits' END AS visit_band,
    COUNT(*) AS patients,
    CAST(100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS DECIMAL(5,1)) AS share_pct
FROM visits
GROUP BY CASE WHEN visit_count = 1 THEN '1 visit'
              WHEN visit_count = 2 THEN '2 visits'
              WHEN visit_count BETWEEN 3 AND 5 THEN '3-5 visits'
              ELSE '6+ visits' END
ORDER BY MIN(visit_count);

-- Q10: Weekly dengue (NS1) tests and positivity - spotting the fever season
SELECT
    DATEADD(DAY, -(DATEDIFF(DAY, '1900-01-01', i.sample_collected_at) % 7),
            CAST(i.sample_collected_at AS DATE)) AS week_start,   -- Monday (1900-01-01 was a Monday)
    COUNT(*)            AS ns1_tests,
    SUM(CAST(i.is_abnormal AS INT)) AS positives,
    CAST(100.0 * SUM(CAST(i.is_abnormal AS INT)) / COUNT(*) AS DECIMAL(5,1)) AS positivity_pct
FROM dbo.order_items AS i
WHERE i.test_code = 'NS1'
GROUP BY DATEADD(DAY, -(DATEDIFF(DAY, '1900-01-01', i.sample_collected_at) % 7),
                 CAST(i.sample_collected_at AS DATE))
ORDER BY week_start;

-- Q11: Revenue and discount by payment mode
SELECT
    payment_mode,
    COUNT(*)              AS orders,
    SUM(gross_amount)     AS gross_revenue,
    SUM(discount_amount)  AS discount_given,
    SUM(net_amount)       AS net_revenue,
    CAST(100.0 * SUM(net_amount) / SUM(SUM(net_amount)) OVER () AS DECIMAL(5,1)) AS share_pct
FROM dbo.orders
GROUP BY payment_mode
ORDER BY net_revenue DESC;

-- Q12: Patient value segments (NTILE quartiles by total spend)
WITH spend AS (
    SELECT patient_id, SUM(net_amount) AS total_spend, COUNT(*) AS visits
    FROM dbo.orders
    GROUP BY patient_id
), q AS (
    SELECT *, NTILE(4) OVER (ORDER BY total_spend DESC) AS spend_quartile
    FROM spend
)
SELECT spend_quartile,
       COUNT(*)                                  AS patients,
       SUM(total_spend)                          AS revenue,
       CAST(AVG(visits * 1.0) AS DECIMAL(4,1))   AS avg_visits,
       CAST(100.0 * SUM(total_spend) / SUM(SUM(total_spend)) OVER () AS DECIMAL(5,1)) AS revenue_share_pct
FROM q
GROUP BY spend_quartile
ORDER BY spend_quartile;
