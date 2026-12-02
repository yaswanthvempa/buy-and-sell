from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, select

from app.extensions import db
from app.models import Order, User
from app.utils.authz import role_required


customers_bp = Blueprint("customers", __name__, url_prefix="/account")


@customers_bp.route("/")
@role_required("customer")
def dashboard():
    orders = db.session.execute(
        select(Order)
        .where(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .limit(5)
    ).scalars().all()
    order_count = db.session.scalar(
        select(func.count(Order.id)).where(Order.user_id == current_user.id)
    )
    return render_template(
        "customers/dashboard.html", orders=orders, order_count=order_count
    )


@customers_bp.route("/profile", methods=("GET", "POST"))
@role_required("customer", "vendor", "admin")
def profile():
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address_line", "").strip()
        city = request.form.get("city", "").strip()
        postal_code = request.form.get("postal_code", "").strip()
        if (
            not first_name
            or not last_name
            or len(first_name) > 80
            or len(last_name) > 80
            or len(phone) > 32
            or len(address) > 255
            or len(city) > 100
            or len(postal_code) > 24
        ):
            flash("Check the profile fields and try again.", "error")
        else:
            user = db.session.get(User, current_user.id)
            user.first_name = first_name
            user.last_name = last_name
            user.phone = phone or None
            user.address_line = address or None
            user.city = city or None
            user.postal_code = postal_code or None
            db.session.commit()
            flash("Your profile was updated.", "success")
            return redirect(url_for("customers.profile"))
    return render_template("customers/profile.html", user=current_user)
