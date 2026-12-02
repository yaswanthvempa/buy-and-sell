from flask import Blueprint, flash, redirect, request, url_for
from flask_login import current_user
from sqlalchemy import select

from app.extensions import db
from app.models import Product, ProductInventory
from app.utils.authz import approved_vendor_required
from app.utils.validation import parse_nonnegative_quantity


inventory_bp = Blueprint("inventory", __name__, url_prefix="/vendor/inventory")


@inventory_bp.route("/<int:product_id>", methods=("POST",))
@approved_vendor_required
def update(product_id):
    product = db.session.execute(
        select(Product).where(
            Product.id == product_id,
            Product.vendor_id == current_user.vendor.id,
        )
    ).scalar_one_or_none()
    quantity = parse_nonnegative_quantity(request.form.get("quantity"))
    if product is None:
        flash("That product was not found.", "error")
    elif quantity is None:
        flash("Inventory must be a whole number greater than or equal to zero.", "error")
    else:
        inventory = product.inventory
        if inventory is None:
            inventory = ProductInventory(product_id=product.id, quantity=quantity)
            db.session.add(inventory)
        else:
            inventory.quantity = quantity
        db.session.commit()
        flash("Inventory was updated.", "success")
    return redirect(url_for("vendor.products"))
