"""Analytics dashboard endpoints.

All endpoints accept the same set of optional filters (query string):
    category   = product_category_name (Portuguese name, matches CSV)
    seller_id
    state      = customer_state code (two letters)
    start_date = YYYY-MM-DD (inclusive, against order_purchase_timestamp)
    end_date   = YYYY-MM-DD (inclusive)
    status     = order_status (default 'delivered' for revenue/delivery metrics)
    limit      = top-N row cap where applicable
"""

from flask import Blueprint, jsonify, request

import db

bp = Blueprint("analytics", __name__)


def _filters(default_status: str | None = "delivered"):
    """Build a (where_sql, params) pair for the filters above.

    Assumes the FROM clause aliases:
        orders -> o, order_items -> oi, products -> p, customers -> c
    Tables not aliased that way must add their own joins.
    """
    where, params = [], []
    args = request.args

    if (cat := args.get("category")):
        where.append("p.product_category_name = %s"); params.append(cat)
    if (sid := args.get("seller_id")):
        where.append("oi.seller_id = %s"); params.append(sid)
    if (state := args.get("state")):
        where.append("c.customer_state = %s"); params.append(state.upper())
    if (start := args.get("start_date")):
        where.append("o.order_purchase_timestamp >= %s"); params.append(start)
    if (end := args.get("end_date")):
        where.append("o.order_purchase_timestamp < (%s::date + INTERVAL '1 day')")
        params.append(end)

    status = args.get("status", default_status)
    if status:
        where.append("o.order_status = %s"); params.append(status)

    sql = (" WHERE " + " AND ".join(where)) if where else ""
    return sql, params


def _limit():
    try:
        return min(max(int(request.args.get("limit", 10)), 1), 100)
    except ValueError:
        return 10


@bp.get("/summary")
def summary():
    where, params = _filters()
    sql = f"""
    SELECT
        COUNT(DISTINCT o.order_id)                AS total_orders,
        COALESCE(ROUND(SUM(oi.price)::numeric, 2), 0)         AS total_revenue,
        COALESCE(ROUND(SUM(oi.freight_value)::numeric, 2), 0) AS total_freight,
        COALESCE(ROUND(AVG(r.review_score)::numeric, 2), 0)   AS avg_review_score,
        COALESCE(ROUND(
          100.0 * SUM(CASE
              WHEN o.order_delivered_customer_date >
                   o.order_estimated_delivery_date THEN 1 ELSE 0
            END)
          / NULLIF(COUNT(DISTINCT o.order_id), 0), 2
        ), 0) AS late_delivery_rate_pct,
        COALESCE(ROUND(AVG(
          EXTRACT(EPOCH FROM (o.order_delivered_customer_date
                              - o.order_purchase_timestamp)) / 86400.0
        )::numeric, 2), 0) AS avg_delivery_days
    FROM orders o
    JOIN customers   c ON c.customer_id   = o.customer_id
    JOIN order_items oi ON oi.order_id    = o.order_id
    JOIN products    p  ON p.product_id   = oi.product_id
    LEFT JOIN order_reviews r ON r.order_id = o.order_id
    {where};
    """
    return jsonify(db.fetch_one(sql, tuple(params)))


@bp.get("/revenue/by-category")
def revenue_by_category():
    where, params = _filters()
    params.append(_limit())
    sql = f"""
    SELECT
        COALESCE(pct.product_category_name_english,
                 p.product_category_name) AS category,
        COUNT(DISTINCT o.order_id)                  AS total_orders,
        ROUND(SUM(oi.price)::numeric, 2)            AS total_revenue,
        ROUND(AVG(r.review_score)::numeric, 2)      AS avg_review_score
    FROM orders o
    JOIN customers   c  ON c.customer_id  = o.customer_id
    JOIN order_items oi ON oi.order_id    = o.order_id
    JOIN products    p  ON p.product_id   = oi.product_id
    LEFT JOIN product_category_translation pct
           ON pct.product_category_name = p.product_category_name
    LEFT JOIN order_reviews r ON r.order_id = o.order_id
    {where}
    GROUP BY category
    ORDER BY total_revenue DESC NULLS LAST
    LIMIT %s;
    """
    return jsonify(db.fetch_all(sql, tuple(params)))


@bp.get("/revenue/over-time")
def revenue_over_time():
    """Monthly revenue series. ?granularity=day|week|month (default month)."""
    granularity = request.args.get("granularity", "month")
    if granularity not in {"day", "week", "month"}:
        granularity = "month"
    where, params = _filters()
    sql = f"""
    SELECT
        DATE_TRUNC('{granularity}', o.order_purchase_timestamp) AS bucket,
        COUNT(DISTINCT o.order_id)         AS total_orders,
        ROUND(SUM(oi.price)::numeric, 2)   AS total_revenue
    FROM orders o
    JOIN customers   c  ON c.customer_id  = o.customer_id
    JOIN order_items oi ON oi.order_id    = o.order_id
    JOIN products    p  ON p.product_id   = oi.product_id
    {where}
    GROUP BY bucket
    ORDER BY bucket;
    """
    return jsonify(db.fetch_all(sql, tuple(params)))


@bp.get("/top-products")
def top_products():
    """Top products by revenue (default) or by review score (?sort=rating)."""
    sort = request.args.get("sort", "revenue")
    where, params = _filters()
    params.append(_limit())
    if sort == "rating":
        order_by = "avg_review_score DESC NULLS LAST, total_orders DESC"
    else:
        order_by = "total_revenue DESC NULLS LAST"
    sql = f"""
    SELECT
        p.product_id,
        COALESCE(pct.product_category_name_english,
                 p.product_category_name) AS category,
        COUNT(DISTINCT o.order_id)                AS total_orders,
        ROUND(SUM(oi.price)::numeric, 2)          AS total_revenue,
        ROUND(AVG(r.review_score)::numeric, 2)    AS avg_review_score
    FROM orders o
    JOIN customers   c  ON c.customer_id  = o.customer_id
    JOIN order_items oi ON oi.order_id    = o.order_id
    JOIN products    p  ON p.product_id   = oi.product_id
    LEFT JOIN product_category_translation pct
           ON pct.product_category_name = p.product_category_name
    LEFT JOIN order_reviews r ON r.order_id = o.order_id
    {where}
    GROUP BY p.product_id, category
    HAVING COUNT(DISTINCT o.order_id) > 0
    ORDER BY {order_by}
    LIMIT %s;
    """
    return jsonify(db.fetch_all(sql, tuple(params)))


@bp.get("/top-sellers")
def top_sellers():
    where, params = _filters()
    params.append(_limit())
    sql = f"""
    SELECT
        oi.seller_id,
        s.seller_city,
        s.seller_state,
        COUNT(DISTINCT o.order_id)                AS total_orders,
        ROUND(SUM(oi.price)::numeric, 2)          AS total_revenue,
        ROUND(AVG(r.review_score)::numeric, 2)    AS avg_review_score,
        ROUND(
          100.0 * SUM(CASE
              WHEN o.order_delivered_customer_date >
                   o.order_estimated_delivery_date THEN 1 ELSE 0
            END)
          / NULLIF(COUNT(DISTINCT o.order_id), 0), 2
        ) AS late_delivery_rate_pct
    FROM orders o
    JOIN customers   c  ON c.customer_id  = o.customer_id
    JOIN order_items oi ON oi.order_id    = o.order_id
    JOIN products    p  ON p.product_id   = oi.product_id
    LEFT JOIN sellers s ON s.seller_id    = oi.seller_id
    LEFT JOIN order_reviews r ON r.order_id = o.order_id
    {where}
    GROUP BY oi.seller_id, s.seller_city, s.seller_state
    ORDER BY total_revenue DESC NULLS LAST
    LIMIT %s;
    """
    return jsonify(db.fetch_all(sql, tuple(params)))


@bp.get("/delivery-performance")
def delivery_performance():
    where, params = _filters()
    sql = f"""
    SELECT
        COUNT(DISTINCT o.order_id) AS total_orders,
        SUM(CASE
            WHEN o.order_delivered_customer_date >
                 o.order_estimated_delivery_date THEN 1 ELSE 0
          END) AS late_orders,
        ROUND(
          100.0 * SUM(CASE
              WHEN o.order_delivered_customer_date >
                   o.order_estimated_delivery_date THEN 1 ELSE 0
            END)
          / NULLIF(COUNT(DISTINCT o.order_id), 0), 2
        ) AS late_delivery_rate_pct,
        ROUND(AVG(
          EXTRACT(EPOCH FROM (o.order_delivered_customer_date
                              - o.order_purchase_timestamp)) / 86400.0
        )::numeric, 2) AS avg_delivery_days,
        ROUND(AVG(
          EXTRACT(EPOCH FROM (o.order_estimated_delivery_date
                              - o.order_purchase_timestamp)) / 86400.0
        )::numeric, 2) AS avg_estimated_days
    FROM orders o
    JOIN customers   c  ON c.customer_id  = o.customer_id
    JOIN order_items oi ON oi.order_id    = o.order_id
    JOIN products    p  ON p.product_id   = oi.product_id
    {where};
    """
    return jsonify(db.fetch_one(sql, tuple(params)))


@bp.get("/by-state")
def by_state():
    """Revenue / orders / late-rate broken down by customer_state."""
    where, params = _filters()
    sql = f"""
    SELECT
        c.customer_state AS state,
        COUNT(DISTINCT o.order_id)                AS total_orders,
        ROUND(SUM(oi.price)::numeric, 2)          AS total_revenue,
        ROUND(
          100.0 * SUM(CASE
              WHEN o.order_delivered_customer_date >
                   o.order_estimated_delivery_date THEN 1 ELSE 0
            END)
          / NULLIF(COUNT(DISTINCT o.order_id), 0), 2
        ) AS late_delivery_rate_pct
    FROM orders o
    JOIN customers   c  ON c.customer_id  = o.customer_id
    JOIN order_items oi ON oi.order_id    = o.order_id
    JOIN products    p  ON p.product_id   = oi.product_id
    {where}
    GROUP BY c.customer_state
    ORDER BY total_revenue DESC NULLS LAST;
    """
    return jsonify(db.fetch_all(sql, tuple(params)))




@bp.get("/filters/categories")
def filter_categories():
    sql = """
    SELECT DISTINCT
        p.product_category_name AS value,
        COALESCE(pct.product_category_name_english,
                 p.product_category_name) AS label
    FROM products p
    LEFT JOIN product_category_translation pct
           ON pct.product_category_name = p.product_category_name
    WHERE p.product_category_name IS NOT NULL
    ORDER BY label;
    """
    return jsonify(db.fetch_all(sql))


@bp.get("/filters/states")
def filter_states():
    return jsonify(db.fetch_all(
        "SELECT DISTINCT customer_state AS state FROM customers "
        "WHERE customer_state IS NOT NULL ORDER BY customer_state;"
    ))
