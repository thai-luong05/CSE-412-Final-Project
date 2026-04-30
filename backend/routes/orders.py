"""Order tracking + status update endpoints."""

from flask import Blueprint, abort, jsonify, request

import db

bp = Blueprint("orders", __name__)


_ORDER_SQL = """
SELECT
    o.order_id,
    o.customer_id,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    c.customer_zip_code_prefix,
    CASE
        WHEN o.order_delivered_customer_date IS NULL
             AND o.order_estimated_delivery_date IS NOT NULL
             AND NOW() > o.order_estimated_delivery_date
            THEN 'LATE'
        WHEN o.order_delivered_customer_date IS NULL THEN 'PENDING'
        WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
            THEN 'LATE'
        ELSE 'ON TIME'
    END AS delivery_status,
    CASE
        WHEN o.order_delivered_customer_date IS NOT NULL
             AND o.order_purchase_timestamp IS NOT NULL
        THEN EXTRACT(EPOCH FROM
                     (o.order_delivered_customer_date - o.order_purchase_timestamp))
             / 86400.0
    END AS delivery_days
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_id = %s;
"""

_ITEMS_SQL = """
SELECT
    oi.order_item_id,
    oi.product_id,
    oi.seller_id,
    oi.shipping_limit_date,
    oi.price,
    oi.freight_value,
    p.product_category_name,
    pct.product_category_name_english,
    s.seller_city,
    s.seller_state
FROM order_items oi
LEFT JOIN products p   ON p.product_id = oi.product_id
LEFT JOIN product_category_translation pct
       ON pct.product_category_name = p.product_category_name
LEFT JOIN sellers s    ON s.seller_id = oi.seller_id
WHERE oi.order_id = %s
ORDER BY oi.order_item_id;
"""

_PAYMENTS_SQL = """
SELECT payment_sequential, payment_type, payment_installments, payment_value
FROM order_payments
WHERE order_id = %s
ORDER BY payment_sequential;
"""

_REVIEW_SQL = """
SELECT review_id, review_score, review_comment_title, review_comment_message,
       review_creation_date, review_answer_timestamp
FROM order_reviews
WHERE order_id = %s
ORDER BY review_creation_date DESC NULLS LAST;
"""


@bp.get("/<order_id>")
def get_order(order_id: str):
    """Full order detail bundle (matches the midterm 'SELECT Order Tracker')."""
    order = db.fetch_one(_ORDER_SQL, (order_id,))
    if not order:
        return jsonify(error="order not found"), 404

    items    = db.fetch_all(_ITEMS_SQL,    (order_id,))
    payments = db.fetch_all(_PAYMENTS_SQL, (order_id,))
    reviews  = db.fetch_all(_REVIEW_SQL,   (order_id,))

    item_total    = sum((i["price"] or 0) + (i["freight_value"] or 0) for i in items)
    payment_total = sum(p["payment_value"] or 0 for p in payments)

    return jsonify({
        "order": order,
        "items": items,
        "payments": payments,
        "reviews": reviews,
        "totals": {
            "item_total": round(item_total, 2),
            "payment_total": round(payment_total, 2),
            "item_count": len(items),
        },
    })


@bp.patch("/<order_id>")
def update_order_status(order_id: str):
    """PATCH /api/orders/<id>  body: {"order_status": "delivered",
                                       "order_delivered_customer_date": "..."}"""
    payload = request.get_json(silent=True) or {}
    allowed = {
        "order_status",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    }
    updates = {k: v for k, v in payload.items() if k in allowed}
    if not updates:
        abort(400, description="no updatable fields supplied")

    set_clause = ", ".join(f"{k} = %s" for k in updates)
    params = list(updates.values()) + [order_id]
    n = db.execute(f"UPDATE orders SET {set_clause} WHERE order_id = %s", params)
    if n == 0:
        return jsonify(error="order not found"), 404
    return jsonify(updated=updates, order_id=order_id)


@bp.get("")
def list_orders():
    """Lightweight listing for autocomplete / browsing.
    Supports ?customer_id=, ?status=, ?limit= (default 50, max 500)."""
    limit = min(int(request.args.get("limit", 50)), 500)
    where, params = [], []
    if cid := request.args.get("customer_id"):
        where.append("customer_id = %s"); params.append(cid)
    if st := request.args.get("status"):
        where.append("order_status = %s"); params.append(st)
    sql = "SELECT order_id, customer_id, order_status, order_purchase_timestamp FROM orders"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY order_purchase_timestamp DESC NULLS LAST LIMIT %s"
    params.append(limit)
    return jsonify(db.fetch_all(sql, tuple(params)))
