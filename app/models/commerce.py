from app.extensions import db
from app.utils.time import utcnow


class Cart(db.Model):
    __tablename__ = "cart"

    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(
        db.BigInteger, db.ForeignKey("users.id"), nullable=False, unique=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="cart")
    items = db.relationship(
        "CartItem", back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(db.Model):
    __tablename__ = "cart_items"
    __table_args__ = (
        db.CheckConstraint("quantity > 0", name="chk_cart_items_quantity_positive"),
        db.UniqueConstraint("cart_id", "product_id", name="uq_cart_items_cart_product"),
    )

    id = db.Column(db.BigInteger, primary_key=True)
    cart_id = db.Column(db.BigInteger, db.ForeignKey("cart.id"), nullable=False)
    product_id = db.Column(db.BigInteger, db.ForeignKey("products.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    cart = db.relationship("Cart", back_populates="items")
    product = db.relationship("Product")


class Order(db.Model):
    __tablename__ = "orders"
    __table_args__ = (
        db.CheckConstraint("total >= 0", name="chk_orders_total_nonnegative"),
        db.UniqueConstraint(
            "user_id",
            "checkout_key",
            "vendor_id",
            name="uq_orders_checkout_vendor",
        ),
    )

    id = db.Column(db.BigInteger, primary_key=True)
    order_number = db.Column(db.String(36), nullable=False, unique=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("users.id"), nullable=False)
    vendor_id = db.Column(db.BigInteger, db.ForeignKey("vendors.id"), nullable=False)
    checkout_key = db.Column(db.String(36), nullable=False)
    status = db.Column(
        db.Enum(
            "placed",
            "processing",
            "shipped",
            "delivered",
            "cancelled",
            name="order_status",
        ),
        nullable=False,
        default="placed",
    )
    total = db.Column(db.Numeric(12, 2), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    customer = db.relationship("User", back_populates="orders")
    vendor = db.relationship("Vendor", back_populates="orders")
    items = db.relationship("OrderItem", back_populates="order")
    payment = db.relationship("Payment", back_populates="order", uselist=False)


class OrderItem(db.Model):
    __tablename__ = "order_items"
    __table_args__ = (
        db.CheckConstraint("quantity > 0", name="chk_order_items_quantity_positive"),
        db.CheckConstraint(
            "unit_price >= 0", name="chk_order_items_price_nonnegative"
        ),
    )

    id = db.Column(db.BigInteger, primary_key=True)
    order_id = db.Column(db.BigInteger, db.ForeignKey("orders.id"), nullable=False)
    product_id = db.Column(db.BigInteger, db.ForeignKey("products.id"), nullable=False)
    product_name = db.Column(db.String(160), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)

    order = db.relationship("Order", back_populates="items")
    product = db.relationship("Product")


class Payment(db.Model):
    __tablename__ = "payments"
    __table_args__ = (
        db.CheckConstraint("amount >= 0", name="chk_payments_amount_nonnegative"),
    )

    id = db.Column(db.BigInteger, primary_key=True)
    order_id = db.Column(
        db.BigInteger, db.ForeignKey("orders.id"), nullable=False, unique=True
    )
    provider = db.Column(
        db.Enum("mock", name="payment_provider"), nullable=False, default="mock"
    )
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    status = db.Column(
        db.Enum(
            "pending", "succeeded", "failed", name="payment_status"
        ),
        nullable=False,
        default="pending",
    )
    reference = db.Column(db.String(64), unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    order = db.relationship("Order", back_populates="payment")
