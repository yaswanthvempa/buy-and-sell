def register_blueprints(app):
    from app.routes.admin import admin_bp
    from app.routes.auth import auth_bp
    from app.routes.cart import cart_bp
    from app.routes.categories import categories_bp
    from app.routes.customers import customers_bp
    from app.routes.inventory import inventory_bp
    from app.routes.orders import orders_bp
    from app.routes.products import products_bp
    from app.routes.vendor import vendor_bp

    for blueprint in (
        auth_bp,
        products_bp,
        categories_bp,
        customers_bp,
        inventory_bp,
        vendor_bp,
        admin_bp,
        cart_bp,
        orders_bp,
    ):
        app.register_blueprint(blueprint)
