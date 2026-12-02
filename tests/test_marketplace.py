from decimal import Decimal
from io import BytesIO
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError

from app.extensions import db
from app.models import (
    Cart,
    CartItem,
    Category,
    Order,
    Product,
    ProductInventory,
    User,
    Vendor,
)
from app.services.checkout import CheckoutError, place_order


def test_registration_validates_email_password_and_duplicate(client, mysql_transaction):
    weak = client.post(
        "/register",
        data={
            "email": "not-an-email",
            "first_name": "A",
            "last_name": "Customer",
            "password": "weak",
        },
    )
    assert weak.status_code == 200
    assert b"valid email" in weak.data

    valid_data = {
        "email": f"test-register-{uuid4().hex}@example.com",
        "first_name": "Fresh",
        "last_name": "Customer",
        "password": "StrongPass123!",
    }
    weak_password = dict(
        valid_data, email=f"test-weak-{uuid4().hex}@example.com", password="weak"
    )
    response = client.post("/register", data=weak_password)
    assert response.status_code == 200
    assert b"at least 10 characters" in response.data

    created = client.post("/register", data=valid_data)
    assert created.status_code == 302
    assert db.session.scalar(
        select(func.count(User.id)).where(User.email == valid_data["email"])
    ) == 1
    client.post("/logout")
    duplicate = client.post("/register", data=valid_data)
    assert duplicate.status_code == 200
    assert b"already uses that email" in duplicate.data


def test_login_rejects_bad_password_and_accepts_good_one(
    client, mysql_transaction, make_user
):
    user = make_user("customer")
    bad = client.post(
        "/login", data={"email": user.email, "password": "incorrect-password"}
    )
    assert bad.status_code == 200
    assert b"Email or password is incorrect" in bad.data
    good = client.post(
        "/login", data={"email": user.email, "password": "StrongPass123!"}
    )
    assert good.status_code == 302
    assert good.headers["Location"].endswith("/account/")


def test_role_permissions_separate_customer_vendor_and_admin(
    client, mysql_transaction, make_user, login_as
):
    customer = make_user("customer")
    login_as(client, customer)
    assert client.get("/vendor/").status_code == 403
    assert client.get("/admin/").status_code == 403

    client.post("/logout")
    vendor = make_user("vendor")
    login_as(client, vendor)
    assert client.get("/admin/").status_code == 403

    client.post("/logout")
    admin = make_user("admin")
    login_as(client, admin)
    assert client.get("/admin/").status_code == 200
    assert client.get("/vendor/").status_code == 403


def test_customer_browses_searches_and_gets_404_for_invalid_product(
    client, mysql_transaction, make_product
):
    product = make_product()
    listing = client.get("/?q=" + product.name.replace(" ", "+"))
    assert listing.status_code == 200
    assert product.name.encode() in listing.data
    assert client.get(f"/products/{product.id}").status_code == 200
    assert client.get("/products/999999999").status_code == 404


def test_vendor_creates_updates_and_archives_owned_listing(
    client, mysql_transaction, make_user
):
    vendor_user = make_user("vendor")
    category = db.session.scalar(select(Category).where(Category.is_active.is_(True)))
    login_as = client.post(
        "/login",
        data={"email": vendor_user.email, "password": "StrongPass123!"},
    )
    assert login_as.status_code == 302

    data = {
        "name": "Hand-thrown cup",
        "description": "A small stoneware cup.",
        "price": "22.50",
        "quantity": "7",
        "category_id": str(category.id),
    }
    created = client.post("/vendor/products/new", data=data)
    assert created.status_code == 302
    product = db.session.scalar(
        select(Product).where(
            Product.vendor_id == vendor_user.vendor.id,
            Product.name == "Hand-thrown cup",
        )
    )
    assert product is not None
    assert product.status == "pending"
    assert product.inventory.quantity == 7

    updated = client.post(
        f"/vendor/products/{product.id}/edit",
        data=dict(data, name="Hand-thrown breakfast cup", price="25.00", quantity="4"),
    )
    assert updated.status_code == 302
    db.session.refresh(product)
    assert product.name == "Hand-thrown breakfast cup"
    assert product.price == Decimal("25.00")
    assert product.inventory.quantity == 4
    assert product.status == "pending"

    archived = client.post(f"/vendor/products/{product.id}/delete")
    assert archived.status_code == 302
    db.session.refresh(product)
    assert product.status == "archived"


def test_product_form_rejects_bad_price_quantity_and_image(
    client, mysql_transaction, make_user
):
    vendor_user = make_user("vendor")
    category = db.session.scalar(select(Category).where(Category.is_active.is_(True)))
    client.post(
        "/login",
        data={"email": vendor_user.email, "password": "StrongPass123!"},
    )
    invalid = {
        "name": "Invalid product",
        "description": "Invalid values should not create a listing.",
        "price": "-2",
        "quantity": "-1",
        "category_id": str(category.id),
    }
    rejected = client.post("/vendor/products/new", data=invalid)
    assert rejected.status_code == 200
    assert db.session.scalar(
        select(func.count(Product.id)).where(Product.name == "Invalid product")
    ) == 0

    invalid["price"] = "2.00"
    invalid["quantity"] = "2"
    invalid["image"] = (BytesIO(b"not an image"), "picture.exe")
    rejected_image = client.post(
        "/vendor/products/new",
        data=invalid,
        content_type="multipart/form-data",
    )
    assert rejected_image.status_code == 200
    assert b"Choose a JPG, PNG or WebP image" in rejected_image.data


def test_cart_checkout_reduces_stock_once_and_saves_order(
    client, mysql_transaction, make_user, make_product, login_as
):
    customer = make_user("customer")
    product = make_product(quantity=5, price="12.50")
    login_as(client, customer)
    added = client.post(
        "/cart/items", data={"product_id": str(product.id), "quantity": "2"}
    )
    assert added.status_code == 302
    cart_item = db.session.scalar(
        select(CartItem).where(CartItem.product_id == product.id)
    )
    assert cart_item.quantity == 2

    key = str(uuid4())
    first = client.post("/orders/checkout", data={"checkout_key": key})
    assert first.status_code == 302
    location = first.headers["Location"]
    second = client.post("/orders/checkout", data={"checkout_key": key})
    assert second.status_code == 302
    assert second.headers["Location"] == location

    db.session.refresh(product.inventory)
    assert product.inventory.quantity == 3
    orders = db.session.scalars(
        select(Order).where(
            Order.user_id == customer.id, Order.checkout_key == key
        )
    ).all()
    assert len(orders) == 1
    assert orders[0].total == Decimal("25.00")
    assert orders[0].payment.status == "succeeded"
    assert db.session.scalar(
        select(func.count(CartItem.id)).where(
            CartItem.cart_id == customer.cart.id
        )
    ) == 0


def test_insufficient_inventory_rolls_back_order_and_keeps_cart(
    mysql_transaction, make_user, make_product
):
    customer = make_user("customer")
    product = make_product(quantity=1)
    cart_item = CartItem(
        cart_id=customer.cart.id,
        product_id=product.id,
        quantity=2,
    )
    db.session.add(cart_item)
    db.session.commit()

    with pytest.raises(CheckoutError, match="not enough stock"):
        place_order(customer.id, str(uuid4()))

    db.session.refresh(product.inventory)
    assert product.inventory.quantity == 1
    assert db.session.scalar(
        select(func.count(Order.id)).where(Order.user_id == customer.id)
    ) == 0
    assert db.session.scalar(
        select(func.count(CartItem.id)).where(CartItem.cart_id == customer.cart.id)
    ) == 1


def test_cart_rejects_invalid_quantity_and_out_of_stock(
    client, mysql_transaction, make_user, make_product, login_as
):
    customer = make_user("customer")
    product = make_product(quantity=1)
    login_as(client, customer)
    negative = client.post(
        "/cart/items", data={"product_id": str(product.id), "quantity": "-1"}
    )
    assert negative.status_code == 302
    too_many = client.post(
        "/cart/items", data={"product_id": str(product.id), "quantity": "2"}
    )
    assert too_many.status_code == 302
    assert db.session.scalar(
        select(func.count(CartItem.id)).where(
            CartItem.cart_id == customer.cart.id
        )
    ) == 0


def test_vendor_can_update_only_own_order_status(
    client, mysql_transaction, make_user, make_product, login_as
):
    customer = make_user("customer")
    vendor_user = make_user("vendor")
    product = make_product(vendor=vendor_user.vendor)
    order = Order(
        order_number=str(uuid4()),
        user_id=customer.id,
        vendor_id=vendor_user.vendor.id,
        checkout_key=str(uuid4()),
        status="placed",
        total=product.price,
    )
    db.session.add(order)
    db.session.flush()
    from app.models import OrderItem

    db.session.add(
        OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            quantity=1,
            unit_price=product.price,
        )
    )
    db.session.commit()

    login_as(client, vendor_user)
    updated = client.post(
        f"/vendor/orders/{order.id}/status", data={"status": "processing"}
    )
    assert updated.status_code == 302
    db.session.refresh(order)
    assert order.status == "processing"
    invalid = client.post(
        f"/vendor/orders/{order.id}/status", data={"status": "delivered"}
    )
    assert invalid.status_code == 302
    db.session.refresh(order)
    assert order.status == "processing"


def test_database_constraints_reject_invalid_relationship_and_price(
    mysql_transaction, make_product
):
    product = make_product()
    product.price = Decimal("-1.00")
    with pytest.raises(DBAPIError):
        db.session.commit()
    db.session.rollback()

    category = db.session.scalar(select(Category).where(Category.is_active.is_(True)))
    user = User(
        email=f"test-orphan-{uuid4().hex}@example.com",
        password_hash="not-used",
        role="vendor",
        first_name="Orphan",
        last_name="Vendor",
    )
    db.session.add(user)
    db.session.flush()
    orphan = Product(
        vendor_id=999999999,
        category_id=category.id,
        name="Invalid relation",
        slug=f"invalid-{uuid4().hex}",
        description="Should fail at the database foreign key.",
        price=Decimal("3.00"),
    )
    db.session.add(orphan)
    with pytest.raises(DBAPIError):
        db.session.commit()
    db.session.rollback()


def test_customer_updates_profile_and_cart_quantity_then_removes_item(
    client, mysql_transaction, make_user, make_product, login_as
):
    customer = make_user("customer")
    product = make_product(quantity=8)
    login_as(client, customer)

    client.post("/cart/items", data={"product_id": product.id, "quantity": "1"})
    item = db.session.scalar(select(CartItem).where(CartItem.product_id == product.id))
    changed = client.post(
        f"/cart/items/{item.id}/update", data={"quantity": "3"}
    )
    assert changed.status_code == 302
    db.session.refresh(item)
    assert item.quantity == 3

    removed = client.post(f"/cart/items/{item.id}/remove")
    assert removed.status_code == 302
    assert db.session.get(CartItem, item.id) is None

    profile = client.post(
        "/account/profile",
        data={
            "first_name": "Updated",
            "last_name": "Customer",
            "phone": "555-0101",
            "address_line": "12 Market Lane",
            "city": "Example City",
            "postal_code": "12345",
        },
    )
    assert profile.status_code == 302
    db.session.refresh(customer)
    assert customer.first_name == "Updated"
    assert customer.city == "Example City"


def test_vendor_cannot_edit_another_shops_product(
    client, mysql_transaction, make_user, make_product
):
    owner = make_user("vendor")
    other_vendor = make_user("vendor")
    product = make_product(vendor=owner.vendor)
    client.post(
        "/login",
        data={"email": other_vendor.email, "password": "StrongPass123!"},
    )

    response = client.post(
        f"/vendor/products/{product.id}/edit",
        data={
            "name": "Stolen listing",
            "description": "This update should not be accepted.",
            "price": "1.00",
            "quantity": "1",
            "category_id": product.category_id,
        },
    )
    assert response.status_code == 302
    db.session.refresh(product)
    assert product.name != "Stolen listing"
    assert product.vendor_id == owner.vendor.id


def test_admin_reviews_listing_and_manages_categories(
    client, mysql_transaction, make_user, make_product
):
    admin = make_user("admin")
    product = make_product(status="pending")
    client.post(
        "/login", data={"email": admin.email, "password": "StrongPass123!"}
    )

    approved = client.post(
        f"/admin/products/{product.id}/status", data={"status": "approved"}
    )
    assert approved.status_code == 302
    db.session.refresh(product)
    assert product.status == "approved"

    created = client.post(
        "/admin/categories",
        data={
            "name": f"Test category {uuid4().hex[:8]}",
            "description": "Created by an integration test.",
        },
    )
    assert created.status_code == 302
    category = db.session.scalar(
        select(Category).where(Category.slug.like("test-category-%"))
    )
    assert category is not None
    updated_name = f"Test category updated {uuid4().hex[:8]}"
    client.post(
        f"/admin/categories/{category.id}/update",
        data={
            "name": updated_name,
            "description": "Updated by the administrator.",
            "active": "true",
        },
    )
    db.session.refresh(category)
    assert category.name == updated_name
    assert category.is_active is True


def test_oversized_product_image_is_rejected(client, mysql_transaction, make_user):
    vendor_user = make_user("vendor")
    client.post(
        "/login",
        data={"email": vendor_user.email, "password": "StrongPass123!"},
    )
    response = client.post(
        "/vendor/products/new",
        data={
            "name": "Oversized image listing",
            "description": "The request exceeds the configured image limit.",
            "price": "10.00",
            "quantity": "1",
            "category_id": str(
                db.session.scalar(select(Category.id).where(Category.is_active.is_(True)))
            ),
            "image": (BytesIO(b"x" * (5 * 1024 * 1024 + 1)), "large.png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 413
