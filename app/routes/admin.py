from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Category, Order, Product, User, Vendor
from app.utils.authz import role_required
from app.utils.validation import make_slug


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@role_required("admin")
def dashboard():
    customer_count = db.session.scalar(
        select(func.count(User.id)).where(User.role == "customer")
    )
    vendor_count = db.session.scalar(select(func.count(Vendor.id)))
    pending_products = db.session.scalar(
        select(func.count(Product.id)).where(Product.status == "pending")
    )
    order_count = db.session.scalar(select(func.count(Order.id)))
    sales_total = db.session.scalar(
        select(func.coalesce(func.sum(Order.total), 0)).where(
            Order.status != "cancelled"
        )
    )
    latest_orders = db.session.execute(
        select(Order).order_by(Order.created_at.desc()).limit(8)
    ).scalars().all()
    return render_template(
        "admin/dashboard.html",
        customer_count=customer_count,
        vendor_count=vendor_count,
        pending_products=pending_products,
        order_count=order_count,
        sales_total=sales_total or Decimal("0.00"),
        latest_orders=latest_orders,
    )


@admin_bp.route("/customers")
@role_required("admin")
def customers():
    users = db.session.execute(
        select(User)
        .where(User.role == "customer")
        .order_by(User.created_at.desc())
        .limit(200)
    ).scalars().all()
    return render_template("admin/customers.html", users=users)


@admin_bp.route("/customers/<int:user_id>/status", methods=("POST",))
@role_required("admin")
def update_customer_status(user_id):
    user = db.session.execute(
        select(User).where(User.id == user_id, User.role == "customer")
    ).scalar_one_or_none()
    if user is None:
        flash("That customer was not found.", "error")
    else:
        user.is_active = request.form.get("active") == "true"
        db.session.commit()
        flash("The customer account status was updated.", "success")
    return redirect(url_for("admin.customers"))


@admin_bp.route("/vendors")
@role_required("admin")
def vendors():
    vendor_rows = db.session.execute(
        select(Vendor).order_by(Vendor.created_at.desc()).limit(200)
    ).scalars().all()
    return render_template("admin/vendors.html", vendors=vendor_rows)


@admin_bp.route("/vendors/<int:vendor_id>/status", methods=("POST",))
@role_required("admin")
def update_vendor_status(vendor_id):
    vendor = db.session.get(Vendor, vendor_id)
    status = request.form.get("status", "")
    if vendor is None:
        flash("That vendor was not found.", "error")
    elif status not in {"approved", "rejected", "suspended"}:
        flash("Choose a valid vendor status.", "error")
    else:
        vendor.status = status
        db.session.commit()
        flash("The vendor status was updated.", "success")
    return redirect(url_for("admin.vendors"))


@admin_bp.route("/products")
@role_required("admin")
def products():
    status = request.args.get("status", "")
    statement = select(Product).order_by(Product.created_at.desc()).limit(300)
    if status in {"pending", "approved", "rejected", "archived"}:
        statement = statement.where(Product.status == status)
    products = db.session.execute(statement).scalars().all()
    return render_template(
        "admin/products.html", products=products, selected_status=status
    )


@admin_bp.route("/products/<int:product_id>/status", methods=("POST",))
@role_required("admin")
def update_product_status(product_id):
    product = db.session.get(Product, product_id)
    status = request.form.get("status", "")
    if product is None:
        flash("That product was not found.", "error")
    elif status not in {"approved", "rejected", "archived"}:
        flash("Choose a valid listing status.", "error")
    else:
        product.status = status
        db.session.commit()
        flash("The listing status was updated.", "success")
    return redirect(url_for("admin.products"))


@admin_bp.route("/orders")
@role_required("admin")
def orders():
    order_rows = db.session.execute(
        select(Order).order_by(Order.created_at.desc()).limit(300)
    ).scalars().all()
    return render_template("admin/orders.html", orders=order_rows)


@admin_bp.route("/categories", methods=("GET", "POST"))
@role_required("admin")
def categories():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        if not name or len(name) > 100 or len(description) > 500:
            flash("Enter a category name (100 characters or fewer).", "error")
        else:
            db.session.add(
                Category(
                    name=name,
                    slug=make_slug(name)[:120],
                    description=description or None,
                )
            )
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("A category with that name already exists.", "error")
            else:
                flash("The category was added.", "success")
                return redirect(url_for("admin.categories"))
    category_rows = db.session.execute(
        select(Category).order_by(Category.name)
    ).scalars().all()
    return render_template("admin/categories.html", categories=category_rows)


@admin_bp.route("/categories/<int:category_id>/update", methods=("POST",))
@role_required("admin")
def update_category(category_id):
    category = db.session.get(Category, category_id)
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    if category is None:
        flash("That category was not found.", "error")
    elif not name or len(name) > 100 or len(description) > 500:
        flash("Enter a valid category name and description.", "error")
    else:
        category.name = name
        category.slug = make_slug(name)[:120]
        category.description = description or None
        category.is_active = request.form.get("active") == "true"
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("A category with that name or URL already exists.", "error")
        else:
            flash("The category was updated.", "success")
    return redirect(url_for("admin.categories"))
