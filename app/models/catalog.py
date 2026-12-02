from app.extensions import db
from app.utils.time import utcnow


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.BigInteger, primary_key=True)
    parent_id = db.Column(db.BigInteger, db.ForeignKey("categories.id"))
    name = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    parent = db.relationship(
        "Category", remote_side=[id], back_populates="children", uselist=False
    )
    children = db.relationship("Category", back_populates="parent")
    products = db.relationship("Product", back_populates="category")


class Product(db.Model):
    __tablename__ = "products"
    __table_args__ = (db.CheckConstraint("price > 0", name="chk_products_price_positive"),)

    id = db.Column(db.BigInteger, primary_key=True)
    vendor_id = db.Column(
        db.BigInteger, db.ForeignKey("vendors.id"), nullable=False
    )
    category_id = db.Column(
        db.BigInteger, db.ForeignKey("categories.id"), nullable=False
    )
    name = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    image_filename = db.Column(db.String(255))
    status = db.Column(
        db.Enum(
            "pending",
            "approved",
            "rejected",
            "archived",
            name="product_status",
        ),
        nullable=False,
        default="pending",
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    vendor = db.relationship("Vendor", back_populates="products")
    category = db.relationship("Category", back_populates="products")
    inventory = db.relationship(
        "ProductInventory", back_populates="product", uselist=False
    )


class ProductInventory(db.Model):
    __tablename__ = "product_inventory"

    product_id = db.Column(
        db.BigInteger, db.ForeignKey("products.id"), primary_key=True
    )
    quantity = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    product = db.relationship("Product", back_populates="inventory")
