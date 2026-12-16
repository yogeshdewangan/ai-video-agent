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

class SidebarPages(tk.Frame):
    def __init__(self, master):
        super().__init__(master,bg="#0b1120")
        self.nav = tk.Frame(self,bg="#111827",width=210)
        self.nav.pack(side="left",fill="y")
        self.nav.pack_propagate(False)
        tk.Label(self.nav,text="WORKSPACE",bg="#111827",fg="#94a3b8",font=("Arial",10,"bold"),anchor="w").pack(fill="x",padx=20,pady=(24,12))
        self.content = tk.Frame(self,bg="#0b1120")
        self.content.pack(side="left",fill="both",expand=True,padx=(20,0))
        self.pages = []
        self.buttons = []
        tk.Label(self.nav,text="ReelZentrix\nCreator workspace",justify="left",bg="#111827",fg="#94a3b8",font=("Arial",10)).pack(side="bottom",anchor="w",padx=20,pady=20)

    def add(self, page, text):
        index = len(self.pages)
        self.pages.append(page)
        button = tk.Button(self.nav,text=text,anchor="w",padx=18,pady=13,relief="flat",bd=0,highlightthickness=0,bg="#111827",fg="#cbd5e1",activebackground="#26354e",activeforeground="white",font=("Arial",11,"bold"),cursor="hand2",command=lambda:self.select(index))
        button.pack(fill="x",padx=10,pady=3)
        self.buttons.append(button)
        if index == 0:
            self.select(0)

    def select(self,index):
        for page in self.pages:
            page.pack_forget()
        for i,button in enumerate(self.buttons):
            button.configure(bg="#4338ca" if i==index else "#111827",fg="white" if i==index else "#cbd5e1")
        self.pages[index].pack(in_=self.content,fill="both",expand=True)


class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ReelZentrix")
        self.geometry("1320x860")
        self.minsize(1100, 740)
        self.configure(bg="#0b1220")
        self.option_add("*Font", "Arial 10")
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background="#111c30", foreground="#e2e8f0", fieldbackground="#1e293b", bordercolor="#334155", font=("Arial", 10))
        style.configure("TFrame", background="#111c30")
        style.configure("TLabel", background="#111c30", foreground="#e2e8f0")
        style.configure("TButton", padding=(12,10), background="#26354e", foreground="#f8fafc", borderwidth=0, relief="flat", focusthickness=0)
        style.map("TButton", background=[("active","#354965"),("disabled","#182438")], foreground=[("disabled","#64748b")])
        style.configure("Start.TButton", background="#4f46e5", foreground="white", font=("Arial",11,"bold"))
        style.map("Start.TButton", background=[("disabled","#24344d"),("active","#6366f1")])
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
        self.option_add("*Text.borderWidth", 0)
        self.option_add("*Text.highlightThickness", 0)
        self.option_add("*Text.padX", 12)
        self.option_add("*Text.padY", 10)
        header = tk.Frame(self,bg="#0b1220",padx=24,pady=18)
        header.pack(fill="x")
        tk.Label(header,text="ReelZentrix",font=("Arial",24,"bold"),fg="#f8fafc",bg="#0b1220").pack(side="left")
        version_file = ROOT / "version.txt"
        version = version_file.read_text(encoding="utf-8-sig").strip() if version_file.exists() else "Development"
        tk.Label(header,text=f"v{version}" if version != "Development" else version,font=("Arial",10,"bold"),fg="#94a3b8",bg="#0b1220").pack(side="right",padx=(16,0))
        self.state_label = tk.Label(header,text="●  READY",font=("Arial",11,"bold"),fg="#34d399",bg="#0b1220")
        self.state_label.pack(side="right")
        tk.Label(self,text="CREATE   /   AUTOMATE   /   PUBLISH",fg="#93a9cc",bg="#0b1220",font=("Arial",10,"bold"),anchor="w",padx=26).pack(fill="x")
        self.proc = None
        self.commands = {}
        self.events = queue.Queue()
        self.mode = tk.StringVar(value="Automatic")
        self.folder = tk.StringVar()
        self.auto_language = tk.StringVar(value="Hindi")
        self.auto_ratio = tk.StringVar(value="9:16")
        self.custom_language = tk.StringVar(value="Hindi")
        self.custom_ratio = tk.StringVar(value="9:16")
        self.animation_ratio = tk.StringVar(value="9:16")
        tabs = SidebarPages(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=12)
        automation = ttk.Frame(tabs.content, padding=8)
        tabs.add(automation, text="Automation")
        automation_tabs = ttk.Notebook(automation)
        automation_tabs.pack(fill="both",expand=True)
        home = ttk.Frame(automation_tabs,padding=12)
        automation_tabs.add(home,text="Workspace")
        ttk.Label(home, text="Automation workspace", font=("Arial", 20,"bold")).pack(anchor="w")
        ttk.Label(home,text="Create original short-form videos and review before publishing.").pack(anchor="w",pady=(4,16))
        cards = tk.Frame(home,bg="#111c30")
        cards.pack(fill="x",pady=(0,18))
        for heading, value, detail in [("OUTPUT","Full HD","Choose aspect ratio"),("TARGET","20–25 sec","Faceless workflow"),("PUBLISHING","Opt-in","Review account restrictions")]:
            tile = tk.Frame(cards,bg="#1e293b",padx=14,pady=12)
            tile.pack(side="left",fill="x",expand=True,padx=(0,8))
            tk.Label(tile,text=heading,bg="#1e293b",fg="#94a3b8",font=("Arial",9,"bold")).pack(anchor="w")
            tk.Label(tile,text=value,bg="#1e293b",fg="#f8fafc",font=("Arial",17,"bold")).pack(anchor="w",pady=5)
            tk.Label(tile,text=detail,bg="#1e293b",fg="#a5b4fc",font=("Arial",10)).pack(anchor="w")
        ttk.Label(home,text="WORKFLOW",font=("Arial",10,"bold")).pack(anchor="w")
        ttk.Combobox(home, textvariable=self.mode, state="readonly", values=["Automatic", "Upload directory only"]).pack(fill="x", pady=8)
        ttk.Label(home,text="Automatic: generate daily batch first, then publish oldest queued videos at dynamic intervals until 11:50 PM. Set daily limits in Restrictions.",wraplength=650).pack(anchor="w")
        self.format_controls(home,self.auto_language,self.auto_ratio)
        ttk.Entry(home, textvariable=self.folder).pack(fill="x", pady=8)
        ttk.Button(home, text="Select existing MP4 folder (upload only)", command=lambda: self.folder.set(filedialog.askdirectory())).pack(anchor="w")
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
            if name == ".env":
                tab = ttk.Frame(tabs.content,padding=12)
                tabs.add(tab,text="Settings")
            else:
                tab = ttk.Frame(automation_tabs,padding=12)
                automation_tabs.add(tab,text="Topics")
            ttk.Label(tab,text="Configuration" if name==".env" else "Video topics",font=("Arial",20,"bold")).pack(anchor="w",pady=(0,12))
            editor = scrolledtext.ScrolledText(tab, undo=True, wrap="word")
            editor.pack(fill="both", expand=True)
            path = ROOT / name
            if path.exists():
                editor.insert("1.0", path.read_text(encoding="utf-8-sig"))
            self.editors[name] = editor
            ttk.Button(tab, text="Save", command=lambda n=name: self.save(n)).pack(anchor="w")
        custom = ttk.Frame(tabs.content, padding=12)
        tabs.add(custom,text="Custom media")
        ttk.Label(custom,text="Create a Short or Reel from your media",font=("Arial",18,"bold")).pack(anchor="w")
        self.format_controls(custom,self.custom_language,self.custom_ratio)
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
        overlay_controls = ttk.Frame(custom)
        overlay_controls.pack(fill="x",pady=(6,0))
        self.custom_captions = tk.BooleanVar(value=False)
        self.custom_brand_enabled = tk.BooleanVar(value=False)
        self.custom_brand_name = tk.StringVar()
        ttk.Checkbutton(overlay_controls,text="Enable captions",variable=self.custom_captions).pack(side="left")
        ttk.Checkbutton(overlay_controls,text="Enable brand name",variable=self.custom_brand_enabled).pack(side="left",padx=8)
        ttk.Entry(overlay_controls,textvariable=self.custom_brand_name,width=24).pack(side="left",fill="x",expand=True)
        ttk.Label(overlay_controls,text="Top right").pack(side="left",padx=4)
        custom_publish = ttk.Frame(custom)
        custom_publish.pack(fill="x",pady=(6,0))
        self.custom_auto_youtube = tk.BooleanVar(value=False)
        self.custom_auto_instagram = tk.BooleanVar(value=False)
        ttk.Checkbutton(custom_publish,text="Auto publish to YouTube",variable=self.custom_auto_youtube).pack(side="left")
        ttk.Checkbutton(custom_publish,text="Auto publish to Instagram",variable=self.custom_auto_instagram).pack(side="left",padx=8)
        controls_custom = ttk.Frame(custom)
        controls_custom.pack(fill="x",pady=8)
        ttk.Label(controls_custom,text="Target seconds").pack(side="left")
        self.custom_duration = tk.StringVar(value="30")
        self.custom_auto_duration = tk.BooleanVar(value=True)
        ttk.Checkbutton(controls_custom,text="Auto duration",variable=self.custom_auto_duration).pack(side="left",padx=4)
        ttk.Spinbox(controls_custom,from_=15,to=300,textvariable=self.custom_duration,width=5).pack(side="left",padx=8)
        ttk.Button(controls_custom,text="Generate local video",command=self.generate_custom).pack(side="left")
        ttk.Button(controls_custom,text="Open videos",command=self.open_output).pack(side="left")
        ttk.Label(custom,text="Exports selected Full HD aspect ratio. Write narration in the selected language. Original clip audio is muted.").pack(anchor="w")
        custom_log_header = ttk.Frame(custom)
        custom_log_header.pack(fill="x",pady=(6,0))
        ttk.Label(custom_log_header,text="Custom media generation log",font=("Arial",11,"bold")).pack(side="left")
        self.custom_log = scrolledtext.ScrolledText(custom,height=7,wrap="word")
        self.custom_log.pack(fill="both",expand=True,pady=4)
        self.copy_button(custom_log_header,self.custom_log)
        animation = ttk.Frame(tabs.content, padding=16)
        tabs.add(animation,text="AI Animation")
        ttk.Label(animation,text="Pixabay Animation Studio",font=("Arial",20,"bold")).pack(anchor="w")
        ttk.Label(animation,text="Cartoon stories using Pixabay illustrations and stock animation clips. Local motion effects; no fal.ai charges.",wraplength=650).pack(anchor="w",pady=8)
        self.animation_topic = scrolledtext.ScrolledText(animation,height=3,wrap="word")
        self.animation_topic.pack(fill="x")
        self.animation_language = tk.StringVar(value="English")
        self.animation_duration = tk.StringVar(value="60")
        self.animation_motion = tk.StringVar(value="1")
        self.animation_budget = tk.StringVar(value="30")
        self.animation_style = tk.StringVar(value="Block-style cartoon")
        animation_options=ttk.Frame(animation)
        animation_options.pack(fill="x",pady=4)
        for col in range(2):
            animation_options.columnconfigure(col,weight=1)
        for i,(label,var,values) in enumerate([("Language",self.animation_language,["English","Hindi","Tamil","Telugu","Kannada"]),("Aspect ratio",self.animation_ratio,["9:16","16:9"]),("Target seconds",self.animation_duration,["15","30","45","60","90"]),("Preferred stock animation scenes",self.animation_motion,["0","1","2","3"]),("Cartoon style",self.animation_style,["Block-style cartoon","3D cartoon","2D cartoon","Animal stories"]),("Estimated budget INR",self.animation_budget,["15","30","50","75","100","150","200"])]):
            cell=ttk.Frame(animation_options)
            cell.grid(row=i//2,column=i%2,sticky="ew",padx=4,pady=2)
            ttk.Label(cell,text=label).pack(anchor="w")
            ttk.Combobox(cell,textvariable=var,values=values,state="readonly").pack(fill="x")
        animation_actions=ttk.Frame(animation)
        animation_actions.pack(fill="x",pady=4)
        self.animation_start=ttk.Button(animation_actions,text="Estimate and generate",command=self.generate_animation)
        self.animation_start.pack(side="left")
        self.animation_output=tk.StringVar(value="")
        ttk.Button(animation_actions,text="Open videos",command=lambda: os.startfile(self.animation_output.get()) if Path(self.animation_output.get()).is_dir() and self.animation_output.get() else self.open_output()).pack(side="left",padx=6)
        ttk.Entry(animation,textvariable=self.animation_output,state="readonly").pack(fill="x",pady=3)
        ttk.Label(animation,text="Requires PIXABAY_API_KEY, Claude and ElevenLabs. Budget is an estimate, not a spending cap.",wraplength=650).pack(anchor="w")
        ttk.Label(animation,text="Animation activity log",font=("Arial",10,"bold")).pack(anchor="w")
        animation_footer=ttk.Frame(animation)
        animation_footer.pack(side="bottom",fill="x")
        self.animation_log=scrolledtext.ScrolledText(animation,height=4,wrap="word")
        self.animation_log.pack(fill="both",expand=True,pady=4)
        self.copy_button(animation_footer,self.animation_log)

        reels = ttk.Frame(tabs.content,padding=16)
        tabs.add(reels,text="Reels from Videos")
        self.build_reels(reels)
        auth = ttk.Frame(tabs.content, padding=16)
        tabs.add(auth, text="Authentication")
        ttk.Label(auth,text="Publishing accounts",font=("Arial",20,"bold")).grid(row=0,column=0,sticky="w")
        auth.columnconfigure(0,weight=1)
        auth.rowconfigure(4,weight=1,minsize=90)
        ttk.Label(auth,text="Connect your publishing accounts or use existing credentials.",wraplength=650).grid(row=1,column=0,sticky="w",pady=4)
        auth_controls=ttk.Notebook(auth)
        auth_controls.grid(row=2,column=0,sticky="ew",pady=4)
        youtube=ttk.Frame(auth_controls,padding=4)
        instagram=ttk.Frame(auth_controls,padding=4)
        auth_controls.add(youtube,text="YouTube")
        auth_controls.add(instagram,text="Instagram")
        for panel,items in [(youtube,[("Import YouTube OAuth JSON",self.import_youtube),("Sign in with Google",lambda:self.test_auth("youtube_oauth")),("Test YouTube connection",lambda:self.test_auth("youtube")),("Use existing YouTube credentials",self.use_legacy_youtube)]),(instagram,[("Import long-lived token",self.import_instagram_token),("Sign in with Instagram",lambda:self.test_auth("instagram_oauth")),("Refresh token",lambda:self.test_auth("instagram_refresh")),("Continue with Facebook",lambda:self.test_auth("meta_oauth")),("Use existing credentials",self.use_legacy_instagram),("Test Instagram connection",lambda:self.test_auth("instagram"))])]:
            for col in range(2):
                panel.columnconfigure(col,weight=1)
            for i,(label,command) in enumerate(items):
                ttk.Button(panel,text=label,command=command).grid(row=i//2,column=i%2,sticky="ew",padx=3,pady=2)
        self.auth_status=ttk.Label(auth,text="Connection results appear below.",wraplength=650)
        self.auth_status.grid(row=3,column=0,sticky="ew",pady=4)
        self.auth_log=scrolledtext.ScrolledText(auth,height=4,wrap="word")
        self.auth_log.grid(row=4,column=0,sticky="nsew")
        auth_footer=ttk.Frame(auth)
        auth_footer.grid(row=5,column=0,sticky="ew")
        self.copy_button(auth_footer,self.auth_log)
        self.copy_button(home,self.log)
        dashboard = ttk.Frame(tabs.content, padding=12)
        tabs.add(dashboard, text="Reports and publishing")
        self.report_text = scrolledtext.ScrolledText(dashboard, height=22, wrap="word")
        controls = ttk.Frame(dashboard)
        controls.pack(fill="x")
        for label, flag in [("Today","--today"),("Yesterday","--yesterday"),("Weekly","--weekly"),("Monthly","--monthly"),("Failed","--failed"),("Pending","--pending"),("Review","--review"),("Export CSV","--export")]:
            ttk.Button(controls,text=label,command=lambda f=flag:self.export_csv() if f=="--export" else self.report_command([f])).grid(row=0 if flag in ("--today","--yesterday","--weekly","--monthly") else 1,column=(["--today","--yesterday","--weekly","--monthly","--failed","--pending","--review","--export"].index(flag)%4),sticky="ew",padx=3,pady=3)
        for column in range(4): controls.columnconfigure(column,weight=1)
        self.report_text.pack(fill="both",expand=True,pady=10)
        self.copy_button(dashboard,self.report_text)
        publish = ttk.Frame(dashboard)
        publish.pack(fill="x",pady=8)
        self.publish_platform = tk.StringVar(value="both")
        ttk.Combobox(publish,textvariable=self.publish_platform,values=["both","youtube","instagram"],state="readonly",width=12).pack(side="left")
        self.publish_ids = ttk.Entry(publish,width=25)
        self.publish_ids.pack(side="left")
        ttk.Label(publish,text="Job IDs (space separated)").pack(side="left")
        ttk.Button(publish,text="Publish IDs",command=self.publish_selected).pack(side="left")
        ttk.Button(publish,text="Retry failed",command=lambda:self.publish_command(["--retry-all",self.publish_platform.get()])).pack(side="left")
        pending = ttk.Frame(tabs.content,padding=12)
        tabs.add(pending,text="Pending Publishing")
        self.build_pending(pending)
        restrictions = ttk.Frame(tabs.content,padding=12)
        tabs.add(restrictions,text="Restrictions")
        self.build_restrictions(restrictions)
        help_tab = ttk.Frame(tabs.content,padding=12)
        tabs.add(help_tab,text="Help & Setup")
        self.build_help(help_tab)
        self.after(150, self.poll)
        self.protocol("WM_DELETE_WINDOW", self.close)
    def format_controls(self,parent,language,ratio):
        row=ttk.Frame(parent)
        row.pack(fill="x",pady=4)
        ttk.Label(row,text="Language").pack(side="left")
        ttk.Combobox(row,textvariable=language,values=["Hindi","English","Tamil","Telugu","Kannada"],state="readonly",width=12).pack(side="left",padx=8)
        ttk.Label(row,text="Aspect ratio").pack(side="left")
        ttk.Combobox(row,textvariable=ratio,values=["9:16","16:9"],state="readonly",width=8).pack(side="left",padx=8)

    def copy_button(self,parent,widget):
        def copy():
            self.clipboard_clear()
            self.clipboard_append(widget.get("1.0","end-1c"))
        ttk.Button(parent,text="Copy log",command=copy).pack(anchor="w")

    def export_csv(self):
        path=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")],initialfile="video_report.csv")
        if path:
            self.report_command(["--export","csv","--export-path",path])

    def build_pending(self,parent):
        ttk.Label(parent,text="Pending Publishing",font=("Arial",20,"bold")).pack(anchor="w")
        ttk.Label(parent,text="Select existing videos. Only missing, eligible destinations allowed in Restrictions are uploaded. Review uncertain uploads remotely.",wraplength=750).pack(anchor="w")
        controls=ttk.Frame(parent)
        controls.pack(fill="x")
        for label,cmd in [("Refresh",self.refresh_pending),("Select all",lambda:self.select_pending(True)),("Clear selection",lambda:self.select_pending(False)),("Publish selected",self.publish_pending),("Resume saved queue",self.resume_pending),("Stop publishing",self.stop_pending)]:
            ttk.Button(controls,text=label,command=cmd).pack(side="left")
        background = ttk.Frame(parent)
        background.pack(fill="x",pady=6)
        ttk.Label(background,text="Background publishing:").pack(side="left")
        self.background_status = ttk.Label(background,text="Stopped")
        self.background_status.pack(side="left",padx=8)
        self.background_start = ttk.Button(background,text="Start service",command=lambda:self.launch_command(["--watch-pending"],channel="pending"))
        self.background_start.pack(side="left",padx=4)
        self.background_stop = ttk.Button(background,text="Stop service",command=self.stop_pending)
        self.background_stop.pack(side="left")
        canvas=tk.Canvas(parent,bg="#111c30",highlightthickness=0,height=300)
        scroll=ttk.Scrollbar(parent,orient="vertical",command=canvas.yview)
        scroll.pack(side="right",fill="y")
        canvas.pack(fill="both",expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        self.pending_rows=ttk.Frame(canvas)
        window=canvas.create_window((0,0),window=self.pending_rows,anchor="nw")
        self.pending_rows.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(window,width=e.width))
        self.pending_log=scrolledtext.ScrolledText(parent,height=7,wrap="word")
        self.pending_log.pack(fill="x")
        self.copy_button(parent,self.pending_log)
        self.refresh_pending()

    def refresh_pending(self):
        from services.job_manager import JobManager
        from services.restrictions import load
        for child in self.pending_rows.winfo_children(): child.destroy()
        self.pending_vars={}
        policy=load()
        for j in reversed(JobManager().get_all_jobs()):
            if not j["video_path"] or not Path(j["video_path"]).is_file(): continue
            missing=[p for p in ("youtube","instagram") if not j[p+"_id"] and j[p+"_status"]!="COMPLETED"]
            if not missing: continue
            eligible=any(policy[p.upper()+"_PUBLISH_ALLOWED"] and j[p+"_status"] in ("PENDING","FAILED") for p in missing)
            var=tk.BooleanVar(value=False)
            if eligible: self.pending_vars[j["id"]]=var
            row=ttk.Frame(self.pending_rows)
            row.pack(fill="x",pady=3)
            ttk.Checkbutton(row,variable=var,state="normal" if eligible else "disabled").pack(side="left")
            ttk.Label(row,text=str(j["id"])+" | "+j["topic"][:65]+" | "+", ".join(p.title()+": "+j[p+"_status"] for p in missing),wraplength=650).pack(side="left",fill="x",expand=True)
            ttk.Button(row,text="Open folder",command=lambda p=j["video_path"]:os.startfile(str(Path(p).resolve().parent))).pack(side="right",padx=(4,0))
            ttk.Button(row,text="Play",command=lambda p=j["video_path"]:os.startfile(p)).pack(side="right")

    def select_pending(self,value):
        for var in self.pending_vars.values(): var.set(value)

    def stop_pending(self):
        (ROOT / ".pending-stop").touch()

    def resume_pending(self):
        if not (ROOT / "database/pending_publish_queue.json").exists():
            messagebox.showinfo("Publishing","No saved publishing queue.")
            return
        self.launch_command(["--resume-pending"],channel="pending")

    def publish_pending(self):
        ids=[str(i) for i,v in self.pending_vars.items() if v.get()]
        if not ids: return
        self.save(".env")
        self.launch_command(["--publish",*ids,"--platform","both"],channel="pending")

    def build_restrictions(self,parent):
        from services.restrictions import load, FIELDS, FLAGS
        ttk.Label(parent,text="Restrictions & Compliance",font=("Arial",20,"bold")).pack(anchor="w")
        ttk.Label(parent,text="Saved limits override .env. Platform rules still apply. Stop automation before editing.").pack(anchor="w",pady=6)
        canvas = tk.Canvas(parent,bg="#111c30",highlightthickness=0)
        scroll = ttk.Scrollbar(parent,orient="vertical",command=canvas.yview)
        scroll.pack(side="right",fill="y")
        canvas.pack(fill="both",expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        form = ttk.Frame(canvas)
        window = canvas.create_window((0,0),window=form,anchor="nw")
        form.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(window,width=e.width))
        values = load()
        self.restriction_vars = {}
        for key,(default,low,high) in FIELDS.items():
            row = ttk.Frame(form)
            row.pack(fill="x",pady=4)
            ttk.Label(row,text=({"GENERATION_DAILY_LIMIT":"Daily generation attempts (batch size)","YOUTUBE_DAILY_UPLOAD_LIMIT":"YouTube videos per day","INSTAGRAM_DAILY_UPLOAD_LIMIT":"Instagram videos per day","YOUTUBE_MIN_UPLOAD_INTERVAL_SECONDS":"YouTube manual upload interval (seconds)","INSTAGRAM_MIN_UPLOAD_INTERVAL_SECONDS":"Instagram manual upload interval (seconds)","BATCH_INTERVAL_SECONDS":"Legacy batch interval (seconds)"}).get(key,key.replace("_"," ").title())).pack(side="left")
            var = tk.StringVar(value=str(values[key]))
            self.restriction_vars[key] = var
            ttk.Spinbox(row,from_=low,to=high,textvariable=var,width=10).pack(side="right")
            ttk.Label(row,text=f"{low}–{high}").pack(side="right",padx=10)
        for key in FLAGS:
            var = tk.BooleanVar(value=values[key])
            self.restriction_vars[key] = var
            ttk.Checkbutton(form,text=key.replace("_"," ").title(),variable=var).pack(anchor="w",pady=5)
        ttk.Label(form,text="Automatic publishing uses remaining daily time, with at least 60 seconds between attempts per platform. Manual uploads retain configured intervals. Duplicate blocking and platform quota checks remain active.",wraplength=650).pack(anchor="w",pady=8)
        ttk.Button(form,text="Save restrictions",style="Start.TButton",command=self.save_restrictions).pack(anchor="w",pady=8)
        ttk.Button(form,text="Resume YouTube after account review",command=lambda:self.resume_platform("youtube")).pack(anchor="w")
        ttk.Button(form,text="Resume Instagram after account review",command=lambda:self.resume_platform("instagram")).pack(anchor="w")

    def save_restrictions(self):
        from services.restrictions import save
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Stop automation before changing restrictions.")
            return
        try:
            save({k:v.get() for k,v in self.restriction_vars.items()})
            messagebox.showinfo("Saved","Restrictions saved. They override managed .env values.")
        except Exception as error:
            messagebox.showerror("Restrictions",str(error))

    def approve_media(self,platform):
        from services.publishing_safety import connect,digest
        file = filedialog.askopenfilename(filetypes=[("MP4","*.mp4")])
        if file and messagebox.askyesno("Content review","Confirm you reviewed the video, rights, accuracy and required disclosures."):
            with connect() as db:
                db.execute("INSERT OR IGNORE INTO approvals VALUES (?,?)",(platform,digest(file)))
            messagebox.showinfo("Approved","Exact video approved for "+platform)

    def resume_platform(self,platform):
        import time
        from services.publishing_safety import connect
        if not messagebox.askyesno("Account review","Confirm the platform has restored access and all account restrictions are resolved."):
            return
        with connect() as db:
            row = db.execute("SELECT until FROM pauses WHERE platform=?",(platform,)).fetchone()
            if row and row[0]>time.time():
                messagebox.showwarning("Cooldown","Minimum cooldown has not elapsed.")
                return
            db.execute("DELETE FROM pauses WHERE platform=?",(platform,))
        messagebox.showinfo("Resumed",platform+" pause cleared.")

    def build_help(self, parent):
        import webbrowser
        ttk.Label(parent,text="API credentials and setup guide",font=("Arial",18,"bold")).pack(anchor="w")
        ttk.Label(parent,text="Choose a service. Credentials belong to you; never share them with support or other users.").pack(anchor="w",pady=6)
        guides = {
            "Reels from Videos": ("https://www.youtube.com/", "Select a local video you have permission to reuse and its matching timestamped YouTube transcript saved as TXT, SRT or VTT. Enter movie name, count, 30–60 seconds and caption language. Claude selects scenes, FFmpeg renders vertical clips with numbered top captions and original audio. Review before publishing. Claude charges apply."),
            "fal.ai": ("https://fal.ai/dashboard/keys", "Create an API key, add credits, set FAL_KEY in Settings and save. AI Animation uses cloud images and optional motion clips. Costs are estimates."),
            "Pending Publishing": ("https://studio.youtube.com/", "Refresh the queue, select videos and publish missing destinations allowed in Restrictions. Review uncertain uploads remotely first. CSV export lets you choose a local filename. Copy logs using Copy log. Select 9:16 or 16:9 and language before generating."),
            "Getting started": ("https://docs.anthropic.com/", """1. Open Settings and enter your own API credentials. Click Save.
2. Configure Claude, ElevenLabs and Pixabay for the standard faceless workflow.
3. Pexels is optional; a key alone does not enable a media provider.
4. Custom media with a supplied script needs ElevenLabs only for narration; silent exports need no AI key.
5. Disable both publishing permissions in Restrictions for local-only generation. Enable desired destinations when ready.
API subscriptions and usage charges are separate from the software license.
Never include your .env, OAuth JSON or tokens in a shared installer or screenshot."""),
            "Claude / Anthropic": ("https://console.anthropic.com/settings/keys", """1. Sign in to Anthropic Console and configure billing if required.
2. Open API Keys and create a key in your workspace.
3. Copy the key into Settings:
ANTHROPIC_API_KEY=your_key
CLAUDE_MODEL=anthropic/claude-sonnet-4-6
4. Save. Ensure your account can access the selected model.
A Claude chat subscription does not automatically include API credits.
If a key is exposed, revoke it and create a replacement."""),
            "ElevenLabs": ("https://elevenlabs.io/app/settings/api-keys", """1. Sign in to ElevenLabs and open API Keys in account settings.
2. Create a key with text-to-speech access and an appropriate spending limit.
3. Open Voices, choose a voice you are permitted to use, and copy its voice ID.
4. Set:
ELEVENLABS_API_KEY=your_key
ELEVENLABS_VOICE_ID=your_voice_id
ELEVENLABS_MODEL_ID=eleven_multilingual_v2
5. Save and generate a short narration test. Check your character allowance.
Use voices only with appropriate rights and consent."""),
            "Pixabay": ("https://pixabay.com/api/docs/", """1. Create or sign in to your Pixabay account.
2. Open the API documentation while signed in and locate your API key.
3. Set PIXABAY_API_KEY=your_key in Settings and save.
4. Keep request delays and caching enabled. Respect rate limits and media licensing.
Do not rotate accounts or keys to evade restrictions."""),
            "Pexels (optional)": ("https://www.pexels.com/api/", """1. Sign in to Pexels and request API access.
2. Complete the application information honestly and obtain your key.
3. Set PEXELS_API_KEY=your_key in Settings.
4. Save. This setting is only useful in builds with an implemented Pexels provider.
Follow Pexels API terms, attribution and licensing requirements."""),
            "YouTube": ("https://console.cloud.google.com/", """1. Create or select a Google Cloud project.
2. Enable YouTube Data API v3 in APIs & Services.
3. Configure Google Auth Platform consent, audience and required test users if applicable.
4. Create an OAuth client of type Desktop app and download its JSON.
5. In Authentication, choose Import YouTube OAuth JSON, then Sign in with Google.
6. Sign in to the intended channel and grant the requested access.
Settings:
YOUTUBE_CLIENT_SECRET_FILE=client_secret.json
YOUTUBE_TOKEN_FILE=token.json
YOUTUBE_PRIVACY=private
Keep AUTO_PUBLISH=false and YOUTUBE_PUBLISH_ALLOWED=false until ready.
OAuth testing, verification and API audit requirements may apply. Uploads from unaudited API projects can be restricted to private visibility.
Channel upload limits are separate from API quotas. Never bypass either."""),
            "Instagram / Meta": ("https://developers.facebook.com/apps/", """Preferred: Generate a direct Instagram long-lived token in Meta Instagram API setup. Wait until it is at least 24 hours old, then use Import Instagram long-lived token in Authentication. No hosted backend needed. Confirm the discovered account. Optional browser OAuth requires a deployed HTTPS broker. Valid long-lived tokens renew before publishing when 30 days or less remain. Use Refresh Instagram token now to renew manually. Reconnect if expired or revoked. Facebook Login / linked Page integration remains available as fallback.
1. Use an eligible Instagram professional account linked to a Facebook Page you manage.
2. Create a Meta developer app and configure the appropriate Instagram API with Facebook Login product/use case.
3. In Graph API Explorer select your app and obtain a user token with granted pages_show_list, pages_read_engagement, instagram_basic and instagram_content_publish permissions. Additional access or app review may be required.
4. Run GET /me/accounts?fields=id,name,access_token,instagram_business_account{id,username}
5. Find the correct Page. Copy its Page access token and the nested Instagram account ID, not the Page ID.
For browser login, configure META_OAUTH_BROKER_URL with your deployed HTTPS broker and click Continue with Facebook.\n6. Set INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_USER_ID in Settings, save, then use Authentication > Test Instagram connection.
7. Check GET /YOUR_IG_ID/content_publishing_limit?fields=quota_usage,config using the appropriate token.
Keep INSTAGRAM_AUTO_PUBLISH=false and INSTAGRAM_PUBLISH_ALLOWED=false until the account is healthy and access verified.
If the nested Instagram account is missing, check account linkage, permissions and account restrictions. Do not bypass a suspension.
Tokens can expire or be revoked. Replace them securely when needed."""),
            "Safety and troubleshooting": ("https://support.google.com/youtube/answer/2801973", """Review every video for originality, accuracy, copyright, consent and required AI disclosures.
Local recommended caps: two uploads per platform per rolling 24 hours, at least six hours apart. These are not official guaranteed safe limits.
YouTube uploadLimitExceeded: stop uploads and wait at least 24 hours.
Instagram OAuth 190: verify or replace the token. Error 100/33: check account access and permissions.
UPLOAD_REVIEW: check the remote account before retrying; do not blindly duplicate posts.
If an account is suspended, disable publishing and follow the official appeal process.
For API errors, share only sanitized logs. Never share keys, tokens or OAuth files.""")
        }
        controls = ttk.Frame(parent)
        controls.pack(fill="x",pady=6)
        choice = tk.StringVar(value="Getting started")
        picker = ttk.Combobox(controls,textvariable=choice,values=list(guides),state="readonly",width=35)
        picker.pack(side="left")
        ttk.Button(controls,text="Open official website",command=lambda:webbrowser.open(guides[choice.get()][0])).pack(side="left",padx=8)
        guide = scrolledtext.ScrolledText(parent,wrap="word",font=("Arial",12),padx=12,pady=12)
        guide.pack(fill="both",expand=True)
        def show(event=None):
            guide.configure(state="normal")
            guide.delete("1.0","end")
            guide.insert("1.0",choice.get()+"\n\n"+guides[choice.get()][1])
            guide.configure(state="disabled")
            guide.yview_moveto(0)
        picker.bind("<<ComboboxSelected>>",show)
        show()

    def generate_animation(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Stop current work first.")
            return
        import json
        from services.animation_studio import estimate
        topic = self.animation_topic.get("1.0","end-1c").strip()
        seconds = int(self.animation_duration.get())
        animated = int(self.animation_motion.get())
        budget = int(self.animation_budget.get())
        cost = estimate(seconds,animated)
        if not topic or cost > budget:
            messagebox.showerror("Animation","Enter a topic and choose a budget above the estimated cost of INR "+str(cost))
            return
        if not messagebox.askyesno("Paid cloud generation",f"Estimated API cost INR {cost}. Actual charges may differ, including failed requests. Continue?"):
            return
        self.save(".env")
        spec = ROOT / "database" / "animation_request.json"
        spec.parent.mkdir(exist_ok=True)
        spec.write_text(json.dumps({"topic":topic,"language":self.animation_language.get(),"duration":seconds,"animated":animated,"budget":budget,"ratio":self.animation_ratio.get(),"style":self.animation_style.get()},ensure_ascii=False),encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PATH"] = str(ROOT/"bin")+os.pathsep+env.get("PATH","")
        self.animation_output.set("")
        self.animation_log.delete("1.0","end")
        self.animation_log.insert("end",f"Starting AI animation. Estimated API cost INR {cost}.\n")
        self.proc = subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u","-m","services.animation_studio",str(spec)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        threading.Thread(target=self.read_logs,args=(self.proc,"animation"),daemon=True).start()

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

    def build_reels(self,parent):
        ttk.Label(parent,text="Reels from Videos",font=("Arial",20,"bold")).pack(anchor="w")
        ttk.Label(parent,text="Claude selects scenes from a timestamped transcript matching your local video. Use content you have permission to republish.",wraplength=700).pack(anchor="w")
        self.reel_fields={}
        for key,label,default in [("video","Source video",""),("transcript","YouTube transcript (timestamped TXT / SRT / VTT)",""),("movie","Movie name",""),("count","Number of reels","5"),("duration","Seconds per reel (30–60)","45"),("language","Top caption language","English")]:
            row=ttk.Frame(parent)
            row.pack(fill="x",pady=5)
            ttk.Label(row,text=label,width=42).pack(side="left")
            var=tk.StringVar(value=default)
            self.reel_fields[key]=var
            if key=="language":
                ttk.Combobox(row,textvariable=var,values=["English","Hindi","Tamil","Telugu","Kannada"],state="readonly").pack(side="left")
            else:
                ttk.Entry(row,textvariable=var).pack(side="left",fill="x",expand=True)
            if key in ("video","transcript"):
                ttk.Button(row,text="Browse",command=lambda v=var:v.set(filedialog.askopenfilename() or v.get())).pack(side="right")
        self.reel_show_movie = tk.BooleanVar(value=False)
        ttk.Checkbutton(parent,text="Show movie name in top caption",variable=self.reel_show_movie).pack(anchor="w",pady=5)
        actions=ttk.Frame(parent)
        actions.pack(fill="x",pady=4)
        self.reel_start=ttk.Button(actions,text="Analyze transcript and generate reels",command=self.generate_reels)
        self.reel_start.pack(side="left")
        self.reel_output=tk.StringVar(value="")
        self.reel_open=ttk.Button(actions,text="Open generated folder",command=self.open_reel_output,state="disabled")
        self.reel_open.pack(side="left",padx=6)
        ttk.Label(parent,text="Output folder").pack(anchor="w")
        ttk.Entry(parent,textvariable=self.reel_output,state="readonly").pack(fill="x",pady=3)
        ttk.Label(parent,text="Activity log — original audio retained; vertical Full HD; Claude API charges apply.").pack(anchor="w")
        footer=ttk.Frame(parent)
        footer.pack(side="bottom",fill="x")
        self.reel_log=scrolledtext.ScrolledText(parent,height=4,wrap="word")
        self.reel_log.pack(fill="both",expand=True,pady=4)
        self.copy_button(footer,self.reel_log)

    def open_reel_output(self):
        path=Path(self.reel_output.get())
        if self.reel_output.get() and path.is_dir():
            os.startfile(str(path))
        else:
            messagebox.showwarning("Output folder","No generated folder is available.")

    def generate_reels(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Wait for the current job.")
            return
        import json
        try:
            data={k:v.get().strip() for k,v in self.reel_fields.items()}
            data["show_movie_name"]=self.reel_show_movie.get()
            if not data["movie"] or not all(Path(data[k]).is_file() for k in ("video","transcript")) or not 1<=int(data["count"])<=100 or not 30<=int(data["duration"])<=60:
                raise ValueError("Select video, matching transcript, movie name, 1–100 reels and 30–60 seconds.")
            self.save(".env")
            spec=ROOT/"database"/"reels_request.json"
            spec.parent.mkdir(exist_ok=True)
            spec.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            env=os.environ.copy()
            env["PYTHONUTF8"]="1"
            env["PATH"]=str(ROOT/"bin")+os.pathsep+env.get("PATH","")
            self.reel_log.delete("1.0","end")
            self.reel_output.set("")
            self.reel_open.configure(state="disabled")
            self.reel_log.insert("end","Starting reel generation...\n")
            self.proc=subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u","-m","services.reels_from_video",str(spec)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            threading.Thread(target=self.read_logs,args=(self.proc,"reels"),daemon=True).start()
        except Exception as error:
            self.reel_log.insert("end",f"Error: {error}\n")
            messagebox.showerror("Reels from Videos",str(error))

    def generate_custom(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Wait for the current job.")
            return
        import json
        try:
            seconds = int(self.custom_duration.get())
            from services.restrictions import load
            maximum = load()["CUSTOM_MAX_DURATION"]
            if not self.custom_files or not 15 <= seconds <= maximum:
                raise ValueError(f"Select media and a duration from 15 to {maximum} seconds.")
            self.save(".env")
            if self.custom_captions.get() and not self.custom_script.get("1.0","end-1c").strip():
                raise ValueError("Captions require a narration script.")
            if self.custom_brand_enabled.get() and not 1 <= len(" ".join(self.custom_brand_name.get().split())) <= 40:
                raise ValueError("Enter a brand name of 1–40 characters.")
            spec = ROOT / "database" / "custom_media_request.json"
            spec.parent.mkdir(exist_ok=True)
            spec.write_text(json.dumps({"files":self.custom_files,"duration":seconds,"auto_duration":self.custom_auto_duration.get(),"script":self.custom_script.get("1.0","end-1c"),"language":self.custom_language.get(),"ratio":self.custom_ratio.get(),"captions":self.custom_captions.get(),"brand_enabled":self.custom_brand_enabled.get(),"brand_name":self.custom_brand_name.get(),"auto_youtube":self.custom_auto_youtube.get(),"auto_instagram":self.custom_auto_instagram.get()},ensure_ascii=False),encoding="utf-8")
            (ROOT / ".studio-stop").unlink(missing_ok=True)
            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            env["PATH"] = str(ROOT / "bin") + os.pathsep + env.get("PATH","")
            self.proc = subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u","-m","services.custom_media",str(spec)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            self.custom_log.delete("1.0","end")
            self.custom_log.insert("end","Starting custom media generation...\n")
            threading.Thread(target=self.read_logs,args=(self.proc,"custom"),daemon=True).start()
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
            self.auth_status.configure(text="OAuth client imported. Click Sign in with Google.")
        except Exception as error:
            messagebox.showerror("Import failed",str(error))

    def use_legacy_youtube(self):
        if self.proc and self.proc.poll() is None:
            return
        if messagebox.askyesno("Switch authentication","Disconnect browser authorization locally and use the existing configured token? Verify that it belongs to your intended channel."):
            from services.youtube_oauth import TOKEN
            TOKEN.unlink(missing_ok=True)
            self.test_auth("youtube")

    def use_legacy_instagram(self):
        if self.proc and self.proc.poll() is None:
            return
        if messagebox.askyesno("Switch authentication","Disconnect browser authorization locally and use the configured Instagram account?"):
            from services.meta_oauth import TOKEN
            TOKEN.unlink(missing_ok=True)
            self.test_auth("instagram")

    def import_instagram_token(self):
        from tkinter import simpledialog
        from services.meta_oauth import import_token, save_account
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Stop current work first.")
            return
        token = simpledialog.askstring("Instagram token","Enter a valid direct Instagram long-lived token at least 24 hours old:",show="*",parent=self)
        if not token:
            return
        self.auth_log.insert("end","Validating direct Instagram token...\n")
        try:
            from dotenv import load_dotenv
            load_dotenv(ROOT/".env",override=True)
            account = import_token(token)
            if messagebox.askyesno("Confirm Instagram account","Connect @"+account["username"]+" for publishing?"):
                save_account(account)
                self.auth_log.insert("end","Connected @"+account["username"]+". Automatic renewal enabled.\n")
                self.test_auth("instagram")
        except Exception as exc:
            self.auth_log.insert("end","Instagram import failed: "+type(exc).__name__+" — "+str(exc).replace(token,"[REDACTED]")+"\n")

    def test_auth(self, platform):
        if self.proc and self.proc.poll() is None:
            messagebox.showwarning("Running","Stop automation first.")
            return
        self.save(".env")
        code = ("from dotenv import load_dotenv; load_dotenv(override=True); "
                "from publishers.youtube import YouTubePublisher; YouTubePublisher(); print('YouTube authentication successful')"
                if platform == "youtube" else
                "from publishers.instagram import InstagramPublisher; p=InstagramPublisher(); p.verify_account(); p.close(); print('Instagram authentication successful')")
        if platform == "instagram_oauth":
            code = "from dotenv import load_dotenv; load_dotenv(override=True); from services.meta_oauth import connect; connect('instagram')"
        if platform == "instagram_refresh":
            code = "from services.meta_oauth import refresh; refresh(force=True)"
        if platform == "meta_oauth":
            code = "from dotenv import load_dotenv; load_dotenv(override=True); from services.meta_oauth import connect; connect()"
        if platform == "youtube_oauth":
            code = "from dotenv import load_dotenv; load_dotenv(override=True); from services.youtube_oauth import connect; connect()"
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        self.proc = subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u","-c",code],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        self.auth_status.configure(text="Connection test started. See authentication log below.")
        threading.Thread(target=self.read_logs,args=(self.proc,"auth"),daemon=True).start()

    def report_command(self, args):
        self.launch_command(args, report=True)

    def publish_selected(self):
        ids = self.publish_ids.get().split()
        if not ids or not all(i.isdigit() for i in ids):
            messagebox.showerror("Job IDs","Enter numeric job IDs.")
            return
        self.publish_command(["--publish", *ids, "--platform", self.publish_platform.get()])

    def publish_command(self, args):
        if messagebox.askyesno("Publish","Publish eligible existing videos to selected accounts?"):
            self.save(".env")
            self.launch_command(args, report=True)

    def launch_command(self, args, report=False, channel="report"):
        mutating = any(a in args for a in ("--publish","--retry-all","--retry","--queue-instagram","--resume-pending","--watch-pending"))
        key = "publish" if mutating else "report"
        if any(self.commands.get(k) and self.commands[k].poll() is None for k in (key,channel)):
            messagebox.showwarning("Running","A command is already running.")
            return
        if any(p.poll() is None and getattr(p,"log_channel",None)==channel for p in self.commands.values()):
            messagebox.showwarning("Running","This log is busy.")
            return
        if mutating:
            (ROOT / ".pending-stop").unlink(missing_ok=True)
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PATH"] = str(ROOT / "bin") + os.pathsep + env.get("PATH","")
        (self.pending_log if channel=="pending" else self.report_text).delete("1.0","end")
        proc = subprocess.Popen([sys.executable.replace("pythonw.exe","python.exe"),"-u",str(ROOT/"check_status.py"),*args],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        proc.log_channel = channel
        proc.background_watch = "--watch-pending" in args
        self.commands[key] = proc
        threading.Thread(target=self.read_logs,args=(proc,channel),daemon=True).start()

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
        from services.restrictions import load
        policy = load()
        yt = policy["YOUTUBE_PUBLISH_ALLOWED"]
        ig = policy["INSTAGRAM_PUBLISH_ALLOWED"]
        if mode == "Upload directory only" and not (yt or ig):
            messagebox.showerror("Restrictions", "Enable at least one publishing destination in Restrictions.")
            return
        if mode == "Upload directory only" and (not self.folder.get().strip() or not Path(self.folder.get()).is_dir()):
            messagebox.showerror("Settings", "Select a video directory.")
            return
        for k,v in {"AUTO_PUBLISH":str(yt).lower(),"INSTAGRAM_AUTO_PUBLISH":str(ig).lower(),"VIDEO_LANGUAGE":self.auto_language.get(),"VIDEO_ASPECT_RATIO":self.auto_ratio.get()}.items():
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
    def read_logs(self, proc, channel="activity"):
        from dotenv import dotenv_values
        secrets = [v for k,v in dotenv_values(ROOT / ".env").items() if v and not k.endswith("_FILE") and any(x in k for x in ("KEY","TOKEN","SECRET"))]
        for line in proc.stdout:
            for secret in secrets:
                line = line.replace(secret,"[REDACTED]")
            self.events.put((channel,line))
        self.events.put((channel,f"Worker exited: {proc.wait()}\n"))
    def poll(self):
        self.log.configure(state="normal")
        while not self.events.empty():
            event = self.events.get_nowait()
            channel,line = event if isinstance(event,tuple) else ("activity",event)
            target = {"auth":self.auth_log,"report":self.report_text,"pending":self.pending_log,"reels":self.reel_log,"animation":self.animation_log,"custom":self.custom_log}.get(channel,self.log)
            follow = target.yview()[1] >= 0.99
            target.insert("end",line)
            if follow: target.see("end")
            if channel == "animation" and line.startswith("Animation completed:"):
                final=Path(line.partition(":")[2].strip())
                if final.is_file():
                    self.animation_output.set(str(final.parent))
            if channel == "animation" and line.startswith("Worker exited:"):
                target.insert("end","Animation completed successfully.\n" if line.strip()=="Worker exited: 0" else "Animation failed. Review the error above.\n")
                target.see("end")
                self.refresh_pending()
            if channel == "reels":
                if line.startswith("Reels completed:"):
                    folder=line.partition(":")[2].strip()
                    if Path(folder).is_dir():
                        self.reel_output.set(folder)
                        self.reel_open.configure(state="normal")
                if line.startswith("Worker exited:"):
                    self.refresh_pending()
                    if line.strip() == "Worker exited: 0":
                        target.insert("end","Generation finished successfully.\n")
                    else:
                        target.insert("end","Generation failed. Review the error above.\n")
                    target.see("end")
            if channel == "custom" and line.startswith("Worker exited:"):
                target.insert("end","Custom video completed successfully.\n" if line.strip()=="Worker exited: 0" else "Custom video failed. Review the error above.\n")
                target.see("end")
                self.refresh_pending()
            if channel == "pending" and line.startswith("Worker exited:"):
                self.refresh_pending()
        self.log.configure(state="disabled")
        running = self.proc is not None and self.proc.poll() is None
        stopping = running and (ROOT / ".studio-stop").exists()
        self.animation_start.configure(state="disabled" if running else "normal")
        self.reel_start.configure(state="disabled" if running else "normal")
        self.start_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running and not stopping else "disabled")
        self.state_label.configure(text="●  STOPPING" if stopping else "●  RUNNING" if running else "●  READY",fg="#fbbf24" if stopping else "#60a5fa" if running else "#34d399")
        pending_proc = self.commands.get("publish")
        busy = pending_proc is not None and pending_proc.poll() is None
        watching = busy and getattr(pending_proc,"background_watch",False)
        stopping_watch = watching and (ROOT / ".pending-stop").exists()
        self.background_status.configure(text="Stopping" if stopping_watch else "Running" if watching else "Stopped")
        self.background_start.configure(state="disabled" if busy else "normal")
        self.background_stop.configure(state="normal" if watching and not stopping_watch else "disabled")
        self.after(150,self.poll)
    def stop(self):
        if self.proc and self.proc.poll() is None:
            (ROOT / ".studio-stop").touch()
            self.events.put("Stop requested. Finishing current job safely.\n")
    def close(self):
        if any(p.poll() is None for p in self.commands.values()):
            self.stop_pending()
            messagebox.showinfo('Running','Stop requested. Wait for the current upload or report to finish, then close.')
            return
        if self.proc and self.proc.poll() is None:
            self.stop()
            messagebox.showinfo("Stopping","Wait for the current job to finish before closing.")
            return
        self.destroy()

if __name__ == "__main__":
    Studio().mainloop()
