import os
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess
import threading
import queue
import shutil

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)

class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AI Video Studio")
        self.geometry("1000x720")
        self.proc = None
        self.events = queue.Queue()
        self.mode = tk.StringVar(value="Generate and publish")
        self.yt = tk.BooleanVar(value=False)
        self.ig = tk.BooleanVar(value=False)
        self.folder = tk.StringVar()
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=12)
        home = ttk.Frame(tabs, padding=16)
        tabs.add(home, text="Automation")
        ttk.Label(home, text="AI Video Studio", font=("Segoe UI", 22)).pack(anchor="w")
        ttk.Combobox(home, textvariable=self.mode, state="readonly", values=["Generate and publish", "Generate only", "Upload directory only"]).pack(fill="x", pady=8)
        ttk.Checkbutton(home, text="YouTube", variable=self.yt).pack(anchor="w")
        ttk.Checkbutton(home, text="Instagram", variable=self.ig).pack(anchor="w")
        ttk.Entry(home, textvariable=self.folder).pack(fill="x", pady=8)
        ttk.Button(home, text="Select video directory", command=lambda: self.folder.set(filedialog.askdirectory())).pack(anchor="w")
        ttk.Button(home, text="Start", command=self.start).pack(side="top", anchor="w", pady=4)
        ttk.Button(home, text="Stop after current job", command=self.stop).pack(anchor="w")
        ttk.Button(home, text="Open source directory", command=lambda: os.startfile(ROOT)).pack(anchor="w")
        ttk.Button(home, text="Open output", command=lambda: self.open_output()).pack(anchor="w")
        self.log = tk.Text(home, height=20, state="disabled")
        self.log.pack(fill="both", expand=True, pady=8)
        self.editors = {}
        for name in (".env", "topics.txt"):
            tab = ttk.Frame(tabs, padding=12)
            tabs.add(tab, text=name)
            editor = tk.Text(tab, undo=True, wrap="none")
            editor.pack(fill="both", expand=True)
            path = ROOT / name
            if path.exists():
                editor.insert("1.0", path.read_text(encoding="utf-8-sig"))
            self.editors[name] = editor
            ttk.Button(tab, text="Save", command=lambda n=name: self.save(n)).pack(anchor="w")
        self.after(150, self.poll)
        self.protocol("WM_DELETE_WINDOW", self.close)
    def save(self, name):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running", "Stop automation before changing settings.")
            return
        path = ROOT / name
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(self.editors[name].get("1.0", "end-1c"), encoding="utf-8")
        tmp.replace(path)
    def open_output(self):
        (ROOT / "output").mkdir(exist_ok=True)
        os.startfile(ROOT / "output")
    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        from dotenv import set_key
        self.save(".env")
        self.save("topics.txt")
        mode = self.mode.get()
        yt = self.yt.get() and mode != "Generate only"
        ig = self.ig.get() and mode != "Generate only"
        if mode != "Generate only" and not (yt or ig):
            messagebox.showerror("Settings", "Select at least one publishing platform.")
            return
        if mode == "Upload directory only" and not Path(self.folder.get()).is_dir():
            messagebox.showerror("Settings", "Select a video directory.")
            return
        if (yt or ig) and not messagebox.askyesno("Publish", "Publish videos to the selected accounts?"):
            return
        for k,v in {"AUTO_PUBLISH":str(yt).lower(),"INSTAGRAM_AUTO_PUBLISH":str(ig).lower(),"BATCH_VIDEO_DURATION":"30"}.items():
            set_key(str(ROOT / ".env"), k, v)
        self.editors[".env"].delete("1.0","end")
        self.editors[".env"].insert("1.0",(ROOT / ".env").read_text(encoding="utf-8"))
        stop = ROOT / ".studio-stop"
        stop.unlink(missing_ok=True)
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        env["PATH"] = str(ROOT / "bin") + os.pathsep + env.get("PATH","")
        args = [sys.executable.replace("pythonw.exe","python.exe"), "-u", str(ROOT / "studio_worker.py"), mode, self.folder.get()]
        self.proc = subprocess.Popen(args, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        threading.Thread(target=self.read_logs, args=(self.proc,), daemon=True).start()
    def read_logs(self, proc):
        from dotenv import dotenv_values
        secrets = [v for k,v in dotenv_values(ROOT / ".env").items() if v and any(x in k for x in ("KEY","TOKEN","SECRET"))]
        for line in proc.stdout:
            for secret in secrets:
                line = line.replace(secret,"[REDACTED]")
            self.events.put(line)
        self.events.put(f"Worker exited: {proc.wait()}\n")
    def poll(self):
        self.log.configure(state="normal")
        while not self.events.empty():
            self.log.insert("end",self.events.get_nowait())
            self.log.see("end")
        self.log.configure(state="disabled")
        self.after(150,self.poll)
    def stop(self):
        (ROOT / ".studio-stop").touch()
    def close(self):
        if self.proc and self.proc.poll() is None:
            self.stop()
            messagebox.showinfo("Stopping","Wait for the current job to finish before closing.")
            return
        self.destroy()

if __name__ == "__main__":
    Studio().mainloop()
