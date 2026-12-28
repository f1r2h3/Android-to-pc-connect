"""MyFiles: open this computer's (or phone's) files from your other device.
Windows:  python myfiles.py
Android (Termux):  python myfiles.py
Optional: add a folder to share, e.g.  python myfiles.py D:\\Photos
"""
import base64, getpass, hmac, html, os, shutil, socket, sys, tempfile, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urlsplit

PORT = 8765
PHONE = os.path.expanduser("~/storage/shared")
ROOT = os.path.realpath(sys.argv[1] if len(sys.argv) > 1 else
                        PHONE if os.path.isdir(PHONE) else os.path.expanduser("~"))
PASSWORD = ""

PAGE = """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MyFiles</title>
<style>
:root{color-scheme:light dark}body{font:17px system-ui,sans-serif;max-width:700px;margin:auto;padding:16px}
a{display:block;padding:14px 4px;border-bottom:1px solid #8884;text-decoration:none;overflow-wrap:anywhere}
.up{border:2px dashed #2a7de1;border-radius:10px;padding:14px;margin:12px 0}
</style>
<h2>__TITLE__</h2>
<div class="up">Send files into this folder<br><input type="file" id="f" multiple><p id="s"></p></div>
__LIST__
<script>
f.onchange=async()=>{let n=0;for(const x of f.files){s.textContent="Sending "+x.name+"...";
try{const r=await fetch(location.pathname.replace(/\\/?$/,"/")+encodeURIComponent(x.name),
{method:"PUT",headers:{"X-MyFiles":"1"},body:x});if(!r.ok)throw 0}
catch(e){s.textContent="Could not send "+x.name+". Try again.";return}n++}
s.textContent="Sent "+n+" file(s).";setTimeout(()=>location.reload(),800)}
</script>"""


class Handler(BaseHTTPRequestHandler):
    def allowed(self):
        given = self.headers.get("Authorization", "")
        good = "Basic " + base64.b64encode(("me:" + PASSWORD).encode()).decode()
        if hmac.compare_digest(given.encode(), good.encode()):
            return True
        if given:
            time.sleep(2)  # slows down password guessing
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="MyFiles"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def target(self):
        rel = unquote(urlsplit(self.path).path).lstrip("/")
        full = os.path.realpath(os.path.join(ROOT, rel))
        try:
            inside = os.path.commonpath([ROOT, full]) == ROOT
        except ValueError:
            inside = False
        return full if inside else None

    def do_GET(self):
        if not self.allowed():
            return
        full = self.target()
        try:
            if full and os.path.isdir(full):
                self.folder(full)
            elif full and os.path.isfile(full):
                with open(full, "rb") as src:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(os.fstat(src.fileno()).st_size))
                    self.send_header("Content-Disposition",
                                     "attachment; filename*=UTF-8''" + quote(os.path.basename(full)))
                    self.end_headers()
                    shutil.copyfileobj(src, self.wfile)
            else:
                self.send_error(404)
        except PermissionError:
            self.send_error(403)

    def folder(self, full):
        path = urlsplit(self.path).path.rstrip("/")
        rows = []
        if full != ROOT:
            rows.append('<a href="%s/">⬅ Back</a>' % html.escape(path.rsplit("/", 1)[0]))
        names = sorted(os.listdir(full),
                       key=lambda n: (not os.path.isdir(os.path.join(full, n)), n.lower()))
        for n in names:
            if n.startswith("."):
                continue
            icon = "📁" if os.path.isdir(os.path.join(full, n)) else "📄"
            rows.append('<a href="%s/%s">%s %s</a>' % (
                html.escape(path), quote(n, errors="replace"), icon, html.escape(n)))
        body = PAGE.replace("__LIST__", "".join(rows)).replace(
            "__TITLE__", html.escape(os.path.basename(full) or full)).encode("utf-8", "replace")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self):
        if not self.allowed():
            return
        full = self.target()
        # the custom header stops other websites from uploading in your name
        if not full or self.headers.get("X-MyFiles") != "1" or not os.path.isdir(os.path.dirname(full)):
            return self.send_error(403)
        left = int(self.headers.get("Content-Length", 0))
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=os.path.dirname(full), delete=False) as out:
                tmp = out.name
                while left > 0:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        raise OSError("transfer stopped")
                    out.write(chunk)
                    left -= len(chunk)
            base, ext = os.path.splitext(full)
            n = 1
            while os.path.exists(full):  # never overwrite an existing file
                full = "%s (%d)%s" % (base, n, ext)
                n += 1
            os.replace(tmp, full)
        except OSError:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
            return self.send_error(500)
        self.send_response(201)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    PASSWORD = getpass.getpass("Choose a password (8+ characters, hidden while typing): ")
    if len(PASSWORD) < 8:
        sys.exit("Password is too short. Run again.")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = "this-device-ip"
    print("Sharing:", ROOT)
    print("Same Wi-Fi: http://%s:%d   username: me" % (ip, PORT))
    print("Keep this window open. Press Ctrl+C to stop.")
    server.serve_forever()
