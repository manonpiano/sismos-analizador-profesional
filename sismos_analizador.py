"""
Analizador Sísmico Profesional v2.9.5
Autor: Tu Nombre
Licencia: GNU GPL-3.0
Año: 2026
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from sklearn.ensemble import RandomForestRegressor
from datetime import datetime, timedelta
import numpy as np
import geopandas as gpd
from shapely.geometry import Point
import os
import warnings
import sys
import time

warnings.filterwarnings("ignore")

class SplashScreen:
    def __init__(self, root):
        self.root = root
        self.root.overrideredirect(True)
        width, height = 600, 400
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"{width}x{height}+{(sw-width)//2}+{(sh-height)//2}")
        self.canvas = tk.Canvas(self.root, width=width, height=height, highlightthickness=0)
        self.canvas.pack()
        try:
            self.bg_img = tk.PhotoImage(file="splash_bg.png")
            self.canvas.create_image(0, 0, anchor="nw", image=self.bg_img)
        except: self.canvas.config(bg="#1a1a1a")
        self.canvas.create_text(width//2, 50, text="ANALIZADOR SÍSMICO PROFESIONAL", fill="white", font=("Arial", 22, "bold"))
        self.canvas.create_text(width//2, 85, text="Versión 2.9.5 - Filtro Geográfico por Estado", fill="#2ecc71", font=("Arial", 12))
        self.progress = ttk.Progressbar(self.root, orient="horizontal", length=400, mode="determinate")
        self.canvas.create_window(width//2, height - 80, window=self.progress)
        self.status_label = self.canvas.create_text(width//2, height - 50, text="Iniciando...", fill="white", font=("Arial", 10, "italic"))

    def update_progress(self, value, text):
        self.progress['value'] = value
        self.canvas.itemconfig(self.status_label, text=text)
        self.root.update()

class EarthquakeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Analizador Sísmico Profesional v2.9.5 - México")
        self.root.geometry("1450x950")
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        self.df_full = None
        self.df_filtered = None
        
        # Variables de Factores
        self.elnino_var = tk.BooleanVar(value=False)
        self.geomag_var = tk.BooleanVar(value=False)
        self.hurricane_var = tk.BooleanVar(value=False)
        self.manual_coords_var = tk.BooleanVar(value=False)
        self.est_depth_var = tk.BooleanVar(value=False)
        self.est_hour_var = tk.BooleanVar(value=False)
        
        self.path_mexico = "mexico_cache.json"
        self.path_plates = "plates_cache.json"
        
        self.setup_ui()
        self.create_context_menu()

    def setup_ui(self):
        # 1. GESTIÓN
        load_f = ttk.LabelFrame(self.root, text="1. Gestión de Catálogo")
        load_f.pack(fill="x", padx=10, pady=5)
        ttk.Button(load_f, text="CARGAR CSV SSN", command=self.load_csv).pack(side="left", padx=10, pady=10)
        self.lbl_info = ttk.Label(load_f, text="Esperando archivo...")
        self.lbl_info.pack(side="left", padx=10)

        # 2. FILTROS (v2.9.5 - Se añade Ref. Estado)
        filter_f = ttk.LabelFrame(self.root, text="2. Filtros de Análisis Histórico")
        filter_f.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(filter_f, text="Mag Min:").grid(row=0, column=0, padx=2)
        self.ui_m_min = ttk.Entry(filter_f, width=4); self.ui_m_min.insert(0, "5.0"); self.ui_m_min.grid(row=0, column=1)
        ttk.Label(filter_f, text="Max:").grid(row=0, column=2, padx=2)
        self.ui_m_max = ttk.Entry(filter_f, width=4); self.ui_m_max.insert(0, "9.0"); self.ui_m_max.grid(row=0, column=3)
        
        ttk.Label(filter_f, text="Desde:").grid(row=0, column=4, padx=5)
        self.hist_start = ttk.Entry(filter_f, width=10); self.hist_start.insert(0, "01/01/1900"); self.hist_start.grid(row=0, column=5)
        ttk.Label(filter_f, text="Hasta:").grid(row=0, column=6, padx=5)
        self.hist_end = ttk.Entry(filter_f, width=10); self.hist_end.insert(0, "28/06/2026"); self.hist_end.grid(row=0, column=7)

        # NUEVO CAMPO v2.9.5
        ttk.Label(filter_f, text="Ref (ej. GRO):").grid(row=0, column=8, padx=5)
        self.ui_ref_filter = ttk.Entry(filter_f, width=6)
        self.ui_ref_filter.grid(row=0, column=9, padx=5)

        ttk.Button(filter_f, text="APLICAR FILTRO GLOBAL", command=self.apply_global_filter).grid(row=0, column=10, padx=15)
        ttk.Button(filter_f, text="VER GRÁFICAS", command=self.show_graphs).grid(row=0, column=11, padx=5)

        # 3. PREDICCIÓN
        pred_f = ttk.LabelFrame(self.root, text="3. Predicción Futura Sincronizada")
        pred_f.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(pred_f, text="Inicio:").grid(row=0, column=0); self.ui_start = ttk.Entry(pred_f, width=10); self.ui_start.insert(0, "28/06/2026"); self.ui_start.grid(row=0, column=1)
        ttk.Label(pred_f, text="Fin:").grid(row=0, column=2); self.ui_end = ttk.Entry(pred_f, width=10); self.ui_end.insert(0, "04/07/2026"); self.ui_end.grid(row=0, column=3)
        
        tk.Checkbutton(pred_f, text="Niño", variable=self.elnino_var).grid(row=0, column=4)
        tk.Checkbutton(pred_f, text="Geomag", variable=self.geomag_var).grid(row=0, column=5)
        tk.Checkbutton(pred_f, text="Huracanes", variable=self.hurricane_var).grid(row=0, column=6)
        self.ui_hurricanes = ttk.Spinbox(pred_f, from_=0, to=10, width=3); self.ui_hurricanes.set(0); self.ui_hurricanes.grid(row=0, column=7)
        
        ttk.Separator(pred_f, orient="vertical").grid(row=0, column=8, sticky="ns", padx=5)
        tk.Checkbutton(pred_f, text="Fijar Coords.", variable=self.manual_coords_var).grid(row=0, column=9)
        ttk.Label(pred_f, text="Lat:").grid(row=0, column=10); self.ui_lat = ttk.Entry(pred_f, width=5); self.ui_lat.insert(0, "17.0"); self.ui_lat.grid(row=0, column=11)
        ttk.Label(pred_f, text="Lon:").grid(row=0, column=12); self.ui_lon = ttk.Entry(pred_f, width=6); self.ui_lon.insert(0, "-100.0"); self.ui_lon.grid(row=0, column=13)

        ttk.Separator(pred_f, orient="vertical").grid(row=0, column=14, sticky="ns", padx=5)
        tk.Checkbutton(pred_f, text="Prof.", variable=self.est_depth_var).grid(row=0, column=15)
        tk.Checkbutton(pred_f, text="Hora", variable=self.est_hour_var).grid(row=0, column=16)
        
        ttk.Button(pred_f, text="EJECUTAR ANÁLISIS", command=self.predict_with_sync).grid(row=0, column=17, padx=10)

        # 4. TABLA
        container = ttk.Frame(self.root); container.pack(fill="both", expand=True, padx=10, pady=5)
        self.cols = ("Fecha", "Hora", "Magnitud", "Latitud", "Longitud", "Profundidad", "Referencia")
        self.tree = ttk.Treeview(container, columns=self.cols, show='headings', selectmode="extended")
        sb = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview); self.tree.configure(yscroll=sb.set)
        self.tree.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        for c in self.cols:
            self.tree.heading(c, text=c, command=lambda _c=c: self.treeview_sort_column(self.tree, _c, False))
            self.tree.column(c, width=100, anchor="center")
        self.tree.column("Referencia", width=400, anchor="w")
        self.tree.bind("<Button-3>", self.show_menu); self.tree.bind("<Button-2>", self.show_menu)

    # --- LÓGICA PRESERVADA Y MEJORADA ---
    def on_closing(self): plt.close('all'); self.root.destroy(); sys.exit()
    def create_context_menu(self): self.context_menu = tk.Menu(self.root, tearoff=0); self.context_menu.add_command(label="📍 Mostrar Selección en Mapa", command=self.plot_on_map)
    def show_menu(self, event): item = self.tree.identify_row(event.y); (item and (item not in self.tree.selection() and self.tree.selection_set(item), self.context_menu.post(event.x_root, event.y_root)))
    def treeview_sort_column(self, tv, col, rev): l = [(tv.set(k, col), k) for k in tv.get_children('')]; (l.sort(key=lambda t: float(t[0]), reverse=rev) if col in ["Magnitud", "Latitud", "Longitud", "Profundidad"] else l.sort(reverse=rev)); [tv.move(k, '', i) for i, (v, k) in enumerate(l)]; tv.heading(col, command=lambda: self.treeview_sort_column(tv, col, not rev))

    def apply_global_filter(self):
        if self.df_full is None: return
        try:
            m_min, m_max = float(self.ui_m_min.get()), float(self.ui_m_max.get())
            h_s, h_e = datetime.strptime(self.hist_start.get(), "%d/%m/%Y"), datetime.strptime(self.hist_end.get(), "%d/%m/%Y")
            ref_txt = self.ui_ref_filter.get().strip()

            # Filtro Base (Mag y Fecha)
            mask = (self.df_full['Magnitud'].between(m_min, m_max)) & (self.df_full['Fecha_dt'].between(h_s, h_e))
            self.df_filtered = self.df_full[mask].copy()

            # NUEVO: Filtro por Referencia (v2.9.5)
            if ref_txt:
                self.df_filtered = self.df_filtered[self.df_filtered['Referencia de localizacion'].str.contains(ref_txt, case=False, na=False)]

            self.df_filtered.sort_values('Fecha_dt', ascending=False, inplace=True)
            [self.tree.delete(i) for i in self.tree.get_children()]
            for _, row in self.df_filtered.iterrows():
                self.tree.insert("", "end", values=(row['Fecha'], row['Hora'], row['Magnitud'], row['Latitud'], row['Longitud'], row['Profundidad'], row['Referencia de localizacion']))
            self.lbl_info.config(text=f"Filtrados: {len(self.df_filtered)} de {len(self.df_full)}")
        except Exception as e: messagebox.showerror("Error", str(e))

    def predict_with_sync(self):
        self.apply_global_filter()
        if self.df_filtered is None or len(self.df_filtered) < 2:
            messagebox.showwarning("Aviso", "No hay datos suficientes para entrenar con este filtro.")
            return
        try:
            s_d, e_d = datetime.strptime(self.ui_start.get(), "%d/%m/%Y"), datetime.strptime(self.ui_end.get(), "%d/%m/%Y")
            X = self.df_filtered[['doy', 'month']]
            model_mag = RandomForestRegressor(n_estimators=100, random_state=42).fit(X, self.df_filtered['Magnitud'])
            model_depth = RandomForestRegressor(n_estimators=100, random_state=42).fit(X, self.df_filtered['Profundidad']) if self.est_depth_var.get() else None
            model_hour = RandomForestRegressor(n_estimators=100, random_state=42).fit(X, self.df_filtered['hora_dec'].fillna(0)) if self.est_hour_var.get() else None
            self.df_filtered['lat_bin'], self.df_filtered['lon_bin'] = self.df_filtered['Latitud'].round(), self.df_filtered['Longitud'].round()
            años = self.df_full['Fecha_dt'].dt.year.nunique() or 1
            is_manual = self.manual_coords_var.get()
            t_lat, t_lon = round(float(self.ui_lat.get())), round(float(self.ui_lon.get()))
            best = {'score': -1}; curr = s_d
            while curr <= e_d:
                doy = curr.timetuple().tm_yday; pred_mag = model_mag.predict([[doy, curr.month]])[0]
                matches = self.df_filtered[self.df_filtered['doy'] == doy]
                if not matches.empty:
                    if is_manual: count = matches[(matches['lat_bin'] == t_lat) & (matches['lon_bin'] == t_lon)].shape[0]; hotspot = (t_lat, t_lon)
                    else: hotspot = matches.groupby(['lat_bin', 'lon_bin']).size().idxmax(); count = matches.groupby(['lat_bin', 'lon_bin']).size().max()
                    prob = (1 - np.exp(-(count / años))) * 100
                    if self.elnino_var.get(): prob *= 1.15; pred_mag += 0.1
                    if self.geomag_var.get(): prob *= 1.10; pred_mag += 0.05
                    if self.hurricane_var.get(): prob *= (1 + (0.05 * int(self.ui_hurricanes.get())))
                    prob = min(prob, 99.9)
                    if (prob * pred_mag) > best['score']:
                        best = {'fecha': curr, 'lat': hotspot[0], 'lon': hotspot[1], 'prob': prob, 'mag': pred_mag, 'score': prob * pred_mag}
                        if model_depth: best['depth'] = model_depth.predict([[doy, curr.month]])[0]
                        if model_hour: h_dec = model_hour.predict([[doy, curr.month]])[0]; best['hour'] = f"{int(h_dec):02d}:{int((h_dec%1)*60):02d}"
                curr += timedelta(days=1)
            if best['score'] > -1:
                info = f"PREDICCIÓN SINCRONIZADA v2.9.5\n--------------------------\nRef. Filtro: {self.ui_ref_filter.get() or 'Todo el país'}\nFecha Est.: {best['fecha'].strftime('%d/%m/%Y')}\n"
                if self.est_hour_var.get(): info += f"Hora Est.: {best['hour']} hrs\n"
                info += f"Mag Est.: {best['mag']:.2f}\n"
                if self.est_depth_var.get(): info += f"Prof. Est.: {best['depth']:.1f} km\n"
                info += f"Prob. Local: {best['prob']:.2f}%\nEpicentro: {best['lat']}°N, {best['lon']}°W"
                self.show_results_window(pd.DataFrame([{'lat': best['lat'], 'lon': best['lon'], 'mag': round(best['mag'],2)}]), "Predicción Sincronizada", is_pred=True, extra_info=info)
        except Exception as e: messagebox.showerror("Error", str(e))

    def load_csv(self):
        path = filedialog.askopenfilename()
        if path:
            try:
                self.df_full = pd.read_csv(path, skiprows=4, encoding='latin-1', on_bad_lines='skip')
                self.df_full.columns = self.df_full.columns.str.strip()
                for c in ['Latitud', 'Longitud', 'Magnitud', 'Profundidad']: self.df_full[c] = pd.to_numeric(self.df_full[c], errors='coerce')
                self.df_full['Fecha_dt'] = pd.to_datetime(self.df_full['Fecha'], dayfirst=True, errors='coerce')
                self.df_full['hora_dec'] = pd.to_datetime(self.df_full['Hora'], format='%H:%M:%S', errors='coerce').dt.hour + pd.to_datetime(self.df_full['Hora'], format='%H:%M:%S', errors='coerce').dt.minute/60.0
                self.df_full = self.df_full.dropna(subset=['Fecha_dt', 'Magnitud', 'Latitud', 'Longitud'])
                self.df_full['doy'] = self.df_full['Fecha_dt'].dt.dayofyear; self.df_full['month'] = self.df_full['Fecha_dt'].dt.month
                self.apply_global_filter()
            except Exception as e: messagebox.showerror("Error", str(e))

    def get_map_layers(self):
        mex, pla = None, None
        try:
            if os.path.exists(self.path_mexico): mex = gpd.read_file(self.path_mexico)
            else: mex = gpd.read_file("https://raw.githubusercontent.com/PublicaMundi/MappingAPI/master/data/geojson/countries.geojson"); mex = mex[mex['name'] == 'Mexico']; mex.to_file(self.path_mexico, driver='GeoJSON')
            pla = gpd.read_file("https://raw.githubusercontent.com/fraxen/tectonicplates/master/GeoJSON/PB2002_boundaries.json")
        except: pass
        return mex, pla

    def show_results_window(self, df_points, title, is_pred=True, extra_info=""):
        res_win = tk.Toplevel(self.root); res_win.title(title); res_win.geometry("1100x750"); res_win.resizable(True, True)
        main_frame = ttk.Frame(res_win); main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        report_frame = ttk.LabelFrame(main_frame, text="Reporte Técnico"); report_frame.pack(side="left", fill="both", padx=5)
        txt = tk.Text(report_frame, width=45, font=("Consolas", 10)); txt.insert("1.0", extra_info); txt.config(state="disabled"); txt.pack(padx=10, pady=10, fill="both", expand=True)
        map_frame = ttk.LabelFrame(main_frame, text="Mapa Tectónico"); map_frame.pack(side="right", fill="both", expand=True, padx=5)
        mex, pla = self.get_map_layers(); gdf = gpd.GeoDataFrame(df_points, geometry=[Point(xy) for xy in zip(df_points['lon'], df_points['lat'])])
        fig, ax = plt.subplots(figsize=(6, 5))
        if mex is not None: mex.plot(ax=ax, color='#f2f2f2', edgecolor='black', zorder=1)
        if pla is not None: pla.plot(ax=ax, color='blue', linewidth=1, alpha=0.3, zorder=2)
        c, m = ('gold', '*') if is_pred else ('red', 'o')
        gdf.plot(ax=ax, color=c, markersize=250 if is_pred else 100, edgecolor='black', zorder=5, marker=m)
        for _, r in gdf.iterrows(): ax.annotate(f"M{r['mag']}", (r['lon'], r['lat']), xytext=(5,5), textcoords='offset points', weight='bold')
        ax.set_xlim([-119, -84]); ax.set_ylim([13, 33]); ax.grid(True, linestyle=':', alpha=0.4); canvas = FigureCanvasTkAgg(fig, master=map_frame); canvas.draw(); canvas.get_tk_widget().pack(fill="both", expand=True)

    def plot_on_map(self):
        items = self.tree.selection()
        if items: data = [{'lat': float(self.tree.item(i, "values")[3]), 'lon': float(self.tree.item(i, "values")[4]), 'mag': self.tree.item(i, "values")[2]} for i in items]; self.show_results_window(pd.DataFrame(data), "Sismos Seleccionados", is_pred=False)

    def show_graphs(self):
        if self.df_filtered is not None: plt.close('all'); fig, ax = plt.subplots(1, 2, figsize=(10, 4)); self.df_filtered['Magnitud'].hist(ax=ax[0], color='skyblue', edgecolor='black'); self.df_filtered.set_index('Fecha_dt').resample('YE').size().plot(ax=ax[1], color='red'); plt.tight_layout(); plt.show()

if __name__ == "__main__":
    sr = tk.Tk(); sp = SplashScreen(sr)
    for v, t in [(30,"IA Multivariante..."),(60,"Cartografía..."),(100,"Listo!")]: time.sleep(0.3); sp.update_progress(v, t)
    sr.destroy(); root = tk.Tk(); app = EarthquakeApp(root); root.mainloop()