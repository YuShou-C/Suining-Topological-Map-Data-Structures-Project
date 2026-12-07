"""遂宁景点路径实验：运行 python src/main.py。"""
import tkinter as tk
import sys
import json
from pathlib import Path
from tkinter import ttk, messagebox, simpledialog
from core import MODES, PathHash
from data import make_graph

BG, PANEL, INK, MUTED, BLUE, GOLD = "#F4F1EA", "#FFFFFF", "#193345", "#70818B", "#087E8B", "#E2A84A"


class App:
    def __init__(self, root):
        self.root, self.graph = root, make_graph()
        self.groups, self.routes, self.page, self.selected = [], [], 0, None
        self.optimal_rows = {}
        self.optimal_order = []
        self.showing_optimal = False
        self.photos = {}
        self.assets = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent)) / 'assets'
        self.map_features = json.loads((self.assets / 'suining_osm.json').read_text(encoding='utf-8'))
        root.title("遂宁 · 景点地图服务系统")
        root.geometry("1390x830"); root.minsize(1100, 690); root.configure(bg=BG)
        style = ttk.Style(); style.theme_use("clam")
        style.configure("TButton", font=("Microsoft YaHei UI", 10), padding=8, background=BLUE, foreground="white", borderwidth=0)
        style.map("TButton", background=[("active", "#075F68")])
        style.configure("TCombobox", padding=5)
        style.configure("Treeview", font=("Microsoft YaHei UI", 9), rowheight=29, background=PANEL, fieldbackground=PANEL)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 9, "bold"))
        self.build()
        self.refresh_spots(); self.draw()

    def label(self, parent, text, size=10, bold=False, color=INK, bg=PANEL):
        return tk.Label(parent, text=text, font=("Microsoft YaHei UI", size, "bold" if bold else "normal"), fg=color, bg=bg)

    def build(self):
        head = tk.Frame(self.root, bg=INK, height=84); head.pack(fill="x"); head.pack_propagate(False)
        self.label(head, "遂宁  /  景点地图服务系统", 20, True, "white", INK).pack(side="left", padx=28, pady=22)
        self.label(head, "10 个地点  ·  18 条连接  ·  每段 3 种出行方式", 10, False, "#BED2D6", INK).pack(side="right", padx=28)
        body = tk.Frame(self.root, bg=BG); body.pack(fill="both", expand=True, padx=18, pady=18)
        body.columnconfigure(0, weight=1); body.columnconfigure(1, weight=0, minsize=500); body.rowconfigure(0, weight=1)
        mapbox = tk.Frame(body, bg=PANEL, highlightbackground="#DCE4E2", highlightthickness=1)
        mapbox.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.label(mapbox, "拓扑地图", 14, True).pack(anchor="w", padx=20, pady=(17, 2))
        self.label(mapbox, "点击景点照片可放大；选中路线后显示每段交通方式", 9, color=MUTED).pack(anchor="w", padx=20)
        self.canvas = tk.Canvas(mapbox, bg="#EAF0E7", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=12)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        right = tk.Frame(body, bg=PANEL, width=500, highlightbackground="#DCE4E2", highlightthickness=1)
        right.grid(row=0, column=1, sticky="nsew")
        right.pack_propagate(False)
        top = tk.Frame(right, bg=PANEL); top.pack(fill="x", padx=18, pady=14)
        self.label(top, "路径探索", 14, True).pack(side="left")
        ttk.Button(top, text="＋ 添加景点", command=self.add_spot).pack(side="right", padx=3)
        ttk.Button(top, text="＋ 添加连接", command=self.add_edge).pack(side="right", padx=3)
        pick = tk.Frame(right, bg=PANEL); pick.pack(fill="x", padx=18)
        self.start = ttk.Combobox(pick, state="readonly", width=19); self.start.pack(side="left", fill="x", expand=True)
        self.label(pick, " → ", 12, True).pack(side="left")
        self.end = ttk.Combobox(pick, state="readonly", width=19); self.end.pack(side="left", fill="x", expand=True)
        actions = tk.Frame(right, bg=PANEL); actions.pack(fill="x", padx=18, pady=12)
        ttk.Button(actions, text="查询所有路径", command=self.query).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ttk.Button(actions, text="三类最优路径", command=self.optimal).pack(side="left", fill="x", expand=True, padx=(5, 0))
        self.note = self.label(right, "先选择起点和终点。", 9, color=MUTED)
        self.note.config(wraplength=450, justify="left")
        self.note.pack(anchor="w", padx=18)
        self.group_title = self.label(right, "① 景点路线（每条含 3ⁿ 种交通组合）", 10, True)
        self.group_title.pack(anchor="w", padx=18, pady=(13, 5))
        self.group_frame = tk.Frame(right, bg=PANEL)
        self.group_frame.pack(fill="x", padx=18)
        self.group_list = tk.Listbox(self.group_frame, height=8, border=0, font=("Microsoft YaHei UI", 9), selectbackground=BLUE)
        self.group_list.pack(side="left", fill="x", expand=True)
        group_scroll = ttk.Scrollbar(self.group_frame, orient="vertical", command=self.group_list.yview)
        group_scroll.pack(side="right", fill="y")
        self.group_list.configure(yscrollcommand=group_scroll.set)
        self.group_list.bind("<<ListboxSelect>>", self.show_group)
        self.group_list.bind("<MouseWheel>", self.scroll_group)
        row = tk.Frame(right, bg=PANEL); row.pack(fill="x", padx=18, pady=(12, 5))
        self.sort_row = row
        self.label(row, "结果排序", 10, True).pack(side="left")
        self.sort = ttk.Combobox(row, state="readonly", width=13, values=("路径长度", "花费时间", "费用", "途经景点数"))
        self.sort.set("花费时间"); self.sort.pack(side="right"); self.sort.bind("<<ComboboxSelected>>", lambda _: self.sort_routes())
        cols = ("序号", "方式", "分钟", "元")
        table_frame = tk.Frame(right, bg=PANEL)
        self.table = ttk.Treeview(table_frame, columns=cols, show="headings", height=9)
        for col, width in zip(cols, (45, 260, 75, 70)):
            self.table.heading(col, text=col); self.table.column(col, width=width, anchor="center")
        table_frame.pack(fill="both", expand=True, padx=18)
        self.table.pack(side="left", fill="both", expand=True)
        table_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        table_scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=table_scroll.set)
        self.table.bind("<ButtonRelease-1>", self.select_route)
        self.table.bind("<MouseWheel>", self.scroll_table)
        pager = tk.Frame(right, bg=PANEL); pager.pack(fill="x", padx=18, pady=10)
        ttk.Button(pager, text="上一页", command=lambda: self.change_page(-1)).pack(side="left")
        self.page_label = self.label(pager, "", 9, color=MUTED); self.page_label.pack(side="left", expand=True)
        ttk.Button(pager, text="下一页", command=lambda: self.change_page(1)).pack(side="right")
        self.detail = self.label(right, "点击结果可在地图中查看路线。", 9, color=MUTED)
        self.detail.config(wraplength=450, justify="left")
        self.detail.pack(anchor="w", padx=18, pady=(0, 15))

    def refresh_spots(self):
        values = [f"{i} · {v[0]}" for i, v in self.graph.spots.items()]
        self.start["values"] = self.end["values"] = values
        if not self.start.get(): self.start.current(0)
        if not self.end.get(): self.end.current(1)

    def ids(self):
        a, b = int(self.start.get().split(" · ")[0]), int(self.end.get().split(" · ")[0])
        if a == b: raise ValueError("起点和终点不能相同")
        return a, b

    def scroll_group(self, event):
        self.group_list.yview_scroll(-int(event.delta / 120), "units")
        return "break"

    def scroll_table(self, event):
        self.table.yview_scroll(-int(event.delta / 120), "units")
        return "break"

    def configure_table(self, optimal):
        """最优结果按终点分组，三种方案各自显示完整的三个指标。"""
        if optimal:
            self.table.configure(show="tree headings", columns=("公里", "分钟", "元"))
            self.table.heading("#0", text="终点 / 最优方案")
            self.table.column("#0", width=160, minwidth=130, stretch=False)
            columns, widths = ("公里", "分钟", "元"), (90, 90, 80)
        else:
            self.table.configure(show="headings", columns=("序号", "方式", "分钟", "元"))
            columns, widths = ("序号", "方式", "分钟", "元"), (45, 235, 75, 70)
        for column, width in zip(columns, widths):
            self.table.heading(column, text=column)
            self.table.column(column, width=width, anchor="center")
        self.showing_optimal = optimal

    def query(self):
        self.configure_table(False)
        if not self.group_frame.winfo_manager():
            self.group_title.pack(anchor="w", padx=18, pady=(13, 5), before=self.sort_row)
            self.group_frame.pack(fill="x", padx=18, before=self.sort_row)
        try: a, b = self.ids()
        except (ValueError, IndexError) as e: messagebox.showerror("输入有误", str(e)); return
        self.optimal_rows = {}
        self.optimal_order = []
        self.groups = sorted(self.graph.paths(a, b), key=lambda nodes: (len(nodes), nodes))
        self.group_list.delete(0, "end")
        for i, nodes in enumerate(self.groups, 1):
            names = " → ".join(self.graph.spots[n][0] for n in nodes)
            km = sum(self.graph.adj[x][y] for x, y in zip(nodes, nodes[1:]))
            self.group_list.insert("end", f"{i:02d}  途经{len(nodes)-2}处  ·  {km:.1f} km  ·  {names}  ·  {3 ** (len(nodes)-1):,} 种")
        total = sum(3 ** (len(p)-1) for p in self.groups)
        self.note.config(text=f"共 {len(self.groups):,} 条景点路线、{total:,} 种交通组合；按途经景点数递增。")
        self.routes = []; self.render_page(); self.selected = None; self.draw()

    def show_group(self, _=None):
        selection = self.group_list.curselection()
        if not selection or selection[0] >= len(self.groups): return
        nodes = self.groups[selection[0]]
        table = PathHash(len(self.graph.spots))
        table.load(self.graph.variants(nodes))
        self.routes = list(table.search(nodes[-1]))
        self.sort_routes()

    def sort_routes(self):
        criterion = self.sort.get()
        if self.showing_optimal:
            def key(target):
                paths = self.optimal_rows[target]
                return {"路径长度": paths["距离"].distance,
                        "花费时间": paths["时间"].minutes,
                        "费用": paths["费用"].cost,
                        "途经景点数": min(len(p.nodes)-2 for p in paths.values())}[criterion], target
            self.optimal_order = sorted(self.optimal_rows, key=key)
        else:
            metric = {"路径长度": lambda p: (p.distance, p.minutes, p.cost),
                      "花费时间": lambda p: (p.minutes, p.cost, p.distance),
                      "费用": lambda p: (p.cost, p.minutes, p.distance),
                      "途经景点数": lambda p: (len(p.nodes), p.minutes, p.cost)}[criterion]
            self.routes.sort(key=metric)
        self.page = 0
        self.render_page()

    def render_page(self):
        self.table.delete(*self.table.get_children())
        if self.showing_optimal:
            for target in self.optimal_order:
                parent = f"spot_{target}"
                self.table.insert("", "end", iid=parent, text=self.graph.spots[target][0], open=True)
                for metric in ("距离", "时间", "费用"):
                    p = self.optimal_rows[target][metric]
                    title = {"距离": "距离最短", "时间": "时间最短", "费用": "费用最少"}[metric]
                    self.table.insert(parent, "end", iid=f"{target}_{metric}", text=title,
                                      values=(f"{p.distance:.1f}", f"{p.minutes:.1f}", f"{p.cost:.2f}"))
            self.page_label.config(text=f"共 {len(self.optimal_order)} 个终点 · 每个终点 3 条最优路线")
            return
        start = self.page * 20
        for index in range(start, min(start + 20, len(self.routes))):
            p = self.routes[index]
            self.table.insert("", "end", iid=str(index), values=(index + 1, " / ".join(p.modes), f"{p.minutes:.1f}", f"{p.cost:.2f}"))
        pages = max(1, (len(self.routes) + 19) // 20)
        self.page_label.config(text=f"第 {self.page + 1} / {pages} 页 · {len(self.routes):,} 条")

    def change_page(self, delta):
        if self.showing_optimal: return
        self.page = max(0, min(self.page + delta, max(0, (len(self.routes) - 1) // 20)))
        self.render_page()

    def select_route(self, event):
        row = self.table.identify_row(event.y)
        if not row: return
        if self.showing_optimal:
            if row.startswith("spot_"): return
            target_text, metric = row.split("_", 1)
            target = int(target_text)
            p = self.optimal_rows[target][metric]
            prefix = f"到 {self.graph.spots[target][0]} · {metric}{'最少' if metric == '费用' else '最短'}\n"
        else:
            p = self.routes[int(row)]
            prefix = ""
        self.selected = p
        self.detail.config(text=prefix + f"距离 {p.distance:.1f} km · 时间 {p.minutes:.1f} 分 · 费用 {p.cost:.2f} 元\n路线：{' → '.join(self.graph.spots[n][0] for n in p.nodes)}；方式：{' / '.join(p.modes)}")
        self.draw()

    def optimal(self):
        try: a = int(self.start.get().split(" · ")[0])
        except (ValueError, IndexError): return
        self.configure_table(True)
        self.group_title.pack_forget()
        self.group_frame.pack_forget()
        self.group_list.delete(0, "end"); self.groups = []
        self.optimal_rows = {target: {} for target in self.graph.spots if target != a}
        for metric in ("距离", "时间", "费用"):
            for target, route in self.graph.shortest(a, metric).items():
                self.optimal_rows[target][metric] = route
        self.optimal_rows = {target: paths for target, paths in self.optimal_rows.items() if len(paths) == 3}
        self.note.config(text="每个终点下有三条最优路线；每条都显示距离、时间和费用。点击方案查看地图，排序可调整终点顺序。")
        self.sort_routes()

    def add_spot(self):
        try:
            ident = simpledialog.askinteger("添加景点", "景点编号：", parent=self.root)
            if ident is None: return
            name = simpledialog.askstring("添加景点", "景点名称：", parent=self.root)
            if name is None: return
            x = simpledialog.askfloat("添加景点", "地图横坐标（经度）：", parent=self.root)
            y = simpledialog.askfloat("添加景点", "地图纵坐标（纬度）：", parent=self.root)
            if x is None or y is None: return
            self.graph.add_spot(ident, name, x, y)
            self.refresh_spots(); self.draw()
        except ValueError as e: messagebox.showerror("无法添加", str(e))

    def add_edge(self):
        try:
            a = simpledialog.askinteger("添加连接", "起点编号：", parent=self.root)
            b = simpledialog.askinteger("添加连接", "终点编号：", parent=self.root)
            km = simpledialog.askfloat("添加连接", "距离（公里）：", parent=self.root)
            if None in (a, b, km): return
            self.graph.add_edge(a, b, km); self.draw()
        except ValueError as e: messagebox.showerror("无法添加", str(e))

    def draw(self):
        if not hasattr(self, "canvas"): return
        c = self.canvas; c.delete("all")
        w, h = max(c.winfo_width(), 1), max(c.winfo_height(), 1)
        values = list(self.graph.spots.values()); xs = [v[1] for v in values]; ys = [v[2] for v in values]
        def xy(n):
            _, x, y = self.graph.spots[n]
            return (85 + (x-min(xs))/max(max(xs)-min(xs), .001)*(w-170),
                    90 + (max(ys)-y)/max(max(ys)-min(ys), .001)*(h-180))
        self.draw_background(c, w, h)
        selected = {}
        if self.selected:
            selected = {(a, b): m for a, b, m in zip(self.selected.nodes, self.selected.nodes[1:], self.selected.modes)}
        colors = {"步行": "#48A878", "公交车": BLUE, "自驾": GOLD}
        for a, links in self.graph.adj.items():
            for b, km in links.items():
                if a >= b: continue
                x1, y1 = xy(a); x2, y2 = xy(b)
                mode = selected.get((a,b), selected.get((b,a)))
                c.create_line(x1,y1,x2,y2, fill=colors.get(mode, "#CBD8D8"), width=5 if mode else 2)
                if mode: c.create_text((x1+x2)/2,(y1+y2)/2-11,text=mode,fill=INK,font=("Microsoft YaHei UI",9,"bold"))
        for n, (name, _, _) in self.graph.spots.items():
            x, y = xy(n); active = self.selected and n in self.selected.nodes
            c.create_oval(x-9,y-9,x+9,y+9,fill=GOLD if active else BLUE,outline="white",width=2)
            path = self.assets / f"spot_{n}_thumb.png"
            if path.exists():
                if n not in self.photos: self.photos[n] = tk.PhotoImage(file=path)
                c.create_image(x+13,y+7,image=self.photos[n],anchor="nw",tags=(f"photo_{n}","photo"))
                c.tag_bind(f"photo_{n}","<Button-1>",lambda event, ident=n: self.open_photo(ident))
                c.tag_bind(f"photo_{n}","<Enter>",lambda event: c.config(cursor="hand2"))
                c.tag_bind(f"photo_{n}","<Leave>",lambda event: c.config(cursor=""))
        # 名称最后绘制，白色标签底板让图片和地图线条都不会盖住字。
        for n, (name, _, _) in self.graph.spots.items():
            x, y = xy(n)
            label = c.create_text(x,y-25,text=f"{n}  {name}",fill=INK,font=("Microsoft YaHei UI",9,"bold"))
            box = c.bbox(label)
            backing = c.create_rectangle(box[0]-4,box[1]-2,box[2]+4,box[3]+2,fill="#FFFFFF",outline="#D8E0DA")
            c.tag_lower(backing,label)
        c.create_rectangle(w-221,7,w-8,30,fill="#FFFFFF",outline="")
        c.create_text(w-14,18,anchor="e",text="© OpenStreetMap contributors",fill=MUTED,font=("Microsoft YaHei UI",8))

    def draw_background(self, c, w, h):
        """依据 OpenStreetMap 实际道路、水系和绿地数据绘制离线底图。"""
        c.create_rectangle(0, 0, w, h, fill="#EFF3ED", outline="")
        spots = list(self.graph.spots.values())
        min_x, max_x = min(v[1] for v in spots), max(v[1] for v in spots)
        min_y, max_y = min(v[2] for v in spots), max(v[2] for v in spots)
        def points(geometry):
            result = []
            for lon, lat in geometry:
                result.extend((85+(lon-min_x)/max(max_x-min_x,.001)*(w-170),
                               90+(max_y-lat)/max(max_y-min_y,.001)*(h-180)))
            return result
        # 地物先于道路，拓扑连接最后绘制。
        for kind, geometry in self.map_features:
            if kind in ("water", "forest") and len(geometry) > 2:
                c.create_polygon(*points(geometry), fill="#C6DFE2" if kind == "water" else "#D5E7D2", outline="")
        roads = {"motorway": ("#DCA977", 5), "trunk": ("#DCA977", 4),
                 "primary": ("#F3C88A", 4), "secondary": ("#E8D8B4", 3),
                 "tertiary": ("#F7F4E9", 3), "residential": ("#FFFFFF", 2),
                 "unclassified": ("#FFFFFF", 2)}
        for kind, geometry in self.map_features:
            if kind in ("river", "stream", "canal"):
                c.create_line(*points(geometry), fill="#9FCED6", width=8 if kind == "river" else 3, smooth=True)
            elif kind in roads:
                color, width = roads[kind]
                c.create_line(*points(geometry), fill="#D5DDD5", width=width+2, smooth=True)
                c.create_line(*points(geometry), fill=color, width=width, smooth=True)

    def open_photo(self, ident):
        path = self.assets / f"spot_{ident}.png"
        if not path.exists(): return
        popup = tk.Toplevel(self.root)
        popup.title(self.graph.spots[ident][0]); popup.configure(bg=INK)
        image = tk.PhotoImage(file=path)
        view = tk.Label(popup,image=image,bg=INK); view.image=image
        view.pack(padx=12,pady=(12,0))
        tk.Label(popup,text=self.graph.spots[ident][0],bg=INK,fg="white",
                 font=("Microsoft YaHei UI",13,"bold")).pack(pady=10)
        popup.transient(self.root)


if __name__ == "__main__":
    root = tk.Tk(); App(root); root.mainloop()
