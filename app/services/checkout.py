from collections import defaultdict
from decimal import Decimal
from uuid import uuid4

from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    Cart,
    CartItem,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductInventory,
)


class CheckoutError(ValueError):
    pass


def place_order(user_id, checkout_key):
    existing_orders = Order.query.filter_by(
        user_id=user_id, checkout_key=checkout_key
    ).order_by(Order.id).all()
    if existing_orders:
        return existing_orders

    try:
        cart = db.session.execute(
            select(Cart).where(Cart.user_id == user_id).with_for_update()
        ).scalar_one_or_none()
        if cart is None:
            raise CheckoutError("Your cart is empty.")

        cart_items = db.session.execute(
            select(CartItem)
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.product_id)
            .with_for_update()
        ).scalars().all()
        if not cart_items:
            raise CheckoutError("Your cart is empty.")

        items_by_vendor = defaultdict(list)
        for cart_item in cart_items:
            product = db.session.execute(
                select(Product)
                .where(Product.id == cart_item.product_id)
                .with_for_update()
            ).scalar_one_or_none()
            if (
                product is None
                or product.status != "approved"
                or product.vendor.status != "approved"
            ):
                raise CheckoutError(
                    "A product in your cart is no longer available. Review your cart."
                )

            inventory = db.session.execute(
                select(ProductInventory)
                .where(ProductInventory.product_id == product.id)
                .with_for_update()
            ).scalar_one_or_none()
            if inventory is None or inventory.quantity < cart_item.quantity:
                raise CheckoutError(
                    f"There is not enough stock for {product.name}. Review your cart."
                )
            items_by_vendor[product.vendor_id].append(
                (cart_item, product, inventory)
            )

        created_orders = []
        for vendor_id, vendor_items in items_by_vendor.items():
            total = sum(
                (
                    item.quantity * product.price
                    for item, product, _inventory in vendor_items
                ),
                Decimal("0.00"),
            )
            order = Order(
                order_number=str(uuid4()),
                user_id=user_id,
                vendor_id=vendor_id,
                checkout_key=checkout_key,
                status="placed",
                total=total,
            )
            db.session.add(order)
            db.session.flush()

            for item, product, inventory in vendor_items:
                inventory.quantity -= item.quantity
                db.session.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=product.id,
                        product_name=product.name,
                        quantity=item.quantity,
                        unit_price=product.price,
                    )
                )

            db.session.add(
                Payment(
                    order_id=order.id,
                    provider="mock",
                    amount=total,
                    status="succeeded",
                    reference=f"demo-{uuid4().hex}",
                )
            )
            created_orders.append(order)

        for item in cart_items:
            db.session.delete(item)
        db.session.commit()
        return created_orders
    except CheckoutError:
        db.session.rollback()
        raise
    except IntegrityError as error:
        db.session.rollback()
        existing_orders = Order.query.filter_by(
            user_id=user_id, checkout_key=checkout_key
        ).order_by(Order.id).all()
        if existing_orders:
            return existing_orders
        current_app.logger.exception("Checkout violated a database constraint")
        raise CheckoutError(
            "Checkout could not be completed because the order data was rejected."
        ) from error
    except SQLAlchemyError as error:
        db.session.rollback()
        current_app.logger.exception("Checkout database transaction failed")
        raise CheckoutError(
            "Checkout could not be completed. Please try again."
        ) from error
