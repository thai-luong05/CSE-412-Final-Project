"""Review CRUD endpoints (matches the INSERT/DELETE queries in the midterm)."""

import uuid
from datetime import datetime

from flask import Blueprint, abort, jsonify, request

import db

bp = Blueprint("reviews", __name__)


@bp.get("/<review_id>")
def get_review(review_id: str):
    row = db.fetch_one(
        "SELECT * FROM order_reviews WHERE review_id = %s", (review_id,)
    )
    if not row:
        return jsonify(error="review not found"), 404
    return jsonify(row)


@bp.post("")
def create_review():
    """POST /api/reviews
    body: { order_id, review_score, review_comment_title?, review_comment_message? }"""
    payload = request.get_json(silent=True) or {}
    order_id = payload.get("order_id")
    score    = payload.get("review_score")

    if not order_id or score is None:
        abort(400, description="order_id and review_score are required")
    try:
        score = int(score)
    except (TypeError, ValueError):
        abort(400, description="review_score must be an integer")
    if not 1 <= score <= 5:
        abort(400, description="review_score must be between 1 and 5")

    if not db.fetch_one("SELECT 1 FROM orders WHERE order_id = %s", (order_id,)):
        return jsonify(error="order not found"), 404

    review_id = payload.get("review_id") or uuid.uuid4().hex
    now = datetime.utcnow()

    db.execute(
        """INSERT INTO order_reviews
           (review_id, order_id, review_score, review_comment_title,
            review_comment_message, review_creation_date, review_answer_timestamp)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (
            review_id,
            order_id,
            score,
            payload.get("review_comment_title"),
            payload.get("review_comment_message"),
            now,
            now,
        ),
    )
    return jsonify(
        review_id=review_id,
        order_id=order_id,
        review_score=score,
    ), 201


@bp.delete("/<review_id>")
def delete_review(review_id: str):
    n = db.execute(
        "DELETE FROM order_reviews WHERE review_id = %s", (review_id,)
    )
    if n == 0:
        return jsonify(error="review not found"), 404
    return jsonify(deleted=review_id)


@bp.put("/<review_id>")
def update_review(review_id: str):
    payload = request.get_json(silent=True) or {}
    allowed = {"review_score", "review_comment_title", "review_comment_message"}
    updates = {k: v for k, v in payload.items() if k in allowed}
    if not updates:
        abort(400, description="no updatable fields supplied")

    if "review_score" in updates:
        try:
            s = int(updates["review_score"])
        except (TypeError, ValueError):
            abort(400, description="review_score must be an integer")
        if not 1 <= s <= 5:
            abort(400, description="review_score must be between 1 and 5")
        updates["review_score"] = s

    updates["review_answer_timestamp"] = datetime.utcnow()

    set_clause = ", ".join(f"{k} = %s" for k in updates)
    params = list(updates.values()) + [review_id]
    n = db.execute(
        f"UPDATE order_reviews SET {set_clause} WHERE review_id = %s", params
    )
    if n == 0:
        return jsonify(error="review not found"), 404
    return jsonify(review_id=review_id, updated=updates)
