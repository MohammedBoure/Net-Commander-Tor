# server.py - (Stable Hub - English - Tor Edition)
from flask import Flask, request, jsonify, send_from_directory
from flask_socketio import SocketIO
from werkzeug.utils import secure_filename
import json
import os
import logging
import time
import socket

# Reduce log noise
logging.getLogger('werkzeug').setLevel(logging.ERROR)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret_key_pass'

# --- CONFIG: Absolute Paths (Fixes 404 Errors) ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'server_files')

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
# -------------------------------------------------

# Allow up to 100MB files
# cors_allowed_origins="*" is CRITICAL for Tor connections
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading', max_http_buffer_size=100 * 1024 * 1024)

CLIENTS_FILE = os.path.join(BASE_DIR, 'clients.json')
clients_sid_map = {}
persistent_clients = {}
command_results = {} 

def load_clients():
    global persistent_clients
    if os.path.exists(CLIENTS_FILE):
        try:
            with open(CLIENTS_FILE, 'r') as f: persistent_clients = json.load(f)
        except: persistent_clients = {}

def save_clients():
    with open(CLIENTS_FILE, 'w') as f: json.dump(persistent_clients, f, indent=2)

load_clients()

@socketio.on('register')
def handle_register(data):
    name = data.get('name')
    clients_sid_map[name] = request.sid
    # Note: On Tor, remote_addr will always be 127.0.0.1
    persistent_clients[name] = {
        "ip": request.remote_addr, 
        "platform": data.get('platform', 'Unknown'),
        "last_seen": time.time()
    }
    save_clients()
    print(f"[+] Client Online: {name}")

@socketio.on('disconnect')
def handle_disconnect():
    name = next((n for n, s in clients_sid_map.items() if s == request.sid), None)
    if name:
        del clients_sid_map[name]
        print(f"[-] Client Offline: {name}")

@socketio.on('cmd_result')
def handle_result(data):
    client = data.get('client')
    output = data.get('output')
    cwd = data.get('cwd', '')
    command_results[client] = {'output': output, 'cwd': cwd}

# --- API ENDPOINTS ---
@app.route('/api/clients')
def get_clients_api():
    for name, info in persistent_clients.items():
        info['status'] = 'online' if name in clients_sid_map else 'offline'
    return jsonify(persistent_clients)

@app.route('/api/exec', methods=['POST'])
def send_command():
    data = request.json
    target = data.get('target')
    if target in clients_sid_map:
        command_results[target] = None  
        socketio.emit('exec_cmd', data, room=clients_sid_map[target])
        return jsonify({"status": "sent"})
    return jsonify({"error": "Offline"}), 404

@app.route('/api/get_output/<target>')
def get_output(target):
    if target in command_results and command_results[target] is not None:
        res = command_results[target]
        del command_results[target]
        return jsonify({"status": "ready", "data": res})
    return jsonify({"status": "pending"})

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files: return "No file", 400
    file = request.files['file']
    if file.filename == '': return "No name", 400
    
    filename = secure_filename(file.filename)
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    try:
        file.save(save_path)
        return "Uploaded", 200
    except Exception as e:
        return str(e), 500

@app.route('/download/<filename>')
def download_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    print(f"{'='*40}")
    print(f" TOR HIDDEN SERVER RUNNING")
    print(f" Local Port: 46759")
    print(f" Accessible ONLY via Localhost or Onion Link")
    print(f" Storage Path: {UPLOAD_FOLDER}")
    print(f"{'='*40}")
    socketio.run(app, host='127.0.0.1', port=46759)