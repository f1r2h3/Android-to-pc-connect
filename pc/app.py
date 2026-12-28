import socket, threading, webbrowser, tkinter as tk
from tkinter import filedialog, messagebox
import myfiles

myfiles.Handler.log_message = lambda *a: None  # a windowed app has no console
win = tk.Tk(); win.title("MyFiles"); win.config(padx=20, pady=16)
folder = tk.StringVar(value=myfiles.ROOT)

def label(t): tk.Label(win, text=t).pack(anchor="w", pady=(10, 2))
def pick():
    d = filedialog.askdirectory()
    if d: folder.set(d)

label("Folder your phone can open")
tk.Entry(win, textvariable=folder, width=42).pack()
tk.Button(win, text="Choose folder", command=pick).pack(anchor="w")
label("Password (8+ characters)")
pw = tk.Entry(win, show="•", width=42); pw.pack()

def start():
    if len(pw.get()) < 8:
        return messagebox.showerror("MyFiles", "Use at least 8 characters.")
    myfiles.ROOT = myfiles.os.path.realpath(folder.get())
    myfiles.PASSWORD = pw.get()
    try:
        server = myfiles.ThreadingHTTPServer(("0.0.0.0", myfiles.PORT), myfiles.Handler)
    except OSError:
        return messagebox.showerror("MyFiles", "Already running, or the port is busy.")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = "your PC's IP"
    button.config(state="disabled", text="Sharing is on")
    status.config(text="On your phone, enter: " + ip)

button = tk.Button(win, text="Start sharing", command=start); button.pack(fill="x", pady=10)
status = tk.Label(win, text=""); status.pack()
label("Open your phone's files (enter the phone's address)")
phone = tk.Entry(win, width=42); phone.pack()
tk.Button(win, text="Open phone files",
          command=lambda: webbrowser.open("http://%s:8765" % phone.get().strip())).pack(fill="x")
win.mainloop()
