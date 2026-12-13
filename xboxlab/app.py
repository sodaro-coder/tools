"""Tkinter desktop UI for the local Xbox research workstation."""
from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk
from pathlib import Path

from .core import create_backup, inspect_file, compare_files, parse_json_file, list_files, write_experiment, verify_backup, restore_backup
from .vault import discover_backups
from .forensics import scan_research_files, write_scan_report
from .hashdb import search_tsv_database
from .research_data import DATASETS, download_dataset, download_all_datasets
from .savegarage import (OFFICIAL_RELEASE_URL, OFFICIAL_PROJECT_URL, OFFICIAL_FEATURES_URL, VICKI_GUIDE_URL, XBOX_GUIDE_URL, CHANGELOG_URL, find_installations, launch_save_garage)


class XboxLabApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("STUMF's MODS FOR XBOX")
        self.geometry("1120x760")
        self.minsize(900, 620)
        self.configure(bg="#10141c")
        self.selected_file: Path | None = None
        self._style()
        self._layout()

    def _style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10))
        style.configure("TFrame", background="#10141c")
        style.configure("Panel.TFrame", background="#171e29")
        style.configure("TLabel", background="#10141c", foreground="#e8edf5")
        style.configure("Muted.TLabel", background="#171e29", foreground="#9ba9bc")
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 22), foreground="#f3f6fb")
        style.configure("Accent.TButton", padding=9)
        style.configure("Treeview", background="#171e29", foreground="#e8edf5",
                        fieldbackground="#171e29", rowheight=28)
        style.configure("Treeview.Heading", background="#222d3d", foreground="#f3f6fb")

    def _layout(self) -> None:
        header = ttk.Frame(self, padding=(22, 18))
        header.pack(fill="x")
        ttk.Label(header, text="STUMF'S MODS FOR XBOX", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text="XBOX MODDING  /  SAVE TOOLS  /  GAME CUSTOMIZATION  /  RESEARCH",
                  foreground="#8fa4bd").pack(anchor="w", pady=(4, 0))

        bar = ttk.Frame(self, padding=(22, 0, 22, 12))
        bar.pack(fill="x")
        for label, command in (
            ("Open file", self.open_file), ("Inspect folder", self.inspect_folder),
            ("Compare files", self.compare), ("Create verified backup", self.backup),
            ("Validate JSON", self.validate_json),
        ):
            ttk.Button(bar, text=label, command=command).pack(side="left", padx=(0, 8))

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=22, pady=(0, 16))
        self.file_tab = ttk.Frame(self.tabs, padding=16)
        self.games_tab = ttk.Frame(self.tabs, padding=16)
        self.research_tab = ttk.Frame(self.tabs, padding=16)
        self.device_tab = ttk.Frame(self.tabs, padding=16)
        self.savegarage_tab = ttk.Frame(self.tabs, padding=20)
        self.vault_tab = ttk.Frame(self.tabs, padding=16)
        self.forensics_tab = ttk.Frame(self.tabs, padding=16)
        self.tabs.add(self.savegarage_tab, text="GTA VI Studio")
        self.tabs.add(self.vault_tab, text="Save Vault")
        self.tabs.add(self.forensics_tab, text="GTA VI Forensics")
        self.tabs.add(self.file_tab, text="File inspector")
        self.tabs.add(self.games_tab, text="Game modules")
        self.tabs.add(self.device_tab, text="Device profile")
        self.tabs.add(self.research_tab, text="Research ledger")
        self._savegarage_view()
        self._vault_view()
        self._forensics_view()
        self._file_view()
        self._games_view()
        self._device_view()
        self._research_view()

        self.status = tk.StringVar(value="Ready · local-only mode · no console connection or credentials used")
        ttk.Label(self, textvariable=self.status, padding=(22, 8), foreground="#91a4ba").pack(fill="x")

    def _savegarage_view(self) -> None:
        canvas = tk.Canvas(self.savegarage_tab, bg="#10141c", highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.savegarage_tab, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        content = ttk.Frame(canvas, padding=(0, 0, 8, 0))
        window_id = canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window_id, width=event.width))

        ttk.Label(content, text="GTA VI  /  STORY MODE", style="Title.TLabel").pack(anchor="w")
        ttk.Label(content, text="Xbox-focused save editing, character customization and progression tools.",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 14))

        hero = ttk.Frame(content, style="Panel.TFrame", padding=16)
        hero.pack(fill="x", pady=(0, 12))
        ttk.Label(hero, text="STUMF GTA VI STUDIO  •  FULL SAVE GARAGE WORKSPACE",
                  font=("Segoe UI Semibold", 15), background="#171e29",
                  foreground="#f3f6fb").pack(anchor="w")
        ttk.Label(hero, text="The complete Save Garage editor is bundled with this STUMF build. Launch the full workspace for money, weapons, stats, vehicles, Car Editor Studio, wardrobe and 3D previews, character looks, completion, map tools, save management and the experimental Xbox cloud bridge. No separate Save Garage download is required.",
                  style="Muted.TLabel", wraplength=850).pack(anchor="w", pady=(5, 12))
        actions = ttk.Frame(hero, style="Panel.TFrame")
        actions.pack(fill="x")
        ttk.Button(actions, text="OPEN FULL SAVE EDITOR", command=self.launch_savegarage).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Find installation", command=self.locate_savegarage).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Latest official release", command=lambda: webbrowser.open(OFFICIAL_RELEASE_URL)).pack(side="left")
        self.sg_status = tk.StringVar(value="Checking for an existing installation…")
        ttk.Label(hero, textvariable=self.sg_status, style="Muted.TLabel").pack(anchor="w", pady=(10, 0))

        ttk.Label(content, text="CHARACTER CUSTOMIZATION", font=("Segoe UI Semibold", 12),
                  foreground="#a9c9e8").pack(anchor="w", pady=(2, 8))
        char = ttk.Frame(content, style="Panel.TFrame", padding=14)
        char.pack(fill="x", pady=(0, 10))
        ttk.Label(char, text="VICKI — FULL-BODY LOOK PRESET",
                  font=("Segoe UI Semibold", 12), background="#171e29",
                  foreground="#f3f6fb").pack(anchor="w")
        ttk.Label(char, text="The documented Vicki preset applies her face, hair, skin, body shape and tattoo to Lucia, plus the matching outfit and render-cache data. It is the persistent save-based appearance swap reported working on Xbox and PS5. Lucia remains the story character; voice, missions and abilities do not become Vicki's.",
                  style="Muted.TLabel", wraplength=850).pack(anchor="w", pady=(5, 8))
        ttk.Button(char, text="Open Vicki swap instructions",
                   command=lambda: webbrowser.open(VICKI_GUIDE_URL)).pack(anchor="w")
        ttk.Label(char, text="ADVANCED: PLAYER MODEL SWAP",
                  font=("Segoe UI Semibold", 11), background="#171e29",
                  foreground="#ffdca6").pack(anchor="w", pady=(14, 4))
        ttk.Label(char, text="Separate from the Vicki look preset. Save Garage exposes an experimental underlying Player model swap, but its documentation says it has not been demonstrated working reliably and may stop the save loading. Do not treat this as a working Vicki model replacement.",
                  style="Muted.TLabel", wraplength=850).pack(anchor="w", pady=(0, 8))
        ttk.Button(char, text="Read current experimental feature notes",
                   command=lambda: webbrowser.open(OFFICIAL_FEATURES_URL)).pack(anchor="w")

        ttk.Label(content, text="FEATURE CONTROL DECK", font=("Segoe UI Semibold", 12),
                  foreground="#a9c9e8").pack(anchor="w", pady=(2, 8))
        deck = ttk.Frame(content)
        deck.pack(fill="x", pady=(0, 10))
        cards = [
            ("01  CARS & GARAGES", "Vehicle collection, garage edits, parts, plates, paint and Car Editor Studio.", "Feature guide", OFFICIAL_FEATURES_URL),
            ("02  WARDROBE", "Clothing, outfits, hair, tattoos, accessories and 3D previews.", "Feature guide", OFFICIAL_FEATURES_URL),
            ("03  MONEY / WEAPONS / STATS", "Story-mode balances, ammo, weapons, character stats and progression.", "Feature guide", OFFICIAL_FEATURES_URL),
            ("04  WORLD / COMPLETION", "Completion checklist, selected map tools, collectibles and story-fix options.", "Feature guide", OFFICIAL_FEATURES_URL),
            ("05  XBOX CLOUD BRIDGE", "Windows-only cloud download and write-back through the Xbox app. Experimental; preserve the original save.", "Xbox workflow", XBOX_GUIDE_URL),
            ("06  RELEASE NOTES", "Check the latest Save Garage features, fixes and experimental status before editing.", "Changelog", CHANGELOG_URL),
        ]
        for idx, (heading, detail, link_label, url) in enumerate(cards):
            card = ttk.Frame(deck, style="Panel.TFrame", padding=12)
            card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=(0, 8), pady=(0, 8))
            ttk.Label(card, text=heading, font=("Segoe UI Semibold", 10),
                      background="#171e29", foreground="#f3f6fb").pack(anchor="w")
            ttk.Label(card, text=detail, style="Muted.TLabel", wraplength=390).pack(anchor="w", pady=(5, 8))
            ttk.Button(card, text=link_label, command=lambda target=url: webbrowser.open(target)).pack(anchor="w")
        deck.columnconfigure(0, weight=1)
        deck.columnconfigure(1, weight=1)

        guide = ttk.Frame(content, style="Panel.TFrame", padding=14)
        guide.pack(fill="x", pady=(0, 10))
        ttk.Label(guide, text="THE SAFE XBOX ROUTE", font=("Segoe UI Semibold", 12),
                  background="#171e29", foreground="#f3f6fb").pack(anchor="w")
        for heading, detail in [
            ("1  Sync", "Save GTA VI Story Mode on Xbox, fully quit the game (including Quick Resume), and wait for cloud sync."),
            ("2  Download + protect", "Use Save Garage on this Windows PC with the same Xbox app account. Keep the untouched cloud-save backup."),
            ("3  Edit one thing", "Apply the Vicki full-body look preset first. Keep the unverified Player model swap separate and experimental."),
            ("4  Write back + verify", "Use Save Garage's send-back and read-back verification. Load the save, switch from Jason to Lucia if needed, save and reload to confirm the look persists."),
        ]:
            row = ttk.Frame(guide, style="Panel.TFrame")
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=heading, font=("Segoe UI Semibold", 9),
                      background="#171e29", foreground="#e8edf5", width=22).pack(side="left", anchor="n")
            ttk.Label(row, text=detail, style="Muted.TLabel", wraplength=700).pack(side="left", fill="x", expand=True)

        warning = tk.Label(content,
            text="EXPERIMENTAL XBOX CLOUD WRITE-BACK  ·  Windows only. GTA VI Story Mode only — not GTA Online. Back up first. The Vicki full-body look is the documented route; underlying Player model replacement remains unverified.",
            bg="#382b1b", fg="#ffdca6", padx=12, pady=10, justify="left", wraplength=900)
        warning.pack(fill="x", pady=(2, 0))
        ttk.Label(content, text="Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) · STUMF includes an independently built, unmodified upstream component; it is not the official Save Garage release and is not made or supported by NotHGM.", style="Muted.TLabel", wraplength=900).pack(anchor="w", pady=(10, 0))
        self.refresh_savegarage_status()

    def refresh_savegarage_status(self) -> None:
        found = find_installations()
        if found:
            self.sg_status.set("Detected: " + str(found[0]))
        else:
            self.sg_status.set("Bundled editor not found in this build. Use Find installation or download the official upstream release.")

    def locate_savegarage(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Select the official Save Garage launcher",
            filetypes=[("Save Garage launchers", "*.exe *.bat *.cmd"), ("All files", "*.*")]
        )
        if not chosen:
            return
        try:
            launch_save_garage(Path(chosen))
            self.sg_status.set("Launched: " + chosen)
        except Exception as exc:
            messagebox.showerror("Could not launch Save Garage", str(exc))

    def launch_savegarage(self) -> None:
        found = find_installations()
        if found:
            try:
                launch_save_garage(found[0])
                self.sg_status.set("Launched: " + str(found[0]))
                return
            except Exception as exc:
                messagebox.showerror("Launch failed", str(exc))
                return
        if messagebox.askyesno("Save Garage not found",
            "Save Garage is not installed or was not detected. Open the official releases page?"):
            webbrowser.open(OFFICIAL_RELEASE_URL)



    def _forensics_view(self) -> None:
        ttk.Label(self.forensics_tab, text="GTA VI SAVE & FILE FORENSICS", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self.forensics_tab,
                  text="Read-only triage of accessible game files, extracted data and user-owned Story Mode saves.",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 10))
        notice = ttk.Frame(self.forensics_tab, style="Panel.TFrame", padding=12)
        notice.pack(fill="x", pady=(0, 10))
        ttk.Label(notice, text="DISCOVERY TARGETS", font=("Segoe UI Semibold", 11),
                  background="#171e29", foreground="#f3f6fb").pack(anchor="w")
        ttk.Label(notice,
                  text="Markets / stocks / crypto • phone apps and services • character abilities and skills • economy variables • unlocks, missions, world flags and hidden activities",
                  style="Muted.TLabel", wraplength=900).pack(anchor="w", pady=(5, 0))
        actions = ttk.Frame(self.forensics_tab)
        actions.pack(fill="x", pady=(0, 10))
        ttk.Button(actions, text="Choose GTA VI research folder", command=self.choose_forensics_folder).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Scan selected folder", command=self.run_forensics_scan).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Export JSON report", command=self.export_forensics_report).pack(side="left")
        refs = ttk.Frame(self.forensics_tab)
        refs.pack(fill="x", pady=(0, 8))
        for label, url in (
            ("1.73M GTA VI hash database", "https://github.com/NotHGM/gta6-hash-database"),
            ("Phone-system research", "https://kerosene.gg/research/handbook/phone/"),
            ("RPF9 file-format notes", "https://kerosene.gg/research/formats/"),
            ("Open research questions", "https://kerosene.gg/research/handbook/open-questions/"),
            ("STUMF sourced findings", "https://github.com/sodaro-coder/tools/blob/main/research/gta6_public_findings.json"),
            ("SparkIV archive viewer (experimental)", "https://reditec.github.io/"),
        ):
            ttk.Button(refs, text=label, command=lambda target=url: webbrowser.open(target)).pack(side="left", padx=(0, 6))
        self.forensics_root = None
        self.forensics_report = None
        self.forensics_running = False
        self.hashdb_path = None
        self.dataset_download_running = False
        lookup = ttk.Frame(self.forensics_tab, style="Panel.TFrame", padding=8)
        lookup.pack(fill="x", pady=(0, 8))
        ttk.Button(lookup, text="Choose local hash TSV", command=self.choose_hash_database).pack(side="left", padx=(0, 8))
        self.hash_query = tk.StringVar()
        ttk.Entry(lookup, textvariable=self.hash_query, width=34).pack(side="left", padx=(0, 8))
        ttk.Button(lookup, text="Search hash database", command=self.search_hash_database).pack(side="left", padx=(0, 10))
        self.dataset_var = tk.StringVar(value="Save JSON keys")
        ttk.Combobox(lookup, textvariable=self.dataset_var, values=list(DATASETS.keys()),
                     state="readonly", width=25).pack(side="left", padx=(0, 6))
        ttk.Button(lookup, text="Download dataset", command=self.download_research_dataset).pack(side="left", padx=(0, 6))
        ttk.Button(lookup, text="Download ALL datasets", command=self.download_all_research_datasets).pack(side="left")
        self.hash_status = tk.StringVar(value="Download a curated public TSV dataset or choose one you already have. Searches stream without loading the full database into RAM.")
        ttk.Label(self.forensics_tab, textvariable=self.hash_status, style="Muted.TLabel").pack(anchor="w", pady=(0, 6))
        columns = ("category", "file", "offset", "encoding", "evidence")
        self.forensics_tree = ttk.Treeview(self.forensics_tab, columns=columns, show="headings", height=15)
        for col, heading, width in (
            ("category", "Research lead", 150), ("file", "File", 240),
            ("offset", "Byte offset", 100), ("encoding", "Encoding", 90),
            ("evidence", "Extracted string", 430)
        ):
            self.forensics_tree.heading(col, text=heading)
            self.forensics_tree.column(col, width=width, anchor="w")
        self.forensics_tree.pack(fill="both", expand=True)
        self.forensics_note = tk.StringVar(value="No scan yet. Select a folder containing files you are authorized to inspect. No files are modified.")
        ttk.Label(self.forensics_tab, textvariable=self.forensics_note, style="Muted.TLabel",
                  wraplength=900).pack(anchor="w", pady=(8, 0))



    def download_research_dataset(self) -> None:
        if self.dataset_download_running:
            return
        self.dataset_download_running = True
        label = self.dataset_var.get()
        self.hash_status.set(f"Downloading {label} from the public research repository…")
        self.status.set("Downloading public GTA VI research dataset…")
        result_queue: queue.Queue = queue.Queue(maxsize=1)

        def worker() -> None:
            try:
                result_queue.put(("ok", download_dataset(label)))
            except Exception as exc:
                result_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True, name="GTA-VI-Research-Download").start()
        self.after(100, self._poll_dataset_download, result_queue)

    def download_all_research_datasets(self) -> None:
        if self.dataset_download_running:
            return
        self.dataset_download_running = True
        self.hash_status.set("Downloading the full curated GTA VI save/game research TSV catalog…")
        self.status.set("Downloading all curated research datasets…")
        result_queue: queue.Queue = queue.Queue(maxsize=1)

        def worker() -> None:
            try:
                result_queue.put(("ok", download_all_datasets()))
            except Exception as exc:
                result_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True, name="GTA-VI-Research-Bulk-Download").start()
        self.after(100, self._poll_dataset_download, result_queue)

    def _poll_dataset_download(self, result_queue: queue.Queue) -> None:
        try:
            status, payload = result_queue.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_dataset_download, result_queue)
            return
        self.dataset_download_running = False
        if status != "ok":
            self.hash_status.set(f"Download failed: {payload}")
            self.status.set("Research dataset download failed")
            return
        if "downloaded" in payload:
            preferred = next((item for item in payload["downloaded"] if item["dataset"] == "Save JSON keys"),
                             payload["downloaded"][0] if payload["downloaded"] else None)
            if preferred:
                self.hashdb_path = Path(preferred["path"])
            self.hash_status.set(
                f"Downloaded {payload['downloaded_count']} of {payload['downloaded_count'] + payload['error_count']} datasets · "
                f"{payload['error_count']} errors · cache: {payload['cache_dir']}. "
                "Choose a dataset from the dropdown, download it, or select a local TSV to search."
            )
            self.status.set("Curated research dataset batch finished")
            return
        self.hashdb_path = Path(payload["path"])
        self.hash_status.set(
            f"Downloaded {payload['dataset']} · {payload['size_bytes']:,} bytes · "
            f"SHA-256 {payload['sha256'][:16]}… · ready to search."
        )
        self.status.set("Research dataset downloaded and hashed")

    def choose_hash_database(self) -> None:
        filename = filedialog.askopenfilename(
            title="Choose a local GTA VI hash database TSV",
            filetypes=[("TSV / text database", "*.tsv *.txt"), ("All files", "*.*")]
        )
        if filename:
            self.hashdb_path = Path(filename)
            self.hash_status.set(f"Hash database selected: {self.hashdb_path.name}")

    def search_hash_database(self) -> None:
        if self.hashdb_path is None:
            self.choose_hash_database()
            if self.hashdb_path is None:
                return
        try:
            result = search_tsv_database(self.hashdb_path, self.hash_query.get(), limit=100)
            for item in self.forensics_tree.get_children():
                self.forensics_tree.delete(item)
            for match in result["matches"]:
                fields = match["fields"]
                self.forensics_tree.insert("", "end", values=(
                    "HASH DB", self.hashdb_path.name, match["line"], "TSV",
                    " | ".join(fields)[:240],
                ))
            suffix = " (result limit reached)" if result["truncated"] else ""
            self.hash_status.set(
                f"{len(result['matches'])} match(es) · {result['lines_scanned']} lines scanned{suffix}. "
                "Search is streamed; the full database is not loaded into RAM."
            )
        except Exception as exc:
            messagebox.showerror("Hash database search failed", str(exc))

    def choose_forensics_folder(self) -> None:
        folder = filedialog.askdirectory(title="Choose an accessible GTA VI research folder")
        if folder:
            self.forensics_root = Path(folder)
            self.forensics_note.set(f"Selected: {self.forensics_root}")

    def run_forensics_scan(self) -> None:
        if self.forensics_running:
            return
        if self.forensics_root is None:
            self.choose_forensics_folder()
            if self.forensics_root is None:
                return
        self.forensics_running = True
        root = self.forensics_root
        self.forensics_note.set("Scanning in the background. The app remains responsive; source files are read-only.")
        self.status.set("GTA VI file scan running…")
        result_queue: queue.Queue = queue.Queue(maxsize=1)

        def worker() -> None:
            try:
                result_queue.put(("ok", scan_research_files(root)))
            except Exception as exc:
                result_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True, name="GTA-VI-Forensics").start()
        self.after(100, self._poll_forensics_scan, result_queue)

    def _poll_forensics_scan(self, result_queue: queue.Queue) -> None:
        try:
            status, payload = result_queue.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_forensics_scan, result_queue)
            return
        self.forensics_running = False
        if status != "ok":
            messagebox.showerror("Forensics scan failed", payload)
            self.forensics_note.set("Scan failed. No source files were modified.")
            self.status.set("Forensics scan failed")
            return
        self.forensics_report = payload
        for item in self.forensics_tree.get_children():
            self.forensics_tree.delete(item)
        for finding in self.forensics_report["findings"][:5000]:
            self.forensics_tree.insert("", "end", values=(
                finding["category"], finding["file"], finding["offset"],
                finding["encoding"], finding["evidence"],
            ))
        self.forensics_note.set(
            f"Scanned {self.forensics_report['files_scanned']} files · "
            f"{self.forensics_report['findings_count']} keyword leads · "
            f"{self.forensics_report['skipped_count']} skipped. "
            "Matches are research leads, not proof of a usable in-game feature."
        )
        self.status.set("GTA VI read-only file scan complete")

    def export_forensics_report(self) -> None:
        if not self.forensics_report:
            messagebox.showinfo("No scan report", "Run a scan before exporting a report.")
            return
        destination = filedialog.asksaveasfilename(
            title="Save GTA VI forensic report", defaultextension=".json",
            filetypes=[("JSON report", "*.json")], initialfile="gta-vi-forensics-report.json"
        )
        if not destination:
            return
        try:
            output = write_scan_report(self.forensics_report, Path(destination))
            messagebox.showinfo("Report exported", f"Saved read-only scan report to:\n{output}")
        except FileExistsError:
            messagebox.showerror("File already exists", "Choose a new filename. Existing reports are never overwritten.")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    def _vault_view(self) -> None:
        ttk.Label(self.vault_tab, text="SAVE VAULT", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self.vault_tab, text="Local backup library | integrity checks | safe export | no cloud upload",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 12))
        actions = ttk.Frame(self.vault_tab)
        actions.pack(fill="x", pady=(0, 10))
        ttk.Button(actions, text="Choose backup folder", command=self.choose_vault_folder).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Refresh", command=self.refresh_vault).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Back up selected file", command=self.backup).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Verify selected", command=self.vault_verify_selected).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Export verified copy", command=self.vault_restore_selected).pack(side="left")
        self.vault_root = None
        columns = ("created", "original", "size", "integrity", "path")
        self.vault_tree = ttk.Treeview(self.vault_tab, columns=columns, show="headings", height=14)
        for col, heading, width in (
            ("created", "Created (UTC)", 170), ("original", "Original file", 190),
            ("size", "Size", 100), ("integrity", "Integrity", 110), ("path", "Backup location", 420)
        ):
            self.vault_tree.heading(col, text=heading)
            self.vault_tree.column(col, width=width, anchor="w")
        self.vault_tree.pack(fill="both", expand=True)
        self.vault_note = tk.StringVar(value="Choose the folder where you store backups. Only manifest-backed backups are indexed.")
        ttk.Label(self.vault_tab, textvariable=self.vault_note, style="Muted.TLabel",
                  wraplength=900).pack(anchor="w", pady=(10, 0))

    def choose_vault_folder(self) -> None:
        folder = filedialog.askdirectory(title="Choose your Save Vault backup folder")
        if not folder:
            return
        self.vault_root = Path(folder)
        self.refresh_vault()

    def refresh_vault(self) -> None:
        if self.vault_root is None:
            self.choose_vault_folder()
            return
        try:
            entries = discover_backups(self.vault_root)
            for item in self.vault_tree.get_children():
                self.vault_tree.delete(item)
            for entry in entries:
                size = entry["size_bytes"]
                display_size = f"{size / 1024:.1f} KB" if size < 1024 * 1024 else f"{size / (1024 * 1024):.2f} MB"
                self.vault_tree.insert("", "end", values=(
                    entry["created_utc"].replace("T", " ")[:19],
                    entry["original_name"], display_size,
                    "VALID" if entry["valid"] else "FAILED", entry["path"],
                ))
            self.vault_note.set(f"{len(entries)} backup(s) indexed. VALID means SHA-256 matches the manifest. FAILED backups must not be restored.")
            self.status.set(f"Save Vault refreshed | {len(entries)} backup(s)")
        except Exception as exc:
            messagebox.showerror("Save Vault error", str(exc))

    def _vault_selected_path(self) -> Path | None:
        selected = self.vault_tree.selection()
        if not selected:
            messagebox.showinfo("Select a backup", "Choose a backup entry first.")
            return None
        return Path(self.vault_tree.item(selected[0], "values")[4])

    def vault_verify_selected(self) -> None:
        path = self._vault_selected_path()
        if path is None:
            return
        try:
            evidence = verify_backup(path)
            if evidence["valid"]:
                messagebox.showinfo("Backup integrity verified", f"SHA-256 matches the manifest.\n\n{evidence['actual_sha256']}\n\n{path}")
            else:
                messagebox.showerror("Backup integrity failed", f"The file does not match its manifest. Do not restore it.\n\n{path}")
            self.refresh_vault()
        except Exception as exc:
            messagebox.showerror("Verification failed", str(exc))

    def vault_restore_selected(self) -> None:
        path = self._vault_selected_path()
        if path is None:
            return
        try:
            evidence = verify_backup(path)
            if not evidence["valid"]:
                messagebox.showerror("Unsafe backup", "Integrity check failed. Export has been blocked.")
                return
            destination = filedialog.asksaveasfilename(
                title="Export a verified copy (existing files are never overwritten)",
                initialfile=path.name,
            )
            if not destination:
                return
            exported = restore_backup(path, Path(destination))
            messagebox.showinfo("Export complete", f"Verified copy exported to:\n{exported}")
            self.status.set("Verified backup exported as a new file")
        except FileExistsError:
            messagebox.showerror("File already exists", "Choose a new filename. Existing files are never overwritten.")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    def _file_view(self) -> None:
        self.file_info = tk.Text(self.file_tab, bg="#0c1118", fg="#dce7f5",
                                 insertbackground="white", relief="flat", wrap="word")
        self.file_info.pack(fill="both", expand=True)
        self.file_info.insert("end", "Open a save or file to inspect its size, SHA-256, timestamp, and first 256 bytes.\n\n"
                                     "This initial release is read-only except for creating a separate backup copy. "
                                     "It does not edit or upload saves.")

    def _games_view(self) -> None:
        columns = ("game", "platform", "capability", "evidence")
        tree = ttk.Treeview(self.games_tab, columns=columns, show="headings", height=12)
        for col, width in (("game", 190), ("platform", 145), ("capability", 175), ("evidence", 430)):
            tree.heading(col, text=col.title())
            tree.column(col, width=width, anchor="w")
        tree.pack(fill="both", expand=True)
        rows = [
            ("GTA VI Story Mode", "Xbox Series X|S", "EXPERIMENTAL", "Save Garage 1.60.1 cloud-save workflow on Windows; Story Mode only."),
            ("GTA Online", "Xbox Series X|S", "NOT SUPPORTED", "No retail mod menu or save injection; online profile is service-managed."),
            ("GTA V Story Mode", "Xbox Series X|S", "UNKNOWN", "Public save editors found are PC-only; no verified Xbox Series editor."),
            ("Ready or Not", "Xbox Series X|S", "NO CONSOLE MODS", "Developer says console mods are unsupported; use the in-game Mission Editor."),
            ("Minecraft Bedrock", "Xbox Series X|S", "SUPPORTED ADD-ONS", "Marketplace resource/behavior packs and supported Realm workflows."),
            ("Xbox Developer Mode", "Xbox console", "DOCUMENTED", "Separate development environment; it does not inject mods into Retail games."),
        ]
        for row in rows:
            tree.insert("", "end", values=row)
        sources = {
            "GTA VI Story Mode": "https://savegarage.dev/features",
            "GTA Online": "https://support.rockstargames.com/",
            "GTA V Story Mode": "https://support.rockstargames.com/articles/4qpoUBQQGvZO3p1MXhHMA9/migrating-your-gtav-story-mode-save-game-from-playstation-4-or-xbox-one-to-playstation-5-or-xbox-series-x-s",
            "Ready or Not": "https://voidinteractive.net/vol-85-ready-or-not-development-briefing/",
            "Minecraft Bedrock": "https://help.minecraft.net/hc/en-us/articles/24120525083533",
            "Xbox Developer Mode": "https://learn.microsoft.com/en-us/windows/uwp/xbox-apps/frequently-asked-questions",
        }
        def open_selected_source(_event=None) -> None:
            selection = tree.selection()
            if not selection:
                return
            game = tree.item(selection[0], "values")[0]
            webbrowser.open(sources[game])
        tree.bind("<Double-1>", open_selected_source)
        actions = ttk.Frame(self.games_tab)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="Open selected official source", command=open_selected_source).pack(side="left")
        ttk.Button(actions, text="Full capability research", command=lambda: webbrowser.open(
            "https://github.com/sodaro-coder/tools/blob/main/docs/XBOX_GAME_MATRIX.md"
        )).pack(side="left", padx=(8, 0))
        ttk.Label(self.games_tab,
                  text="Double-click a game to open its source. UNKNOWN means no reliable compatibility proof; it does not mean impossible.",
                  style="Muted.TLabel", wraplength=900).pack(anchor="w", pady=(10, 0))

    def _device_view(self) -> None:
        ttk.Label(self.device_tab, text="TESTED DEVICE BASELINE", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            self.device_tab,
            text="Compatibility notes are tied to recorded versions. This app does not connect to the console or collect device identifiers.",
            foreground="#9ba9bc", wraplength=820
        ).pack(anchor="w", pady=(5, 16))

        console = ttk.Frame(self.device_tab, style="Panel.TFrame", padding=16)
        console.pack(fill="x", pady=(0, 12))
        ttk.Label(console, text="XBOX CONSOLE", font=("Segoe UI Semibold", 13),
                  background="#171e29", foreground="#f3f6fb").pack(anchor="w")
        for label, value in (
            ("Platform", "Xbox Series X|S family"),
            ("Exact model", "Not confirmed by the supplied System Console info photo"),
            ("OS version", "10.0.26100.9691"),
            ("Shell version", "2610.0.2612.1001"),
            ("Console identifiers", "Not stored or displayed"),
        ):
            row = ttk.Frame(console, style="Panel.TFrame")
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=label, width=22, background="#171e29",
                      foreground="#9ba9bc").pack(side="left", anchor="w")
            ttk.Label(row, text=value, background="#171e29",
                      foreground="#e8edf5").pack(side="left", anchor="w")

        laptop = ttk.Frame(self.device_tab, style="Panel.TFrame", padding=16)
        laptop.pack(fill="x", pady=(0, 12))
        ttk.Label(laptop, text="TARGET WINDOWS LAPTOP", font=("Segoe UI Semibold", 13),
                  background="#171e29", foreground="#f3f6fb").pack(anchor="w")
        for label, value in (
            ("Operating system", "Windows 11"),
            ("Processor", "Intel Celeron N5095"),
            ("Memory", "4 GB RAM"),
            ("Design target", "Lightweight Tkinter UI; no Electron, Docker, GPU or local AI runtime"),
            ("Build target", "Windows x64 standalone executable"),
        ):
            row = ttk.Frame(laptop, style="Panel.TFrame")
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=label, width=22, background="#171e29",
                      foreground="#9ba9bc").pack(side="left", anchor="w")
            ttk.Label(row, text=value, background="#171e29",
                      foreground="#e8edf5", wraplength=680).pack(side="left", anchor="w")

        note = tk.Label(
            self.device_tab,
            text="BASELINE ONLY — these values are not a compatibility certification. The Xbox OS and shell versions were transcribed from the supplied photo. The console serial number, console ID, network device ID and global device ID are intentionally excluded.",
            bg="#222d3d", fg="#cbd8e8", padx=12, pady=10, justify="left", wraplength=900
        )
        note.pack(fill="x", pady=(2, 0))

    def _research_view(self) -> None:
        text = tk.Text(self.research_tab, bg="#0c1118", fg="#dce7f5", relief="flat", wrap="word")
        text.pack(fill="both", expand=True)
        ttk.Button(self.research_tab, text="Create experiment record", command=self.new_experiment).pack(anchor="e", pady=(10, 0))
        text.insert("end", "EXPERIMENT STANDARD\n\n"
                           "VERIFIED — independently reproduced with environment and evidence.\n"
                           "DOCUMENTED — supported by primary documentation/source but not reproduced here.\n"
                           "EXPERIMENTAL — reported or plausible, reproduction incomplete.\n"
                           "DISPROVED — failed the predefined test under recorded conditions.\n"
                           "UNKNOWN — insufficient evidence.\n\n"
                           "Every experiment should record: console model, OS build, game/version, tool commit, "
                           "test date, exact steps, expected result, observed result, evidence, and repeat count.\n\n"
                           "This release does not perform firmware exploitation or retail-game process injection. "
                           "It provides a safe foundation for repeatable local file research and evidence collection.")
        text.configure(state="disabled")

    def new_experiment(self) -> None:
        title = simpledialog.askstring("New experiment", "Experiment title:", parent=self)
        if not title:
            return
        hypothesis = simpledialog.askstring("New experiment", "Falsifiable hypothesis:", parent=self)
        if not hypothesis:
            return
        environment = simpledialog.askstring("Environment", "Record console, OS build, game/version, and tool revision:", parent=self)
        steps = simpledialog.askstring("Steps", "Enter test steps separated by semicolons:", parent=self)
        expected = simpledialog.askstring("Expected result", "Predefined success criterion:", parent=self)
        observed = simpledialog.askstring("Observed result", "What happened? Use 'Not run' if not yet tested:", parent=self)
        status = simpledialog.askstring("Evidence status", "VERIFIED / DOCUMENTED / EXPERIMENTAL / DISPROVED / UNKNOWN:", initialvalue="EXPERIMENTAL", parent=self)
        if not all((environment, steps, expected, observed, status)):
            messagebox.showwarning("Incomplete record", "All experiment fields are required.")
            return
        record = {
            "title": title,
            "hypothesis": hypothesis,
            "environment": environment,
            "steps": [step.strip() for step in steps.split(";") if step.strip()],
            "expected": expected,
            "observed": observed,
            "status": status.strip().upper(),
            "repeat_count": 0,
            "evidence": [],
        }
        folder = filedialog.askdirectory(title="Choose experiment records folder")
        if not folder:
            return
        safe_name = "".join(ch.lower() if ch.isalnum() else "-" for ch in title).strip("-")[:60] or "experiment"
        target = Path(folder) / f"{safe_name}.json"
        try:
            write_experiment(target, record)
            messagebox.showinfo("Experiment saved", f"Record saved to:\\n{target}")
            self.status.set(f"Saved experiment: {target.name}")
        except Exception as exc:
            messagebox.showerror("Could not save experiment", str(exc))

    def open_file(self) -> None:
        name = filedialog.askopenfilename()
        if not name:
            return
        self.selected_file = Path(name)
        try:
            report = inspect_file(self.selected_file)
            self.file_info.delete("1.0", "end")
            self.file_info.insert("end", json.dumps(report.__dict__, indent=2))
            self.status.set(f"Inspected {report.path}")
        except Exception as exc:
            messagebox.showerror("Inspection failed", str(exc))

    def inspect_folder(self) -> None:
        name = filedialog.askdirectory()
        if not name:
            return
        try:
            files = list_files(Path(name))
            self.file_info.delete("1.0", "end")
            self.file_info.insert("end", f"Found {len(files)} files\n\n")
            for path in files[:2000]:
                self.file_info.insert("end", str(path) + "\n")
            self.status.set(f"Listed {len(files)} files")
        except Exception as exc:
            messagebox.showerror("Folder inspection failed", str(exc))

    def compare(self) -> None:
        first = filedialog.askopenfilename(title="Choose first file")
        if not first:
            return
        second = filedialog.askopenfilename(title="Choose second file")
        if not second:
            return
        try:
            result = compare_files(Path(first), Path(second))
            self.file_info.delete("1.0", "end")
            self.file_info.insert("end", json.dumps(result, indent=2))
            self.status.set("File comparison complete")
        except Exception as exc:
            messagebox.showerror("Comparison failed", str(exc))

    def backup(self) -> None:
        if not self.selected_file:
            messagebox.showinfo("Select a file", "Open a file first.")
            return
        folder = filedialog.askdirectory(title="Choose backup destination")
        if not folder:
            return
        try:
            target = create_backup(self.selected_file, Path(folder))
            messagebox.showinfo("Backup verified", f"Backup created and SHA-256 verified:\n{target}")
            self.status.set("Backup created and verified")
        except Exception as exc:
            messagebox.showerror("Backup failed", str(exc))

    def validate_json(self) -> None:
        name = filedialog.askopenfilename(filetypes=[("JSON files", "*.json"), ("All files", "*.*")])
        if not name:
            return
        try:
            data = parse_json_file(Path(name))
            preview = json.dumps(data, indent=2, ensure_ascii=False)
            self.file_info.delete("1.0", "end")
            self.file_info.insert("end", preview[:200000])
            self.status.set("JSON parsed successfully")
        except Exception as exc:
            messagebox.showerror("JSON validation failed", str(exc))


def main() -> None:
    XboxLabApp().mainloop()
