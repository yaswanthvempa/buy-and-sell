from flask import Blueprint, abort, render_template, request
from sqlalchemy import or_, select

from app.extensions import db
from app.models import Category, Product, Vendor


products_bp = Blueprint("products", __name__)


@products_bp.route("/")
def index():
    search = request.args.get("q", "").strip()[:100]
    category_slug = request.args.get("category", "").strip()
    statement = (
        select(Product)
        .join(Product.vendor)
        .where(
            Product.status == "approved",
            Vendor.status == "approved",
        )
        .order_by(Product.created_at.desc())
        .limit(100)
    )
    if search:
        term = f"%{search}%"
        statement = statement.where(
            or_(Product.name.ilike(term), Product.description.ilike(term))
        )
    if category_slug:
        statement = statement.join(Product.category).where(
            Category.slug == category_slug,
            Category.is_active.is_(True),
        )
    products = db.session.execute(statement).scalars().all()
    return render_template(
        "products/index.html",
        products=products,
        search=search,
        selected_category=category_slug,
    )


@products_bp.route("/products/<int:product_id>")
def detail(product_id):
    product = db.session.execute(
        select(Product)
        .join(Product.vendor)
        .where(
            Product.id == product_id,
            Product.status == "approved",
            Vendor.status == "approved",
        )
    ).scalar_one_or_none()
    if product is None:
        abort(404)
    return render_template("products/detail.html", product=product)
