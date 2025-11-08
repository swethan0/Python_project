import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError
from pathlib import Path

class YouTubeDownloader(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Downloader")
        self.geometry("780x260")
        self.resizable(False, False)

        self.url_var = tk.StringVar()
        self.folder_var = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.progress_var = tk.IntVar(value=0)
        self.status_var = tk.StringVar(value="Idle")
        self.quality_var = tk.StringVar(value="Best")
        self.info = None

        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 12, "pady": 8}

        # Row: URL + Fetch
        row1 = ttk.Frame(self); row1.pack(fill="x", **pad)
        ttk.Label(row1, text="YouTube URL:").pack(side="left")
        ttk.Entry(row1, textvariable=self.url_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row1, text="Fetch", command=self.fetch).pack(side="left")

        # Row: Select Quality (the dropdown you want)
        row2 = ttk.Frame(self); row2.pack(fill="x", **pad)
        ttk.Label(row2, text="Select Quality:").pack(side="left")
        self.quality_combo = ttk.Combobox(
            row2,
            textvariable=self.quality_var,
            state="readonly",
            values=["Best", "2160p", "1440p", "1080p", "720p", "480p", "360p", "240p", "144p"],
            width=12
        )
        self.quality_combo.current(0)
        self.quality_combo.pack(side="left", padx=8)

        # Row: Save to + Browse
        row3 = ttk.Frame(self); row3.pack(fill="x", **pad)
        ttk.Label(row3, text="Save to:").pack(side="left")
        ttk.Entry(row3, textvariable=self.folder_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row3, text="Browse...", command=self.pick_folder).pack(side="left")

        # Row: Progress + Status
        row4 = ttk.Frame(self); row4.pack(fill="x", **pad)
        self.pbar = ttk.Progressbar(row4, orient="horizontal", mode="determinate", maximum=100,
                                    variable=self.progress_var)
        self.pbar.pack(fill="x")
        ttk.Label(self, textvariable=self.status_var).pack(anchor="w", padx=14)

        # Row: Buttons
        row5 = ttk.Frame(self); row5.pack(fill="x", **pad)
        self.download_btn = ttk.Button(row5, text="Download", command=self.download, state="disabled")
        self.download_btn.pack(side="left")
        ttk.Button(row5, text="Open Folder", command=self.open_folder).pack(side="left", padx=8)

        try:
            style = ttk.Style()
            for theme in ("vista", "clam", "default"):
                if theme in style.theme_names():
                    style.theme_use(theme); break
        except Exception:
            pass

    def pick_folder(self):
        path = filedialog.askdirectory(initialdir=self.folder_var.get() or str(Path.home()))
        if path:
            self.folder_var.set(path)

    def fetch(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Please paste a YouTube link.")
            return

        self.status_var.set("Fetching video info…")
        self.progress_var.set(0)
        self.download_btn.config(state="disabled")

        def worker():
            try:
                opts = {"quiet": True, "no_warnings": True}
                with YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                self.info = info

                def update_resolutions():
                    heights = set()
                    for f in info.get("formats", []) or []:
                        h = f.get("height"); vcodec = f.get("vcodec")
                        if isinstance(h, int) and h > 0 and vcodec and vcodec != "none":
                            heights.add(h)
                    if heights:
                        values = ["Best"] + [f"{h}p" for h in sorted(heights, reverse=True)]
                        self.quality_combo.configure(values=values)
                        if self.quality_var.get() not in values:
                            self.quality_var.set("Best")
                    self.status_var.set("Ready to download.")
                    self.download_btn.config(state="normal")

                self.after(0, update_resolutions)
            except DownloadError as e:
                self.after(0, lambda: messagebox.showerror("Fetch failed", str(e)))
                self.after(0, lambda: self.status_var.set("Fetch failed."))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", str(e)))
                self.after(0, lambda: self.status_var.set("Fetch failed."))

        threading.Thread(target=worker, daemon=True).start()

    def _format_selector(self):
        selected = (self.quality_var.get() or "Best").strip()
        if selected == "Best":
            return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
        try:
            height = int(selected.rstrip("p"))
        except ValueError:
            height = None
        if height:
            return (
                f"bestvideo[ext=mp4][height<={height}]+bestaudio[ext=m4a]/"
                f"best[ext=mp4][height<={height}]/"
                f"best[height<={height}]"
            )
        return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"

    def download(self):
        folder = self.folder_var.get().strip() or str(Path.home() / "Downloads")
        os.makedirs(folder, exist_ok=True)
        self.progress_var.set(0)
        self.status_var.set("Starting download…")
        self.download_btn.config(state="disabled")

        def hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                percent = int(downloaded * 100 / total) if total else 0
                self.after(0, lambda: self.progress_var.set(percent))
                self.after(0, lambda: self.status_var.set(f"Downloading… {percent}%"))
            elif d.get("status") == "finished":
                self.after(0, lambda: self.progress_var.set(100))
                self.after(0, lambda: self.status_var.set("Processing…"))

        ydl_opts = {
            "format": self._format_selector(),
            "merge_output_format": "mp4",
            "outtmpl": os.path.join(folder, "%(title)s.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [hook],
        }

        def worker():
            try:
                with YoutubeDL(ydl_opts) as ydl:
                    ydl.download([self.url_var.get().strip()])
                self.after(0, lambda: self.status_var.set("✅ Download complete!"))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Download failed", str(e)))
                self.after(0, lambda: self.status_var.set("Download failed."))
            finally:
                self.after(0, lambda: self.download_btn.config(state="normal"))

        threading.Thread(target=worker, daemon=True).start()

    def open_folder(self):
        path = self.folder_var.get().strip()
        if not os.path.isdir(path):
            return
        try:
            if os.name == "nt":
                os.startfile(path)
            elif hasattr(os, "uname") and os.uname().sysname == "Darwin":
                os.system(f'open "{path}"')
            else:
                os.system(f'xdg-open "{path}"')
        except Exception:
            pass

if __name__ == "__main__":
    YouTubeDownloader().mainloop()
