-- SQLite. Run against results/analysis.sqlite after python build.py.
-- Q01
SELECT COUNT(*) AS delivered_orders FROM orders;
-- Q02
SELECT city, ROUND(SUM(net_gmv),2) AS net_gmv FROM orders
WHERE launch=1 GROUP BY city ORDER BY net_gmv DESC;
-- Q03
SELECT ROUND(100.0*SUM(night)/COUNT(*),4) AS night_pct FROM orders WHERE launch=1;
-- Q04
SELECT period, ROUND(AVG(gmv),2) AS aov FROM orders
WHERE launch=1 GROUP BY period ORDER BY period;
-- Q05
SELECT period, ROUND(100.0*AVG(ontime),4) AS ontime_pct FROM orders
WHERE launch=1 GROUP BY period ORDER BY period;
-- Q06
SELECT period, ROUND(AVG(margin),2) AS margin_per_order FROM orders
WHERE launch=1 GROUP BY period ORDER BY period;
-- Q07
SELECT city, ROUND(AVG(margin),2) AS margin_per_night_order FROM orders
WHERE launch=1 AND night=1 GROUP BY city ORDER BY AVG(margin) ASC LIMIT 1;
-- Q08
WITH n AS (SELECT customer_id, COUNT(*) AS orders_n FROM orders
WHERE launch=1 AND night=1 GROUP BY customer_id)
SELECT ROUND(100.0*AVG(CASE WHEN orders_n>=2 THEN 1.0 ELSE 0 END),4) AS repeat_pct FROM n;
-- Q09
SELECT period, ROUND(100.0*SUM(refund)/SUM(gmv),4) AS refund_pct FROM orders
WHERE launch=1 GROUP BY period ORDER BY period;
-- Q10
SELECT COUNT(*)-COUNT(DISTINCT order_id) AS duplicate_order_rows FROM raw_orders;
-- Q11
SELECT COUNT(*) AS utc_raw_rows FROM raw_orders WHERE substr(created_at,-1)='Z';
-- Q12
SELECT a.experiment_group, COUNT(DISTINCT a.customer_id) AS assigned_users,
COUNT(o.order_id) AS night_orders, ROUND(1.0*COUNT(o.order_id)/COUNT(DISTINCT a.customer_id),6) AS orders_per_user
FROM assignment a LEFT JOIN orders o ON o.customer_id=a.customer_id AND o.launch=1 AND o.night=1
GROUP BY a.experiment_group ORDER BY a.experiment_group;
-- Q12 lift is computed from unrounded counts.
WITH r AS (SELECT a.experiment_group, 1.0*COUNT(o.order_id)/COUNT(DISTINCT a.customer_id) AS rate
FROM assignment a LEFT JOIN orders o ON o.customer_id=a.customer_id AND o.launch=1 AND o.night=1
GROUP BY a.experiment_group)
SELECT ROUND(100.0*((SELECT rate FROM r WHERE experiment_group='free_delivery')/
(SELECT rate FROM r WHERE experiment_group='control')-1),4) AS lift_pct;
