# Entity relationship design

The marketplace stores login identities separately from vendor business profiles. Products belong to a vendor and category; inventory is a one-to-one extension of a product. A cart belongs to one user. Orders are split by vendor at checkout so each vendor can process only their own order, while a customer can check out a cart containing multiple vendors' products.

```mermaid
erDiagram
    USERS ||--o| VENDORS : "has vendor profile"
    USERS ||--o| CART : owns
    CATEGORIES ||--o{ PRODUCTS : classifies
    VENDORS ||--o{ PRODUCTS : lists
    PRODUCTS ||--|| PRODUCT_INVENTORY : tracks
    CART ||--o{ CART_ITEMS : contains
    PRODUCTS ||--o{ CART_ITEMS : selected
    USERS ||--o{ ORDERS : places
    VENDORS ||--o{ ORDERS : fulfills
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : snapshots
    ORDERS ||--o| PAYMENTS : records

    USERS {
        bigint id PK
        varchar email UK
        varchar password_hash
        enum role
        boolean is_active
    }
    VENDORS {
        bigint id PK
        bigint user_id FK,UK
        varchar business_name
        enum status
    }
    CATEGORIES {
        bigint id PK
        bigint parent_id FK
        varchar name UK
        varchar slug UK
    }
    PRODUCTS {
        bigint id PK
        bigint vendor_id FK
        bigint category_id FK
        varchar name
        decimal price
        enum status
    }
    PRODUCT_INVENTORY {
        bigint product_id PK,FK
        int quantity
    }
    CART {
        bigint id PK
        bigint user_id FK,UK
    }
    CART_ITEMS {
        bigint id PK
        bigint cart_id FK
        bigint product_id FK
        int quantity
    }
    ORDERS {
        bigint id PK
        bigint user_id FK
        bigint vendor_id FK
        varchar checkout_key
        enum status
        decimal total
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
    PAYMENTS {
        bigint id PK
        bigint order_id FK,UK
        decimal amount
        enum status
    }
```

## Integrity rules

- Every table has a primary key; foreign keys keep related rows valid.
- User email, vendor-to-user association, category name/slug, cart owner, cart/product pair, payment/order association and checkout idempotency key are unique.
- Prices and order totals use `DECIMAL`, not floating-point values. Prices must be greater than zero; quantities and totals cannot be negative.
- Product and order status values are constrained to known states. Orders and order items retain price snapshots so later catalog price changes do not rewrite purchase history.
- Product deletion should be restricted once it is part of order history; listings should normally be unpublished/soft-deleted. Cart rows may be removed when a cart is cleared.
- Indexes will support role/status checks, category browsing, vendor listings, customer order history and order-item lookups.

The finalized column definitions and exact `ON DELETE` behavior will be recorded in `schema.sql` before the schema is applied to MySQL.
