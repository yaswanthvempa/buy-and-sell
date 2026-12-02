USE buy_and_sell;

INSERT INTO categories (name, slug, description, is_active)
VALUES
    ('Home & Living', 'home-living', 'Useful goods for everyday spaces.', TRUE),
    ('Clothing', 'clothing', 'Everyday clothing and accessories.', TRUE),
    ('Books', 'books', 'New and pre-loved reading.', TRUE),
    ('Electronics', 'electronics', 'Practical electronics and accessories.', TRUE),
    ('Outdoor', 'outdoor', 'Goods for travel and outdoor activities.', TRUE)
ON DUPLICATE KEY UPDATE
    description = VALUES(description),
    is_active = VALUES(is_active);

-- Demo users and sample products are created by the application's seed command
-- so their passwords can be hashed with the same password hasher used at login.
