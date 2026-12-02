from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Cart, User, Vendor
from app.utils.validation import normalize_email, valid_password


auth_bp = Blueprint("auth", __name__)


def _role_home(user):
    if user.role == "vendor":
        return url_for("vendor.dashboard")
    if user.role == "admin":
        return url_for("admin.dashboard")
    return url_for("customers.dashboard")


def _safe_next_url(value):
    if not value:
        return None
    parts = urlsplit(value)
    if not parts.netloc and parts.path.startswith("/") and not parts.path.startswith("//"):
        return value
    return None


@auth_bp.route("/register", methods=("GET", "POST"))
def register():
    if current_user.is_authenticated:
        return redirect(_role_home(current_user))
    if request.method == "POST":
        email = normalize_email(request.form.get("email", ""))
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        password = request.form.get("password", "")
        if not email or not first_name or not last_name:
            flash("Enter a valid email address and both names.", "error")
        elif len(first_name) > 80 or len(last_name) > 80:
            flash("Names must be 80 characters or fewer.", "error")
        elif not valid_password(password):
            flash(
                "Use at least 10 characters with an uppercase letter, "
                "a lowercase letter and a number.",
                "error",
            )
        elif db.session.execute(
            select(User.id).where(User.email == email)
        ).scalar_one_or_none():
            flash("An account already uses that email address.", "error")
        else:
            user = User(
                email=email,
                first_name=first_name,
                last_name=last_name,
                role="customer",
            )
            user.set_password(password)
            user.cart = Cart()
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("An account already uses that email address.", "error")
            else:
                login_user(user)
                flash("Your account is ready.", "success")
                return redirect(url_for("customers.dashboard"))
    return render_template("auth/register.html", vendor=False)


@auth_bp.route("/vendor/register", methods=("GET", "POST"))
def register_vendor():
    if current_user.is_authenticated:
        return redirect(_role_home(current_user))
    if request.method == "POST":
        email = normalize_email(request.form.get("email", ""))
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        business_name = request.form.get("business_name", "").strip()
        password = request.form.get("password", "")
        if not email or not first_name or not last_name or not business_name:
            flash("Complete each field with a valid email address.", "error")
        elif len(first_name) > 80 or len(last_name) > 80 or len(business_name) > 120:
            flash("Names and business name exceed their allowed length.", "error")
        elif not valid_password(password):
            flash(
                "Use at least 10 characters with an uppercase letter, "
                "a lowercase letter and a number.",
                "error",
            )
        elif db.session.execute(
            select(User.id).where(User.email == email)
        ).scalar_one_or_none():
            flash("An account already uses that email address.", "error")
        else:
            user = User(
                email=email,
                first_name=first_name,
                last_name=last_name,
                role="vendor",
            )
            user.set_password(password)
            user.vendor = Vendor(business_name=business_name, status="pending")
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("An account already uses that email address.", "error")
            else:
                login_user(user)
                flash(
                    "Your vendor application was received. "
                    "An administrator must approve it before you can list products.",
                    "success",
                )
                return redirect(url_for("vendor.dashboard"))
    return render_template("auth/register.html", vendor=True)


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if current_user.is_authenticated:
        return redirect(_role_home(current_user))
    next_url = request.args.get("next") or request.form.get("next")
    if request.method == "POST":
        email = normalize_email(request.form.get("email", ""))
        password = request.form.get("password", "")
        user = (
            db.session.execute(select(User).where(User.email == email)).scalar_one_or_none()
            if email
            else None
        )
        if not user or not user.is_active or not user.check_password(password):
            flash("Email or password is incorrect.", "error")
        else:
            login_user(user)
            flash("Welcome back.", "success")
            return redirect(_safe_next_url(next_url) or _role_home(user))
    return render_template("auth/login.html", next_url=next_url)


@auth_bp.route("/logout", methods=("POST",))
def logout():
    if current_user.is_authenticated:
        logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("products.index"))
