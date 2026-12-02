from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete, or_, select

from app import create_app
from app.extensions import db
from app.models import (
    Cart,
    CartItem,
    Category,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductInventory,
    User,
    Vendor,
)


@pytest.fixture(scope="session")
def app():
    application = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-only-secret",
        }
    )
    yield application
    with application.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def mysql_transaction(app):
    with app.app_context():
        cleanup_test_data(app)
        yield
        db.session.remove()
        cleanup_test_data(app)


def cleanup_test_data(app):
    with app.app_context():
        db.session.remove()
        user_ids = select(User.id).where(User.email.like("test-%@example.com"))
        vendor_ids = select(Vendor.id).where(Vendor.user_id.in_(user_ids))
        order_ids = select(Order.id).where(
            or_(
                Order.user_id.in_(user_ids),
                Order.vendor_id.in_(vendor_ids),
            )
        )
        product_ids = select(Product.id).where(Product.vendor_id.in_(vendor_ids))
        cart_ids = select(Cart.id).where(Cart.user_id.in_(user_ids))

        db.session.execute(delete(Payment).where(Payment.order_id.in_(order_ids)))
        db.session.execute(delete(OrderItem).where(OrderItem.order_id.in_(order_ids)))
        db.session.execute(
            delete(Order).where(
                or_(
                    Order.user_id.in_(user_ids),
                    Order.vendor_id.in_(vendor_ids),
                )
            )
        )
        db.session.execute(delete(CartItem).where(CartItem.cart_id.in_(cart_ids)))
        db.session.execute(
            delete(ProductInventory).where(
                ProductInventory.product_id.in_(product_ids)
            )
        )
        db.session.execute(
            delete(Product).where(
                or_(
                    Product.name.like("Test product %"),
                    Product.vendor_id.in_(vendor_ids),
                )
            )
        )
        db.session.execute(delete(Vendor).where(Vendor.user_id.in_(user_ids)))
        db.session.execute(delete(Cart).where(Cart.user_id.in_(user_ids)))
        db.session.execute(delete(User).where(User.email.like("test-%@example.com")))
        db.session.execute(
            delete(Category).where(Category.slug.like("test-category-%"))
        )
        db.session.commit()
        db.session.remove()


@pytest.fixture
def client(app, mysql_transaction):
    return app.test_client()


def create_user(role="customer", vendor_status="approved"):
    unique = uuid4().hex
    user = User(
        email=f"test-{role}-{unique}@example.com",
        first_name="Sample",
        last_name=role.title(),
        role=role,
    )
    user.set_password("StrongPass123!")
    if role == "customer":
        user.cart = Cart()
    if role == "vendor":
        user.vendor = Vendor(
            business_name=f"Shop {unique[:8]}",
            status=vendor_status,
        )
    db.session.add(user)
    db.session.flush()
    return user


def create_product(vendor=None, quantity=10, status="approved", price="12.50"):
    if vendor is None:
        vendor_user = create_user("vendor")
        vendor = vendor_user.vendor
    category = db.session.execute(
        db.select(Category).where(Category.is_active.is_(True)).limit(1)
    ).scalar_one()
    product = Product(
        vendor_id=vendor.id,
        category_id=category.id,
        name=f"Test product {uuid4().hex[:8]}",
        slug=f"test-product-{uuid4().hex}",
        description="A listing created for an integration test.",
        price=Decimal(price),
        status=status,
    )
    product.inventory = ProductInventory(quantity=quantity)
    db.session.add(product)
    db.session.flush()
    return product


def login(client, user):
    response = client.post(
        "/login",
        data={"email": user.email, "password": "StrongPass123!"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    return response


@pytest.fixture
def make_user():
    return create_user


@pytest.fixture
def make_product():
    return create_product


@pytest.fixture
def login_as():
    return login
