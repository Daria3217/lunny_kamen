-- schema.sql
-- Скрипт БД «Лунный камень» (SQLite). Создание + базовые справочники.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS manufacturers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS models (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category_id INTEGER NOT NULL,
    manufacturer_id INTEGER NOT NULL,
    composition TEXT,
    description TEXT,
    price REAL NOT NULL,
    photo TEXT,
    FOREIGN KEY (category_id) REFERENCES categories(id),
    FOREIGN KEY (manufacturer_id) REFERENCES manufacturers(id)
);
CREATE TABLE IF NOT EXISTS sizes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    value REAL NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS stock (
    model_id INTEGER NOT NULL,
    size_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (model_id, size_id),
    FOREIGN KEY (model_id) REFERENCES models(id) ON DELETE CASCADE,
    FOREIGN KEY (size_id) REFERENCES sizes(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    login TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK(role IN ('admin', 'manager', 'client'))
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_date TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER NOT NULL,
    model_id INTEGER NOT NULL,
    size_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    price REAL NOT NULL,
    PRIMARY KEY (order_id, model_id, size_id),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (model_id) REFERENCES models(id),
    FOREIGN KEY (size_id) REFERENCES sizes(id)
);

INSERT OR IGNORE INTO categories(name) VALUES
('Обручальные кольца'),('Помолвочные кольца'),('Кольца с камнями'),
('Печатки'),('Кольца без вставок');

INSERT OR IGNORE INTO manufacturers(name) VALUES
('Златоцвет'),('Огранка'),('Яхонт'),('Серебряный ручей'),
('Малахитовая шкатулка'),('Ювелир-Мастер');

INSERT OR IGNORE INTO sizes(value) VALUES
(15.0),(15.5),(16.0),(16.5),(17.0),(17.5),(18.0),(18.5),(19.0),(19.5),(20.0);