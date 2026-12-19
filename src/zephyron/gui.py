"""Small, local Tk desktop interface for Zephyron AI.

All potentially slow indexing and model calls run in worker threads. Each worker
opens its own SQLite connection; Tk widgets are updated only on the UI thread.
"""
from __future__ import annotations

import os
import queue
import threading
from pathlib import Path
from typing import Callable

from .core import (
    DEFAULT_MODEL, DEFAULT_OLLAMA_URL, KnowledgeBase, SearchResult, ask_ollama,
    list_ollama_models, ollama_embeddings, pull_ollama_model,
)


class ZephyronDesktop:
    def __init__(self, root, database_path: Path | str | None = None) -> None:
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.root = root
        self.database_path = database_path
        self.events: queue.Queue = queue.Queue()
        self.busy = False
        self.source_rows: dict[str, dict[str, object]] = {}

        root.title("Zephyron AI")
        root.geometry("1120x740")
        root.minsize(820, 560)
        root.configure(background="#101827")

        style = ttk.Style(root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#101827")
        style.configure("Panel.TFrame", background="#172338")
        style.configure("TLabel", background="#101827", foreground="#e8eef8")
        style.configure("Title.TLabel", font=("TkDefaultFont", 18, "bold"))
        style.configure("Muted.TLabel", foreground="#9fb0c8")
        style.configure("TButton", padding=(10, 7))
        style.configure("Treeview", rowheight=27)
        style.configure("Treeview.Heading", font=("TkDefaultFont", 9, "bold"))
        style.configure("TNotebook", background="#101827", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(14, 8))

        outer = ttk.Frame(root, padding=16)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="ZEPHYRON AI", style="Title.TLabel").pack(side="left")
        ttk.Label(
            header,
            text="LOCAL DOCUMENT ASSISTANT  ·  NO CLOUD INFERENCE",
            style="Muted.TLabel",
        ).pack(side="left", padx=16, pady=(6, 0))

        toolbar = ttk.Frame(outer)
        toolbar.pack(fill="x", pady=(0, 12))
        self.add_folder_button = ttk.Button(toolbar, text="Add folder", command=self.add_folder)
        self.add_folder_button.pack(side="left", padx=(0, 7))
        self.add_files_button = ttk.Button(toolbar, text="Add files", command=self.add_files)
        self.add_files_button.pack(side="left", padx=7)
        self.refresh_button = ttk.Button(toolbar, text="Refresh sources", command=self.refresh_sources)
        self.refresh_button.pack(side="left", padx=7)
        self.rebuild_button = ttk.Button(toolbar, text="Rebuild index", command=self.rebuild_folder)
        self.rebuild_button.pack(side="left", padx=7)

        content = ttk.Panedwindow(outer, orient=tk.HORIZONTAL)
        content.pack(fill="both", expand=True)

        left = ttk.Frame(content, style="Panel.TFrame", padding=10)
        right = ttk.Frame(content, padding=(12, 0, 0, 0))
        content.add(left, weight=1)
        content.add(right, weight=3)

        ttk.Label(left, text="DOCUMENT LIBRARY", background="#172338").pack(anchor="w", pady=(0, 8))
        self.source_tree = ttk.Treeview(
            left,
            columns=("chunks", "state"),
            show="tree headings",
            selectmode="browse",
        )
        self.source_tree.heading("#0", text="Source")
        self.source_tree.heading("chunks", text="Chunks")
        self.source_tree.heading("state", text="Disk")
        self.source_tree.column("#0", width=190, minwidth=100)
        self.source_tree.column("chunks", width=55, anchor="center", stretch=False)
        self.source_tree.column("state", width=75, anchor="center", stretch=False)
        self.source_tree.pack(fill="both", expand=True)

        self.remove_button = ttk.Button(
            left, text="Remove selected from index", command=self.remove_selected
        )
        self.remove_button.pack(fill="x", pady=(10, 0))
        ttk.Label(
            left,
            text="Removing a source only removes its index entry. The original file stays on disk.",
            style="Muted.TLabel",
            background="#172338",
            wraplength=260,
        ).pack(anchor="w", pady=(8, 0))

        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill="both", expand=True)

        search_tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(search_tab, text="Search")
        ttk.Label(search_tab, text="Find passages in your indexed documents").pack(anchor="w")
        search_row = ttk.Frame(search_tab)
        search_row.pack(fill="x", pady=(8, 12))
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_row, textvariable=self.search_var)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.search_entry.bind("<Return>", lambda _event: self.search())
        self.search_button = ttk.Button(search_row, text="Search", command=self.search)
        self.search_button.pack(side="left")
        self.search_output = self._text_area(search_tab)

        ask_tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(ask_tab, text="Ask local AI")
        ttk.Label(ask_tab, text="Ask a question about your indexed documents").pack(anchor="w")

        model_frame = ttk.LabelFrame(ask_tab, text="Local model settings", padding=10)
        model_frame.pack(fill="x", pady=(0, 10))
        self.chat_model_var = tk.StringVar(
            value=os.environ.get("ZEPHYRON_MODEL", DEFAULT_MODEL)
        )
        self.embedding_model_var = tk.StringVar(
            value=os.environ.get("ZEPHYRON_EMBEDDING_MODEL", "")
        )
        ttk.Label(model_frame, text="Chat model").grid(row=0, column=0, sticky="w")
        self.chat_model_combo = ttk.Combobox(
            model_frame, textvariable=self.chat_model_var, state="normal", width=26
        )
        self.chat_model_combo.grid(row=0, column=1, sticky="ew", padx=(8, 14))
        ttk.Label(model_frame, text="Embedding model (optional)").grid(row=0, column=2, sticky="w")
        self.embedding_model_combo = ttk.Combobox(
            model_frame, textvariable=self.embedding_model_var, state="normal", width=24
        )
        self.embedding_model_combo.grid(row=0, column=3, sticky="ew", padx=(8, 0))
        self.refresh_models_button = ttk.Button(
            model_frame, text="Refresh models", command=self.refresh_models
        )
        self.refresh_models_button.grid(row=1, column=0, sticky="w", pady=(10, 0))
        self.pull_model_button = ttk.Button(
            model_frame, text="Pull model", command=self.pull_model
        )
        self.pull_model_button.grid(row=1, column=1, sticky="w", padx=(8, 0), pady=(10, 0))
        self.embed_button = ttk.Button(
            model_frame, text="Build embeddings", command=self.build_embeddings
        )
        self.embed_button.grid(row=1, column=2, sticky="w", padx=(8, 0), pady=(10, 0))
        model_frame.columnconfigure(1, weight=1)
        model_frame.columnconfigure(3, weight=1)

        ask_row = ttk.Frame(ask_tab)
        ask_row.pack(fill="x", pady=(8, 12))
        self.question_var = tk.StringVar()
        self.question_entry = ttk.Entry(ask_row, textvariable=self.question_var)
        self.question_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.question_entry.bind("<Return>", lambda _event: self.ask())
        self.ask_button = ttk.Button(ask_row, text="Ask Ollama", command=self.ask)
        self.ask_button.pack(side="left")
        self.ask_output = self._text_area(ask_tab)

        history_tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(history_tab, text="History")
        history_toolbar = ttk.Frame(history_tab)
        history_toolbar.pack(fill="x", pady=(0, 10))
        ttk.Label(history_toolbar, text="Conversation saved locally on this device").pack(side="left")
        self.clear_history_button = ttk.Button(
            history_toolbar, text="Clear history", command=self.clear_history
        )
        self.clear_history_button.pack(side="right")
        self.history_output = self._text_area(history_tab)


        self.status_var = tk.StringVar(value="Ready · local index")
        status = ttk.Label(outer, textvariable=self.status_var, style="Muted.TLabel")
        status.pack(fill="x", pady=(10, 0))

        self.refresh_sources()
        self.root.after(120, self._poll_events)

    def _text_area(self, parent):
        tk = self.tk
        ttk = self.ttk
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        widget = tk.Text(
            frame,
            wrap="word",
            background="#0b1220",
            foreground="#e8eef8",
            insertbackground="#ffffff",
            relief="flat",
            padx=12,
            pady=10,
            font=("TkFixedFont", 10),
        )
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=widget.yview)
        widget.configure(yscrollcommand=scrollbar.set)
        widget.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        widget.insert("1.0", "Your results will appear here.")
        widget.configure(state="disabled")
        return widget

    def _write(self, widget, content: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def _run_task(
        self,
        label: str,
        task: Callable[[], object],
        on_success: Callable[[object], None] | None = None,
    ) -> None:
        if self.busy:
            self.status_var.set("Please wait for the current task to finish.")
            return
        self.busy = True
        self._set_busy(True)
        self.status_var.set(label)

        def worker() -> None:
            try:
                result = task()
                self.events.put((label, result, None, on_success))
            except Exception as exc:
                self.events.put((label, None, f"{type(exc).__name__}: {exc}", on_success))

        threading.Thread(target=worker, name="zephyron-worker", daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for widget in (
            self.add_folder_button,
            self.add_files_button,
            self.refresh_button,
            self.rebuild_button,
            self.remove_button,
            self.clear_history_button,
            self.search_button,
            self.ask_button,
            self.refresh_models_button,
            self.pull_model_button,
            self.embed_button,
        ):
            widget.configure(state=state)

    def _poll_events(self) -> None:
        try:
            label, result, error, callback = self.events.get_nowait()
        except queue.Empty:
            self.root.after(120, self._poll_events)
            return

        if label == "__progress__":
            self.status_var.set(str(result))
            self.root.after(120, self._poll_events)
            return

        self.busy = False
        self._set_busy(False)
        if error:
            self.status_var.set(f"{label} failed")
            from tkinter import messagebox
            messagebox.showerror("Zephyron AI", error, parent=self.root)
        else:
            self.status_var.set(f"{label} complete")
            if callback:
                callback(result)
        self.root.after(120, self._poll_events)

    def _open_database(self) -> KnowledgeBase:
        return KnowledgeBase(self.database_path)

    def add_folder(self) -> None:
        from tkinter import filedialog

        selected = filedialog.askdirectory(parent=self.root, title="Choose a folder to index")
        if not selected:
            return

        def task():
            with self._open_database() as kb:
                return kb.index_path(selected)

        def done(counts):
            self.status_var.set(
                f"Folder indexed · {counts['indexed']} added · "
                f"{counts['unchanged']} unchanged · {counts['errors']} errors"
            )
            self.refresh_sources()

        self._run_task("Indexing folder", task, done)

    def add_files(self) -> None:
        from tkinter import filedialog

        selected = filedialog.askopenfilenames(parent=self.root, title="Choose documents to index")
        if not selected:
            return

        def task():
            totals = {"indexed": 0, "unchanged": 0, "errors": 0}
            with self._open_database() as kb:
                for path in selected:
                    counts = kb.index_path(path)
                    for key in totals:
                        totals[key] += counts[key]
            return totals

        def done(counts):
            self.status_var.set(
                f"Files indexed · {counts['indexed']} added · "
                f"{counts['unchanged']} unchanged · {counts['errors']} errors"
            )
            self.refresh_sources()

        self._run_task("Indexing selected files", task, done)

    def rebuild_folder(self) -> None:
        from tkinter import filedialog

        selected = filedialog.askdirectory(parent=self.root, title="Choose a folder to rebuild")
        if not selected:
            return

        def task():
            with self._open_database() as kb:
                return kb.rebuild_path(selected)

        def done(counts):
            self.status_var.set(
                f"Rebuild complete · {counts['indexed']} indexed · "
                f"{counts['removed']} stale removed · {counts['errors']} errors"
            )
            self.refresh_sources()

        self._run_task("Rebuilding selected index", task, done)

    def refresh_sources(self) -> None:
        def task():
            with self._open_database() as kb:
                return kb.list_documents(), kb.get_history()

        def done(result):
            documents, history = result
            for item in self.source_tree.get_children():
                self.source_tree.delete(item)
            self.source_rows.clear()
            for number, document in enumerate(documents):
                iid = str(number)
                self.source_rows[iid] = document
                path = str(document["path"])
                marker = "Present" if document["exists"] else "Missing"
                self.source_tree.insert(
                    "",
                    "end",
                    iid=iid,
                    text=Path(path).name or path,
                    values=(document["chunks"], marker),
                )
            self._render_history(history)
            self.status_var.set(f"{len(documents)} indexed source(s)")

        self._run_task("Refreshing source library", task, done)


    def _render_history(self, messages) -> None:
        if not messages:
            self._write(self.history_output, "No saved conversation history yet.")
            return
        blocks = []
        for item in messages:
            blocks.append(
                f"{item['created_at']}  ·  {item['role'].upper()}\n{item['content']}"
            )
        self._write(self.history_output, "\n\n" + ("-" * 72 + "\n\n").join(blocks))

    def clear_history(self) -> None:
        from tkinter import messagebox

        if not messagebox.askyesno(
            "Clear local history",
            "Delete the saved conversation history from this device?",
            parent=self.root,
        ):
            return

        def task():
            with self._open_database() as kb:
                return kb.clear_history()

        def done(count):
            self._render_history([])
            self.status_var.set(f"Deleted {count} saved message(s).")

        self._run_task("Clearing local history", task, done)

    def remove_selected(self) -> None:
        from tkinter import messagebox

        selection = self.source_tree.selection()
        if not selection:
            self.status_var.set("Select a source to remove.")
            return
        document = self.source_rows.get(selection[0])
        if not document:
            return
        path = str(document["path"])
        if not messagebox.askyesno(
            "Remove from index",
            f"Remove this source and its indexed text?\n\n{path}\n\nThe original file will not be deleted.",
            parent=self.root,
        ):
            return

        def task():
            with self._open_database() as kb:
                return kb.remove_document(path)

        def done(removed):
            self.status_var.set("Source removed from index." if removed else "Source was not found.")
            self.refresh_sources()

        self._run_task("Removing source", task, done)

    def search(self) -> None:
        query = self.search_var.get().strip()
        if not query:
            self.status_var.set("Enter a search query.")
            return

        def task():
            with self._open_database() as kb:
                return kb.search(query, limit=10)

        def done(results: list[SearchResult]):
            if not results:
                self._write(self.search_output, "No matching passages. Add documents with the Add folder or Add files buttons.")
                return
            blocks = []
            for number, item in enumerate(results, start=1):
                blocks.append(
                    f"[{number}] {item.path} · chunk {item.chunk_index + 1} · BM25 {item.score:.3f}\n"
                    f"{item.text}\n"
                )
            self._write(self.search_output, "\n" + ("-" * 76 + "\n").join(blocks))

        self._run_task("Searching local index", task, done)


    def refresh_models(self) -> None:
        url = os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL)

        def task():
            return list_ollama_models(base_url=url)

        def done(models):
            names = [str(item["name"]) for item in models]
            self.chat_model_combo.configure(values=names)
            self.embedding_model_combo.configure(values=names)
            self.status_var.set(
                f"Loaded {len(names)} locally installed Ollama model(s). "
                "Embedding models may be listed separately by their name."
            )

        self._run_task("Checking local Ollama models", task, done)

    def pull_model(self) -> None:
        from tkinter import simpledialog

        model = simpledialog.askstring(
            "Pull local model",
            "Enter an Ollama model name (for example, llama3.2:1b or nomic-embed-text):",
            parent=self.root,
        )
        if not model or not model.strip():
            return
        url = os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL)

        def task():
            return pull_ollama_model(
                model.strip(),
                base_url=url,
                progress=lambda status: self.events.put(
                    ("__progress__", status, None, None)
                ),
            )

        def done(result):
            self.status_var.set(f"Model installed locally: {result}")
            self.refresh_models()

        self._run_task(f"Pulling model {model.strip()}", task, done)

    def build_embeddings(self) -> None:
        model = self.embedding_model_var.get().strip()
        if not model:
            self.status_var.set("Choose an embedding model first.")
            return
        url = os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL)

        def task():
            with self._open_database() as kb:
                return kb.embed_missing_chunks(model, base_url=url)

        def done(counts):
            self.status_var.set(
                f"Local embeddings ready · {counts['embedded']} created · "
                f"{counts['unchanged']} already current"
            )

        self._run_task(f"Building embeddings with {model}", task, done)

    def ask(self) -> None:
        question = self.question_var.get().strip()
        if not question:
            self.status_var.set("Enter a question first.")
            return

        model = self.chat_model_var.get().strip() or DEFAULT_MODEL
        embedding_model = self.embedding_model_var.get().strip()
        url = os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL)

        def task():
            with self._open_database() as kb:
                passages = (
                    kb.hybrid_search(question, embedding_model, limit=5, base_url=url)
                    if embedding_model else kb.search(question, limit=5)
                )
            if not passages:
                raise RuntimeError("No matching source passages. Index documents first or try another question.")
            answer = ask_ollama(question, passages, model=model, base_url=url)
            with self._open_database() as kb:
                kb.save_message("user", question)
                kb.save_message("assistant", answer)
                history = kb.get_history()
            return answer, passages, history

        def done(result):
            answer, passages, history = result
            sources = "\n".join(
                f"[Source {i}] {hit.path} · chunk {hit.chunk_index + 1}"
                for i, hit in enumerate(passages, start=1)
            )
            self._write(self.ask_output, f"{answer}\n\nSources\n-------\n{sources}")
            self._render_history(history)

        self._run_task("Asking local Ollama model", task, done)


def launch(database_path: Path | str | None = None) -> None:
    """Start the desktop app. Requires Tkinter from the operating system."""
    try:
        import tkinter as tk
    except ImportError as exc:
        raise ImportError(
            "Tkinter is not installed. Install your operating system's python3-tk package."
        ) from exc

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise RuntimeError(
            "Cannot open the desktop window. Make sure a graphical desktop session is available."
        ) from exc
    ZephyronDesktop(root, database_path)
    root.mainloop()
