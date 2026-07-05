"""
Waheed Medical Store Management System
========================================
Run:   python app.py
Install: pip install mysql-connector-python

Schema uses lowercase table names:
  supplier, medicine, customer, sale, sale_details
  sale.sale_date  (DATETIME)
  sale_details.unit_price
  Trigger trg_reduce_stock handles stock decrement automatically.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, datetime
import db

# ── colours ──────────────────────────────────────────────────────────────────
BG      = "#f0f4f8"
SIDEBAR = "#1a2332"
ACCENT  = "#2563eb"
SUCCESS = "#16a34a"
DANGER  = "#dc2626"
WARNING = "#d97706"
WHITE   = "#ffffff"
BORDER  = "#cbd5e1"
TEXT    = "#1e293b"
MUTED   = "#64748b"
CARD    = "#ffffff"
HOVER   = "#1e3a5f"

FN  = ("Segoe UI", 10)
FNB = ("Segoe UI", 10, "bold")
FNH = ("Segoe UI", 13, "bold")
FNL = ("Segoe UI", 9)


# ── helpers ───────────────────────────────────────────────────────────────────

def pkr(v):
    try:    return f"Rs. {float(v):,.2f}"
    except: return str(v)

def get_status(qty, exp):
    today = str(date.today())
    qty   = int(qty); exp = str(exp)[:10]
    if qty == 0:              return "OUT OF STOCK", WARNING
    if exp < today:           return "EXPIRED",      DANGER
    return "AVAILABLE",  SUCCESS

def center(win, w, h):
    win.update_idletasks()
    sw = win.winfo_screenwidth();  sh = win.winfo_screenheight()
    win.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")


# ── styled treeview table ─────────────────────────────────────────────────────

class Table(tk.Frame):
    def __init__(self, parent, cols, widths):
        super().__init__(parent, bg=CARD)
        s = ttk.Style()
        try: s.theme_use("clam")
        except: pass
        s.configure("MS.Treeview.Heading", background=SIDEBAR, foreground=WHITE,
                    font=FNB, relief="flat", padding=5)
        s.configure("MS.Treeview", background=WHITE, foreground=TEXT,
                    rowheight=27, font=FN, fieldbackground=WHITE, borderwidth=0)
        s.map("MS.Treeview", background=[("selected", ACCENT)],
              foreground=[("selected", WHITE)])

        self.tv = ttk.Treeview(self, columns=cols, show="headings", style="MS.Treeview")
        for c, w in zip(cols, widths):
            self.tv.heading(c, text=c)
            self.tv.column(c, width=w, anchor="w", minwidth=40)

        vsb = ttk.Scrollbar(self, orient="vertical",   command=self.tv.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tv.xview)
        self.tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tv.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1); self.columnconfigure(0, weight=1)

        self.tv.tag_configure("odd",    background="#f1f5f9")
        self.tv.tag_configure("even",   background=WHITE)
        self.tv.tag_configure("red",    foreground=DANGER)
        self.tv.tag_configure("green",  foreground=SUCCESS)
        self.tv.tag_configure("orange", foreground=WARNING)

    def clear(self):
        self.tv.delete(*self.tv.get_children())

    def add(self, vals, color=None):
        n    = len(self.tv.get_children())
        base = "odd" if n % 2 else "even"
        self.tv.insert("", "end", values=vals,
                       tags=(base, color) if color else (base,))

    def selected(self):
        sel = self.tv.selection()
        return self.tv.item(sel[0])["values"] if sel else None


# ── toast notification ────────────────────────────────────────────────────────

class Toast:
    def __init__(self, root):
        self.root = root; self._w = None

    def show(self, msg, ok=True):
        if self._w:
            try: self._w.destroy()
            except: pass
        bg = SUCCESS if ok else DANGER
        w  = tk.Toplevel(self.root)
        w.overrideredirect(True); w.configure(bg=bg)
        tk.Label(w, text=f"   {'✔' if ok else '✖'}  {msg}   ",
                 bg=bg, fg=WHITE, font=FNB, pady=8).pack()
        w.update_idletasks()
        sw = self.root.winfo_screenwidth(); sh = self.root.winfo_screenheight()
        w.geometry(f"+{sw - w.winfo_width() - 20}+{sh - 90}")
        self._w = w
        self.root.after(2800, self._hide)

    def _hide(self):
        if self._w:
            try: self._w.destroy()
            except: pass
            self._w = None


# ── generic form popup ────────────────────────────────────────────────────────
# Fields dict keys:  key, label, type ('text'|'number'|'date'|'combo'), values, hint, required

class FormPopup(tk.Toplevel):
    def __init__(self, parent, title, fields, on_ok, prefill=None):
        super().__init__(parent)
        self.title(title)
        self.resizable(True, True)          # resizable so buttons never get cut off
        self.configure(bg=BG)
        self.grab_set()

        # calculate height: header(50) + each field(68) + hint rows + button bar(60)
        h = 50 + len(fields) * 68 + 70
        center(self, 460, max(h, 260))

        self.fields = fields
        self.on_ok  = on_ok
        self.vars   = {}

        # ── header ──
        tk.Label(self, text=title, font=FNH, bg=SIDEBAR,
                 fg=WHITE, pady=12, padx=20, anchor="w").pack(fill="x")

        # ── scrollable body ──
        canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        sb     = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        body = tk.Frame(canvas, bg=BG, padx=22, pady=10)
        win_id = canvas.create_window((0, 0), window=body, anchor="nw")

        def _resize(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(win_id, width=e.width)
        canvas.bind("<Configure>", _resize)

        # ── fields ──
        for f in fields:
            tk.Label(body, text=f["label"], font=FNB,
                     bg=BG, fg=TEXT, anchor="w").pack(fill="x", pady=(10, 1))

            var = tk.StringVar()
            ft  = f.get("type", "text")

            if ft == "combo":
                vals = f.get("values", [])
                w = ttk.Combobox(body, textvariable=var, values=vals,
                                 state="readonly", font=FN)
            else:
                w = tk.Entry(body, textvariable=var, font=FN,
                             bg=WHITE, relief="solid", bd=1)

            w.pack(fill="x", ipady=5)

            if f.get("hint"):
                tk.Label(body, text=f["hint"], font=FNL,
                         bg=BG, fg=MUTED, anchor="w").pack(fill="x")

            # pre-fill value
            if prefill and f["key"] in prefill and prefill[f["key"]] is not None:
                var.set(str(prefill[f["key"]]))

            self.vars[f["key"]] = (var, f)

        # ── button bar (always visible at bottom of window) ──
        btn_bar = tk.Frame(self, bg=BG, pady=12, padx=22)
        btn_bar.pack(side="bottom", fill="x")

        tk.Button(btn_bar, text="  Save  ", font=FNB,
                  bg=ACCENT, fg=WHITE, relief="flat",
                  padx=18, pady=7, cursor="hand2",
                  command=self._save).pack(side="right")

        tk.Button(btn_bar, text="Cancel", font=FN,
                  bg=BORDER, fg=TEXT, relief="flat",
                  padx=14, pady=7, cursor="hand2",
                  command=self.destroy).pack(side="right", padx=(0, 8))

        # separator above buttons
        tk.Frame(self, bg=BORDER, height=1).pack(side="bottom", fill="x")

    def _save(self):
        data = {}
        for key, (var, f) in self.vars.items():
            v = var.get().strip()
            if f.get("required", True) and not v:
                messagebox.showerror(
                    "Field Required",
                    f"Please fill in:  {f['label']}",
                    parent=self)
                return
            data[key] = v
        self.on_ok(data)
        self.destroy()


# ── page base ─────────────────────────────────────────────────────────────────

class Page(tk.Frame):
    def __init__(self, parent, toast):
        super().__init__(parent, bg=BG)
        self.toast = toast

    def top_bar(self, title, btn_label=None, btn_cmd=None):
        f = tk.Frame(self, bg=BG)
        f.pack(fill="x", padx=22, pady=(18, 8))
        tk.Label(f, text=title, font=FNH, bg=BG, fg=TEXT).pack(side="left")
        if btn_label:
            tk.Button(f, text=btn_label, font=FNB, bg=ACCENT, fg=WHITE,
                      relief="flat", padx=14, pady=5, cursor="hand2",
                      command=btn_cmd).pack(side="right")

    def action_row(self, buttons):
        f = tk.Frame(self, bg=BG, padx=22, pady=6)
        f.pack(fill="x")
        for lbl, cmd, bg, fg in buttons:
            tk.Button(f, text=lbl, font=FN, bg=bg, fg=fg,
                      relief="flat", padx=10, pady=4, cursor="hand2",
                      command=cmd).pack(side="left", padx=(0, 6))

    def refresh(self): pass


# ══════════════════════════════════════════════════════════════════════════════
#  DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════

class Dashboard(Page):
    def __init__(self, parent, toast):
        super().__init__(parent, toast)
        self._build()

    def refresh(self): self._build()

    def _build(self):
        for w in self.winfo_children(): w.destroy()

        tk.Label(self, text="Dashboard", font=FNH,
                 bg=BG, fg=TEXT).pack(anchor="w", padx=22, pady=(18, 10))
        try:
            tm  = db.fetchone("SELECT COUNT(*) c FROM medicine")["c"]
            ins = db.fetchone("SELECT COUNT(*) c FROM medicine WHERE quantity>0 AND expiry_date>=CURDATE()")["c"]
            exp = db.fetchone("SELECT COUNT(*) c FROM medicine WHERE expiry_date<CURDATE() AND quantity>0")["c"]
            oos = db.fetchone("SELECT COUNT(*) c FROM medicine WHERE quantity=0")["c"]
            sup = db.fetchone("SELECT COUNT(*) c FROM supplier")["c"]
            cus = db.fetchone("SELECT COUNT(*) c FROM customer")["c"]
            sal = db.fetchone("SELECT COUNT(*) c FROM sale")["c"]
            rev = db.fetchone("SELECT COALESCE(SUM(total_amount),0) t FROM sale")["t"]
        except Exception as e:
            tk.Label(self, text=f"Database error: {e}",
                     fg=DANGER, bg=BG, font=FN).pack(pady=40)
            return

        # stat cards
        cf = tk.Frame(self, bg=BG)
        cf.pack(fill="x", padx=22, pady=(0, 14))
        cards = [
            ("Total Medicines",  str(tm),    ACCENT),
            ("Available",        str(ins),   SUCCESS),
            ("Expired on Shelf", str(exp),   DANGER),
            ("Out of Stock",     str(oos),   WARNING),
            ("Suppliers",        str(sup),   ACCENT),
            ("Customers",        str(cus),   ACCENT),
            ("Sales",            str(sal),   SUCCESS),
            ("Total Revenue",    pkr(rev),   SUCCESS),
        ]
        for i, (lbl, val, clr) in enumerate(cards):
            c = tk.Frame(cf, bg=CARD, padx=12, pady=10,
                         highlightbackground=BORDER, highlightthickness=1)
            c.grid(row=0, column=i, padx=3, sticky="ew")
            cf.columnconfigure(i, weight=1)
            tk.Label(c, text=lbl, font=FNL, bg=CARD, fg=MUTED).pack(anchor="w")
            tk.Label(c, text=val, font=("Segoe UI", 16, "bold"),
                     bg=CARD, fg=clr).pack(anchor="w")

        # two panels
        pf = tk.Frame(self, bg=BG)
        pf.pack(fill="both", expand=True, padx=22, pady=(0, 14))
        pf.columnconfigure(0, weight=1); pf.columnconfigure(1, weight=1)

        lf = tk.LabelFrame(pf, text="  Low Stock  (qty ≤ 30)",
                            font=FNB, bg=CARD, fg=WARNING, padx=6, pady=6)
        lf.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        t1 = Table(lf, ("Medicine", "Qty", "Expiry"), [240, 60, 100])
        t1.pack(fill="both", expand=True)
        for r in db.fetchall(
            "SELECT name,quantity,expiry_date FROM medicine "
            "WHERE quantity>0 AND quantity<=30 AND expiry_date>=CURDATE() "
            "ORDER BY quantity LIMIT 15"):
            t1.add((r["name"], r["quantity"], str(r["expiry_date"])[:10]), "orange")

        ef = tk.LabelFrame(pf, text="  Expired on Shelf",
                            font=FNB, bg=CARD, fg=DANGER, padx=6, pady=6)
        ef.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        t2 = Table(ef, ("Medicine", "Qty", "Expired"), [240, 60, 100])
        t2.pack(fill="both", expand=True)
        for r in db.fetchall(
            "SELECT name,quantity,expiry_date FROM medicine "
            "WHERE expiry_date<CURDATE() AND quantity>0 "
            "ORDER BY expiry_date LIMIT 15"):
            t2.add((r["name"], r["quantity"], str(r["expiry_date"])[:10]), "red")


# ══════════════════════════════════════════════════════════════════════════════
#  MEDICINE SEARCH  (uses medicine_search_view)
# ══════════════════════════════════════════════════════════════════════════════

class SearchPage(Page):
    def __init__(self, parent, toast):
        super().__init__(parent, toast)
        self._build()

    def _build(self):
        tk.Label(self, text="Search Medicine Availability",
                 font=FNH, bg=BG, fg=TEXT).pack(anchor="w", padx=22, pady=(18, 2))
        tk.Label(self, text="Searches medicine_search_view  —  AVAILABLE / OUT OF STOCK / EXPIRED",
                 font=FNL, bg=BG, fg=MUTED).pack(anchor="w", padx=22, pady=(0, 10))

        sf = tk.Frame(self, bg=BG)
        sf.pack(fill="x", padx=22, pady=(0, 6))
        self.sv = tk.StringVar()
        e = tk.Entry(sf, textvariable=self.sv, font=("Segoe UI", 12),
                     bg=WHITE, relief="solid", bd=1)
        e.pack(side="left", fill="x", expand=True, ipady=7)
        e.bind("<KeyRelease>", lambda _: self._run())
        e.bind("<Return>",     lambda _: self._run())
        e.focus_set()
        tk.Button(sf, text="  Search  ", font=FNB, bg=ACCENT, fg=WHITE,
                  relief="flat", padx=10, pady=6, cursor="hand2",
                  command=self._run).pack(side="left", padx=(8, 0))
        tk.Button(sf, text="Clear", font=FN, bg=BORDER, fg=TEXT,
                  relief="flat", padx=8, pady=6, cursor="hand2",
                  command=self._clear).pack(side="left", padx=(4, 0))

        self.info = tk.Label(self, text="Type a medicine name to search...",
                             font=FN, bg=BG, fg=MUTED)
        self.info.pack(anchor="w", padx=22)

        tf = tk.Frame(self, bg=BG)
        tf.pack(fill="both", expand=True, padx=22, pady=(6, 16))
        self.tbl = Table(tf,
            ("ID", "Medicine Name", "Supplier", "Price (PKR)", "Stock Qty", "Expiry", "Status"),
            [50, 200, 160, 110, 80, 110, 110])
        self.tbl.pack(fill="both", expand=True)

    def _run(self):
        q = self.sv.get().strip()
        self.tbl.clear()
        if not q:
            self.info.config(text="Type a medicine name to search...")
            return
        rows = db.fetchall(
            "SELECT * FROM medicine_search_view "
            "WHERE medicine_name LIKE %s ORDER BY medicine_name",
            (f"%{q}%",))
        self.info.config(text=f"{len(rows)} result(s) for  \"{q}\"")
        for r in rows:
            s   = r["status"]
            clr = "green" if s == "AVAILABLE" else "red" if s == "EXPIRED" else "orange"
            self.tbl.add((
                r["medicine_id"], r["medicine_name"], r["supplier_name"],
                pkr(r["price"]), r["quantity"],
                str(r["expiry_date"])[:10], s), clr)

    def _clear(self):
        self.sv.set("")
        self.tbl.clear()
        self.info.config(text="Type a medicine name to search...")

    def refresh(self): pass


# ══════════════════════════════════════════════════════════════════════════════
#  SUPPLIERS
# ══════════════════════════════════════════════════════════════════════════════

class SuppliersPage(Page):
    def __init__(self, parent, toast):
        super().__init__(parent, toast)
        self._build()

    def _build(self):
        self.top_bar("Suppliers", "+ Add Supplier", self._add)
        tf = tk.Frame(self, bg=BG)
        tf.pack(fill="both", expand=True, padx=22, pady=(0, 4))
        self.tbl = Table(tf,
            ("ID", "Company Name", "Phone", "Address", "Medicines Supplied"),
            [50, 200, 130, 230, 120])
        self.tbl.pack(fill="both", expand=True)
        self.action_row([
            ("✏  Edit Selected",   self._edit,   "#e2e8f0", TEXT),
            ("🗑  Delete Selected", self._delete, "#fee2e2", DANGER),
        ])
        self.refresh()

    _FIELDS = [
        {"key": "name",    "label": "Company / Supplier Name",
         "hint": "e.g.  MedLife Pharma"},
        {"key": "phone",   "label": "Phone Number",
         "hint": "e.g.  03001234567  (must be unique)"},
        {"key": "address", "label": "Address",
         "hint": "e.g.  Gulberg, Lahore"},
    ]

    def refresh(self):
        self.tbl.clear()
        for r in db.fetchall(
            "SELECT s.*, COUNT(m.medicine_id) mc "
            "FROM supplier s "
            "LEFT JOIN medicine m ON s.supplier_id=m.supplier_id "
            "GROUP BY s.supplier_id ORDER BY s.name"):
            self.tbl.add((r["supplier_id"], r["name"],
                          r["phone"], r["address"], r["mc"]))

    def _add(self):
        def save(d):
            try:
                db.execute(
                    "INSERT INTO supplier(name,phone,address) VALUES(%s,%s,%s)",
                    (d["name"], d["phone"], d["address"]))
                self.toast.show("Supplier added successfully")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Database Error", str(e))
        FormPopup(self.winfo_toplevel(), "Add New Supplier", self._FIELDS, save)

    def _edit(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a supplier row first."); return
        row = db.fetchone("SELECT * FROM supplier WHERE supplier_id=%s", (v[0],))
        def save(d):
            try:
                db.execute(
                    "UPDATE supplier SET name=%s,phone=%s,address=%s WHERE supplier_id=%s",
                    (d["name"], d["phone"], d["address"], v[0]))
                self.toast.show("Supplier updated")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Database Error", str(e))
        FormPopup(self.winfo_toplevel(), "Edit Supplier", self._FIELDS, save,
                  {"name": row["name"], "phone": row["phone"], "address": row["address"]})

    def _delete(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a supplier row first."); return
        if not messagebox.askyesno("Confirm Delete",
                                   f"Delete supplier  \"{v[1]}\" ?\nThis will fail if medicines are linked."): return
        try:
            db.execute("DELETE FROM supplier WHERE supplier_id=%s", (v[0],))
            self.toast.show("Supplier deleted")
            self.refresh()
        except Exception as e:
            messagebox.showerror("Cannot Delete",
                                 f"Supplier has linked medicines.\n\n{e}")


# ══════════════════════════════════════════════════════════════════════════════
#  MEDICINES
# ══════════════════════════════════════════════════════════════════════════════

class MedicinesPage(Page):
    def __init__(self, parent, toast):
        super().__init__(parent, toast)
        self._build()

    def _build(self):
        self.top_bar("Medicines", "+ Add Medicine", self._add)

        # filter bar
        ff = tk.Frame(self, bg=BG)
        ff.pack(fill="x", padx=22, pady=(0, 6))
        tk.Label(ff, text="Search name:", font=FN, bg=BG, fg=MUTED).pack(side="left")
        self.fv = tk.StringVar()
        tk.Entry(ff, textvariable=self.fv, font=FN, bg=WHITE,
                 relief="solid", bd=1, width=26).pack(side="left", padx=6, ipady=3)
        self.fv.trace_add("write", lambda *_: self.refresh())

        tk.Label(ff, text="Filter:", font=FN, bg=BG, fg=MUTED).pack(side="left", padx=(12, 0))
        self.stv = tk.StringVar(value="All")
        for txt in ("All", "Available", "Out of Stock", "Expired"):
            tk.Radiobutton(ff, text=txt, variable=self.stv, value=txt,
                           bg=BG, font=FN, command=self.refresh).pack(side="left", padx=3)

        tf = tk.Frame(self, bg=BG)
        tf.pack(fill="both", expand=True, padx=22, pady=(0, 4))
        self.tbl = Table(tf,
            ("ID", "Medicine Name", "Price (PKR)", "Qty", "Expiry Date", "Supplier", "Status"),
            [50, 200, 110, 60, 110, 170, 110])
        self.tbl.pack(fill="both", expand=True)

        self.action_row([
            ("✏  Edit",         self._edit,    "#e2e8f0", TEXT),
            ("🗑  Delete",      self._delete,  "#fee2e2", DANGER),
            ("📦  Restock +50", self._restock, "#dcfce7", SUCCESS),
            ("✎  Set Qty",      self._setqty,  "#fef3c7", WARNING),
        ])
        self.refresh()

    def _supplier_data(self):
        rows = db.fetchall("SELECT supplier_id, name FROM supplier ORDER BY name")
        name_to_id = {r["name"]: r["supplier_id"] for r in rows}
        names      = list(name_to_id.keys())
        return name_to_id, names

    def refresh(self):
        self.tbl.clear()
        q     = self.fv.get().strip()  if hasattr(self, "fv")  else ""
        sf    = self.stv.get()         if hasattr(self, "stv") else "All"
        today = str(date.today())

        sql    = ("SELECT m.medicine_id, m.name, m.price, m.quantity, "
                  "m.expiry_date, s.name AS sup "
                  "FROM medicine m "
                  "JOIN supplier s ON m.supplier_id=s.supplier_id "
                  "WHERE m.name LIKE %s")
        params = [f"%{q}%"]

        if sf == "Available":
            sql += " AND m.quantity>0 AND m.expiry_date>=%s"; params.append(today)
        elif sf == "Out of Stock":
            sql += " AND m.quantity=0"
        elif sf == "Expired":
            sql += " AND m.expiry_date<%s AND m.quantity>0"; params.append(today)

        sql += " ORDER BY m.name"

        for r in db.fetchall(sql, params):
            st, _ = get_status(r["quantity"], r["expiry_date"])
            clr   = "green" if st=="AVAILABLE" else "red" if st=="EXPIRED" else "orange"
            self.tbl.add((
                r["medicine_id"], r["name"],
                pkr(r["price"]), r["quantity"],
                str(r["expiry_date"])[:10], r["sup"], st), clr)

    def _form_fields(self, sup_names):
        return [
            {"key": "name",        "label": "Medicine Name",
             "hint": "e.g.  Panadol 500mg"},
            {"key": "price",       "label": "Price (PKR)",
             "hint": "e.g.  75.50  — must be greater than 0"},
            {"key": "quantity",    "label": "Quantity in Stock",
             "hint": "e.g.  100"},
            {"key": "expiry_date", "label": "Expiry Date",
             "hint": "Format:  YYYY-MM-DD   e.g.  2027-06-30"},
            {"key": "supplier",    "label": "Select Supplier",
             "type": "combo", "values": sup_names,
             "hint": "Choose from the dropdown list"},
        ]

    def _add(self):
        nm, sn = self._supplier_data()
        if not sn:
            messagebox.showwarning("No Suppliers",
                                   "Please add at least one supplier first\n(go to Suppliers tab).")
            return

        def save(d):
            # validate supplier was actually chosen from combo
            if d["supplier"] not in nm:
                messagebox.showerror("Invalid Supplier",
                                     "Please select a supplier from the dropdown list.")
                return
            try:
                price = float(d["price"])
                qty   = int(d["quantity"])
                if price <= 0:
                    messagebox.showerror("Invalid Price", "Price must be greater than 0."); return
                if qty < 0:
                    messagebox.showerror("Invalid Qty",   "Quantity cannot be negative.");  return
                db.execute(
                    "INSERT INTO medicine(name,price,quantity,expiry_date,supplier_id)"
                    " VALUES(%s,%s,%s,%s,%s)",
                    (d["name"], price, qty, d["expiry_date"], nm[d["supplier"]]))
                self.toast.show(f"Medicine '{d['name']}' added")
                self.refresh()
            except ValueError:
                messagebox.showerror("Invalid Input",
                                     "Price must be a number.\nQuantity must be a whole number.")
            except Exception as e:
                messagebox.showerror("Database Error", str(e))

        FormPopup(self.winfo_toplevel(), "Add New Medicine", self._form_fields(sn), save)

    def _edit(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a medicine row first."); return
        nm, sn = self._supplier_data()
        row = db.fetchone(
            "SELECT m.*, s.name sup FROM medicine m "
            "JOIN supplier s ON m.supplier_id=s.supplier_id "
            "WHERE m.medicine_id=%s", (v[0],))

        def save(d):
            if d["supplier"] not in nm:
                messagebox.showerror("Invalid Supplier",
                                     "Please select a supplier from the dropdown list.")
                return
            try:
                db.execute(
                    "UPDATE medicine SET name=%s,price=%s,quantity=%s,"
                    "expiry_date=%s,supplier_id=%s WHERE medicine_id=%s",
                    (d["name"], float(d["price"]), int(d["quantity"]),
                     d["expiry_date"], nm[d["supplier"]], v[0]))
                self.toast.show("Medicine updated")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Database Error", str(e))

        FormPopup(self.winfo_toplevel(), "Edit Medicine", self._form_fields(sn), save,
                  {"name": row["name"], "price": row["price"],
                   "quantity": row["quantity"],
                   "expiry_date": str(row["expiry_date"])[:10],
                   "supplier": row["sup"]})

    def _delete(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a medicine row first."); return
        if not messagebox.askyesno("Confirm Delete", f"Delete  \"{v[1]}\" ?"): return
        try:
            db.execute("DELETE FROM medicine WHERE medicine_id=%s", (v[0],))
            self.toast.show("Medicine deleted")
            self.refresh()
        except Exception as e:
            messagebox.showerror("Database Error", str(e))

    def _restock(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a medicine row first."); return
        db.execute("UPDATE medicine SET quantity=quantity+50 WHERE medicine_id=%s", (v[0],))
        self.toast.show(f"Restocked  {v[1]}  (+50 units)")
        self.refresh()

    def _setqty(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a medicine row first."); return
        def save(d):
            try:
                db.execute("UPDATE medicine SET quantity=%s WHERE medicine_id=%s",
                           (int(d["qty"]), v[0]))
                self.toast.show("Quantity updated")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))
        FormPopup(self.winfo_toplevel(), f"Set Quantity — {v[1]}",
                  [{"key": "qty", "label": "New Stock Quantity",
                    "hint": "Enter the exact number of units in stock"}],
                  save, {"qty": v[3]})


# ══════════════════════════════════════════════════════════════════════════════
#  CUSTOMERS
# ══════════════════════════════════════════════════════════════════════════════

class CustomersPage(Page):
    def __init__(self, parent, toast):
        super().__init__(parent, toast)
        self._build()

    def _build(self):
        self.top_bar("Customers", "+ Add Customer", self._add)
        tf = tk.Frame(self, bg=BG)
        tf.pack(fill="both", expand=True, padx=22, pady=(0, 4))
        self.tbl = Table(tf,
            ("ID", "Full Name", "Phone Number", "Total Sales", "Total Spent"),
            [50, 210, 140, 100, 150])
        self.tbl.pack(fill="both", expand=True)
        self.action_row([
            ("✏  Edit Selected",   self._edit,   "#e2e8f0", TEXT),
            ("🗑  Delete Selected", self._delete, "#fee2e2", DANGER),
        ])
        self.refresh()

    _FIELDS = [
        {"key": "name",  "label": "Customer Full Name",
         "hint": "e.g.  Ahmed Raza"},
        {"key": "phone", "label": "Phone Number",
         "hint": "e.g.  03001234567  (must be unique)"},
    ]

    def refresh(self):
        self.tbl.clear()
        for r in db.fetchall(
            "SELECT c.*, COUNT(s.sale_id) sc, COALESCE(SUM(s.total_amount),0) ts "
            "FROM customer c "
            "LEFT JOIN sale s ON c.customer_id=s.customer_id "
            "GROUP BY c.customer_id ORDER BY c.name"):
            self.tbl.add((r["customer_id"], r["name"],
                          r["phone"], r["sc"], pkr(r["ts"])))

    def _add(self):
        def save(d):
            try:
                db.execute("INSERT INTO customer(name,phone) VALUES(%s,%s)",
                           (d["name"], d["phone"]))
                self.toast.show(f"Customer '{d['name']}' added")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Database Error", str(e))
        FormPopup(self.winfo_toplevel(), "Add New Customer", self._FIELDS, save)

    def _edit(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a customer row first."); return
        row = db.fetchone("SELECT * FROM customer WHERE customer_id=%s", (v[0],))
        def save(d):
            try:
                db.execute("UPDATE customer SET name=%s,phone=%s WHERE customer_id=%s",
                           (d["name"], d["phone"], v[0]))
                self.toast.show("Customer updated")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Database Error", str(e))
        FormPopup(self.winfo_toplevel(), "Edit Customer", self._FIELDS, save,
                  {"name": row["name"], "phone": row["phone"]})

    def _delete(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a customer row first."); return
        if not messagebox.askyesno("Confirm Delete", f"Delete customer  \"{v[1]}\" ?"): return
        try:
            db.execute("DELETE FROM customer WHERE customer_id=%s", (v[0],))
            self.toast.show("Customer deleted")
            self.refresh()
        except Exception as e:
            messagebox.showerror("Database Error", str(e))


# ══════════════════════════════════════════════════════════════════════════════
#  SALES
# ══════════════════════════════════════════════════════════════════════════════

class SalesPage(Page):
    def __init__(self, parent, toast, on_global_refresh):
        super().__init__(parent, toast)
        self.on_global_refresh = on_global_refresh
        self._build()

    def _build(self):
        self.top_bar("Sales", "+ New Sale", self._new)
        tf = tk.Frame(self, bg=BG)
        tf.pack(fill="both", expand=True, padx=22, pady=(0, 4))
        self.tbl = Table(tf,
            ("ID", "Sale Date/Time", "Customer", "Items", "Total Amount"),
            [60, 160, 210, 70, 150])
        self.tbl.pack(fill="both", expand=True)
        self.action_row([
            ("📄  View Invoice", self._invoice, "#e2e8f0", TEXT),
        ])
        self.refresh()

    def refresh(self):
        self.tbl.clear()
        for r in db.fetchall(
            "SELECT sa.sale_id, sa.sale_date, c.name cname, "
            "COUNT(sd.sale_detail_id) items, sa.total_amount "
            "FROM sale sa "
            "JOIN customer c ON sa.customer_id=c.customer_id "
            "LEFT JOIN sale_details sd ON sa.sale_id=sd.sale_id "
            "GROUP BY sa.sale_id ORDER BY sa.sale_id DESC"):
            self.tbl.add((r["sale_id"], str(r["sale_date"])[:16],
                          r["cname"], r["items"], pkr(r["total_amount"])))

    def _new(self):
        NewSaleDialog(self.winfo_toplevel(), self.toast,
                      self.refresh, self.on_global_refresh)

    def _invoice(self):
        v = self.tbl.selected()
        if not v:
            messagebox.showinfo("Nothing Selected", "Click a sale row first."); return
        InvoiceDialog(self.winfo_toplevel(), v[0])


# ══════════════════════════════════════════════════════════════════════════════
#  NEW SALE DIALOG
#  — Trigger trg_reduce_stock handles stock decrement automatically
#  — total_amount computed from cart and saved to sale
# ══════════════════════════════════════════════════════════════════════════════

class NewSaleDialog(tk.Toplevel):
    def __init__(self, parent, toast, on_done, on_refresh_all):
        super().__init__(parent)
        self.title("New Sale")
        self.configure(bg=BG)
        center(self, 720, 600)
        self.resizable(True, True)
        self.grab_set()
        self.toast          = toast
        self.on_done        = on_done
        self.on_refresh_all = on_refresh_all
        self.cart           = []
        self._build()

    def _build(self):
        # header
        tk.Label(self, text="Record New Sale", font=FNH,
                 bg=SIDEBAR, fg=WHITE, pady=12, padx=20, anchor="w").pack(fill="x")

        body = tk.Frame(self, bg=BG, padx=20, pady=12)
        body.pack(fill="both", expand=True)

        # ── row 1: customer ──────────────────────────────────────────────────
        r1 = tk.Frame(body, bg=BG)
        r1.pack(fill="x", pady=(0, 10))

        tk.Label(r1, text="Customer:", font=FNB, bg=BG, fg=TEXT,
                 width=10, anchor="w").pack(side="left")
        custs = db.fetchall(
            "SELECT customer_id, name, phone FROM customer ORDER BY name")
        self.cmap = {
            f"{r['name']}  —  {r['phone']}": r["customer_id"]
            for r in custs}
        self.cvar = tk.StringVar()
        cb = ttk.Combobox(r1, textvariable=self.cvar,
                          values=list(self.cmap.keys()),
                          state="readonly", font=FN, width=36)
        cb.pack(side="left", padx=(6, 0))
        if not custs:
            tk.Label(r1, text="  ⚠ No customers — add one first",
                     fg=DANGER, bg=BG, font=FNL).pack(side="left")

        # ── row 2: medicine picker ───────────────────────────────────────────
        r2 = tk.Frame(body, bg=BG)
        r2.pack(fill="x", pady=(0, 8))

        tk.Label(r2, text="Medicine:", font=FNB, bg=BG, fg=TEXT,
                 width=10, anchor="w").pack(side="left")

        # load only available (in-stock, not expired) medicines
        meds = db.fetchall(
            "SELECT medicine_id, name, price, quantity "
            "FROM medicine "
            "WHERE quantity > 0 AND expiry_date >= CURDATE() "
            "ORDER BY name")
        self.mmap  = {}
        med_labels = []
        for m in meds:
            lbl = f"{m['name']}   (Rs. {float(m['price']):.2f}  |  stock: {m['quantity']})"
            self.mmap[lbl] = m
            med_labels.append(lbl)

        self.mvar = tk.StringVar()
        self.mcb  = ttk.Combobox(r2, textvariable=self.mvar,
                                  values=med_labels,
                                  state="readonly", font=FN, width=44)
        self.mcb.pack(side="left", padx=(6, 0))
        if not meds:
            tk.Label(r2, text="  ⚠ No medicines available",
                     fg=DANGER, bg=BG, font=FNL).pack(side="left")

        # ── row 3: qty + add button ──────────────────────────────────────────
        r3 = tk.Frame(body, bg=BG)
        r3.pack(fill="x", pady=(0, 10))

        tk.Label(r3, text="Quantity:", font=FNB, bg=BG, fg=TEXT,
                 width=10, anchor="w").pack(side="left")
        self.qvar = tk.StringVar(value="1")
        tk.Entry(r3, textvariable=self.qvar, font=FN, width=8,
                 bg=WHITE, relief="solid", bd=1).pack(side="left", padx=(6,0), ipady=4)

        tk.Button(r3, text="  + Add to Cart  ", font=FNB,
                  bg=SUCCESS, fg=WHITE, relief="flat",
                  padx=12, pady=4, cursor="hand2",
                  command=self._add_item).pack(side="left", padx=14)

        # ── cart table ───────────────────────────────────────────────────────
        tk.Label(body, text="Cart items:", font=FNB,
                 bg=BG, fg=TEXT).pack(anchor="w", pady=(4, 2))
        ctf = tk.Frame(body, bg=BG)
        ctf.pack(fill="both", expand=True)
        self.ctbl = Table(ctf,
            ("Medicine Name", "Unit Price", "Qty", "Line Total"),
            [280, 110, 70, 130])
        self.ctbl.pack(fill="both", expand=True)

        tk.Button(body, text="✖  Remove Selected from Cart", font=FN,
                  bg="#fee2e2", fg=DANGER, relief="flat",
                  padx=8, pady=3, cursor="hand2",
                  command=self._remove_item).pack(anchor="e", pady=(4, 0))

        # ── footer ───────────────────────────────────────────────────────────
        tk.Frame(self, bg=BORDER, height=1).pack(side="bottom", fill="x")
        foot = tk.Frame(self, bg=BG, padx=20, pady=10)
        foot.pack(side="bottom", fill="x")

        self.tlbl = tk.Label(foot, text="Total:   Rs. 0.00",
                             font=("Segoe UI", 13, "bold"),
                             bg=BG, fg=SUCCESS)
        self.tlbl.pack(side="left")

        tk.Button(foot, text="  Record Sale  ", font=FNB,
                  bg=ACCENT, fg=WHITE, relief="flat",
                  padx=16, pady=7, cursor="hand2",
                  command=self._save).pack(side="right")

        tk.Button(foot, text="Cancel", font=FN,
                  bg=BORDER, fg=TEXT, relief="flat",
                  padx=14, pady=7, cursor="hand2",
                  command=self.destroy).pack(side="right", padx=(0, 8))

    # ── cart operations ───────────────────────────────────────────────────────

    def _add_item(self):
        lbl = self.mvar.get()
        if not lbl:
            messagebox.showerror("No Medicine", "Please select a medicine from the dropdown.",
                                 parent=self); return
        try:
            qty = int(self.qvar.get())
        except ValueError:
            messagebox.showerror("Invalid Qty", "Quantity must be a whole number.", parent=self); return
        if qty < 1:
            messagebox.showerror("Invalid Qty", "Quantity must be at least 1.", parent=self); return

        med = self.mmap[lbl]

        # if already in cart, merge
        for it in self.cart:
            if it["medicine_id"] == med["medicine_id"]:
                new_q = it["quantity"] + qty
                if new_q > med["quantity"]:
                    messagebox.showerror(
                        "Not Enough Stock",
                        f"Cannot add {qty} more.\n"
                        f"Stock: {med['quantity']}  |  Already in cart: {it['quantity']}",
                        parent=self); return
                it["quantity"] = new_q
                self._refresh_cart()
                return

        if qty > med["quantity"]:
            messagebox.showerror("Not Enough Stock",
                                 f"Only {med['quantity']} units available.", parent=self); return

        self.cart.append({
            "medicine_id": med["medicine_id"],
            "name":        med["name"],
            "price":       float(med["price"]),
            "quantity":    qty,
        })
        self._refresh_cart()

    def _remove_item(self):
        v = self.ctbl.selected()
        if not v: return
        self.cart = [it for it in self.cart if it["name"] != v[0]]
        self._refresh_cart()

    def _refresh_cart(self):
        self.ctbl.clear()
        total = 0
        for it in self.cart:
            line   = it["price"] * it["quantity"]
            total += line
            self.ctbl.add((it["name"], pkr(it["price"]),
                           it["quantity"], pkr(line)))
        self.tlbl.config(text=f"Total:   {pkr(total)}")

    # ── save sale ─────────────────────────────────────────────────────────────

    def _save(self):
        cl = self.cvar.get()
        if not cl:
            messagebox.showerror("No Customer", "Please select a customer.", parent=self); return
        if not self.cart:
            messagebox.showerror("Empty Cart",  "Add at least one medicine to the cart.", parent=self); return

        cust_id = self.cmap[cl]
        total   = sum(it["price"] * it["quantity"] for it in self.cart)

        try:
            # Insert sale — sale_date defaults to CURRENT_TIMESTAMP
            sid = db.execute(
                "INSERT INTO sale(total_amount, customer_id) VALUES(%s,%s)",
                (total, cust_id))

            # Insert sale_details — trigger trg_reduce_stock fires automatically
            for it in self.cart:
                db.execute(
                    "INSERT INTO sale_details(sale_id, medicine_id, quantity, unit_price)"
                    " VALUES(%s, %s, %s, %s)",
                    (sid, it["medicine_id"], it["quantity"], it["price"]))

            self.toast.show(f"Sale #{sid} recorded  —  {pkr(total)}")
            self.on_done()
            self.on_refresh_all()
            self.destroy()

        except Exception as e:
            messagebox.showerror("Database Error", str(e), parent=self)


# ══════════════════════════════════════════════════════════════════════════════
#  INVOICE DIALOG
# ══════════════════════════════════════════════════════════════════════════════

class InvoiceDialog(tk.Toplevel):
    def __init__(self, parent, sale_id):
        super().__init__(parent)
        self.title(f"Invoice — Sale #{sale_id}")
        self.configure(bg=WHITE)
        center(self, 560, 520)
        self.grab_set()

        sale = db.fetchone(
            "SELECT sa.*, c.name cname, c.phone "
            "FROM sale sa "
            "JOIN customer c ON sa.customer_id=c.customer_id "
            "WHERE sa.sale_id=%s", (sale_id,))
        items = db.fetchall(
            "SELECT sd.*, m.name mname "
            "FROM sale_details sd "
            "JOIN medicine m ON sd.medicine_id=m.medicine_id "
            "WHERE sd.sale_id=%s", (sale_id,))

        # header
        tk.Label(self, text="WAHEED MEDICAL STORE",
                 font=("Segoe UI", 14, "bold"),
                 bg=SIDEBAR, fg=WHITE, pady=10).pack(fill="x")
        tk.Label(self, text="Tax Invoice / Receipt",
                 font=FNL, bg=SIDEBAR, fg="#94a3b8").pack(fill="x")

        body = tk.Frame(self, bg=WHITE, padx=26, pady=12)
        body.pack(fill="both", expand=True)

        def row(l, v, bold=False):
            f = tk.Frame(body, bg=WHITE); f.pack(fill="x", pady=2)
            tk.Label(f, text=l, width=14, anchor="w", bg=WHITE,
                     fg=MUTED, font=FNB if bold else FN).pack(side="left")
            tk.Label(f, text=v, anchor="w", bg=WHITE,
                     fg=TEXT, font=FNB if bold else FN).pack(side="left")

        row("Sale ID:",   f"# {sale['sale_id']}")
        row("Date/Time:", str(sale["sale_date"])[:16])
        row("Customer:",  sale["cname"])
        row("Phone:",     sale["phone"])

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=10)

        tf = tk.Frame(body, bg=WHITE)
        tf.pack(fill="both", expand=True)
        tbl = Table(tf, ("Medicine", "Qty", "Unit Price", "Line Total"),
                    [230, 60, 110, 110])
        tbl.pack(fill="both", expand=True)

        grand = 0
        for it in items:
            line   = float(it["unit_price"]) * int(it["quantity"])
            grand += line
            tbl.add((it["mname"], it["quantity"],
                     pkr(it["unit_price"]), pkr(line)))

        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=10)
        row("Grand Total:", pkr(grand), bold=True)

        tk.Button(body, text="  Close  ", font=FNB,
                  bg=ACCENT, fg=WHITE, relief="flat",
                  padx=16, pady=6, cursor="hand2",
                  command=self.destroy).pack(anchor="e", pady=(10, 0))


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN APPLICATION WINDOW
# ══════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Waheed Medical Store — Management System")
        self.configure(bg=SIDEBAR)
        center(self, 1240, 760)
        self.minsize(1000, 640)
        self.toast = Toast(self)
        self.pages = {}
        self._build_ui()
        self._show("dashboard")
        self.protocol("WM_DELETE_WINDOW", self._quit)

    def _build_ui(self):
        # ── sidebar ──────────────────────────────────────────────────────────
        sb = tk.Frame(self, bg=SIDEBAR, width=210)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)

        # logo
        tk.Frame(sb, bg=SIDEBAR, height=10).pack()
        tk.Label(sb, text="🏥", font=("Segoe UI", 32),
                 bg=SIDEBAR, fg=WHITE).pack()
        tk.Label(sb, text="MedStore", font=("Segoe UI", 14, "bold"),
                 bg=SIDEBAR, fg=WHITE).pack()
        tk.Label(sb, text="Waheed Medical Store", font=FNL,
                 bg=SIDEBAR, fg="#64748b").pack(pady=(0, 4))
        tk.Frame(sb, bg="#2c3e50", height=1).pack(fill="x", padx=16, pady=6)

        NAV = [
            ("dashboard", "📊   Dashboard"),
            ("search",    "🔍   Search Medicine"),
            ("medicines", "💊   Medicines"),
            ("suppliers", "🚚   Suppliers"),
            ("customers", "👥   Customers"),
            ("sales",     "🧾   Sales"),
        ]
        self.nb = {}
        for key, lbl in NAV:
            b = tk.Button(sb, text=lbl, font=("Segoe UI", 10),
                          bg=SIDEBAR, fg="#94a3b8",
                          activebackground=HOVER, activeforeground=WHITE,
                          relief="flat", anchor="w",
                          padx=20, pady=11, cursor="hand2",
                          command=lambda k=key: self._show(k))
            b.pack(fill="x")
            self.nb[key] = b

        tk.Frame(sb, bg="#2c3e50", height=1).pack(fill="x", padx=16, pady=8)
        tk.Button(sb, text="➕  New Sale", font=FNB,
                  bg=ACCENT, fg=WHITE, relief="flat",
                  padx=20, pady=9, cursor="hand2",
                  command=lambda: NewSaleDialog(
                      self, self.toast,
                      lambda: self.pages["sales"].refresh(),
                      self._refresh_all)
                  ).pack(fill="x", padx=14, pady=(0, 10))

        tk.Label(sb, text="BS SE — Group A\nSenan Waheed & Zain Ali",
                 font=FNL, bg=SIDEBAR, fg="#334155",
                 justify="center").pack(side="bottom", pady=12)

        # ── main content ──────────────────────────────────────────────────────
        self.main = tk.Frame(self, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)

        self.pages["dashboard"] = Dashboard(self.main, self.toast)
        self.pages["search"]    = SearchPage(self.main, self.toast)
        self.pages["suppliers"] = SuppliersPage(self.main, self.toast)
        self.pages["medicines"] = MedicinesPage(self.main, self.toast)
        self.pages["customers"] = CustomersPage(self.main, self.toast)
        self.pages["sales"]     = SalesPage(self.main, self.toast, self._refresh_all)

    def _show(self, key):
        for p in self.pages.values(): p.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.pages[key].refresh()
        for k, b in self.nb.items():
            b.config(bg=ACCENT  if k == key else SIDEBAR,
                     fg=WHITE   if k == key else "#94a3b8")

    def _refresh_all(self):
        for p in self.pages.values():
            try: p.refresh()
            except: pass

    def _quit(self):
        db.close()
        self.destroy()


# ── entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    try:
        db.get_connection()
    except ConnectionError as e:
        root = tk.Tk(); root.withdraw()
        messagebox.showerror(
            "MySQL Connection Failed",
            f"{e}\n\n"
            "Fix checklist:\n"
            "1. Open  config.py  — set DB_USER and DB_PASSWORD\n"
            "2. Run  schema.sql  in MySQL Workbench first\n"
            "3. Make sure MySQL Server is running")
        root.destroy()
    else:
        App().mainloop()