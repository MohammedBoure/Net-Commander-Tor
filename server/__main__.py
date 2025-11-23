# server/__main__.py
from .app import app, socketio, UPLOAD_FOLDER, socket

if __name__ == '__main__':
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    print(f"{'='*40}")
    print(f" SERVER RUNNING @ http://{local_ip}:46758")
    print(f" STORAGE PATH: {UPLOAD_FOLDER}")
    print(f"{'='*40}")
    socketio.run(app, host='127.0.0.1', port=46758)