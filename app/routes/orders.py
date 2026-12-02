from uuid import UUID, uuid4

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import select

from app.extensions import db
from app.models import Order
from app.services.checkout import CheckoutError, place_order
from app.utils.authz import role_required


orders_bp = Blueprint("orders", __name__, url_prefix="/orders")


@orders_bp.route("/")
@role_required("customer")
def history():
    orders = db.session.execute(
        select(Order)
        .where(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
    ).scalars().all()
    return render_template("orders/history.html", orders=orders)


@orders_bp.route("/<int:order_id>")
@role_required("customer")
def detail(order_id):
    order = db.session.execute(
        select(Order).where(
            Order.id == order_id, Order.user_id == current_user.id
        )
    ).scalar_one_or_none()
    if order is None:
        abort(404)
    return render_template("orders/detail.html", order=order)


@orders_bp.route("/checkout", methods=("GET", "POST"))
@role_required("customer")
def checkout():
    cart = current_user.cart
    if request.method == "GET" and (not cart or not cart.items):
        flash("Your cart is empty.", "info")
        return redirect(url_for("cart.view"))
    if request.method == "POST":
        key_value = request.form.get("checkout_key", "")
        try:
            checkout_key = str(UUID(key_value))
        except (ValueError, AttributeError):
            flash("This checkout form is invalid. Please try again.", "error")
            return redirect(url_for("orders.checkout"))
        try:
            orders = place_order(current_user.id, checkout_key)
        except CheckoutError as error:
            flash(str(error), "error")
            return redirect(url_for("cart.view"))
        if len(orders) == 1:
            return redirect(url_for("orders.detail", order_id=orders[0].id))
        flash(f"Your order was placed with {len(orders)} vendors.", "success")
        return redirect(url_for("orders.history"))
    return render_template("orders/checkout.html", checkout_key=str(uuid4()), cart=cart)
