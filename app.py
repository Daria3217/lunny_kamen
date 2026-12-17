# app.py
import os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime, timedelta
from database import get_connection, ensure_db
from style import COLORS, FONT, FONT_BOLD, TITLE_FONT

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

def load_image(path, size=(100, 80)):
    if not path or not os.path.exists(path):
        return None
    if HAS_PIL:
        try:
            img = Image.open(path)
            img = img.resize(size, Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(img)
        except Exception:
            return None
    try:
        return tk.PhotoImage(file=path)
    except Exception:
        return None

def calc_price(conn, model_id, base_price):
    today = datetime.now().date()
    first_this = today.replace(day=1)
    first_prev = (first_this - timedelta(days=1)).replace(day=1)
    cur = conn.cursor()
    cur.execute("""SELECT COUNT(*) FROM order_items oi
                   JOIN orders o ON o.id = oi.order_id
                   WHERE oi.model_id = ? AND date(o.order_date) >= ? AND date(o.order_date) < ?""",
                (model_id, first_prev.isoformat(), first_this.isoformat()))
    cnt = cur.fetchone()[0]
    return round(base_price * 0.75, 2) if cnt == 0 else base_price

def get_catalog(conn, search="", category="Все категории", sort_asc=True):
    sql = """SELECT m.id, m.article, m.name, c.name, mn.name,
                    m.composition, m.price, m.photo
             FROM models m
             JOIN categories c ON c.id = m.category_id
             JOIN manufacturers mn ON mn.id = m.manufacturer_id
             WHERE 1=1"""
    params = []
    if search:
        sql += " AND (m.name LIKE ? OR COALESCE(m.description,'') LIKE ?)"
        params += [f"%{search}%", f"%{search}%"]
    if category != "Все категории":
        sql += " AND c.name = ?"
        params.append(category)
    sql += " ORDER BY m.price " + ("ASC" if sort_asc else "DESC")
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    result = []
    for mid, article, name, cat, man, comp, price, photo in rows:
        cur.execute("SELECT COALESCE(SUM(quantity),0) FROM stock WHERE model_id=?", (mid,))
        total_qty = cur.fetchone()[0]
        final_price = calc_price(conn, mid, price)
        label = "много" if total_qty > 5 else "мало"
        result.append({"id": mid, "article": article, "name": name,
                       "category": cat, "manufacturer": man,
                       "composition": comp or "", "price": final_price,
                       "total_qty": total_qty, "qty_label": label,
                       "photo": photo})
    return result

class LoginWindow(tk.Toplevel):
    def __init__(self, master, on_success):
        super().__init__(master)
        self.on_success = on_success
        self.title("Вход — Лунный камень")
        self.geometry("420x320")
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)

        tk.Label(self, text="ООО «Лунный камень»", font=TITLE_FONT,
                 bg=COLORS["bg"], fg=COLORS["accent"]).pack(pady=15)
        frm = tk.Frame(self, bg=COLORS["bg"])
        frm.pack(pady=5)
        tk.Label(frm, text="Логин:", font=FONT, bg=COLORS["bg"]).grid(row=0, column=0, padx=6, pady=6)
        self.entry = ttk.Entry(frm, font=FONT, width=24)
        self.entry.grid(row=0, column=1, pady=6)
        self.entry.focus()
        tk.Label(frm, text="(пароль не требуется)", font=("Georgia", 9),
                 bg=COLORS["bg"], fg="#666").grid(row=1, column=0, columnspan=2)
        tk.Button(self, text="Войти", font=FONT_BOLD, bg=COLORS["accent"],
                  fg=COLORS["accent_text"], command=self.do_login).pack(pady=15, ipadx=20, ipady=4)
        tk.Button(self, text="Продолжить как гость", font=FONT, bg=COLORS["panel"],
                  fg=COLORS["accent"], command=self.guest).pack()

    def do_login(self):
        login = self.entry.get().strip()
        if not login:
            messagebox.showerror("Ошибка", "Введите логин.", parent=self)
            return
        conn = get_connection()
        row = conn.execute("SELECT id, full_name, role FROM users WHERE login=?", (login,)).fetchone()
        conn.close()
        if not row:
            messagebox.showerror("Ошибка", "Пользователь не найден.", parent=self)
            return
        self.destroy()
        self.on_success({"id": row[0], "name": row[1], "role": row[2]})

    def guest(self):
        self.destroy()
        self.on_success(None)

class ProductWindow(tk.Toplevel):
    def __init__(self, master, model_id, user, on_added):
        super().__init__(master)
        self.master_app = master
        self.model_id = model_id
        self.user = user
        self.on_added = on_added
        self.title("Информация о товаре")
        self.geometry("520x620")
        self.configure(bg=COLORS["bg"])
        self.conn = get_connection()

        cur = self.conn.cursor()
        cur.execute("""SELECT m.name, c.name, mn.name, m.composition, m.description,
                              m.price, m.photo
                       FROM models m
                       JOIN categories c ON c.id=m.category_id
                       JOIN manufacturers mn ON mn.id=m.manufacturer_id
                       WHERE m.id=?""", (model_id,))
        row = cur.fetchone()
        if not row:
            messagebox.showerror("Ошибка", "Товар не найден.", parent=self)
            self.destroy(); return
        name, cat, man, comp, desc, base_price, photo = row
        self.name = name
        self.final_price = calc_price(self.conn, model_id, base_price)

        img = load_image(photo, (150, 120))
        if img:
            lbl = tk.Label(self, image=img, bg=COLORS["bg"])
            lbl.image = img
            lbl.pack(pady=10)

        tk.Label(self, text=name, font=TITLE_FONT, bg=COLORS["bg"],
                 fg=COLORS["accent"], wraplength=480).pack(pady=5)
        tk.Label(self, text=f"Категория: {cat}\nПроизводство: {man}\n"
                            f"Состав: {comp or '—'}\nЦена: {self.final_price:.2f} руб.",
                 font=FONT, bg=COLORS["bg"], justify="left").pack(anchor="w", padx=20)
        tk.Label(self, text=f"Описание: {desc or '—'}", font=FONT,
                 bg=COLORS["bg"], wraplength=480, justify="left").pack(anchor="w", padx=20, pady=6)

        tk.Label(self, text="Размер:", font=FONT_BOLD, bg=COLORS["bg"]).pack(anchor="w", padx=20, pady=(10, 0))
        cur.execute("""SELECT s.value, st.quantity, s.id
                       FROM stock st JOIN sizes s ON s.id = st.size_id
                       WHERE st.model_id=? ORDER BY s.value""", (model_id,))
        sizes = cur.fetchall()
        self.size_var = tk.StringVar()
        self.sizes_map = {str(sid): (val, qty) for val, qty, sid in sizes}
        if sizes:
            sf = tk.Frame(self, bg=COLORS["bg"]); sf.pack(anchor="w", padx=20)
            for val, qty, sid in sizes:
                text = f"{val:g} ({qty} шт.)" if qty > 0 else f"{val:g} (нет)"
                tk.Radiobutton(sf, text=text, variable=self.size_var, value=str(sid),
                               bg=COLORS["bg"], font=FONT,
                               state="normal" if qty > 0 else "disabled").pack(anchor="w")
            avail = [s for s in sizes if s[1] > 0]
            if avail:
                self.size_var.set(str(avail[0][2]))

        tk.Label(self, text="Количество:", font=FONT_BOLD, bg=COLORS["bg"]).pack(anchor="w", padx=20, pady=(10, 0))
        self.qty_spin = ttk.Spinbox(self, from_=1, to=99, width=6, font=FONT)
        self.qty_spin.set(1)
        self.qty_spin.pack(anchor="w", padx=20)

        bf = tk.Frame(self, bg=COLORS["bg"]); bf.pack(pady=20)
        tk.Button(bf, text="Добавить в корзину", font=FONT_BOLD,
                  bg=COLORS["accent"], fg=COLORS["accent_text"],
                  command=self.add_to_cart).pack(side="left", padx=10, ipadx=8, ipady=4)
        tk.Button(bf, text="← Назад", font=FONT, bg=COLORS["panel"],
                  fg=COLORS["accent"], command=self.destroy).pack(side="left", padx=10)

    def add_to_cart(self):
        if not self.user:
            messagebox.showwarning("Гость", "Оформление доступно только авторизованным клиентам.", parent=self)
            return
        sid_str = self.size_var.get()
        if not sid_str:
            messagebox.showerror("Ошибка", "Выберите размер.", parent=self); return
        try:
            qty = int(self.qty_spin.get())
            if qty < 1: raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка", "Некорректное количество.", parent=self); return
        sid = int(sid_str)
        cur = self.conn.cursor()
        cur.execute("SELECT quantity FROM stock WHERE model_id=? AND size_id=?", (self.model_id, sid))
        avail = cur.fetchone()[0]
        # учитываем уже добавленное в корзине
        already = sum(q for mid, s_id, q, *_ in self.master_app.cart if mid == self.model_id and s_id == sid)
        if qty + already > avail:
            messagebox.showerror("Ошибка",
                f"Недостаточно товара. Доступно: {avail} шт., в корзине уже {already}.", parent=self)
            return
        size_val = self.sizes_map[sid_str][0]
        self.master_app.cart.append((self.model_id, sid, qty, self.final_price, self.name, size_val))
        self.on_added()
        messagebox.showinfo("Корзина", "Товар добавлен в корзину.", parent=self)
        self.destroy()

class OrdersWindow(tk.Toplevel):
    def __init__(self, master, user):
        super().__init__(master)
        self.title("Список заказов — Лунный камень")
        self.geometry("820x560")
        self.configure(bg=COLORS["bg"])
        self.user = user
        self.conn = get_connection()

        tk.Label(self, text="Заказы", font=TITLE_FONT, bg=COLORS["bg"], fg=COLORS["accent"]).pack(pady=8)

        cols = ("id", "number", "date", "client", "sum")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        headers = ("ID", "Номер", "Дата", "Клиент", "Сумма, руб.")
        widths = (50, 110, 100, 260, 120)
        for c, h, w in zip(cols, headers, widths):
            self.tree.heading(c, text=h); self.tree.column(c, width=w, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=10)
        self.tree.bind("<Double-1>", lambda e: self.show_items())

        bf = tk.Frame(self, bg=COLORS["bg"]); bf.pack(pady=10)
        tk.Button(bf, text="Открыть состав", font=FONT_BOLD, bg=COLORS["accent"],
                  fg=COLORS["accent_text"], command=self.show_items).pack(side="left", padx=5, ipadx=5, ipady=3)
        if user["role"] == "admin":
            tk.Button(bf, text="Изменить дату", font=FONT, bg=COLORS["panel"],
                      fg=COLORS["accent"], command=self.change_date).pack(side="left", padx=5)
        tk.Button(bf, text="Удалить заказ", font=FONT, bg=COLORS["danger"],
                  fg="white", command=self.delete_order).pack(side="left", padx=5)
        tk.Button(bf, text="← Назад", font=FONT, bg=COLORS["panel"],
                  fg=COLORS["accent"], command=self.destroy).pack(side="left", padx=5)

        self.load_orders()

    def load_orders(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        cur = self.conn.cursor()
        cur.execute("""SELECT o.id, COALESCE(o.number, o.id), o.order_date, u.full_name,
                              COALESCE(SUM(oi.price*oi.quantity),0)
                       FROM orders o
                       JOIN users u ON u.id=o.user_id
                       LEFT JOIN order_items oi ON oi.order_id=o.id
                       GROUP BY o.id ORDER BY o.id DESC""")
        for r in cur.fetchall():
            self.tree.insert("", "end", values=(r[0], r[1], str(r[2])[:10], r[3], f"{r[4]:.2f}"))

    def show_items(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите заказ.", parent=self); return
        oid = self.tree.item(sel[0])["values"][0]
        win = tk.Toplevel(self)
        win.title(f"Позиции заказа №{oid}")
        win.geometry("700x380")
        cols = ("rowid", "name", "man", "size", "qty", "price", "sum")
        tree = ttk.Treeview(win, columns=cols, show="headings", height=12)
        for c, h in zip(cols, ("ID", "Модель", "Произв.", "Размер", "Кол-во", "Цена", "Сумма")):
            tree.heading(c, text=h); tree.column(c, width=90, anchor="center")
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        cur = self.conn.cursor()
        cur.execute("""SELECT oi.id, m.name, mn.name, s.value, oi.quantity, oi.price,
                              oi.quantity*oi.price
                       FROM order_items oi
                       JOIN models m ON m.id=oi.model_id
                       JOIN manufacturers mn ON mn.id=m.manufacturer_id
                       JOIN sizes s ON s.id=oi.size_id
                       WHERE oi.order_id=?""", (oid,))
        rows = cur.fetchall()
        total = 0
        for r in rows:
            tree.insert("", "end", values=r)
            total += r[6]
        tk.Label(win, text=f"Итого по заказу: {total:.2f} руб.",
                 font=FONT_BOLD, bg=COLORS["bg"], fg=COLORS["accent"]).pack(pady=4)

        if self.user["role"] == "admin":
            def delete_item():
                s = tree.selection()
                if not s: return
                item_id = tree.item(s[0])["values"][0]
                cur.execute("SELECT model_id, size_id, quantity FROM order_items WHERE id=?", (item_id,))
                mid, sid, q = cur.fetchone()
                cur.execute("UPDATE stock SET quantity = quantity + ? WHERE model_id=? AND size_id=?",
                            (q, mid, sid))
                cur.execute("DELETE FROM order_items WHERE id=?", (item_id,))
                self.conn.commit()
                tree.delete(s[0])
                self.load_orders()
                messagebox.showinfo("Готово", "Позиция удалена, остаток возвращён.", parent=win)
            tk.Button(win, text="Удалить выбранную позицию", font=FONT,
                      bg=COLORS["danger"], fg="white", command=delete_item).pack(pady=6, ipadx=10)

    def change_date(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите заказ.", parent=self); return
        oid = self.tree.item(sel[0])["values"][0]
        new_date = simpledialog.askstring("Дата", "Введите дату (YYYY-MM-DD):", parent=self)
        if not new_date: return
        try:
            datetime.strptime(new_date, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Ошибка", "Неверный формат даты.", parent=self); return
        cur = self.conn.cursor()
        cur.execute("UPDATE orders SET order_date=? WHERE id=?", (new_date, oid))
        self.conn.commit()
        self.load_orders()

    def delete_order(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите заказ.", parent=self); return
        oid = self.tree.item(sel[0])["values"][0]
        if not messagebox.askyesno("Подтверждение",
            f"Удалить заказ №{oid}?\nВсе товары вернутся на склад.", parent=self):
            return
        cur = self.conn.cursor()
        cur.execute("SELECT model_id, size_id, quantity FROM order_items WHERE order_id=?", (oid,))
        for mid, sid, q in cur.fetchall():
            cur.execute("UPDATE stock SET quantity=quantity+? WHERE model_id=? AND size_id=?",
                        (q, mid, sid))
        cur.execute("DELETE FROM orders WHERE id=?", (oid,))
        self.conn.commit()
        self.load_orders()

class MainApp(tk.Tk):
    def __init__(self):
        super().__init__()
        ensure_db()
        self.title("Лунный камень — Каталог")
        self.geometry("1000x700")
        self.configure(bg=COLORS["bg"])
        try:
            self.iconbitmap("icon.ico")
        except Exception:
            pass
        self.conn = get_connection()
        self.user = None
        self.cart = []       # список позиций корзины
        self._photos = []
        self.build_ui()
        self.after(300, self.ask_login)
        self.refresh_catalog()

    def build_ui(self):
        top = tk.Frame(self, bg=COLORS["panel"], height=60)
        top.pack(fill="x"); top.pack_propagate(False)
        tk.Label(top, text="🌙 ЛУННЫЙ КАМЕНЬ", font=("Georgia", 15, "bold"),
                 bg=COLORS["panel"], fg=COLORS["accent"]).pack(side="left", padx=15)
        self.user_label = tk.Label(top, text="Гость", font=FONT,
                                   bg=COLORS["panel"], fg=COLORS["accent"])
        self.user_label.pack(side="right", padx=15)

        frm = tk.Frame(self, bg=COLORS["bg"]); frm.pack(fill="x", padx=10, pady=8)
        tk.Label(frm, text="Поиск:", font=FONT, bg=COLORS["bg"]).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *a: self.refresh_catalog())
        ttk.Entry(frm, textvariable=self.search_var, width=22, font=FONT).pack(side="left", padx=5)

        tk.Label(frm, text="Категория:", font=FONT, bg=COLORS["bg"]).pack(side="left", padx=(10, 0))
        self.cat_var = tk.StringVar(value="Все категории")
        self.cat_combo = ttk.Combobox(frm, textvariable=self.cat_var, state="readonly",
                                      font=FONT, width=20)
        self.cat_combo.pack(side="left", padx=5)
        self.cat_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_catalog())
        self.load_categories()

        tk.Label(frm, text="Сортировка:", font=FONT, bg=COLORS["bg"]).pack(side="left", padx=(10, 0))
        self.sort_var = tk.StringVar(value="По возрастанию цены")
        sc = ttk.Combobox(frm, textvariable=self.sort_var, state="readonly", font=FONT, width=18,
                          values=["По возрастанию цены", "По убыванию цены"])
        sc.pack(side="left", padx=5)
        sc.bind("<<ComboboxSelected>>", lambda e: self.refresh_catalog())

        self.orders_btn = tk.Button(frm, text="Заказы", font=FONT_BOLD,
                                    bg=COLORS["accent"], fg=COLORS["accent_text"],
                                    command=self.open_orders, state="disabled")
        self.orders_btn.pack(side="right", padx=5)
                # нижняя панель корзины — пакуем ДО canvas, чтобы canvas не съел всё место
        bottom = tk.Frame(self, bg=COLORS["panel"], height=50)
        bottom.pack(side="bottom", fill="x")
        bottom.pack_propagate(False)

        self.cart_label = tk.Label(bottom, text="Корзина пуста",
                                   font=FONT_BOLD, bg=COLORS["panel"], fg=COLORS["accent"])
        self.cart_label.pack(side="left", padx=15)

        self.confirm_btn = tk.Button(bottom, text="Подтвердить заказ",
                                     font=FONT_BOLD, bg=COLORS["accent"],
                                     fg=COLORS["accent_text"],
                                     command=self.confirm_order, state="disabled")
        self.confirm_btn.pack(side="right", padx=15, pady=8)

        tk.Button(bottom, text="Очистить корзину", font=FONT, bg=COLORS["bg"],
                  fg=COLORS["accent"], command=self.clear_cart).pack(side="right", padx=5, pady=8)

        self.canvas = tk.Canvas(self, bg=COLORS["bg"], highlightthickness=0)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.catalog_frame = tk.Frame(self.canvas, bg=COLORS["bg"])
        self.catalog_frame.bind("<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.catalog_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(10, 0))
        scroll.pack(side="right", fill="y")
        self.canvas.bind_all("<MouseWheel>",
            lambda e: self.canvas.yview_scroll(int(-e.delta/120), "units"))

    def load_categories(self):
        cur = self.conn.cursor()
        cur.execute("SELECT name FROM categories ORDER BY name")
        cats = ["Все категории"] + [r[0] for r in cur.fetchall()]
        self.cat_combo["values"] = cats

    def ask_login(self):
        LoginWindow(self, self.set_user)

    def set_user(self, user):
        self.user = user
        if user is None:
            self.user_label.config(text="Гость")
            self.orders_btn.config(state="disabled")
            self.cart.clear()
        else:
            self.user_label.config(text=user["name"])
            self.orders_btn.config(state="normal")
        self.update_cart_label()
        self.refresh_catalog()

    def update_cart_label(self):
        if not self.cart:
            self.cart_label.config(text="Корзина пуста")
            self.confirm_btn.config(state="disabled")
            return
        total = sum(q * p for _, _, q, p, *_ in self.cart)
        self.cart_label.config(
            text=f"В корзине: {len(self.cart)} поз., сумма {total:.2f} руб.")
        self.confirm_btn.config(
            state="normal" if self.user and self.user["role"] in ("client", "manager", "admin") else "disabled")

    def clear_cart(self):
        self.cart.clear()
        self.update_cart_label()

    def refresh_catalog(self):
        for w in self.catalog_frame.winfo_children():
            w.destroy()
        self._photos.clear()
        search = self.search_var.get().strip()
        cat = self.cat_var.get()
        asc = self.sort_var.get() == "По возрастанию цены"
        items = get_catalog(self.conn, search, cat, asc)
        if not items:
            tk.Label(self.catalog_frame, text="Ничего не найдено",
                     font=FONT, bg=COLORS["bg"]).pack(pady=30)
            return
        for it in items:
            self.create_card(it)

    def create_card(self, it):
        low = it["total_qty"] <= 3
        bg = COLORS["low_stock"] if low else COLORS["panel"]
        card = tk.Frame(self.catalog_frame, bg=bg, bd=1, relief="solid", cursor="hand2")
        card.pack(fill="x", padx=8, pady=4)

        img = load_image(it["photo"], (100, 80))
        if img:
            self._photos.append(img)
            lbl_img = tk.Label(card, image=img, bg=bg)
        else:
            lbl_img = tk.Label(card, text="🖼", font=("Arial", 28), bg="white",
                               fg="#999", width=5, relief="solid")
        lbl_img.pack(side="left", padx=8, pady=8)

        info = tk.Frame(card, bg=bg)
        info.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        tk.Label(info, text=f"{it['manufacturer']} | {it['name']}",
                 font=FONT_BOLD, bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"Артикул: {it['article']}", font=FONT, bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"Категория: {it['category']}", font=FONT, bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"Количество: {it['qty_label']}", font=FONT, bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"Состав: {it['composition'] or '—'}", font=FONT, bg=bg, anchor="w").pack(fill="x")

        right = tk.Frame(card, bg=bg)
        right.pack(side="right", padx=10)
        tk.Label(right, text=f"{it['price']:.2f} руб.", font=("Georgia", 13, "bold"),
                 bg=bg, fg=COLORS["accent"]).pack(pady=10)

        for widget in (card, info, right, lbl_img):
            widget.bind("<Button-1>", lambda e, mid=it["id"]: self.open_product(mid))
        for child in info.winfo_children() + right.winfo_children():
            child.bind("<Button-1>", lambda e, mid=it["id"]: self.open_product(mid))

    def open_product(self, model_id):
        ProductWindow(self, model_id, self.user, self.update_cart_label)

    def open_orders(self):
        if not self.user or self.user["role"] not in ("admin", "manager"):
            messagebox.showwarning("Доступ", "Раздел заказов доступен менеджеру и администратору.", parent=self)
            return
        OrdersWindow(self, self.user)

    def choose_client(self):
        """Для менеджера/админа: выбор клиента, на которого оформляется заказ."""
        if self.user["role"] == "client":
            return self.user["id"]
        cur = self.conn.cursor()
        cur.execute("SELECT id, full_name FROM users WHERE role='client' ORDER BY full_name")
        clients = cur.fetchall()
        if not clients:
            return self.user["id"]
        dlg = tk.Toplevel(self)
        dlg.title("Выбор клиента")
        dlg.geometry("380x300")
        dlg.configure(bg=COLORS["bg"])
        tk.Label(dlg, text="Выберите клиента:", font=FONT_BOLD,
                 bg=COLORS["bg"]).pack(pady=8)
        var = tk.StringVar(value=str(clients[0][0]))
        for cid, fio in clients:
            tk.Radiobutton(dlg, text=fio, variable=var, value=str(cid),
                           bg=COLORS["bg"], font=FONT).pack(anchor="w", padx=20)
        result = {"id": None}
        def ok():
            result["id"] = int(var.get())
            dlg.destroy()
        tk.Button(dlg, text="Выбрать", font=FONT_BOLD, bg=COLORS["accent"],
                  fg=COLORS["accent_text"], command=ok).pack(pady=12, ipadx=15)
        dlg.grab_set()
        self.wait_window(dlg)
        return result["id"] or self.user["id"]

    def confirm_order(self):
        if not self.user:
            messagebox.showwarning("Гость", "Войдите, чтобы оформить заказ.", parent=self); return
        if not self.cart:
            messagebox.showinfo("Корзина", "Корзина пуста.", parent=self); return
        cur = self.conn.cursor()
        for mid, sid, qty, *_ in self.cart:
            cur.execute("SELECT quantity FROM stock WHERE model_id=? AND size_id=?", (mid, sid))
            avail = cur.fetchone()[0]
            if qty > avail:
                messagebox.showerror("Ошибка",
                    f"Недостаточно товара. Доступно: {avail} шт.", parent=self); return
        client_id = self.choose_client()
        now = datetime.now().isoformat(sep=" ", timespec="seconds")
        cur.execute("INSERT INTO orders(number, order_date, user_id) VALUES(?,?,?)",
                    (f"ORD-{int(datetime.now().timestamp())}", now, client_id))
        oid = cur.lastrowid
        for mid, sid, qty, price, *_ in self.cart:
            cur.execute("""INSERT INTO order_items(order_id, model_id, size_id, quantity, price)
                           VALUES(?,?,?,?,?)""", (oid, mid, sid, qty, price))
            cur.execute("UPDATE stock SET quantity = quantity - ? WHERE model_id=? AND size_id=?",
                        (qty, mid, sid))
        self.conn.commit()
        self.cart.clear()
        self.update_cart_label()
        self.refresh_catalog()
        messagebox.showinfo("Готово", f"Заказ №{oid} оформлен.", parent=self)

if __name__ == "__main__":
    MainApp().mainloop()