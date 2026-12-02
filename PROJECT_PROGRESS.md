# Project progress

## Current status

The Flask/MySQL marketplace MVP is implemented and deployed to Vercel with Neon PostgreSQL. The production homepage and category data load successfully. Rotate the exposed Neon password and Flask secret before treating the deployment as ready for public use; customer, vendor, admin and checkout workflows still need hosted testing.

## Completed phases

1. **Environment and design:** Created an independent `buy-and-sell` project without modifying neighboring projects. Confirmed Python 3.14 and MySQL Server 8.0; documented the architecture, folder structure and database relationships.
2. **Flask and MySQL setup:** Configured the Flask application factory and environment-based settings. Connected to the existing local MySQL server and created only the new `buy_and_sell` database.
3. **Schema and sample data:** Created and checked the 10 required InnoDB tables, foreign keys, indexes and constraints; seeded categories, sample listings and public demonstration accounts.
4. **Authentication and permissions:** Implemented registration, sign-in/out, password hashing, CSRF protection and customer/vendor/admin authorization.
5. **Customer experience:** Implemented product browsing, details, search, category filtering, profile management, cart operations, checkout, order history and status tracking.
6. **Vendor experience:** Implemented vendor registration, dashboard, product and inventory management, image uploads, incoming orders and status updates.
7. **Administrator experience:** Implemented customer/vendor management, product listing review, category management and order visibility.
8. **Cart and checkout:** Implemented transactional, idempotent checkout with inventory locking, stock reduction, per-vendor orders and mock payments.
9. **Frontend:** Added responsive role-specific pages with a consistent marketplace design. Browser smoke checks confirmed the homepage and customer, vendor and administrator dashboards render and demo sign-in works.
10. **Tests and documentation:** Added MySQL integration tests and setup/learning/deployment documentation. The latest full run completed with **20 passed**.
11. **Deployment:** Added Neon PostgreSQL URL support, a Vercel WSGI entry point and static-asset build, plus safe database initialization and administrator bootstrap commands. Fixed Vercel dependency installation and PostgreSQL enum naming. The Neon schema was initialized and the public homepage/category queries were smoke-tested successfully.

## Database verification

- The local MySQL project database contains 10 tables, 13 foreign keys and 6 check constraints.
- The Neon database was initialized with all 10 tables and starter categories; the deployed homepage successfully queried the categories.
- Seed data includes 5 categories, 3 products and their inventory rows, plus customer, vendor and administrator demo accounts.
- A temporary SQL CRUD smoke check exercised `SELECT`, `INSERT`, `UPDATE` and `DELETE`; its test row was removed.
- Tests use MySQL and clean up their own prefixed test records. No other database was modified.

## Test checklist

- [x] Registration, login, logout and input validation.
- [x] Customer, vendor and admin route authorization.
- [x] Product management, listing review and invalid-input handling.
- [x] Cart add, quantity update, removal and invalid product handling.
- [x] Transactional checkout, inventory checks and repeated-submission handling.
- [x] Inventory reduction and order-status updates.
- [x] Image type and upload-size validation.
- [x] Database relationships, constraints and transaction behavior.
- [x] Browser smoke checks for the marketplace homepage and customer, vendor and admin dashboards.
- [ ] Dedicated small-screen visual review.
- [x] Push to the selected public GitHub repository.
- [x] Initialize the Neon PostgreSQL schema and verify the deployed homepage/category query.
- [x] Deploy to Vercel and smoke-test the production homepage.
- [ ] Rotate the exposed Neon password and Flask secret, update local/Vercel environment values, and redeploy.
- [ ] Verify hosted sign-in, role permissions, vendor listings, checkout and inventory updates.

## Environment notes

- The local MySQL credentials are supplied through environment variables; `.env` is ignored by Git.
- On this managed Windows environment, application control blocked native SQLAlchemy/bcrypt extensions. SQLAlchemy's pure-Python build and Werkzeug scrypt password hashing are used instead; see the README for setup details.
- Payment processing is mock-only. No card details are collected.
- The optional Neon route uses PostgreSQL through `DATABASE_URL`; local MySQL remains supported.
- Product image uploads are disabled on Vercel until persistent object storage is added. Local uploads remain enabled.
- Full deployment validation is incomplete until exposed credentials are rotated and hosted workflows are tested. Keep provider secrets out of the public repository.
