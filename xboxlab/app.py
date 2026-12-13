"""Tkinter desktop UI for the local Xbox research workstation."""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from pathlib import Path

from .core import create_backup, inspect_file, compare_files, parse_json_file, list_files, write_experiment


class XboxLabApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Xbox Research & Save Lab")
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
        ttk.Label(header, text="XBOX RESEARCH LAB", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text="Save analysis  /  reproducible experiments  /  game capability research",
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
        self.tabs.add(self.file_tab, text="File inspector")
        self.tabs.add(self.games_tab, text="Game modules")
        self.tabs.add(self.research_tab, text="Research ledger")
        self._file_view()
        self._games_view()
        self._research_view()

        self.status = tk.StringVar(value="Ready · local-only mode · no console connection or credentials used")
        ttk.Label(self, textvariable=self.status, padding=(22, 8), foreground="#91a4ba").pack(fill="x")

    def _file_view(self) -> None:
        self.file_info = tk.Text(self.file_tab, bg="#0c1118", fg="#dce7f5",
                                 insertbackground="white", relief="flat", wrap="word")
        self.file_info.pack(fill="both", expand=True)
        self.file_info.insert("end", "Open a save or file to inspect its size, SHA-256, timestamp, and first 256 bytes.\n\n"
                                     "This initial release is read-only except for creating a separate backup copy. "
                                     "It does not edit or upload saves.")

    def _games_view(self) -> None:
        columns = ("game", "platform", "capability", "evidence")
        tree = ttk.Treeview(self.games_tab, columns=columns, show="headings")
        for col, width in (("game", 210), ("platform", 160), ("capability", 220), ("evidence", 390)):
            tree.heading(col, text=col.title())
            tree.column(col, width=width, anchor="w")
        tree.pack(fill="both", expand=True)
        rows = [
            ("GTA VI Story Mode", "Xbox Series X|S", "EXPERIMENTAL", "Save Garage documents Windows cloud-save write-back; independently verify before use."),
            ("GTA Online", "Xbox Series X|S", "NOT AVAILABLE", "No verified retail mod-menu or local save-injection route; online profile is service-managed."),
            ("Ready or Not", "Xbox console", "OFFICIAL EDITOR", "Mission Editor supports in-game variable/AI customization; console arbitrary mods unsupported."),
            ("Minecraft Bedrock", "Xbox console", "SUPPORTED PATHS", "Use platform-supported add-ons and worlds; PC mod loaders are not console installers."),
        ]
        for row in rows:
            tree.insert("", "end", values=row)
        ttk.Label(self.games_tab, text="Evidence status is intentionally conservative. Open the README for source links and scope notes.",
                  style="Muted.TLabel").pack(anchor="w", pady=(12, 0))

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
