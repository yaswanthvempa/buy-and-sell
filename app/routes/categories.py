from flask import Blueprint, redirect, url_for


categories_bp = Blueprint("categories", __name__)


@categories_bp.route("/categories/<slug>")
def browse(slug):
    return redirect(url_for("products.index", category=slug))
