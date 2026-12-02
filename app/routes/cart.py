from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import select

from app.extensions import db
from app.models import Cart, CartItem, Product, ProductInventory, Vendor
from app.utils.authz import role_required
from app.utils.validation import parse_positive_quantity


cart_bp = Blueprint("cart", __name__, url_prefix="/cart")


def _get_or_create_cart():
    cart = current_user.cart
    if cart is None:
        cart = Cart(user_id=current_user.id)
        db.session.add(cart)
        db.session.flush()
    return cart


@cart_bp.route("/")
@role_required("customer")
def view():
    cart = current_user.cart
    items = cart.items if cart else []
    total = sum(
        (item.product.price * item.quantity for item in items), Decimal("0.00")
    )
    return render_template("cart/index.html", items=items, total=total)


@cart_bp.route("/items", methods=("POST",))
@role_required("customer")
def add_item():
    product_id = request.form.get("product_id", type=int)
    quantity = parse_positive_quantity(request.form.get("quantity", "1"))
    product = (
        db.session.execute(
            select(Product)
            .join(Product.vendor)
            .where(
                Product.id == product_id,
                Product.status == "approved",
                Vendor.status == "approved",
            )
        ).scalar_one_or_none()
        if product_id
        else None
    )
    if product is None or quantity is None:
        flash("Choose an available product and a positive quantity.", "error")
        return redirect(url_for("products.detail", product_id=product.id) if product else url_for("products.index"))

    inventory = db.session.get(ProductInventory, product.id)
    cart = _get_or_create_cart()
    item = db.session.execute(
        select(CartItem).where(
            CartItem.cart_id == cart.id, CartItem.product_id == product.id
        )
    ).scalar_one_or_none()
    new_quantity = quantity + (item.quantity if item else 0)
    if inventory is None or new_quantity > inventory.quantity:
        flash("That quantity is not available in stock.", "error")
        return redirect(url_for("products.detail", product_id=product.id))
    if item:
        item.quantity = new_quantity
    else:
        db.session.add(
            CartItem(cart_id=cart.id, product_id=product.id, quantity=quantity)
        )
    db.session.commit()
    flash(f"{product.name} was added to your cart.", "success")
    return redirect(url_for("cart.view"))


@cart_bp.route("/items/<int:item_id>/update", methods=("POST",))
@role_required("customer")
def update_item(item_id):
    item = db.session.execute(
        select(CartItem)
        .join(Cart)
        .where(CartItem.id == item_id, Cart.user_id == current_user.id)
    ).scalar_one_or_none()
    quantity = parse_positive_quantity(request.form.get("quantity"))
    if item is None:
        flash("That cart item is no longer available.", "error")
    elif quantity is None:
        flash("Enter a quantity greater than zero.", "error")
    else:
        inventory = db.session.get(ProductInventory, item.product_id)
        if inventory is None or quantity > inventory.quantity:
            flash("That quantity is not available in stock.", "error")
        else:
            item.quantity = quantity
            db.session.commit()
            flash("Your cart was updated.", "success")
    return redirect(url_for("cart.view"))


@cart_bp.route("/items/<int:item_id>/remove", methods=("POST",))
@role_required("customer")
def remove_item(item_id):
    item = db.session.execute(
        select(CartItem)
        .join(Cart)
        .where(CartItem.id == item_id, Cart.user_id == current_user.id)
    ).scalar_one_or_none()
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("The item was removed from your cart.", "info")
    else:
        flash("That cart item is no longer available.", "error")
    return redirect(url_for("cart.view"))
