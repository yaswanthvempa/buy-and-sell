# Application architecture

The project uses a small Flask application factory and separates request handling from database models and business rules. It is intentionally a server-rendered application: Flask/Jinja renders HTML, and a little browser JavaScript improves forms and cart interactions.

```text
Browser
  -> Flask routes (parse requests, validate input, check permissions)
      -> services (checkout, inventory, image handling)
          -> SQLAlchemy models / MySQL
      -> Jinja templates + static CSS/JavaScript
```

## Planned modules

- `app/__init__.py`: create the Flask app, load configuration, initialize extensions and register route blueprints.
- `app/routes/`: separate authentication, customer, vendor, admin, product, category, cart, order and inventory endpoints.
- `app/models/`: SQLAlchemy models and relationships that map Python objects to MySQL rows.
- `app/services/`: business operations that need a clear transaction boundary, especially checkout and inventory changes.
- `app/utils/`: shared validation, authorization and upload helpers.
- `app/templates/`: shared layout and role-appropriate pages rendered by Flask.
- `app/static/`: the shared marketplace stylesheet, small JavaScript interactions and local static assets.
- `config.py`: read configuration from environment variables; never store local secrets in source control.
- `database/`: reviewed SQL schema, sample data and the entity-relationship explanation.
- `tests/`: focused tests for routes, permissions, validation and transactional behavior.

## Request and permission flow

1. A browser submits a request to a Flask route.
2. The route checks form data on the server and uses Flask-Login to identify the signed-in user.
3. A role guard checks whether that user is a customer, vendor or administrator before protected work begins.
4. The route calls a service for multi-step operations; the service uses SQLAlchemy's parameterized database operations and commits or rolls back a transaction.
5. Flask returns a rendered page or a redirect with a clear success/error message.

## Roles

The `users` table stores a single login identity and a role (`customer`, `vendor` or `admin`). A vendor also has a row in `vendors`, linked one-to-one to its user row. Vendor listings are only manageable by their owner; administrator routes require the admin role. Customer-facing routes never grant access to vendor or administrator functions.

## Checkout boundary

The cart can contain products from multiple vendors. Checkout will create one vendor-specific order per vendor inside one database transaction. It will lock/check each product's inventory, calculate prices on the server, create order and order-item snapshots, decrement inventory, clear the purchased cart items and record a mock payment. A unique checkout idempotency key prevents a repeated submit from creating duplicate orders. Any failure rolls the transaction back so stock and orders do not become inconsistent.

## Local configuration

Database credentials will come from environment variables (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`). The local `.env` file will be ignored by Git. Public setup documentation will use placeholders and demonstration-only application accounts, never the developer's local database password.

## Junior developer guide

- **Flask request handling:** Flask maps an HTTP method and URL to a Python view function. The function reads validated request data and returns a response.
- **Routes and controllers:** A route is the URL entry point; its view function coordinates the request. Blueprints group related routes without putting the whole application in one file.
- **Python and MySQL:** SQLAlchemy maps model classes to tables and sends parameterized SQL through a MySQL driver. Foreign keys and constraints are still enforced by MySQL.
- **Sessions and login:** Flask-Login stores a signed session identity in the browser's session cookie. The password itself is stored only as a salted password hash, and the server reloads the user for protected requests.
- **Role permissions:** Authentication answers “who is signed in?”; authorization checks that user's role and, for vendor records, ownership.
- **Orders and inventory:** Checkout is one transaction. If an order insert, stock check or stock update fails, rollback restores the pre-checkout database state.

Password hashes use Werkzeug's scrypt implementation. The local Windows application-control policy blocked Flask-Bcrypt's native DLL, so the project uses Flask's built-in password-hashing alternative instead of bypassing that policy.
