import os
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import subprocess
import threading
import queue
import shutil

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
if not (ROOT / "topics.txt").exists() and (ROOT / "topics.example.txt").exists():
    shutil.copyfile(ROOT / "topics.example.txt", ROOT / "topics.txt")

class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AI Video Studio")
        self.geometry("1180x800")
        self.minsize(950, 680)
        self.configure(bg="#0b1220")
        self.option_add("*Font", "Arial 10")
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background="#111c30", foreground="#e2e8f0", fieldbackground="#1e293b", bordercolor="#334155", font=("Arial", 10))
        style.configure("TFrame", background="#111c30")
        style.configure("TLabel", background="#111c30", foreground="#e2e8f0")
        style.configure("TButton", padding=(14,9), background="#24344d", foreground="#f8fafc")
        style.map("TButton", background=[("active","#354965"),("disabled","#182438")], foreground=[("disabled","#64748b")])
        style.configure("Start.TButton", background="#087f65", foreground="white", font=("Arial",11,"bold"))
        style.map("Start.TButton", background=[("disabled","#24344d"),("active","#0a9879")])
        style.configure("Stop.TButton", background="#b91c36", foreground="white", font=("Arial",11,"bold"))
        style.map("Stop.TButton", background=[("disabled","#24344d"),("active","#e11d48")])
        style.configure("TNotebook", background="#0b1220", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(20,12), background="#1e293b", foreground="#a5b4cf")
        style.map("TNotebook.Tab", background=[("selected","#334d82")], foreground=[("selected","white")])
        style.map("TCombobox", fieldbackground=[("readonly","#1e293b")], foreground=[("readonly","#f8fafc")])
        style.configure("TCheckbutton", background="#111c30", foreground="#e2e8f0")
        self.option_add("*TCombobox*Listbox.background", "#1e293b")
        self.option_add("*TCombobox*Listbox.foreground", "#ffffff")
        self.option_add("*Text.background", "#0b1220")
        self.option_add("*Text.foreground", "#dbeafe")
        self.option_add("*Text.insertBackground", "#ffffff")
        self.option_add("*Text.relief", "flat")
        header = tk.Frame(self,bg="#0b1220",padx=24,pady=18)
        header.pack(fill="x")
        tk.Label(header,text="AI  /  VIDEO STUDIO",font=("Arial",24,"bold"),fg="#f8fafc",bg="#0b1220").pack(side="left")
        self.state_label = tk.Label(header,text="●  READY",font=("Arial",11,"bold"),fg="#34d399",bg="#0b1220")
        self.state_label.pack(side="right")
        tk.Label(self,text="CREATE   /   AUTOMATE   /   PUBLISH",fg="#93a9cc",bg="#0b1220",font=("Arial",10,"bold"),anchor="w",padx=26).pack(fill="x")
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
        ttk.Label(home, text="Automation workspace", font=("Arial", 20,"bold")).pack(anchor="w")
        ttk.Label(home,text="Choose a workflow and publishing destinations.").pack(anchor="w",pady=(2,12))
        ttk.Combobox(home, textvariable=self.mode, state="readonly", values=["Generate and publish", "Generate only", "Upload directory only"]).pack(fill="x", pady=8)
        ttk.Checkbutton(home, text="YouTube", variable=self.yt).pack(anchor="w")
        ttk.Checkbutton(home, text="Instagram", variable=self.ig).pack(anchor="w")
        ttk.Entry(home, textvariable=self.folder).pack(fill="x", pady=8)
        ttk.Button(home, text="Select video directory", command=lambda: self.folder.set(filedialog.askdirectory())).pack(anchor="w")
        actions = ttk.Frame(home)
        actions.pack(fill="x",pady=12)
        self.start_button = ttk.Button(actions,text="Start automation",style="Start.TButton",command=self.start)
        self.start_button.pack(side="left",padx=(0,8))
        self.stop_button = ttk.Button(actions,text="Stop",style="Stop.TButton",command=self.stop,state="disabled")
        self.stop_button.pack(side="left",padx=(0,8))
        ttk.Button(actions,text="Open videos",command=self.open_output).pack(side="left")
        ttk.Label(home,text="Activity log  •  Stop finishes the current job safely.",font=("Arial",10,"bold")).pack(anchor="w")
        self.log = scrolledtext.ScrolledText(home, height=20, state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True, pady=8)
        self.editors = {}
        for name in (".env", "topics.txt"):
            tab = ttk.Frame(tabs, padding=12)
            tabs.add(tab, text="Settings" if name == ".env" else "Topics")
            editor = tk.Text(tab, undo=True, wrap="none")
            editor.pack(fill="both", expand=True)
            path = ROOT / name
            if path.exists():
                editor.insert("1.0", path.read_text(encoding="utf-8-sig"))
            self.editors[name] = editor
            ttk.Button(tab, text="Save", command=lambda n=name: self.save(n)).pack(anchor="w")
        custom = ttk.Frame(tabs, padding=12)
        tabs.add(custom,text="Custom media")
        ttk.Label(custom,text="Create a Short or Reel from your media",font=("Arial",18,"bold")).pack(anchor="w")
        self.custom_files = []
        media_frame = ttk.Frame(custom)
        media_frame.pack(fill="x",pady=6)
        self.media_list = tk.Listbox(media_frame,height=7,background="#0b1220",foreground="#dbeafe")
        self.media_list.pack(side="left",fill="both",expand=True)
        scroll = ttk.Scrollbar(media_frame,command=self.media_list.yview)
        scroll.pack(side="right",fill="y")
        self.media_list.configure(yscrollcommand=scroll.set)
        buttons = ttk.Frame(custom)
        buttons.pack(fill="x")
        for label,cmd in [("Add images / videos",self.add_custom),("Remove",lambda:self.move_custom(0)),("Move up",lambda:self.move_custom(-1)),("Move down",lambda:self.move_custom(1))]:
            ttk.Button(buttons,text=label,command=cmd).pack(side="left")
        ttk.Label(custom,text="Narration script (optional; uses configured ElevenLabs voice)").pack(anchor="w",pady=(8,0))
        self.custom_script = scrolledtext.ScrolledText(custom,height=5,wrap="word")
        self.custom_script.pack(fill="both",expand=True)
        controls_custom = ttk.Frame(custom)
        controls_custom.pack(fill="x",pady=8)
        ttk.Label(controls_custom,text="Target seconds").pack(side="left")
        self.custom_duration = tk.StringVar(value="30")
        ttk.Spinbox(controls_custom,from_=15,to=60,textvariable=self.custom_duration,width=5).pack(side="left",padx=8)
        ttk.Button(controls_custom,text="Generate local video",command=self.generate_custom).pack(side="left")
        ttk.Button(controls_custom,text="Open videos",command=self.open_output).pack(side="left")
        ttk.Label(custom,text="Exports 1080 x 1920 MP4. Original clip audio is muted. Progress appears in Activity log.").pack(anchor="w")
        auth = ttk.Frame(tabs, padding=16)
        tabs.add(auth, text="Authentication")
        ttk.Label(auth, text="Publishing accounts", font=("Arial",20,"bold")).pack(anchor="w")
        ttk.Label(auth, text="Import your Google Desktop OAuth JSON, then connect YouTube. Set Instagram token and user ID in Settings.").pack(anchor="w",pady=12)
        ttk.Button(auth,text="Import YouTube OAuth JSON",command=self.import_youtube).pack(anchor="w",pady=5)
        ttk.Button(auth,text="Connect / test YouTube",command=lambda:self.test_auth("youtube")).pack(anchor="w",pady=5)
        ttk.Button(auth,text="Test Instagram connection",command=lambda:self.test_auth("instagram")).pack(anchor="w",pady=5)
        self.auth_status = ttk.Label(auth,text="Connection results appear in Activity log.")
        self.auth_status.pack(anchor="w",pady=12)
        dashboard = ttk.Frame(tabs, padding=12)
        tabs.add(dashboard, text="Reports and publishing")
        self.report_text = scrolledtext.ScrolledText(dashboard, height=22, wrap="word")
        controls = ttk.Frame(dashboard)
        controls.pack(fill="x")
        for label, flag in [("Today","--today"),("Yesterday","--yesterday"),("Weekly","--weekly"),("Monthly","--monthly"),("Failed","--failed"),("Pending","--pending"),("Review","--review"),("Export CSV","--export")]:
            ttk.Button(controls,text=label,command=lambda f=flag:self.report_command([f]+(["csv"] if f=="--export" else []))).pack(side="left")
        self.report_text.pack(fill="both",expand=True)
        publish = ttk.Frame(dashboard)
        publish.pack(fill="x",pady=8)
        self.publish_platform = tk.StringVar(value="both")
        ttk.Combobox(publish,textvariable=self.publish_platform,values=["both","youtube","instagram"],state="readonly",width=12).pack(side="left")
        self.publish_ids = ttk.Entry(publish,width=25)
        self.publish_ids.pack(side="left")
        ttk.Label(publish,text="Job IDs (space separated)").pack(side="left")
        ttk.Button(publish,text="Publish IDs",command=self.publish_selected).pack(side="left")
        ttk.Button(publish,text="Retry failed",command=lambda:self.publish_command(["--retry-all",self.publish_platform.get()])).pack(side="left")
        self.after(150, self.poll)
        self.protocol("WM_DELETE_WINDOW", self.close)
    def add_custom(self):
        for file in filedialog.askopenfilenames(filetypes=[("Media","*.jpg *.jpeg *.png *.webp *.bmp *.mp4 *.mov *.mkv *.avi *.webm")]):
            self.custom_files.append(file)
            self.media_list.insert("end",file)

    def move_custom(self, direction):
        selection = self.media_list.curselection()
        if not selection:
            return
        i = selection[0]
        if direction == 0:
            self.custom_files.pop(i)
        elif 0 <= i+direction < len(self.custom_files):
            self.custom_files[i],self.custom_files[i+direction] = self.custom_files[i+direction],self.custom_files[i]
            i += direction
        self.media_list.delete(0,"end")
        for file in self.custom_files:
            self.media_list.insert("end",file)
        if self.custom_files:
            self.media_list.selection_set(min(i,len(self.custom_files)-1))

    def generate_custom(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Wait for the current job.")
            return
        import json
        try:
            seconds = int(self.custom_duration.get())
            if not self.custom_files or not 15 <= seconds <= 60:
                raise ValueError("Select media and a duration from 15 to 60 seconds.")
            self.save(".env")
            spec = ROOT / "database" / "custom_media_request.json"
            spec.parent.mkdir(exist_ok=True)
            spec.write_text(json.dumps({"files":self.custom_files,"duration":seconds,"script":self.custom_script.get("1.0","end-1c")},ensure_ascii=False),encoding="utf-8")
            (ROOT / ".studio-stop").unlink(missing_ok=True)
            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            env["PATH"] = str(ROOT / "bin") + os.pathsep + env.get("PATH","")
            self.proc = subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u","-m","services.custom_media",str(spec)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            threading.Thread(target=self.read_logs,args=(self.proc,),daemon=True).start()
            messagebox.showinfo("Rendering","Custom video started. See Activity log for progress.")
        except Exception as error:
            messagebox.showerror("Custom media",str(error))

    def import_youtube(self):
        if self.proc and self.proc.poll() is None:
            return
        import json
        from dotenv import dotenv_values
        source = filedialog.askopenfilename(filetypes=[("JSON files","*.json")])
        if not source:
            return
        try:
            data = json.loads(Path(source).read_text(encoding="utf-8-sig"))
            if not isinstance(data.get("installed"), dict):
                raise ValueError("Select a Google Desktop OAuth client JSON.")
            self.save(".env")
            dest = ROOT / (dotenv_values(ROOT / ".env").get("YOUTUBE_CLIENT_SECRET_FILE") or "client_secret.json")
            if dest.exists() and not messagebox.askyesno("Replace credentials","Replace the existing OAuth client file? Existing tokens are retained."):
                return
            if Path(source).resolve() != dest.resolve():
                shutil.copyfile(source,dest)
            self.auth_status.configure(text="OAuth client imported. Click Connect / test YouTube.")
        except Exception as error:
            messagebox.showerror("Import failed",str(error))

    def test_auth(self, platform):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Stop automation first.")
            return
        self.save(".env")
        code = ("from dotenv import load_dotenv; load_dotenv(override=True); "
                "from publishers.youtube import YouTubePublisher; YouTubePublisher(); print('YouTube authentication successful')"
                if platform == "youtube" else
                "from publishers.instagram import InstagramPublisher; p=InstagramPublisher(); p.verify_account(); p.close(); print('Instagram authentication successful')")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        self.proc = subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u","-c",code],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.auth_status.configure(text="Connection test started. See Activity log for result.")
        threading.Thread(target=self.read_logs,args=(self.proc,),daemon=True).start()

    def report_command(self, args):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Stop worker before running report commands.")
            return
        self.launch_command(args, report=True)

    def publish_selected(self):
        ids = self.publish_ids.get().split()
        if not ids or not all(i.isdigit() for i in ids):
            messagebox.showerror("Job IDs","Enter numeric job IDs.")
            return
        self.publish_command(["--publish", *ids, "--platform", self.publish_platform.get()])

    def publish_command(self, args):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Stop worker before publishing.")
            return
        if messagebox.askyesno("Publish","Publish eligible existing videos to selected accounts?"):
            self.save(".env")
            (ROOT / ".studio-stop").unlink(missing_ok=True)
            self.launch_command(args, report=True)

    def launch_command(self, args, report=False):
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PATH"] = str(ROOT / "bin") + os.pathsep + env.get("PATH","")
        self.report_text.delete("1.0","end")
        self.proc = subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u",str(ROOT/"check_status.py"),*args],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        threading.Thread(target=self.read_logs,args=(self.proc,),daemon=True).start()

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
        if mode == "Upload directory only" and (not self.folder.get().strip() or not Path(self.folder.get()).is_dir()):
            messagebox.showerror("Settings", "Select a video directory.")
            return
        if (yt or ig) and not messagebox.askyesno("Publish", "Publish videos to the selected accounts?"):
            return
        for k,v in {"AUTO_PUBLISH":str(yt).lower(),"INSTAGRAM_AUTO_PUBLISH":str(ig).lower(),"BATCH_VIDEO_DURATION":"25"}.items():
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
        secrets = [v for k,v in dotenv_values(ROOT / ".env").items() if v and not k.endswith("_FILE") and any(x in k for x in ("KEY","TOKEN","SECRET"))]
        for line in proc.stdout:
            for secret in secrets:
                line = line.replace(secret,"[REDACTED]")
            self.events.put(line)
        self.events.put(f"Worker exited: {proc.wait()}\n")
    def poll(self):
        self.log.configure(state="normal")
        while not self.events.empty():
            line = self.events.get_nowait()
            follow_log = self.log.yview()[1] >= 0.99
            follow_report = self.report_text.yview()[1] >= 0.99
            self.log.insert("end",line)
            self.report_text.insert("end",line)
            if follow_log: self.log.see("end")
            if follow_report: self.report_text.see("end")
        self.log.configure(state="disabled")
        running = self.proc is not None and self.proc.poll() is None
        stopping = running and (ROOT / ".studio-stop").exists()
        self.start_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running and not stopping else "disabled")
        self.state_label.configure(text="●  STOPPING" if stopping else "●  RUNNING" if running else "●  READY",fg="#fbbf24" if stopping else "#60a5fa" if running else "#34d399")
        self.after(150,self.poll)
    def stop(self):
        if self.proc and self.proc.poll() is None:
            (ROOT / ".studio-stop").touch()
            self.events.put("Stop requested. Finishing current job safely.\n")
    def close(self):
        if self.proc and self.proc.poll() is None:
            self.stop()
            messagebox.showinfo("Stopping","Wait for the current job to finish before closing.")
            return
        self.destroy()

if __name__ == "__main__":
    Studio().mainloop()
