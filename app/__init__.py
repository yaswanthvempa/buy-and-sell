import logging
import os
from decimal import Decimal

import click
from dotenv import load_dotenv
from flask import Flask, render_template
from flask_login import current_user
from sqlalchemy import select

from app.extensions import csrf, db, login_manager
from app.utils.validation import normalize_email, valid_password


def create_app(test_config=None):
    load_dotenv()
    app = Flask(__name__)
    app.config.from_object("config.Config")
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set SECRET_KEY in the local environment before starting Flask.")

    if app.config["UPLOADS_ENABLED"]:
        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    logging.basicConfig(level=logging.INFO)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.models import Cart, Category, Product, ProductInventory, User, Vendor
    from app.routes import register_blueprints

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @app.context_processor
    def inject_navigation_data():
        categories = db.session.execute(
            select(Category).where(Category.is_active.is_(True)).order_by(Category.name)
        ).scalars().all()
        cart_count = 0
        if current_user.is_authenticated and current_user.role == "customer":
            cart = current_user.cart
            cart_count = sum(item.quantity for item in cart.items) if cart else 0
        return {"nav_categories": categories, "nav_cart_count": cart_count}

    register_blueprints(app)

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html", error=error), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def upload_too_large(_error):
        return render_template(
            "errors/message.html",
            title="File too large",
            message="Uploads must be no larger than 5 MB.",
        ), 413

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables and seed the starter categories."""
        db.create_all()
        categories = (
            ("Home & Living", "home-living", "Useful goods for everyday spaces."),
            ("Clothing", "clothing", "Everyday clothing and accessories."),
            ("Books", "books", "New and pre-loved reading."),
            ("Electronics", "electronics", "Practical electronics and accessories."),
            ("Outdoor", "outdoor", "Goods for travel and outdoor activities."),
        )
        existing_slugs = set(
            db.session.execute(select(Category.slug)).scalars().all()
        )
        for name, slug, description in categories:
            if slug not in existing_slugs:
                db.session.add(
                    Category(name=name, slug=slug, description=description)
                )
        db.session.commit()
        click.echo("Database tables and starter categories are ready.")

    @app.cli.command("create-admin")
    def create_admin():
        """Create an administrator using credentials entered interactively."""
        email = normalize_email(click.prompt("Administrator email"))
        if not email:
            raise click.ClickException("Enter a valid email address.")
        if db.session.execute(
            select(User.id).where(User.email == email)
        ).scalar_one_or_none():
            raise click.ClickException(
                "That email already belongs to an account; no changes were made."
            )

        password = click.prompt(
            "Administrator password", hide_input=True, confirmation_prompt=True
        )
        if not valid_password(password):
            raise click.ClickException(
                "Choose a password with at least 10 characters, including "
                "uppercase, lowercase and a number."
            )

        admin = User(
            email=email,
            first_name="Marketplace",
            last_name="Administrator",
            role="admin",
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Administrator account created for {email}.")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Create local-only demo accounts and example approved listings."""
        if os.environ.get("VERCEL") == "1" or os.environ.get("DATABASE_URL"):
            raise click.ClickException(
                "The local demo seeder is disabled for hosted databases. "
                "Use init-db and create-admin with your own credentials."
            )

        accounts = (
            ("customer@example.com", "Customer", "Demo", "customer"),
            ("vendor@example.com", "Vendor", "Demo", "vendor"),
            ("admin@example.com", "Admin", "Demo", "admin"),
        )
        for email, first_name, last_name, role in accounts:
            user = db.session.execute(
                select(User).where(User.email == email)
            ).scalar_one_or_none()
            if user is None:
                user = User(
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                )
                user.set_password("DemoPass123!")
                db.session.add(user)
                db.session.flush()
            if role == "customer" and user.cart is None:
                user.cart = Cart()
            if role == "vendor":
                user.vendor = user.vendor or Vendor(
                    business_name="Willow & Stone",
                    description="Thoughtful everyday goods from an independent shop.",
                    status="approved",
                )

        db.session.flush()
        vendor = db.session.execute(
            select(Vendor).join(User).where(User.email == "vendor@example.com")
        ).scalar_one()
        vendor.status = "approved"
        products = (
            (
                "Linen Table Runner",
                "linen-table-runner",
                "A relaxed natural-linen runner for everyday meals.",
                "28.00",
                "home-living",
                14,
            ),
            (
                "Canvas Market Tote",
                "canvas-market-tote",
                "A sturdy cotton-canvas tote with reinforced handles.",
                "24.50",
                "clothing",
                20,
            ),
            (
                "Field Notes Journal",
                "field-notes-journal",
                "A compact recycled-paper journal for daily notes.",
                "12.00",
                "books",
                32,
            ),
        )
        for name, slug, description, price, category_slug, quantity in products:
            product = db.session.execute(
                select(Product).where(
                    Product.vendor_id == vendor.id, Product.slug == slug
                )
            ).scalar_one_or_none()
            if product is None:
                category = db.session.execute(
                    select(Category).where(Category.slug == category_slug)
                ).scalar_one()
                product = Product(
                    vendor_id=vendor.id,
                    category_id=category.id,
                    name=name,
                    slug=slug,
                    description=description,
                    price=Decimal(price),
                    status="approved",
                )
                db.session.add(product)
                db.session.flush()
                db.session.add(
                    ProductInventory(product_id=product.id, quantity=quantity)
                )
            elif product.inventory is None:
                db.session.add(
                    ProductInventory(product_id=product.id, quantity=quantity)
                )

        db.session.commit()
        app.logger.info("Demo accounts and listings are ready.")
        print(
            "Demo accounts: customer@example.com, vendor@example.com, "
            "admin@example.com (password: DemoPass123!)"
        )

    return app
