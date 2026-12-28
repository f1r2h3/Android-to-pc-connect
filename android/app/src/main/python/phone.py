import threading, myfiles

def start(root, password):
    myfiles.ROOT = myfiles.os.path.realpath(root)
    myfiles.PASSWORD = password
    myfiles.Handler.log_message = lambda *a: None
    server = myfiles.ThreadingHTTPServer(("0.0.0.0", myfiles.PORT), myfiles.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
