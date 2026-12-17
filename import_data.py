# import_data.py
import os
import sqlite3
from openpyxl import load_workbook
from database import get_connection

IMPORT_DIR = "import"
ROLE_MAP = {
    "Администратор": "admin",
    "Менеджер": "manager",
    "Клиент": "client",
    "Авторизированный клиент": "client",
}

def _get_or_create(cur, table, name):
    """Возвращает id записи по name, создавая её при отсутствии."""
    cur.execute(f"SELECT id FROM {table} WHERE name=?", (name,))
    row = cur.fetchone()
    if row:
        return row[0]
    cur.execute(f"INSERT INTO {table}(name) VALUES(?)", (name,))
    return cur.lastrowid

def import_products(conn):
    path = os.path.join(IMPORT_DIR, "Товары_import.xlsx")
    if not os.path.exists(path):
        print("Нет файла", path); return
    wb = load_workbook(path)
    ws = wb.active
    cur = conn.cursor()
    rows = list(ws.iter_rows(values_only=True))
    loaded = 0
    for row in rows:
        if not row or row[0] is None:
            continue
        article = str(row[0]).strip()
        if not article or article.lower() in ("артикул", "article"):
            continue
        if len(row) < 8:
            continue
        article, name, cat, man, comp, desc, price, photo = row
        if not cat or str(cat).strip() == "":
            print("Пропущена строка без категории:", article); continue
        if not man or str(man).strip() == "":
            print("Пропущена строка без производителя:", article); continue
        try:
            price_val = float(price) if price not in (None, "") else 0
        except ValueError:
            print("Пропущена строка (цена не число):", article, price); continue
        cat_id = _get_or_create(cur, "categories", str(cat).strip())
        man_id = _get_or_create(cur, "manufacturers", str(man).strip())
        photo_path = f"images/{photo}" if photo else None
        cur.execute("""INSERT OR IGNORE INTO models
            (article, name, category_id, manufacturer_id, composition, description, price, photo)
            VALUES(?,?,?,?,?,?,?,?)""",
            (article, name, cat_id, man_id, comp or "", desc or "", price_val, photo_path))
        loaded += 1
    conn.commit()
    print("Товары загружены:", loaded)

def import_stock(conn):
    path = os.path.join(IMPORT_DIR, "Остатки_import.xlsx")
    if not os.path.exists(path):
        print("Нет файла", path); return
    wb = load_workbook(path)
    ws = wb.active
    cur = conn.cursor()
    rows = list(ws.iter_rows(values_only=True))
    for row in rows[1:]:
        article, size, qty = row
        cur.execute("SELECT id FROM models WHERE article=?", (str(article).strip(),))
        m = cur.fetchone()
        if not m:
            continue
        cur.execute("INSERT OR IGNORE INTO sizes(value) VALUES(?)", (float(size),))
        cur.execute("SELECT id FROM sizes WHERE value=?", (float(size),))
        sid = cur.fetchone()[0]
        cur.execute("""INSERT OR REPLACE INTO stock(model_id, size_id, quantity)
                       VALUES(?,?,?)""",
                    (m[0], sid, int(qty) if qty not in (None, "") else 0))
    conn.commit()
    print("Остатки загружены:", len(rows) - 1)

def import_users(conn):
    path = os.path.join(IMPORT_DIR, "Пользователи_import.xlsx")
    if not os.path.exists(path):
        print("Нет файла", path); return
    wb = load_workbook(path)
    ws = wb.active
    cur = conn.cursor()
    rows = list(ws.iter_rows(values_only=True))
    for row in rows[1:]:
        role_raw, fio, login = row
        role = ROLE_MAP.get(str(role_raw).strip(), "client")
        cur.execute("INSERT OR IGNORE INTO users(full_name, login, role) VALUES(?,?,?)",
                    (str(fio).strip(), str(login).strip(), role))
    conn.commit()
    print("Пользователи загружены:", len(rows) - 1)

def import_orders(conn):
    path = os.path.join(IMPORT_DIR, "Заказы_import.xlsx")
    if not os.path.exists(path):
        print("Нет файла", path); return
    wb = load_workbook(path)
    ws = wb.active
    cur = conn.cursor()
    rows = list(ws.iter_rows(values_only=True))
    for row in rows[1:]:
        number, date, client_fio, items_str = row
        client_fio = str(client_fio).strip()
        cur.execute("SELECT id FROM users WHERE full_name=?", (client_fio,))
        u = cur.fetchone()
        if not u:
            cur.execute("INSERT INTO users(full_name, login, role) VALUES(?,?, 'client')",
                        (client_fio, f"auto_{number}"))
            uid = cur.lastrowid
        else:
            uid = u[0]
        cur.execute("""INSERT INTO orders(number, order_date, user_id)
                       VALUES(?,?,?)""",
                    (str(number), str(date), uid))
        oid = cur.lastrowid
        for part in str(items_str).split(";"):
            part = part.strip()
            if not part:
                continue
            article, size, qty = [p.strip() for p in part.split(",")]
            cur.execute("SELECT id, price FROM models WHERE article=?", (article,))
            m = cur.fetchone()
            cur.execute("INSERT OR IGNORE INTO sizes(value) VALUES(?)", (float(size),))
            cur.execute("SELECT id FROM sizes WHERE value=?", (float(size),))
            s = cur.fetchone()
            if m and s:
                cur.execute("""INSERT INTO order_items
                    (order_id, model_id, size_id, quantity, price)
                    VALUES(?,?,?,?,?)""",
                    (oid, m[0], s[0], int(qty), m[1]))
    conn.commit()
    print("Заказы загружены:", len(rows) - 1)

def main():
    conn = get_connection()
    import_products(conn)
    import_stock(conn)
    import_users(conn)
    import_orders(conn)
    conn.close()
    print("Импорт завершён.")

if __name__ == "__main__":
    main()