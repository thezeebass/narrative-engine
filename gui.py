"""
gui.py — question-driven wizard for the Narrative Engine (tkinter, stdlib only).

Run:  python gui.py
Flow: Format -> Genre/Skeleton -> Tone/Stakes -> Characters -> Environments
      -> Props -> Generate (beat sheet / scaffold / save)
"""
import json
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from narrative_engine.core import (lint, load_skeletons, load_formats, expand_format, Severity)
from narrative_engine.pipeline import load_story_dict, render_beat_sheet

PKG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "narrative_engine")
VOGLER = ["HERO", "MENTOR", "SHADOW", "HERALD", "THRESHOLD_GUARDIAN", "SHAPESHIFTER", "TRICKSTER", "ALLY"]
PEARSON = ["INNOCENT", "ORPHAN", "HERO", "CAREGIVER", "EXPLORER", "REBEL", "LOVER",
           "CREATOR", "JESTER", "SAGE", "MAGICIAN", "RULER"]
CHRONOTOPES = ["HOME", "ROAD", "THRESHOLD", "ENCLOSURE", "MEETING", "LABYRINTH", "FRONTIER"]
PRESSURES = ["CONTAINED", "ESCALATING", "EXPOSED", "COLLAPSING"]
ARCS = ["POSITIVE", "FLAT", "DISILLUSIONMENT", "FALL", "CORRUPTION"]
CHARGES = ["LOW", "MEDIUM", "HIGH"]


class Wizard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Narrative Engine — Story Wizard")
        self.geometry("860x640")
        self.skeletons = load_skeletons(os.path.join(PKG, "skeletons"))
        self.formats = load_formats(os.path.join(PKG, "formats"))
        self.data = {"characters": [], "environments": [], "props": []}
        self.page = 0
        self.frames = []
        container = ttk.Frame(self)
        container.pack(fill="both", expand=True, padx=10, pady=10)
        self.body = ttk.Frame(container)
        self.body.pack(fill="both", expand=True)
        nav = ttk.Frame(container)
        nav.pack(fill="x", pady=(8, 0))
        self.back_btn = ttk.Button(nav, text="<- Back", command=self.prev)
        self.next_btn = ttk.Button(nav, text="Next ->", command=self.next)
        self.back_btn.pack(side="left")
        self.next_btn.pack(side="right")
        self.build_pages()
        self.show(0)

    # ------------------------------------------------------------------ pages
    def build_pages(self):
        self.frames = [self._page_format(), self._page_genre(), self._page_tone(),
                       self._page_characters(), self._page_envs(), self._page_props(),
                       self._page_generate()]

    def show(self, i):
        self.page = i
        for f in self.frames:
            f.pack_forget()
        self.frames[i].pack(fill="both", expand=True)
        self.back_btn.config(state="normal" if i else "disabled")
        self.next_btn.config(text="Next ->" if i < len(self.frames) - 1 else "Generate")

    def prev(self):
        self.show(max(0, self.page - 1))

    def next(self):
        if self.page < len(self.frames) - 1:
            self.show(self.page + 1)
        else:
            self.run_engine()

    def _page(self, title, subtitle):
        f = ttk.Frame(self.body)
        ttk.Label(f, text=title, font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(f, text=subtitle, foreground="#555").pack(anchor="w", pady=(0, 10))
        return f

    def _page_format(self):
        f = self._page("1. Format", "What shape is the story? The engine expands or contracts to fit.")
        self.fmt_var = tk.StringVar(value="film")
        for fid in ["film", "limited_series", "tv_series", "animation", "video_game"]:
            name = self.formats[fid].get("name", fid)
            ttk.Radiobutton(f, text=name, value=fid, variable=self.fmt_var,
                            command=self._fmt_changed).pack(anchor="w")
        self.fmt_opts = ttk.Frame(f)
        self.fmt_opts.pack(anchor="w", pady=8)
        self.ep_var = tk.IntVar(value=6)
        self.anim_base = tk.StringVar(value="film")
        self.game_branch = tk.BooleanVar(value=True)
        self._fmt_changed()
        return f

    def _fmt_changed(self):
        for w in self.fmt_opts.winfo_children():
            w.destroy()
        fid = self.fmt_var.get()
        pack = self.formats.get(fid, {})
        if fid in ("limited_series", "tv_series"):
            lo, hi = pack.get("episodes", [1, 1])
            ttk.Label(self.fmt_opts, text=f"Episodes ({lo}-{hi}):").pack(side="left")
            tk.Scale(self.fmt_opts, from_=lo, to=hi, orient="horizontal",
                     variable=self.ep_var, length=180).pack(side="left")
        if fid == "animation":
            ttk.Label(self.fmt_opts, text="Based on:").pack(side="left")
            ttk.Combobox(self.fmt_opts, textvariable=self.anim_base, width=12,
                         values=["film", "limited_series"], state="readonly").pack(side="left")
        if fid == "video_game":
            ttk.Checkbutton(self.fmt_opts, text="Branching narrative (player choices)",
                            variable=self.game_branch).pack(side="left")

    def _page_genre(self):
        f = self._page("2. Genre & Skeleton", "Genre is a promise; the skeleton is the spine.")
        row = ttk.Frame(f); row.pack(anchor="w", pady=4)
        ttk.Label(row, text="Genre pack:").pack(side="left")
        packs = sorted(os.path.splitext(x)[0] for x in os.listdir(os.path.join(PKG, "genre_packs")))
        self.genre_var = tk.StringVar(value="thriller")
        ttk.Combobox(row, textvariable=self.genre_var, values=packs, width=18,
                     state="readonly").pack(side="left", padx=6)
        row2 = ttk.Frame(f); row2.pack(anchor="w", pady=4)
        ttk.Label(row2, text="Skeleton:").pack(side="left")
        self.skel_var = tk.StringVar(value="three_act.v0")
        ttk.Combobox(row2, textvariable=self.skel_var, width=22, state="readonly",
                     values=sorted(self.skeletons)).pack(side="left", padx=6)
        self.nonlinear_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="Non-linear telling (flashbacks / flashforwards)",
                        variable=self.nonlinear_var).pack(anchor="w", pady=4)
        self.skel_info = ttk.Label(f, text="", foreground="#555", wraplength=760)
        self.skel_info.pack(anchor="w", pady=6)
        def info(*_):
            s = self.skeletons.get(self.skel_var.get())
            self.skel_info.config(text=(s.philosophy + " | invariants: " + ", ".join(s.invariants)) if s else "")
        self.skel_var.trace_add("write", info)
        info()
        return f

    def _page_tone(self):
        f = self._page("3. Tone & Stakes", "What does it feel like, and what can be lost?")
        self.tone_var = tk.StringVar()
        self.stakes_var = tk.StringVar()
        for label, var in [("Tone (e.g. grounded neo-noir, warm, clinical):", self.tone_var),
                           ("Stakes (what is lost either way?):", self.stakes_var)]:
            ttk.Label(f, text=label).pack(anchor="w")
            ttk.Entry(f, textvariable=var, width=70).pack(anchor="w", pady=(2, 10))
        return f

    def _page_characters(self):
        f = self._page("4. Characters", "Add the cast. Pick a plot function (Vogler), a drive (Pearson), and an arc.")
        top = ttk.Frame(f); top.pack(fill="x")
        self.char_list = tk.Listbox(top, height=6, width=40)
        self.char_list.pack(side="left")
        form = ttk.Frame(top); form.pack(side="left", padx=10, fill="x", expand=True)
        self.c_vars = {}
        fields = [("name", "Name:"), ("vogler", "Vogler role:"), ("pearson", "Pearson drive:"),
                  ("arc", "Arc type:"), ("want", "Want:"), ("need", "Need:"),
                  ("lie", "Lie:"), ("truth", "Truth:")]
        combos = {"vogler": VOGLER, "pearson": PEARSON, "arc": ARCS}
        for i, (key, label) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w")
            if key in combos:
                v = tk.StringVar(value=combos[key][0])
                ttk.Combobox(form, textvariable=v, values=combos[key], width=32,
                             state="readonly").grid(row=i, column=1, sticky="w")
            else:
                v = tk.StringVar()
                ttk.Entry(form, textvariable=v, width=35).grid(row=i, column=1, sticky="w")
            self.c_vars[key] = v
        ttk.Button(form, text="Add character", command=self._add_char).grid(row=len(fields), column=1, sticky="w", pady=4)
        row = ttk.Frame(f); row.pack(anchor="w", pady=6)
        ttk.Label(row, text="Protagonist:").pack(side="left")
        self.protag_var = tk.StringVar()
        self.protag_menu = ttk.Combobox(row, textvariable=self.protag_var, values=[], width=24, state="readonly")
        self.protag_menu.pack(side="left", padx=6)
        ttk.Button(row, text="Remove selected", command=self._del_char).pack(side="left", padx=6)
        return f

    def _add_char(self):
        c = {k: v.get().strip() for k, v in self.c_vars.items()}
        if not c["name"]:
            messagebox.showwarning("Wizard", "Name required")
            return
        c["id"] = "char_" + c["name"].lower().replace(" ", "_")
        self.data["characters"].append(c)
        self.char_list.insert("end", f'{c["name"]} [{c["vogler"]}/{c["arc"]}]')
        self.protag_menu.config(values=[x["name"] for x in self.data["characters"]])
        if len(self.data["characters"]) == 1:
            self.protag_var.set(c["name"])

    def _del_char(self):
        sel = self.char_list.curselection()
        if sel:
            self.char_list.delete(sel[0])
            del self.data["characters"][sel[0]]
            self.protag_menu.config(values=[x["name"] for x in self.data["characters"]])

    def _page_envs(self):
        f = self._page("5. Environments", "Locations are constraint-bearing: chronotope, affordances, pressure.")
        top = ttk.Frame(f); top.pack(fill="x")
        self.env_list = tk.Listbox(top, height=5, width=40); self.env_list.pack(side="left")
        form = ttk.Frame(top); form.pack(side="left", padx=10)
        self.e_vars = {}
        for i, (key, label, vals) in enumerate([("name", "Name:", None),
                                                ("chronotope", "Chronotope:", CHRONOTOPES),
                                                ("pressure", "Pressure:", PRESSURES),
                                                ("register", "Register:", ["ordinary_world", "special_world"])]):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w")
            if vals:
                v = tk.StringVar(value=vals[0])
                ttk.Combobox(form, textvariable=v, values=vals, width=18, state="readonly").grid(row=i, column=1)
            else:
                v = tk.StringVar()
                ttk.Entry(form, textvariable=v, width=21).grid(row=i, column=1)
            self.e_vars[key] = v
        ttk.Label(form, text="Affordances (comma-sep):").grid(row=4, column=0, sticky="w")
        self.e_aff = tk.StringVar()
        ttk.Entry(form, textvariable=self.e_aff, width=21).grid(row=4, column=1)
        ttk.Button(form, text="Add environment", command=self._add_env).grid(row=5, column=1, sticky="w", pady=4)
        return f

    def _add_env(self):
        e = {k: v.get().strip() for k, v in self.e_vars.items()}
        if not e["name"]:
            return
        e["id"] = "env_" + e["name"].lower().replace(" ", "_")
        e["affordances"] = [a.strip() for a in self.e_aff.get().split(",") if a.strip()]
        self.data["environments"].append(e)
        self.env_list.insert("end", f'{e["name"]} [{e["chronotope"]}]')

    def _page_props(self):
        f = self._page("6. Props", "Charged props must be planted and paid off (linter R1).")
        top = ttk.Frame(f); top.pack(fill="x")
        self.prop_list = tk.Listbox(top, height=5, width=40); self.prop_list.pack(side="left")
        form = ttk.Frame(top); form.pack(side="left", padx=10)
        self.p_vars = {}
        for i, (key, label, vals) in enumerate([("name", "Name:", None), ("charge", "Charge:", CHARGES)]):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w")
            if vals:
                v = tk.StringVar(value=vals[1])
                ttk.Combobox(form, textvariable=v, values=vals, width=12, state="readonly").grid(row=i, column=1)
            else:
                v = tk.StringVar()
                ttk.Entry(form, textvariable=v, width=15).grid(row=i, column=1)
            self.p_vars[key] = v
        ttk.Button(form, text="Add prop", command=self._add_prop).grid(row=2, column=1, sticky="w", pady=4)
        return f

    def _add_prop(self):
        pr = {k: v.get().strip() for k, v in self.p_vars.items()}
        if not pr["name"]:
            return
        pr["id"] = "prop_" + pr["name"].lower().replace(" ", "_")
        self.data["props"].append(pr)
        self.prop_list.insert("end", f'{pr["name"]} [{pr["charge"]}]')

    # ------------------------------------------------------------------ generate
    def _page_generate(self):
        f = self._page("7. Generate", "Produce the beat sheet, or expand the format scaffold (series/seasons).")
        row = ttk.Frame(f); row.pack(anchor="w", pady=4)
        ttk.Button(row, text="Generate narrative (auto slot-fill)", command=lambda: self.run_engine(scaffold=False)).pack(side="left", padx=4)
        ttk.Button(row, text="Expand format scaffold", command=lambda: self.run_engine(scaffold=True)).pack(side="left", padx=4)
        ttk.Button(row, text="Save StoryInput JSON", command=self.save_json).pack(side="left", padx=4)
        ttk.Button(row, text="Export output .md", command=self.export_md).pack(side="left", padx=4)
        ttk.Label(row, text="Adapter:").pack(side="left", padx=(12, 2))
        self.adapter_var = tk.StringVar(value="template")
        ttk.Combobox(row, textvariable=self.adapter_var, width=9, state="readonly",
                     values=["template", "llm"]).pack(side="left")
        ttk.Button(row, text="Generate prose (Stage 7+8)",
                   command=self.run_prose).pack(side="left", padx=4)
        ttk.Button(row, text="Open Writers' Room (browser)",
                   command=self.open_room).pack(side="left", padx=4)
        self.output = scrolledtext.ScrolledText(f, wrap="word", font=("Consolas", 9))
        self.output.pack(fill="both", expand=True, pady=6)
        return f

    def collect(self):
        fmt = self.fmt_var.get()
        if fmt == "animation":
            fmt = self.anim_base.get()   # animation inherits its base format
        protag_name = self.protag_var.get()
        protag_id = next((c["id"] for c in self.data["characters"] if c["name"] == protag_name), None)
        return {
            "story": {
                "id": "wizard1",
                "title": "Untitled (wizard)",
                "genre": self.genre_var.get(), "tone": self.tone_var.get(),
                "stakes": self.stakes_var.get(),
                "skeleton_id": self.skel_var.get(),
                "protagonist_id": protag_id,
                "nonlinear": self.nonlinear_var.get(),
                "format_id": fmt, "episode_count": self.ep_var.get(),
                "characters": {c["id"]: {"name": c["name"],
                    "vogler": [{"role": c["vogler"]}], "pearson": [c["pearson"]],
                    "arc": {"type": c["arc"], "want": c["want"], "need": c["need"],
                            "lie": c["lie"], "truth": c["truth"], "checkpoints": []}}
                    for c in self.data["characters"]},
                "environments": {e["id"]: e for e in self.data["environments"]},
                "props": {pr["id"]: pr for pr in self.data["props"]},
            },
            "graph": {"nodes": [], "causal": []},
        }

    def run_engine(self, scaffold=False):
        spec = self.collect()
        try:
            if scaffold:
                from narrative_engine.core import StoryInput, Character, Arc, TimeRangedRole, ArcType
                story = StoryInput(id=spec["story"]["id"], title=spec["story"]["title"],
                                   genre=spec["story"]["genre"], tone=spec["story"]["tone"],
                                   skeleton_id=spec["story"]["skeleton_id"],
                                   protagonist_id=spec["story"]["protagonist_id"],
                                   format_id=spec["story"]["format_id"],
                                   episode_count=spec["story"]["episode_count"])
                for cid, c in spec["story"]["characters"].items():
                    story.characters[cid] = Character(cid, c["name"],
                        vogler=[TimeRangedRole(r["role"]) for r in c.get("vogler", [])],
                        pearson=c.get("pearson", []),
                        arc=Arc(type=ArcType[c["arc"]["type"]], want=c["arc"].get("want", ""),
                                need=c["arc"].get("need", ""), lie=c["arc"].get("lie", ""),
                                truth=c["arc"].get("truth", "")))
                graph, n_ep = expand_format(story, self.formats, self.skeletons)
                issues = lint(graph, story, self.skeletons, self.formats)
                lines = [f"FORMAT SCAFFOLD: {story.format_id} -> {n_ep} episode(s), {len(graph.nodes)} nodes", ""]
                cps = next((c.arc.checkpoints for c in story.characters.values() if c.arc and c.arc.checkpoints), [])
                for cp in cps:
                    lines.append(f"  season thread: {cp.beat} -> {cp.state}")
                lines += ["", "lint: " + (f"{len(issues)} issue(s) (expected: scaffold TBDs until Stage 2 slot-fill)"
                                           if issues else "clean")]
                for i in issues[:10]:
                    lines.append(f"  [{i.severity.value}] {i.rule} {i.message}")
                self._show("\n".join(lines))
            else:
                if not spec["graph"]["nodes"]:
                    from narrative_engine.generator import generate_story
                    graph, story = generate_story(spec["story"], self.skeletons, self.formats)
                else:
                    graph, story = load_story_dict(spec)
                issues = lint(graph, story, self.skeletons, self.formats)
                self._show(render_beat_sheet(graph, story, issues, self.skeletons))
        except Exception as e:  # noqa
            messagebox.showerror("Engine error", str(e))

    def run_prose(self):
        """Stage 7+8: generate (or load) the graph, apply discourse defaults, render prose."""
        from narrative_engine.generator import generate_story
        from narrative_engine.pipeline import render_prose
        spec = self.collect()
        try:
            if not spec["graph"]["nodes"]:
                graph, story = generate_story(spec["story"], self.skeletons, self.formats)
            else:
                graph, story = load_story_dict(spec)
            md, log = render_prose(graph, story, self.adapter_var.get(), self.skeletons)
            self._show(md + "\n\n---\n" + "\n".join(log))
        except Exception as e:  # noqa
            messagebox.showerror("Engine error", str(e))

    def open_room(self):
        import threading, webbrowser
        from narrative_engine.webapp import serve
        threading.Thread(target=lambda: serve(port=8321, open_browser=False),
                         daemon=True).start()
        import time
        time.sleep(0.6)
        webbrowser.open("http://127.0.0.1:8321")

    def _show(self, text):
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)

    def save_json(self):
        path = filedialog.asksaveasfilename(defaultextension=".json")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self.collect(), fh, indent=1, ensure_ascii=False)

    def export_md(self):
        path = filedialog.asksaveasfilename(defaultextension=".md")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.output.get("1.0", "end"))


if __name__ == "__main__":
    Wizard().mainloop()
