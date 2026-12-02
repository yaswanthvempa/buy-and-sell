# Field & Found — Buy and Sell

A server-rendered Flask marketplace portfolio project with separate customer, vendor and administrator experiences. Local development uses MySQL; the optional free-tier Vercel deployment uses Neon PostgreSQL. Product listings are reviewed before publication; checkout creates vendor-specific orders and uses a clearly labelled mock payment.

## Status

The local MySQL database and initial marketplace workflow are running. See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for what has been built and which tests have actually passed. The design is in [docs/architecture.md](docs/architecture.md) and [database/ER_DIAGRAM.md](database/ER_DIAGRAM.md).

## Screenshots

These screenshots were captured from the running local application:

| Marketplace home | Customer dashboard |
|---|---|
| ![Marketplace home](docs/screenshots/marketplace-home.png) | ![Customer dashboard](docs/screenshots/customer-dashboard.png) |

| Vendor dashboard | Administrator dashboard |
|---|---|
| ![Vendor dashboard](docs/screenshots/vendor-dashboard.png) | ![Administrator dashboard](docs/screenshots/admin-dashboard.png) |

## Local setup

Requirements: Python 3.14 (or a compatible current Python), MySQL Server 8.0 and the MySQL command-line client.

1. Open a terminal in the project folder and create the local environment:

   ```powershell
   py -3.14 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   On managed Windows machines where application control blocks SQLAlchemy's compiled extension, install its supported pure-Python build:

   ```powershell
   pip install setuptools
   pip install --no-build-isolation --no-binary=SQLAlchemy -r requirements.txt
   ```

2. Copy `.env.example` to `.env`. Set `DB_PASSWORD` to your own local MySQL password and set `SECRET_KEY` to a fresh random value (for example, generate one with `python -c "import secrets; print(secrets.token_hex(32))"`). Never commit `.env`.

3. Apply the idempotent project schema and category seed. From the project folder, use the MySQL client; `-p` prompts for your password rather than putting it in the command:

   ```powershell
   mysql --protocol=TCP --host=localhost --port=3306 --user=root -p --execute="source database\schema.sql"
   mysql --protocol=TCP --host=localhost --port=3306 --user=root -p --execute="source database\seed.sql"
   ```

4. Create demonstration users/products, then start Flask:

   ```powershell
   python -m flask --app run.py seed-demo
   python run.py
   ```

   Open `http://127.0.0.1:5000`.

5. Run the integration tests with a working local MySQL connection in `.env`:

   ```powershell
   python -m pytest -q
   ```

The app does not create, drop or migrate tables at startup. Review and apply `database/schema.sql` explicitly. The tests use MySQL, not SQLite, and remove only their own prefixed test records.

## Local demonstration accounts

For local MySQL only, run `flask --app run.py seed-demo`. The same demo-only password is used for these local accounts:

| Role | Email |
|---|---|
| Customer | `customer@example.com` |
| Vendor | `vendor@example.com` |
| Administrator | `admin@example.com` |

Password: `DemoPass123!`

These are public demonstration credentials, not private developer credentials. The app deliberately refuses to run this demo seeder when `DATABASE_URL` or Vercel is configured. Do not use this sample password for real users.

## Features

- Customer registration/sign-in, shopping, product search/category filter, cart quantity controls, profile, order history and order status.
- Vendor applications requiring administrator approval, product and stock management, image uploads, incoming orders and status updates.
- Administrator dashboards, customer/vendor management, listing approval/rejection, category management and order visibility.
- Server-side validation, role/ownership guards, CSRF protection, password hashing, upload checks and database constraints.
- Transactional checkout locks stock rows, verifies inventory, creates a separate order for each vendor, records a mock payment, reduces stock and clears the cart. A repeated checkout key does not create duplicate orders.

## Junior developer map

- Flask maps a URL and HTTP method to a route function; route modules are grouped by feature in `app/routes/`.
- Routes validate the request and check who is signed in; `app/utils/authz.py` checks role and vendor approval.
- SQLAlchemy model classes in `app/models/` map to relational tables. Local development uses MySQL; the optional Vercel deployment uses PostgreSQL. Database foreign keys/checks enforce integrity even if a browser sends invalid data.
- `app/services/checkout.py` owns the multi-step transaction so order creation and stock reduction either succeed together or roll back.
- Flask-Login identifies the signed-in user from a signed session cookie; only a password hash is stored.
- Templates use Jinja and a shared stylesheet; `app/static/` contains the responsive UI and local sample illustrations.

## Free-tier deployment with Vercel and Neon

Deployment is not complete until the deployed website and database have been tested. The deployment files select Vercel's Python runtime and Neon PostgreSQL; runtime packages are listed in `pyproject.toml`, while `requirements.txt` supports local setup. The existing MySQL setup remains for local development.

1. Push this project to a GitHub repository and import it into Vercel. Use the project root as the root directory and a free Hobby plan. The Vercel build script copies checked-in assets into `public/static`.
2. Create a Neon PostgreSQL project on its free tier. Copy its pooled connection URL from the Neon dashboard; do not put it in GitHub or this README.
3. Add these environment variables to Vercel's Production environment:

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | Neon pooled PostgreSQL connection URL |
   | `SECRET_KEY` | Fresh random value, generated privately |
   | `SESSION_COOKIE_SECURE` | `1` |
   | `FLASK_DEBUG` | `0` |

4. Initialize the Neon database from the project folder. Temporarily put the Neon `DATABASE_URL` and a fresh `SECRET_KEY` in the local, Git-ignored `.env`, then run:

   ```powershell
   python -m flask --app run.py init-db
   python -m flask --app run.py create-admin
   ```

   `init-db` creates missing tables and starter categories; it does not drop existing tables. `create-admin` asks for a private password interactively. Do not run `seed-demo` against Neon or a public deployment.
5. After initialization, remove the Neon URL from your local `.env` and restore your local MySQL settings. Deploy from Vercel, sign in with the administrator account you just created, approve a vendor application and their listing, then test customer registration and checkout against the hosted site.

**Current hosting limitation:** Vercel's function filesystem is temporary, so product image uploads are disabled on that deployment. The existing sample product illustrations still work. Durable vendor uploads require a separate object-storage integration. Do not assume a provider's free tier will remain free or enter payment details without reviewing its current plan.

Payments remain mock-only. Do not collect card details or connect a real payment provider without a separate security review.
