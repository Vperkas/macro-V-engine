import os
import json
import time
import threading
import tkinter as tk
import customtkinter as ctk
import pyautogui
import pydirectinput
from pynput import keyboard, mouse

pydirectinput.FAILSAFE = False
pydirectinput.PAUSE = 0.0

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
_exec_lock = threading.Lock()

# ── Paleta de cores ────────────────────────────────────────────────────────────
C = {
    "bg":         "#0D0D0D",
    "bg2":        "#111111",
    "card":       "#181818",
    "card2":      "#1E1E1E",
    "border":     "#2A0808",
    "red":        "#E63946",
    "red_dark":   "#B01020",
    "red_dim":    "#2D0A0A",
    "red_glow":   "#FF2233",
    "white":      "#FFFFFF",
    "gray":       "#888888",
    "gray2":      "#444444",
    "green":      "#22C55E",
    "green_dark": "#15803D",
    "yellow":     "#FBBF24",
    "blue":       "#3B82F6",
    "blue_dark":  "#1D4ED8",
}


def send_key(k, n=1, delay=0.001):
    for _ in range(n):
        pydirectinput.keyDown(k); time.sleep(delay)
        pydirectinput.keyUp(k);   time.sleep(delay)


class VEngineApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("V Engine")
        self.geometry("400x500")
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color=C["bg"])

        self.modo0_ativo  = True
        self.modo1_ativo  = True
        self.modo2_ativo  = True
        self.is_paused    = False

        self.teclaAtiv0   = "r"   # gatilho do Modo 0
        self.teclaTeleporte = "r" # tecla que o macro realmente pressiona (Loop 6)
        self.teclaComb0   = "x"   # combo apos pixel check
        self.teclaAtiv1   = "g"
        self.teclaAtivXB2 = "f"
        self.checkX          = 1051
        self.checkY          = 927
        self.tpSuccessColor  = None   # None = nao calibrado ainda
        self.calibrated      = False
        self.custom_macros  = []
        self._editing_index = None

        self.load_config()
        self.create_ui()
        self.create_mini_windows()

        self.update_idletasks()
        w, h = 400, 500
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        self.start_listeners()

    # ── Config ────────────────────────────────────────────────────────────────

    def load_config(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH) as f:
                    cfg = json.load(f)
                self.teclaAtiv0     = cfg.get("teclaAtiv0", "r")
                self.teclaTeleporte  = cfg.get("teclaTeleporte", "r")
                self.teclaComb0     = cfg.get("teclaComb0", "x")
                self.teclaAtiv1     = cfg.get("teclaAtiv1", "g")
                self.teclaAtivXB2   = cfg.get("teclaAtivXB2", "f")
                self.checkX         = cfg.get("checkX", 1051)
                self.checkY         = cfg.get("checkY", 927)
                raw_color           = cfg.get("tpSuccessColor", None)
                self.tpSuccessColor = tuple(raw_color) if raw_color else None
                self.calibrated     = raw_color is not None
                self.custom_macros  = cfg.get("custom_macros", [])
            except Exception:
                pass

    def save_config(self):
        with open(CONFIG_PATH, "w") as f:
            json.dump({
                "teclaAtiv0": self.teclaAtiv0,
                "teclaTeleporte": self.teclaTeleporte,
                "teclaComb0": self.teclaComb0,
                "teclaAtiv1": self.teclaAtiv1,
                "teclaAtivXB2": self.teclaAtivXB2,
                "checkX": self.checkX,
                "checkY": self.checkY,
                "tpSuccessColor": list(self.tpSuccessColor) if self.tpSuccessColor else None,
                "custom_macros": self.custom_macros,
            }, f, indent=2)

    # ── UI Principal ──────────────────────────────────────────────────────────

    def create_ui(self):
        # ── Header ──────────────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=C["bg2"], height=48)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        hdr.bind("<Button-1>", self._move_start)
        hdr.bind("<B1-Motion>", self._move_do)

        # Barra vermelha lateral esquerda (detalhe estético)
        tk.Frame(hdr, bg=C["red"], width=4).pack(side="left", fill="y")

        # Ícone / logo "V"
        tk.Label(hdr, text=" V", bg=C["bg2"],
                 fg=C["red"], font=("Segoe UI", 20, "bold")).pack(side="left", padx=(8, 0))
        tk.Label(hdr, text=" ENGINE", bg=C["bg2"],
                 fg=C["white"], font=("Segoe UI", 14, "bold")).pack(side="left")

        # Status pill
        self._status_frame = tk.Frame(hdr, bg=C["red_dim"], padx=10, pady=2)
        self._status_frame.pack(side="right", padx=(0, 12))
        self.status_lbl = tk.Label(self._status_frame, text="● ATIVO",
                                   bg=C["red_dim"], fg=C["red"],
                                   font=("Segoe UI", 10, "bold"))
        self.status_lbl.pack()

        # Botão minimizar
        min_btn = tk.Label(hdr, text="  ─  ", bg=C["bg2"], fg=C["gray"],
                           font=("Segoe UI", 12), cursor="hand2")
        min_btn.pack(side="right", padx=4)
        min_btn.bind("<Button-1>", lambda e: self.minimize_to_mini())

        # ── Linha vermelha decorativa ────────────────────────────────────────
        tk.Frame(self, bg=C["red"], height=2).pack(fill="x")

        # ── Tab Bar ─────────────────────────────────────────────────────────
        self._tab_bar = tk.Frame(self, bg=C["bg2"])
        self._tab_bar.pack(fill="x")

        self._tabs = {}
        for name, label in [
            ("macros",  "MACROS"),
            ("config",  "CONFIG"),
            ("builder", "CRIAR MACRO"),
            ("credits", "CRÉDITOS"),
        ]:
            btn = tk.Label(self._tab_bar, text=label, bg=C["bg2"], fg=C["gray"],
                           font=("Segoe UI", 10, "bold"), padx=14, pady=10, cursor="hand2")
            btn.pack(side="left")
            btn.bind("<Button-1>", lambda e, n=name: self._switch_tab(n))
            self._tabs[name] = btn

        # ── Conteúdo ─────────────────────────────────────────────────────────
        self.content = tk.Frame(self, bg=C["bg"])
        self.content.pack(fill="both", expand=True, padx=12, pady=8)

        self._build_aba_macros()
        self._build_aba_config()
        self._build_aba_builder()
        self._build_aba_credits()

        # ── Footer ───────────────────────────────────────────────────────────
        ftr = tk.Frame(self, bg=C["bg2"], height=48)
        ftr.pack(fill="x", side="bottom")
        ftr.pack_propagate(False)
        tk.Frame(self, bg=C["border"], height=1).pack(fill="x", side="bottom")

        self._foot_btn(ftr, "F3  CALIBRAR", C["red_dim"], C["red"],    self.calibrar).pack(side="left", fill="both", expand=True, padx=1, pady=6)
        self._foot_btn(ftr, "F1  PAUSAR",   C["card"],   C["gray"],    self.toggle_pause).pack(side="left", fill="both", expand=True, padx=1, pady=6)
        self._foot_btn(ftr, "F2  FECHAR",   C["red"],    C["white"],   self.close_app).pack(side="left", fill="both", expand=True, padx=1, pady=6)

        self._switch_tab("macros")

    def _foot_btn(self, parent, text, bg, fg, cmd):
        f = tk.Frame(parent, bg=bg, cursor="hand2")
        tk.Label(f, text=text, bg=bg, fg=fg,
                 font=("Segoe UI", 10, "bold")).pack(expand=True)
        f.bind("<Button-1>", lambda e: cmd())
        for w in f.winfo_children():
            w.bind("<Button-1>", lambda e: cmd())
        return f

    def _switch_tab(self, name):
        for n, btn in self._tabs.items():
            if n == name:
                btn.configure(fg=C["red"], bg=C["bg"])
            else:
                btn.configure(fg=C["gray"], bg=C["bg2"])
        for frm in [self.frm_macros, self.frm_config,
                    self.frm_builder, self.frm_credits]:
            frm.pack_forget()
        {"macros": self.frm_macros, "config": self.frm_config,
         "builder": self.frm_builder, "credits": self.frm_credits}[name].pack(fill="both", expand=True)

    # ── Abas ─────────────────────────────────────────────────────────────────

    def _build_aba_macros(self):
        self.frm_macros = tk.Frame(self.content, bg=C["bg"])

        tk.Label(self.frm_macros,
                 text="Alterne os modos ou use o Botão Lateral (XButton1)",
                 bg=C["bg"], fg=C["gray"], font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 6))

        self.btn_m0 = self._mode_btn(self.frm_macros, "MODO 0  ·  TELEPORTE", True,  self.toggle_m0)
        self.btn_m1 = self._mode_btn(self.frm_macros, "MODO 1  ·  DARKBLADE", True,  self.toggle_m1)
        self.btn_m2 = self._mode_btn(self.frm_macros, "MODO 2  ·  SPAM  Z/X/C/F", True, self.toggle_m2)

    def _mode_btn(self, parent, text, active, cmd):
        color = C["red"] if active else C["gray2"]
        f = tk.Frame(parent, bg=color, pady=1)
        f.pack(fill="x", pady=4)
        inner = tk.Frame(f, bg=C["card"], cursor="hand2")
        inner.pack(fill="x", padx=1, pady=1)

        indicator = tk.Frame(inner, bg=color, width=4)
        indicator.pack(side="left", fill="y")

        lbl = tk.Label(inner, text=f"  {text}",
                       bg=C["card"], fg=C["white"],
                       font=("Segoe UI", 11, "bold"), pady=10, anchor="w")
        lbl.pack(side="left", fill="x", expand=True)

        status = tk.Label(inner, text="ON  ●" if active else "OFF  ○",
                          bg=C["card"], fg=color,
                          font=("Segoe UI", 10, "bold"), padx=10)
        status.pack(side="right")

        for w in (f, inner, lbl, status):
            w.bind("<Button-1>", lambda e: cmd())
        f._indicator = indicator
        f._status_lbl = status
        f._label = lbl
        f._inner = inner
        return f

    def _update_mode_btn(self, btn, text, active):
        color = C["red"] if active else C["gray2"]
        btn.configure(bg=color)
        btn._indicator.configure(bg=color)
        btn._inner.configure(bg=C["card"])
        btn._label.configure(text=f"  {text}", bg=C["card"])
        btn._status_lbl.configure(
            text="ON  ●" if active else "OFF  ○",
            fg=color, bg=C["card"])

    def _build_aba_config(self):
        self.frm_config = tk.Frame(self.content, bg=C["bg"])

        card = tk.Frame(self.frm_config, bg=C["card"], padx=14, pady=12)
        card.pack(fill="x", pady=(0, 8))

        tk.Label(card, text="MAPA DE TECLAS", bg=C["card"],
                 fg=C["red"], font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 8))

        self.var_ativ0  = tk.StringVar(value=self.teclaAtiv0)
        self.var_tp     = tk.StringVar(value=self.teclaTeleporte)
        self.var_comb0  = tk.StringVar(value=self.teclaComb0)
        self.var_ativ1  = tk.StringVar(value=self.teclaAtiv1)
        self.var_xb2    = tk.StringVar(value=self.teclaAtivXB2)
        self._cfg_row(card, "M0  Gatilho (tecla ativar)",  self.var_ativ0)
        self._cfg_row(card, "M0  Tecla Teleporte (envia)", self.var_tp)
        self._cfg_row(card, "M0  Combo após acerto",       self.var_comb0)
        self._cfg_row(card, "M1  Ativação (Darkblade)",     self.var_ativ1)
        self._cfg_row(card, "XB2  Primeira Tecla",         self.var_xb2)

        self._action_btn(self.frm_config, "APLICAR MAPA DE TECLAS",
                         C["red"], C["red_dark"], self.apply_keymap).pack(fill="x", pady=(4, 0))

    def _cfg_row(self, parent, label, var):
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x", pady=3)
        tk.Label(row, text=label, bg=C["card"], fg=C["gray"],
                 font=("Segoe UI", 10), width=26, anchor="w").pack(side="left")
        e = tk.Entry(row, textvariable=var, width=8,
                     bg=C["card2"], fg=C["white"],
                     insertbackground=C["red"],
                     relief="flat", font=("Segoe UI", 10))
        e.pack(side="right", ipady=4, padx=(0, 2))
        tk.Frame(row, bg=C["red"], width=2).pack(side="right", fill="y")

    def _action_btn(self, parent, text, bg, hover, cmd):
        f = tk.Frame(parent, bg=bg, cursor="hand2")
        lbl = tk.Label(f, text=text, bg=bg, fg=C["white"],
                       font=("Segoe UI", 10, "bold"), pady=8)
        lbl.pack()
        f.bind("<Button-1>", lambda e: cmd())
        lbl.bind("<Button-1>", lambda e: cmd())
        f.bind("<Enter>", lambda e: f.configure(bg=hover) or lbl.configure(bg=hover))
        f.bind("<Leave>", lambda e: f.configure(bg=bg) or lbl.configure(bg=bg))
        return f

    def _build_aba_builder(self):
        self.frm_builder = tk.Frame(self.content, bg=C["bg"])

        # Formulário
        card = tk.Frame(self.frm_builder, bg=C["card"], padx=12, pady=10)
        card.pack(fill="x", pady=(0, 6))

        tk.Label(card, text="CRIADOR DE MACRO",
                 bg=C["card"], fg=C["red"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 6))

        self._bld_entry(card, "Nome do Macro", "bld_name",    "Ex: Meu Spam")
        self._bld_entry(card, "Tecla Ativação", "bld_key",    "Ex: h")
        self._bld_entry(card, "Teclas (vírgula)", "bld_keys", "Ex: z,x,c")

        r3 = tk.Frame(card, bg=C["card"])
        r3.pack(fill="x", pady=3)
        tk.Label(r3, text="Repetições", bg=C["card"], fg=C["gray"],
                 font=("Segoe UI", 10), width=16, anchor="w").pack(side="left")
        self.bld_loops = tk.Entry(r3, width=5, bg=C["card2"], fg=C["white"],
                                  insertbackground=C["red"], relief="flat",
                                  font=("Segoe UI", 10))
        self.bld_loops.insert(0, "10")
        self.bld_loops.pack(side="left", ipady=4)
        tk.Label(r3, text="  Delay ms", bg=C["card"], fg=C["gray"],
                 font=("Segoe UI", 10)).pack(side="left", padx=(8, 0))
        self.bld_delay = tk.Entry(r3, width=5, bg=C["card2"], fg=C["white"],
                                  insertbackground=C["red"], relief="flat",
                                  font=("Segoe UI", 10))
        self.bld_delay.insert(0, "1")
        self.bld_delay.pack(side="left", ipady=4)

        # Pixel check
        r4 = tk.Frame(card, bg=C["card"])
        r4.pack(fill="x", pady=(8, 2))
        self.bld_pixel_var = tk.BooleanVar(value=False)
        chk = tk.Checkbutton(r4, text="  Verificação de Pixel (acerto)",
                             variable=self.bld_pixel_var,
                             bg=C["card"], fg=C["gray"],
                             activebackground=C["card"],
                             activeforeground=C["red"],
                             selectcolor=C["red_dim"],
                             font=("Segoe UI", 10),
                             command=self._toggle_pixel_fields)
        chk.pack(side="left")

        self.frm_pixel = tk.Frame(card, bg=C["card"])

        r5 = tk.Frame(self.frm_pixel, bg=C["card"])
        r5.pack(fill="x", pady=2)

        for lbl, attr, w in [("X", "bld_px", 5), ("Y", "bld_py", 5), ("Tol", "bld_ptol", 4)]:
            tk.Label(r5, text=f" {lbl}", bg=C["card"], fg=C["gray"],
                     font=("Segoe UI", 10)).pack(side="left")
            e = tk.Entry(r5, width=w, bg=C["card2"], fg=C["white"],
                         insertbackground=C["red"], relief="flat", font=("Segoe UI", 10))
            e.pack(side="left", ipady=3, padx=(2, 4))
            setattr(self, attr, e)

        cal = tk.Label(r5, text="📍 Calibrar", bg=C["red"], fg=C["white"],
                       font=("Segoe UI", 9, "bold"), padx=8, pady=4, cursor="hand2")
        cal.pack(side="left")
        cal.bind("<Button-1>", lambda e: self._calibrar_custom())

        self.bld_color_lbl = tk.Label(self.frm_pixel,
                                      text="Cor capturada: N/A",
                                      bg=C["card"], fg=C["gray"],
                                      font=("Segoe UI", 9))
        self.bld_color_lbl.pack(anchor="w", pady=(2, 0))
        self._bld_pixel_color = None
        self._toggle_pixel_fields()

        # Botões de ação
        r6 = tk.Frame(card, bg=C["card"])
        r6.pack(fill="x", pady=(10, 0))
        self.bld_save_btn = self._action_btn(r6, "SALVAR MACRO", C["red"], C["red_dark"], self._save_custom_macro)
        self.bld_save_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._action_btn(r6, "LIMPAR", C["gray2"], C["gray"], self._clear_builder).pack(side="right")

        # Lista de macros
        tk.Label(self.frm_builder, text="MACROS CRIADOS",
                 bg=C["bg"], fg=C["gray"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(4, 2))

        self.bld_list_canvas = tk.Canvas(self.frm_builder, bg=C["bg"],
                                          highlightthickness=0, height=140)
        self.bld_list_canvas.pack(fill="x")
        self.bld_list_frame = tk.Frame(self.bld_list_canvas, bg=C["bg"])
        self.bld_list_canvas.create_window((0, 0), window=self.bld_list_frame, anchor="nw")
        self.bld_list_frame.bind("<Configure>",
            lambda e: self.bld_list_canvas.configure(
                scrollregion=self.bld_list_canvas.bbox("all")))
        sb = tk.Scrollbar(self.frm_builder, orient="vertical",
                          command=self.bld_list_canvas.yview)
        self.bld_list_canvas.configure(yscrollcommand=sb.set)

        self._refresh_macro_list()

    def _bld_entry(self, parent, label, attr, placeholder):
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x", pady=3)
        tk.Label(row, text=label, bg=C["card"], fg=C["gray"],
                 font=("Segoe UI", 10), width=16, anchor="w").pack(side="left")
        e = tk.Entry(row, bg=C["card2"], fg=C["white"],
                     insertbackground=C["red"], relief="flat",
                     font=("Segoe UI", 10))
        e.pack(side="right", fill="x", expand=True, ipady=4, padx=(0, 2))
        tk.Frame(row, bg=C["red"], width=2).pack(side="right", fill="y")
        setattr(self, attr, e)

    def _build_aba_credits(self):
        self.frm_credits = tk.Frame(self.content, bg=C["bg"])
        tk.Frame(self.frm_credits, bg=C["red"], height=3).pack(fill="x", pady=(30, 0))
        tk.Label(self.frm_credits, text="V ENGINE",
                 bg=C["bg"], fg=C["red"],
                 font=("Segoe UI", 28, "bold")).pack(pady=(12, 0))
        tk.Label(self.frm_credits, text="SOFTWARE DESENVOLVIDO POR",
                 bg=C["bg"], fg=C["gray"],
                 font=("Segoe UI", 10)).pack()
        tk.Label(self.frm_credits, text="VPerkas",
                 bg=C["bg"], fg=C["white"],
                 font=("Segoe UI", 18, "bold")).pack(pady=(6, 0))
        tk.Label(self.frm_credits, text="Todos os direitos reservados  ©  2026",
                 bg=C["bg"], fg=C["gray2"],
                 font=("Segoe UI", 9)).pack(pady=(20, 0))

    # ── Builder helpers ───────────────────────────────────────────────────────

    def _toggle_pixel_fields(self):
        if self.bld_pixel_var.get():
            self.frm_pixel.pack(fill="x", after=self.bld_pixel_var._root())
        else:
            self.frm_pixel.pack_forget()

    def _calibrar_custom(self):
        self.set_status("Mova o cursor...  2s", C["yellow"])
        def _do():
            time.sleep(2)
            x, y = pyautogui.position()
            pix = pyautogui.pixel(x, y)
            self._bld_pixel_color = pix
            self.bld_px.delete(0, "end"); self.bld_px.insert(0, str(x))
            self.bld_py.delete(0, "end"); self.bld_py.insert(0, str(y))
            hex_c = f"#{pix[0]:02x}{pix[1]:02x}{pix[2]:02x}"
            self.bld_color_lbl.configure(text=f"Cor capturada: {hex_c}  {pix[:3]}",
                                          fg=hex_c if pix[0]+pix[1]+pix[2] > 60 else C["white"])
            self.set_status("● ATIVO", C["red"])
        threading.Thread(target=_do, daemon=True).start()

    def _save_custom_macro(self):
        name    = self.bld_name.get().strip()
        act_key = self.bld_key.get().strip().lower()
        keys    = [k.strip().lower() for k in self.bld_keys.get().split(",") if k.strip()]
        try:    loops = int(self.bld_loops.get().strip() or "10")
        except: loops = 10
        try:    delay_ms = int(self.bld_delay.get().strip() or "1")
        except: delay_ms = 1

        if not name or not act_key or not keys:
            self.set_status("PREENCHA OS CAMPOS", C["yellow"], reset=True)
            return

        pixel_data = None
        if self.bld_pixel_var.get():
            try:
                px   = int(self.bld_px.get())
                py   = int(self.bld_py.get())
                ptol = int(self.bld_ptol.get() or "40")
                pc   = list(self._bld_pixel_color[:3]) if self._bld_pixel_color else [62, 62, 62]
            except Exception:
                self.set_status("CALIBRE O PIXEL PRIMEIRO", C["yellow"], reset=True)
                return
            pixel_data = {"x": px, "y": py, "color": pc, "tolerance": ptol}

        macro = {"name": name, "activation_key": act_key, "keys": keys,
                 "loops": loops, "delay_ms": delay_ms,
                 "pixel_check": pixel_data, "enabled": True}

        if self._editing_index is not None:
            self.custom_macros[self._editing_index] = macro
            self._editing_index = None
        else:
            self.custom_macros.append(macro)

        self.save_config()
        self._refresh_macro_list()
        self._clear_builder()
        self.set_status("MACRO SALVO", C["green"], reset=True)

    def _clear_builder(self):
        self._editing_index = None
        for attr in ("bld_name", "bld_key", "bld_keys", "bld_loops", "bld_delay",
                     "bld_px", "bld_py", "bld_ptol"):
            getattr(self, attr).delete(0, "end")
        self.bld_pixel_var.set(False)
        self._bld_pixel_color = None
        self.bld_color_lbl.configure(text="Cor capturada: N/A", fg=C["gray"])
        self._toggle_pixel_fields()

    def _edit_macro(self, idx):
        m = self.custom_macros[idx]
        self._editing_index = idx
        self.bld_name.delete(0, "end"); self.bld_name.insert(0, m["name"])
        self.bld_key.delete(0, "end");  self.bld_key.insert(0, m["activation_key"])
        self.bld_keys.delete(0, "end"); self.bld_keys.insert(0, ", ".join(m["keys"]))
        self.bld_loops.delete(0, "end"); self.bld_loops.insert(0, str(m["loops"]))
        self.bld_delay.delete(0, "end"); self.bld_delay.insert(0, str(m["delay_ms"]))
        if m["pixel_check"]:
            pc = m["pixel_check"]
            self.bld_pixel_var.set(True)
            self.bld_px.delete(0, "end"); self.bld_px.insert(0, str(pc["x"]))
            self.bld_py.delete(0, "end"); self.bld_py.insert(0, str(pc["y"]))
            self.bld_ptol.delete(0, "end"); self.bld_ptol.insert(0, str(pc["tolerance"]))
            self._bld_pixel_color = tuple(pc["color"])
        self._toggle_pixel_fields()
        self._switch_tab("builder")

    def _toggle_custom_macro(self, idx):
        self.custom_macros[idx]["enabled"] = not self.custom_macros[idx]["enabled"]
        self.save_config()
        self._refresh_macro_list()

    def _delete_macro(self, idx):
        self.custom_macros.pop(idx)
        if self._editing_index == idx:
            self._clear_builder()
        self.save_config()
        self._refresh_macro_list()

    def _refresh_macro_list(self):
        for w in self.bld_list_frame.winfo_children():
            w.destroy()

        if not self.custom_macros:
            tk.Label(self.bld_list_frame,
                     text="Nenhum macro criado ainda.",
                     bg=C["bg"], fg=C["gray2"],
                     font=("Segoe UI", 10)).pack(pady=10)
            return

        for i, m in enumerate(self.custom_macros):
            row = tk.Frame(self.bld_list_frame, bg=C["card"], pady=0)
            row.pack(fill="x", pady=3)

            ind_color = C["red"] if m["enabled"] else C["gray2"]
            tk.Frame(row, bg=ind_color, width=4).pack(side="left", fill="y")

            info = tk.Frame(row, bg=C["card"])
            info.pack(side="left", fill="x", expand=True, padx=8, pady=6)

            pixel_tag = "  🎯" if m["pixel_check"] else ""
            tk.Label(info, text=f"{m['name']}{pixel_tag}",
                     bg=C["card"], fg=C["white"] if m["enabled"] else C["gray"],
                     font=("Segoe UI", 11, "bold")).pack(anchor="w")
            tk.Label(info, text=f"[{m['activation_key'].upper()}] → {', '.join(m['keys'])}  ×{m['loops']}",
                     bg=C["card"], fg=C["gray"],
                     font=("Segoe UI", 9)).pack(anchor="w")

            btns = tk.Frame(row, bg=C["card"])
            btns.pack(side="right", padx=6)

            for text, bg, cb in [
                ("ON" if m["enabled"] else "OFF", C["red"] if m["enabled"] else C["gray2"],
                 lambda i=i: self._toggle_custom_macro(i)),
                ("✏", C["blue"],   lambda i=i: self._edit_macro(i)),
                ("✖", C["red_dark"], lambda i=i: self._delete_macro(i)),
            ]:
                b = tk.Label(btns, text=text, bg=bg, fg=C["white"],
                             font=("Segoe UI", 9, "bold"),
                             padx=8, pady=4, cursor="hand2")
                b.pack(side="left", padx=2)
                b.bind("<Button-1>", lambda e, f=cb: f())

    # ── Mini Windows ─────────────────────────────────────────────────────────

    def create_mini_windows(self):
        self.mini_win = tk.Toplevel(self)
        self.mini_win.overrideredirect(True)
        self.mini_win.attributes("-topmost", True)
        self.mini_win.configure(bg=C["bg"])
        self.mini_win.geometry("130x30+20+20")
        tk.Frame(self.mini_win, bg=C["red"], height=2).pack(fill="x")
        self.mini_lbl = tk.Label(self.mini_win, text="SPAM  ON",
                                 font=("Segoe UI", 10, "bold"),
                                 fg=C["red"], bg=C["bg"])
        self.mini_lbl.pack(expand=True, fill="both")
        self.mini_win.withdraw()

        self.mini_vp = tk.Toplevel(self)
        self.mini_vp.overrideredirect(True)
        self.mini_vp.attributes("-topmost", True)
        self.mini_vp.configure(bg=C["bg"])
        self.mini_vp.geometry("44x30+155+20")
        lbl = tk.Label(self.mini_vp, text="V", font=("Segoe UI", 14, "bold"),
                       fg=C["red"], bg=C["bg"], cursor="hand2")
        lbl.pack(expand=True, fill="both")
        lbl.bind("<Button-1>", lambda e: self.restore_from_mini())
        self.mini_vp.withdraw()

    def _move_start(self, e): self._dx, self._dy = e.x, e.y
    def _move_do(self, e):
        self.geometry(f"+{self.winfo_x()+e.x-self._dx}+{self.winfo_y()+e.y-self._dy}")

    def minimize_to_mini(self):
        self.withdraw(); self.mini_win.deiconify(); self.mini_vp.deiconify()

    def restore_from_mini(self):
        self.mini_win.withdraw(); self.mini_vp.withdraw(); self.deiconify()

    # ── Ações ─────────────────────────────────────────────────────────────────

    def toggle_m0(self):
        self.modo0_ativo = not self.modo0_ativo
        self._update_mode_btn(self.btn_m0, "MODO 0  ·  TELEPORTE", self.modo0_ativo)

    def toggle_m1(self):
        self.modo1_ativo = not self.modo1_ativo
        self._update_mode_btn(self.btn_m1, "MODO 1  ·  DARKBLADE", self.modo1_ativo)

    def toggle_m2(self):
        self.modo2_ativo = not self.modo2_ativo
        self._update_mode_btn(self.btn_m2, "MODO 2  ·  SPAM  Z/X/C/F", self.modo2_ativo)
        self.mini_lbl.configure(
            text="SPAM  ON" if self.modo2_ativo else "SPAM  OFF",
            fg=C["red"] if self.modo2_ativo else C["gray"])

    def apply_keymap(self):
        self.teclaAtiv0     = self.var_ativ0.get().strip().lower()
        self.teclaTeleporte = self.var_tp.get().strip().lower()
        self.teclaComb0     = self.var_comb0.get().strip().lower()
        self.teclaAtiv1     = self.var_ativ1.get().strip().lower()
        self.teclaAtivXB2   = self.var_xb2.get().strip().lower()
        self.save_config()
        self.set_status("TECLAS APLICADAS", C["green"], reset=True)

    def calibrar(self):
        x, y = pyautogui.position()
        pix = pyautogui.pixel(x, y)
        self.tpSuccessColor = pix[:3]
        self.checkX, self.checkY = x, y
        self.calibrated = True
        self.save_config()
        hex_c = f"#{pix[0]:02x}{pix[1]:02x}{pix[2]:02x}"
        self.set_status(f"CALIBRADO  {hex_c}", C["yellow"], reset=True)

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        if self.is_paused:
            self.set_status("⏸  PAUSADO", C["yellow"])
        else:
            self.set_status("●  ATIVO", C["red"])

    def set_status(self, text, color, reset=False):
        self.status_lbl.configure(text=text, fg=color)
        self._status_frame.configure(bg=C["red_dim"] if color == C["red"] else C["bg2"])
        self.status_lbl.configure(bg=self._status_frame.cget("bg"))
        if reset:
            self.after(1500, lambda: (
                self.status_lbl.configure(text="●  ATIVO", fg=C["red"]),
                self._status_frame.configure(bg=C["red_dim"]),
                self.status_lbl.configure(bg=C["red_dim"])
            ))

    def close_app(self):
        self.mini_win.destroy(); self.mini_vp.destroy()
        self.destroy(); os._exit(0)

    # ── Macros ────────────────────────────────────────────────────────────────

    def _run(self, fn):
        if not _exec_lock.acquire(blocking=False):
            return
        def _wrapped():
            try:    fn()
            finally: _exec_lock.release()
        threading.Thread(target=_wrapped, daemon=True).start()

    def macro_modo0(self):
        """Modo 0 - Teleporte: igual ao AHK.
        - Envia 'teclaTeleporte' 6x
        - Aguarda 80ms
        - Checa pixel; SE bater: envia combo. SE nao calibrado: nao envia.
        """
        if not self.modo0_ativo or self.is_paused:
            return
        def _exec():
            # Envia a tecla do jogo (teleporte) 6 vezes
            for _ in range(6):
                pydirectinput.keyDown(self.teclaTeleporte)
                pydirectinput.keyUp(self.teclaTeleporte)
            time.sleep(0.08)

            # Se nao calibrou, nao tenta enviar combo
            if not self.calibrated or self.tpSuccessColor is None:
                self.after(0, lambda: self.set_status(
                    "CALIBRE O PIXEL (F3)", C["yellow"], reset=True))
                return

            try:
                pix = pyautogui.pixel(self.checkX, self.checkY)
                r, g, b = pix[0], pix[1], pix[2]
                tr, tg, tb = self.tpSuccessColor[0], self.tpSuccessColor[1], self.tpSuccessColor[2]
                # Verifica se a cor atual bate com a cor calibrada (tolerancia 10)
                if abs(r - tr) <= 1 and abs(g - tg) <= 1 and abs(b - tb) <= 1:
                    for _ in range(10):
                        pydirectinput.keyDown(self.teclaComb0)
                        time.sleep(0.001)
                        pydirectinput.keyUp(self.teclaComb0)
                        time.sleep(0.001)
                # Cor nao bateu = teleporte nao acertou, nao envia combo
            except Exception:
                pass
        self._run(_exec)

    def macro_modo1(self):
        if not self.modo1_ativo or self.is_paused: return
        def _exec():
            for _ in range(50):
                pydirectinput.keyDown("x"); pydirectinput.keyDown("z")
                pydirectinput.keyUp("x");   pydirectinput.keyUp("z")
        self._run(_exec)

    def macro_spam(self, k):
        if not self.modo2_ativo or self.is_paused: return
        def _exec():
            for _ in range(10):
                pydirectinput.keyDown(k); time.sleep(0.001)
                pydirectinput.keyUp(k);   time.sleep(0.001)
        self._run(_exec)

    def macro_xbutton2(self):
        if self.is_paused: return
        def _exec():
            pydirectinput.keyDown(self.teclaAtivXB2); pydirectinput.keyUp(self.teclaAtivXB2)
            time.sleep(0.1)
            pydirectinput.keyDown("1"); pydirectinput.keyUp("1")
            pydirectinput.keyDown("c"); pydirectinput.keyUp("c")
        self._run(_exec)

    def macro_custom(self, m):
        if not m["enabled"] or self.is_paused: return
        def _exec():
            if m["pixel_check"]:
                pc = m["pixel_check"]
                try:
                    pix = pyautogui.pixel(pc["x"], pc["y"])
                    if not all(abs(a-b) <= pc["tolerance"] for a, b in zip(pix, pc["color"])):
                        return
                except Exception:
                    return
            delay = m["delay_ms"] / 1000.0
            for k in m["keys"]:
                for _ in range(m["loops"]):
                    pydirectinput.keyDown(k); time.sleep(delay)
                    pydirectinput.keyUp(k);   time.sleep(delay)
        self._run(_exec)

    # ── Listeners ─────────────────────────────────────────────────────────────

    def start_listeners(self):
        def on_press(key):
            if _exec_lock.locked(): return
            try:
                k = key.char.lower() if hasattr(key, "char") and key.char else None
            except Exception:
                k = None

            if   key == keyboard.Key.f1: self.after(0, self.toggle_pause)
            elif key == keyboard.Key.f2: self.after(0, self.close_app)
            elif key == keyboard.Key.f3: self.after(0, self.calibrar)
            elif k == "m":               self.after(0, self.toggle_m2)
            elif k == self.teclaAtiv0:   self.macro_modo0()
            elif k == self.teclaAtiv1:   self.macro_modo1()
            elif k in ("z", "x", "c", "f"):
                self.macro_spam(k)
            elif k:
                for m in self.custom_macros:
                    if m["enabled"] and k == m["activation_key"]:
                        self.macro_custom(m)
                        break

        def on_click(x, y, btn, pressed):
            if not pressed or _exec_lock.locked(): return
            if btn == mouse.Button.x2:  self.macro_xbutton2()
            elif btn == mouse.Button.x1: self.after(0, self.toggle_m2)

        kb = keyboard.Listener(on_press=on_press)
        kb.daemon = True; kb.start()
        ms = mouse.Listener(on_click=on_click)
        ms.daemon = True; ms.start()


if __name__ == "__main__":
    app = VEngineApp()
    app.mainloop()
