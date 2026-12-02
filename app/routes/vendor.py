from decimal import Decimal
from uuid import uuid4

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Category, Order, Product, ProductInventory
from app.services.images import (
    ImageValidationError,
    remove_product_image,
    save_product_image,
)
from app.utils.authz import approved_vendor_required, role_required
from app.utils.validation import (
    make_slug,
    parse_nonnegative_quantity,
    parse_price,
)


vendor_bp = Blueprint("vendor", __name__, url_prefix="/vendor")


@vendor_bp.route("/")
@role_required("vendor")
def dashboard():
    vendor = current_user.vendor
    if not vendor:
        flash("This account does not have a vendor profile.", "error")
        return redirect(url_for("products.index"))
    product_count = db.session.scalar(
        select(func.count(Product.id)).where(Product.vendor_id == vendor.id)
    )
    pending_count = db.session.scalar(
        select(func.count(Order.id)).where(
            Order.vendor_id == vendor.id,
            Order.status.in_(("placed", "processing")),
        )
    )
    sales_total = db.session.scalar(
        select(func.coalesce(func.sum(Order.total), 0)).where(
            Order.vendor_id == vendor.id,
            Order.status != "cancelled",
        )
    )
    recent_orders = db.session.execute(
        select(Order)
        .where(Order.vendor_id == vendor.id)
        .order_by(Order.created_at.desc())
        .limit(8)
    ).scalars().all()
    return render_template(
        "vendor/dashboard.html",
        vendor=vendor,
        product_count=product_count,
        pending_count=pending_count,
        sales_total=sales_total or Decimal("0.00"),
        recent_orders=recent_orders,
    )


@vendor_bp.route("/products")
@approved_vendor_required
def products():
    products = db.session.execute(
        select(Product)
        .where(Product.vendor_id == current_user.vendor.id)
        .order_by(Product.created_at.desc())
    ).scalars().all()
    return render_template("vendor/products.html", products=products)


def _save_product(product=None):
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    price = parse_price(request.form.get("price"))
    quantity = parse_nonnegative_quantity(request.form.get("quantity"))
    category_id = request.form.get("category_id", type=int)
    category = db.session.get(Category, category_id) if category_id else None

    if (
        not name
        or len(name) > 160
        or not description
        or len(description) > 5000
        or price is None
        or quantity is None
        or category is None
        or not category.is_active
    ):
        flash("Check the product name, description, price, category and stock.", "error")
        return None

    slug = make_slug(name)
    existing = db.session.execute(
        select(Product.id).where(
            Product.vendor_id == current_user.vendor.id,
            Product.slug == slug,
            Product.id != (product.id if product else -1),
        )
    ).scalar_one_or_none()
    if existing:
        slug = f"{slug}-{uuid4().hex[:8]}"

    upload = request.files.get("image")
    try:
        image_filename = save_product_image(upload)
    except ImageValidationError as error:
        flash(str(error), "error")
        return None

    previous_image = None
    if product is None:
        product = Product(
            vendor_id=current_user.vendor.id,
            status="pending",
        )
        db.session.add(product)
        inventory = ProductInventory(quantity=quantity)
        product.inventory = inventory
    else:
        previous_image = product.image_filename
        inventory = product.inventory
        if inventory is None:
            inventory = ProductInventory(product_id=product.id, quantity=quantity)
            db.session.add(inventory)
        else:
            inventory.quantity = quantity
        product.status = "pending"
        if image_filename:
            product.image_filename = image_filename

    product.name = name
    product.slug = slug
    product.description = description
    product.price = price
    product.category_id = category.id
    if product.image_filename is None and image_filename:
        product.image_filename = image_filename

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if image_filename:
            remove_product_image(image_filename)
        flash("A listing with these details already exists.", "error")
        return None
    if previous_image and image_filename:
        remove_product_image(previous_image)
    return product


@vendor_bp.route("/products/new", methods=("GET", "POST"))
@approved_vendor_required
def new_product():
    if request.method == "POST":
        product = _save_product()
        if product:
            flash("Your listing was submitted for administrator approval.", "success")
            return redirect(url_for("vendor.products"))
    categories = db.session.execute(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.name)
    ).scalars().all()
    return render_template(
        "vendor/product_form.html", product=None, categories=categories
    )


@vendor_bp.route("/products/<int:product_id>/edit", methods=("GET", "POST"))
@approved_vendor_required
def edit_product(product_id):
    product = db.session.execute(
        select(Product).where(
            Product.id == product_id,
            Product.vendor_id == current_user.vendor.id,
        )
    ).scalar_one_or_none()
    if product is None:
        flash("That listing was not found.", "error")
        return redirect(url_for("vendor.products"))
    if request.method == "POST":
        saved = _save_product(product)
        if saved:
            flash("Your changes were submitted for review.", "success")
            return redirect(url_for("vendor.products"))
    categories = db.session.execute(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.name)
    ).scalars().all()
    return render_template(
        "vendor/product_form.html", product=product, categories=categories
    )


@vendor_bp.route("/products/<int:product_id>/delete", methods=("POST",))
@approved_vendor_required
def delete_product(product_id):
    product = db.session.execute(
        select(Product).where(
            Product.id == product_id,
            Product.vendor_id == current_user.vendor.id,
        )
    ).scalar_one_or_none()
    if product is None:
        flash("That listing was not found.", "error")
    else:
        product.status = "archived"
        db.session.commit()
        flash("The listing was archived and removed from the marketplace.", "success")
    return redirect(url_for("vendor.products"))


@vendor_bp.route("/orders")
@approved_vendor_required
def orders():
    orders = db.session.execute(
        select(Order)
        .where(Order.vendor_id == current_user.vendor.id)
        .order_by(Order.created_at.desc())
    ).scalars().all()
    return render_template("vendor/orders.html", orders=orders)


@vendor_bp.route("/orders/<int:order_id>/status", methods=("POST",))
@approved_vendor_required
def update_order_status(order_id):
    order = db.session.execute(
        select(Order).where(
            Order.id == order_id,
            Order.vendor_id == current_user.vendor.id,
        )
    ).scalar_one_or_none()
    next_status = request.form.get("status", "")
    transitions = {
        "placed": "processing",
        "processing": "shipped",
        "shipped": "delivered",
    }
    if order is None:
        flash("That order was not found.", "error")
    elif transitions.get(order.status) != next_status:
        flash("That order status transition is not allowed.", "error")
    else:
        order.status = next_status
        db.session.commit()
        flash("The order status was updated.", "success")
    return redirect(url_for("vendor.orders"))
