import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import datetime
import pandas as pd
import customtkinter as ctk
from tkcalendar import DateEntry
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# --- 全域美化設定 ---
plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei'] 
plt.rcParams['axes.unicode_minus'] = False
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class FinanceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Elite Wallet - 終極融合版 v15.0")
        self.root.geometry("1500x900")
        self.root.configure(fg_color="#121212")
        
        # 核心數據
        self.exchange_rates = {"TWD": 1.0, "USD": 32.5, "JPY": 0.21, "EUR": 35.0}
        self.rev_map = {"台幣 (TWD)": "TWD", "美金 (USD)": "USD", "日幣 (JPY)": "JPY", "歐元 (EUR)": "EUR"}
        self.cur_map = {v: k for k, v in self.rev_map.items()}
        
        # 預算與目標變數
        self.budget_limit = 15000.0
        self.goal_target = 50000.0
        self.goal_current = 12000.0

        # UI 變數
        now = datetime.datetime.now()
        self.curr_year = tk.StringVar(value=str(now.year))
        self.curr_month = tk.StringVar(value=f"{now.month:02d}")
        self.var_search = tk.StringVar()
        self.var_date = tk.StringVar(value=now.strftime("%Y-%m-%d"))
        self.var_category = tk.StringVar(value="食物")
        self.var_amount = tk.StringVar()
        self.var_currency = tk.StringVar(value="台幣 (TWD)")
        self.var_note = tk.StringVar()
        self.var_total_twd = tk.StringVar(value="TWD $ 0")

        self.init_db()
        self.init_styles()
        self.setup_ui()
        self.load_data()
        self.check_recurring_logic() # 啟動時檢查

    def init_db(self):
        self.conn = sqlite3.connect("finance_ultimate.db")
        self.cur = self.conn.cursor()
        self.cur.execute("CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, category TEXT, amount REAL, currency TEXT, note TEXT)")
        self.cur.execute("CREATE TABLE IF NOT EXISTS recurring_rules (id INTEGER PRIMARY KEY AUTOINCREMENT, day INTEGER, category TEXT, amount REAL, note TEXT)")
        
        # 欄位自動修復
        self.cur.execute("PRAGMA table_info(recurring_rules)")
        columns = [column[1] for column in self.cur.fetchall()]
        if 'category' not in columns:
            self.cur.execute("ALTER TABLE recurring_rules ADD COLUMN category TEXT DEFAULT '固定支出'")
        self.conn.commit()

    def init_styles(self):
        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background="#1A1A1D", foreground="white", fieldbackground="#1A1A1D", 
                        rowheight=40, font=("微軟正黑體", 11), borderwidth=0)
        style.map("Treeview", background=[('selected', '#2563EB')], foreground=[('selected', 'white')])
        style.configure("Treeview.Heading", background="#2D2D30", foreground="#9CA3AF", relief="flat", font=("微軟正黑體", 11, "bold"))

    def setup_ui(self):
        # --- 1. Top Bar ---
        header = ctk.CTkFrame(self.root, fg_color="#1E1E21", height=70, corner_radius=0)
        header.pack(fill="x")
        ctk.CTkLabel(header, text="ELITE WALLET", font=("Arial Black", 26), text_color="#3B82F6").pack(side="left", padx=30)
        
        # 時間選擇器
        time_f = ctk.CTkFrame(header, fg_color="transparent")
        time_f.pack(side="left", padx=20)
        ctk.CTkComboBox(time_f, values=[str(y) for y in range(2024, 2031)], variable=self.curr_year, width=95, command=lambda x: self.load_data()).pack(side="left", padx=5)
        ctk.CTkComboBox(time_f, values=[f"{m:02d}" for m in range(1, 13)], variable=self.curr_month, width=75, command=lambda x: self.load_data()).pack(side="left", padx=5)

        # 功能按鈕群
        btn_f = ctk.CTkFrame(header, fg_color="transparent")
        btn_f.pack(side="right", padx=30)
        ctk.CTkButton(btn_f, text="📊 分析", command=self.show_chart, fg_color="#F59E0B", text_color="black", width=80, font=("微軟正黑體", 12, "bold")).pack(side="left", padx=5)
        ctk.CTkButton(btn_f, text="🗓️ 自動扣款", command=self.open_recurring_manager, fg_color="#8B5CF6", width=100).pack(side="left", padx=5)
        ctk.CTkButton(btn_f, text="⚙️ 目標", command=self.open_goal_settings, fg_color="#4B5563", width=80).pack(side="left", padx=5)
        ctk.CTkButton(btn_f, text="📥 匯出", command=self.export_excel, fg_color="#10B981", width=80).pack(side="left", padx=5)

        # --- 2. Dashboard (雙進度條) ---
        dash = ctk.CTkFrame(self.root, fg_color="#1E1E21", corner_radius=15)
        dash.pack(fill="x", padx=30, pady=15)
        
        # 支出進度
        self.lbl_budget = ctk.CTkLabel(dash, text="支出載入中...", font=("微軟正黑體", 13, "bold"))
        self.lbl_budget.pack(pady=(10, 0), padx=30, anchor="w")
        self.budget_bar = ctk.CTkProgressBar(dash, height=12, progress_color="#3B82F6")
        self.budget_bar.pack(fill="x", padx=30, pady=(5, 10))
        
        # 存款進度
        self.lbl_goal = ctk.CTkLabel(dash, text="存款進度載入中...", font=("微軟正黑體", 13, "bold"), text_color="#10B981")
        self.lbl_goal.pack(padx=30, anchor="w")
        self.goal_bar = ctk.CTkProgressBar(dash, height=12, progress_color="#10B981")
        self.goal_bar.pack(fill="x", padx=30, pady=(5, 15))

        # --- 3. Input Area ---
        input_card = ctk.CTkFrame(self.root, fg_color="#262626", corner_radius=15)
        input_card.pack(fill="x", padx=30, pady=5)
        grid = ctk.CTkFrame(input_card, fg_color="transparent")
        grid.pack(pady=20, padx=20)
        
        DateEntry(grid, textvariable=self.var_date, date_pattern='yyyy-mm-dd', font=("Arial", 11)).grid(row=0, column=0, padx=8)
        ctk.CTkComboBox(grid, values=["食物", "交通", "購物", "娛樂", "房租", "醫療", "其他"], variable=self.var_category, width=110).grid(row=0, column=1, padx=8)
        ctk.CTkEntry(grid, textvariable=self.var_amount, placeholder_text="金額", width=100).grid(row=0, column=2, padx=8)
        ctk.CTkComboBox(grid, values=list(self.rev_map.keys()), variable=self.var_currency, width=120).grid(row=0, column=3, padx=8)
        ctk.CTkEntry(grid, textvariable=self.var_note, width=220, placeholder_text="備註...").grid(row=0, column=4, padx=8)
        
        ctk.CTkButton(grid, text="新增記錄", command=self.add_record, fg_color="#3B82F6", width=90).grid(row=0, column=5, padx=5)
        ctk.CTkButton(grid, text="更新", command=self.update_record, fg_color="#10B981", width=70).grid(row=0, column=6, padx=5)
        ctk.CTkButton(grid, text="刪除", command=self.delete_record, fg_color="#EF4444", width=70).grid(row=0, column=7, padx=5)

        # --- 4. Search & List ---
        list_card = ctk.CTkFrame(self.root, fg_color="#1A1A1D", corner_radius=15)
        list_card.pack(fill="both", expand=True, padx=30, pady=15)
        
        search_f = ctk.CTkFrame(list_card, fg_color="transparent")
        search_f.pack(fill="x", padx=30, pady=15)
        ctk.CTkEntry(search_f, textvariable=self.var_search, placeholder_text="🔍 搜尋類別或備註...", width=300).pack(side="left")
        ctk.CTkButton(search_f, text="搜尋", command=self.load_data, width=70).pack(side="left", padx=10)
        
        self.lbl_total_disp = ctk.CTkLabel(search_f, textvariable=self.var_total_twd, font=("Arial", 38, "bold"), text_color="#10B981")
        self.lbl_total_disp.pack(side="right")

        self.tree = ttk.Treeview(list_card, columns=("ID", "Date", "Cat", "Amt", "Cur", "TWD", "Note"), show="headings")
        cols = {"ID": 0, "Date": 130, "Cat": 150, "Amt": 120, "Cur": 100, "TWD": 150, "Note": 400}
        heads = ["ID", "日期", "類別", "金額", "幣別", "台幣結算", "備註"]
        for (k, v), h in zip(cols.items(), heads):
            self.tree.heading(k, text=h)
            self.tree.column(k, width=v, anchor="center")
        self.tree.column("ID", width=0, stretch=tk.NO)
        self.tree.pack(fill="both", expand=True, padx=25, pady=(0, 20))
        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)

    # --- 邏輯函數 ---
    def load_data(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        target = f"{self.curr_year.get()}-{self.curr_month.get()}%"
        search_q = f"%{self.var_search.get()}%"
        
        self.cur.execute("""SELECT * FROM expenses WHERE date LIKE ? AND (category LIKE ? OR note LIKE ?) 
                            ORDER BY date DESC""", (target, search_q, search_q))
        
        total_twd = 0
        for r in self.cur.fetchall():
            conv = r[3] * self.exchange_rates.get(r[4], 1.0)
            total_twd += conv
            self.tree.insert("", "end", values=(r[0], r[1], r[2], r[3], r[4], f"{int(conv)} TWD", r[5]))
        
        self.var_total_twd.set(f"TWD $ {int(total_twd):,}")
        self.update_progress_bars(total_twd)

    def update_progress_bars(self, total_spent):
        # 支出進度
        spent_perc = min(total_spent / self.budget_limit, 1.0)
        self.budget_bar.set(spent_perc)
        b_color = "#EF4444" if total_spent > self.budget_limit else "#3B82F6"
        self.budget_bar.configure(progress_color=b_color)
        self.lbl_budget.configure(text=f"本月支出: ${int(total_spent):,} / 預算: ${int(self.budget_limit):,}", text_color=b_color)
        
        # 存款進度
        goal_perc = min(self.goal_current / self.goal_target, 1.0)
        self.goal_bar.set(goal_perc)
        self.lbl_goal.configure(text=f"存款目標進度: ${int(self.goal_current):,} / ${int(self.goal_target):,}")

    def add_record(self):
        try:
            self.cur.execute("INSERT INTO expenses (date, category, amount, currency, note) VALUES (?,?,?,?,?)",
                             (self.var_date.get(), self.var_category.get(), float(self.var_amount.get()), 
                              self.rev_map[self.var_currency.get()], self.var_note.get()))
            self.conn.commit()
            self.load_data()
            self.var_amount.set("")
        except: messagebox.showerror("錯誤", "請輸入正確的金額格式")

    def update_record(self):
        sel = self.tree.selection()
        if not sel: return
        rid = self.tree.item(sel[0])['values'][0]
        try:
            self.cur.execute("UPDATE expenses SET date=?, category=?, amount=?, currency=?, note=? WHERE id=?",
                             (self.var_date.get(), self.var_category.get(), float(self.var_amount.get()), 
                              self.rev_map[self.var_currency.get()], self.var_note.get(), rid))
            self.conn.commit(); self.load_data()
        except: messagebox.showerror("錯誤", "更新失敗，請檢查輸入")

    def delete_record(self):
        sel = self.tree.selection()
        if sel:
            if messagebox.askyesno("確認", "確定要刪除此筆記錄？"):
                self.cur.execute("DELETE FROM expenses WHERE id=?", (self.tree.item(sel[0])['values'][0],))
                self.conn.commit(); self.load_data()

    def on_tree_select(self, event):
        sel = self.tree.selection()
        if sel:
            v = self.tree.item(sel[0])['values']
            self.var_date.set(v[1]); self.var_category.set(v[2]); self.var_amount.set(v[3])
            self.var_currency.set(self.cur_map.get(v[4], "台幣 (TWD)")); self.var_note.set(v[6])

    # --- 功能視窗 ---
    def show_chart(self):
        target = f"{self.curr_year.get()}-{self.curr_month.get()}%"
        self.cur.execute("SELECT category, amount, currency FROM expenses WHERE date LIKE ?", (target,))
        data = {}
        for cat, amt, cur in self.cur.fetchall():
            val = amt * self.exchange_rates.get(cur, 1.0)
            data[cat] = data.get(cat, 0) + val
        
        if not data: return messagebox.showinfo("提示", "本月尚無資料可繪製圖表")
        
        win = ctk.CTkToplevel(self.root); win.title("支出分析"); win.geometry("600x600"); win.attributes("-topmost", True)
        fig, ax = plt.subplots(figsize=(6,6), facecolor='#1E1E21')
        ax.pie(data.values(), labels=data.keys(), autopct='%1.1f%%', textprops={'color':"w"}, startangle=140)
        ax.set_title(f"{self.curr_month.get()}月 支出分配圖", color="white")
        FigureCanvasTkAgg(fig, master=win).get_tk_widget().pack(fill="both", expand=True)

    def open_recurring_manager(self):
        win = ctk.CTkToplevel(self.root); win.title("自動扣款設定"); win.geometry("650x550"); win.attributes("-topmost", True)
        f = ctk.CTkFrame(win, fg_color="#1E1E21"); f.pack(pady=20, padx=20, fill="x")
        
        e_d = ctk.CTkEntry(f, width=60, placeholder_text="日期"); e_d.grid(row=0, column=0, padx=5)
        e_c = ctk.CTkEntry(f, width=100, placeholder_text="類別"); e_c.grid(row=0, column=1, padx=5)
        e_a = ctk.CTkEntry(f, width=100, placeholder_text="金額"); e_a.grid(row=0, column=2, padx=5)
        e_n = ctk.CTkEntry(f, width=150, placeholder_text="備註"); e_n.grid(row=0, column=3, padx=5)
        
        tr = ttk.Treeview(win, columns=("ID", "Day", "Cat", "Amt", "Note"), show="headings", height=10)
        for c, h in zip(["ID", "Day", "Cat", "Amt", "Note"], ["ID", "日期", "類別", "金額", "名稱"]):
            tr.heading(c, text=h); tr.column(c, anchor="center")
        tr.column("ID", width=0, stretch=tk.NO); tr.pack(padx=20, fill="both", expand=True)

        def refresh_r():
            for i in tr.get_children(): tr.delete(i)
            self.cur.execute("SELECT id, day, category, amount, note FROM recurring_rules")
            for r in self.cur.fetchall(): tr.insert("", "end", values=r)

        def add_r():
            try:
                self.cur.execute("INSERT INTO recurring_rules (day, category, amount, note) VALUES (?,?,?,?)", 
                                 (int(e_d.get()), e_c.get(), float(e_a.get()), e_n.get()))
                self.conn.commit(); refresh_r(); self.check_recurring_logic()
            except: messagebox.showerror("錯誤", "格式錯誤")

        ctk.CTkButton(f, text="新增", command=add_r, width=70).grid(row=0, column=4, padx=5)
        refresh_r()

    def check_recurring_logic(self):
        """核心邏輯：每月自動檢查並新增固定扣款，避免重複"""
        today = datetime.datetime.now()
        year_month = f"{today.year}-{today.month:02d}"
        self.cur.execute("SELECT day, category, amount, note FROM recurring_rules")
        rules = self.cur.fetchall()
        
        for day, cat, amt, note in rules:
            target_date = f"{year_month}-{day:02d}"
            # 檢查是否已經存在 (相同日期、類別、金額且備註含有 [自動])
            self.cur.execute("SELECT * FROM expenses WHERE date=? AND category=? AND amount=? AND note LIKE '[自動]%'", 
                             (target_date, cat, amt))
            if not self.cur.fetchone() and today.day >= day:
                self.cur.execute("INSERT INTO expenses (date, category, amount, currency, note) VALUES (?,?,?,?,?)",
                                 (target_date, cat, amt, "TWD", f"[自動] {note}"))
        self.conn.commit()
        if hasattr(self, 'tree'): self.load_data()

    def open_goal_settings(self):
        win = ctk.CTkToplevel(self.root); win.title("目標與預算設定"); win.geometry("350x400"); win.attributes("-topmost", True)
        def create_e(label, val):
            ctk.CTkLabel(win, text=label).pack(pady=(15,0))
            e = ctk.CTkEntry(win); e.pack(pady=5); e.insert(0, str(val)); return e
        e_b = create_e("每月預算上限 (TWD):", self.budget_limit)
        e_c = create_e("目前存款金額 (TWD):", self.goal_current)
        e_t = create_e("總存款目標 (TWD):", self.goal_target)
        def save():
            self.budget_limit, self.goal_current, self.goal_target = float(e_b.get()), float(e_c.get()), float(e_t.get())
            self.load_data(); win.destroy()
        ctk.CTkButton(win, text="儲存設定", command=save, fg_color="#10B981").pack(pady=30)

    def export_excel(self):
        df = pd.read_sql_query("SELECT * FROM expenses", self.conn)
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")])
        if path: 
            df.to_excel(path, index=False)
            messagebox.showinfo("成功", f"資料已成功匯出至:\n{path}")

if __name__ == "__main__":
    root = ctk.CTk()
    app = FinanceApp(root)
    root.mainloop()