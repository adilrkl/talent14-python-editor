# backend/app.py (NİHAİ VE HATASIZ VERSİYON)

# KRİTİK: Bu iki satır dosyanın en başında olmalı.
import eventlet
eventlet.monkey_patch()

# Diğer importlar
from flask import Flask, request, send_from_directory
from flask_socketio import SocketIO, emit
import subprocess
import os
import threading
import time
import signal
import socket
from contextlib import closing
import pty
import select
import fcntl
from datetime import datetime
from werkzeug.utils import secure_filename
import shutil
from pathlib import Path

# --- SABİTLER ---
USER_FILES_PARENT_DIR = '/app/user_files'
INACTIVITY_THRESHOLD_HOURS = 24
CLEANUP_INTERVAL_HOURS = 1
INACTIVITY_THRESHOLD_SECONDS = INACTIVITY_THRESHOLD_HOURS * 3600
CLEANUP_INTERVAL_SECONDS = CLEANUP_INTERVAL_HOURS * 3600
DEFAULT_PYTHON_CODE = """import pygame
import sys

# Ekran boyutları
WIDTH, HEIGHT = 800, 600
BG_COLOR = (40, 42, 54)
PLAYER_COLOR = (255, 121, 198)
PLAYER_SIZE = 50

# Pygame'i başlat
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Pygame Test Ekranı")
clock = pygame.time.Clock()

# Oyuncu başlangıç pozisyonu
player_x = (WIDTH - PLAYER_SIZE) // 2
player_y = (HEIGHT - PLAYER_SIZE) // 2

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill(BG_COLOR)
    pygame.draw.rect(screen, PLAYER_COLOR, (player_x, player_y, PLAYER_SIZE, PLAYER_SIZE))
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()
"""

# --- LOGLAMA YARDIMCISI ---
def log(sid, context, message):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
    print(f"{timestamp} | [{sid or 'NO_SID'}][{context}] {message}", flush=True)

# --- FLASK UYGULAMASI KURULUMU ---
app = Flask(__name__, static_folder='static')
socketio = SocketIO(app, cors_allowed_origins="*", ping_timeout=20, ping_interval=10, max_http_buffer_size=10 * 1024 * 1024)
sessions = {}
os.makedirs(USER_FILES_PARENT_DIR, exist_ok=True)

# --- STATİK REACT ARAYÜZÜNÜ SUNMA ---
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    else:
        return send_from_directory(app.static_folder, 'index.html')

def get_user_dir(user_token):
    if not user_token: raise ValueError("User token cannot be empty.")
    safe_token = secure_filename(str(user_token))
    return os.path.join(USER_FILES_PARENT_DIR, safe_token)

# --- DÜŞÜK SEVİYE YARDIMCI FONKSİYONLAR ---
def find_free_port(start=40000, end=40100, used_ports=None):
    if used_ports is None: used_ports = set()
    for port in range(start, end + 1):
        if port in used_ports: continue
        try:
            with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
                s.bind(('', port)); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); return s.getsockname()[1]
        except OSError: continue
    raise IOError(f"No free ports in range {start}-{end}")
def find_free_display(start=10):
    display_num = start
    while os.path.exists(f"/tmp/.X11-unix/X{display_num}"): display_num += 1
    return display_num
def code_uses_gui(code: str):
    c = code.lower()
    return any(ind in c for ind in ['import tkinter', 'from tkinter', 'tk.', 'import turtle', 'from turtle', 'import pygame', 'from pygame', 'pygame.'])
def wait_for_port(port, timeout=5.0):
    start_time = time.time()
    while time.time() < start_time + timeout:
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
            if s.connect_ex(('localhost', port)) == 0: return True
        time.sleep(0.1)
    return False
def wrap_code_with_flush(code: str):
    wrapper = "import sys\nimport builtins\n_original_print = builtins.print\ndef _flushed_print(*args, **kwargs):\n    kwargs['flush'] = True\n    _original_print(*args, **kwargs)\nbuiltins.print = _flushed_print\nsys.stdout.reconfigure(line_buffering=True)\n"
    return wrapper + code

# --- THREAD FONKSİYONLARI ---
def wait_for_process(proc, sid):
    try:
        return_code = proc.wait()
        log(sid, "wait_proc", f"Process {proc.pid} exited with code {return_code}.")
        socketio.emit('process_exit', {'code': return_code}, room=sid)
    except Exception as e:
        log(sid, "wait_proc", f"ERROR: {e}")
def forward_pty_output(master_fd, sid):
    try:
        while True:
            session = sessions.get(sid)
            if not session or session.get('pty_master_fd') is None: break
            r, _, _ = select.select([master_fd], [], [], 0.1)
            if r:
                try:
                    data = os.read(master_fd, 1024)
                    if not data: break
                    socketio.emit('output', {'data': data.decode('utf-8', 'replace')}, room=sid)
                except OSError: break
    except Exception as e: log(sid, "forward_pty", f"Exception: {e}")
    finally:
        try: os.close(master_fd)
        except OSError: pass

# --- OTOMATİK TEMİZLİK VE OTURUM YÖNETİMİ ---
def cleanup_inactive_users_periodically():
    log(None, "CleanupThread", f"Inactive user cleanup thread started. Checking every {CLEANUP_INTERVAL_HOURS} hour(s).")
    while True:
        time.sleep(CLEANUP_INTERVAL_SECONDS)
        log(None, "CleanupThread", "Running scheduled cleanup...")
        try:
            now = time.time()
            parent_dir = Path(USER_FILES_PARENT_DIR)
            if not parent_dir.is_dir(): continue
            for user_dir in parent_dir.iterdir():
                if not user_dir.is_dir(): continue
                activity_marker = user_dir / ".last_active"
                if activity_marker.exists():
                    if now - activity_marker.stat().st_mtime > INACTIVITY_THRESHOLD_SECONDS:
                        log(None, "CleanupThread", f"'{user_dir.name}' is inactive. Deleting.")
                        shutil.rmtree(user_dir)
                elif now - user_dir.stat().st_mtime > INACTIVITY_THRESHOLD_SECONDS:
                     log(None, "CleanupThread", f"'{user_dir.name}' has no marker and is old. Deleting.")
                     shutil.rmtree(user_dir)
        except Exception as e:
            log(None, "CleanupThread", f"ERROR during scheduled cleanup: {e}")
def cleanup_processes_for_sid(sid):
    session_data = sessions.get(sid)
    if not session_data: return
    for p in session_data.get("procs", []):
        if p.poll() is None:
            try:
                pgid = os.getpgid(p.pid)
                os.killpg(pgid, signal.SIGTERM)
                p.wait(timeout=1)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try: os.killpg(pgid, signal.SIGKILL)
                except ProcessLookupError: pass
            except Exception: pass
    session_data["procs"] = []

# --- DOSYA SİSTEMİ YARDIMCISI ---
def emit_file_list(sid):
    session_data = sessions.get(sid)
    if not session_data or 'user_token' not in session_data: return
    user_dir = get_user_dir(session_data['user_token'])
    try:
        os.makedirs(user_dir, exist_ok=True)
        files = [f for f in os.listdir(user_dir) if os.path.isfile(os.path.join(user_dir, f))]
        socketio.emit('file_list', {'files': files}, room=sid)
    except Exception as e:
        log(sid, "emit_files", f"Error listing files: {e}")

# --- SOCKET.IO OLAYLARI ---
@socketio.on('connect')
def handle_connect():
    sid = request.sid
    try:
        user_token = request.args.get('token')
        if not user_token: raise ValueError("Auth token missing.")
    except ValueError as e:
        log(sid, "connect", f"Connection rejected: {e}")
        return False
    
    log(sid, "connect", f"Client connected with token: {user_token}")
    sessions[sid] = {"procs": [], "user_token": user_token}

    user_dir_path = Path(get_user_dir(user_token))
    user_dir_path.mkdir(exist_ok=True)

    try:
        (user_dir_path / ".last_active").touch(exist_ok=True)
    except Exception as e:
        log(sid, "connect", f"Could not update activity marker: {e}")

    main_py_path = user_dir_path / "main.py"
    if not main_py_path.exists():
        log(sid, "connect", f"Creating default 'main.py' for user {user_token}.")
        with open(main_py_path, 'w', encoding='utf-8') as f: f.write(DEFAULT_PYTHON_CODE)
    
    socketio.emit('output', {'data': '[Backend bağlantısı aktif]\n'}, room=sid)
    emit_file_list(sid)

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    log(sid, "disconnect", "Client disconnected. Cleaning up processes.")
    cleanup_processes_for_sid(sid)
    sessions.pop(sid, None)

@socketio.on('get_file_content')
def handle_get_file_content(data):
    sid = request.sid
    session = sessions.get(sid)
    if not session: return
    try:
        raw_filename = data.get('filename')
        if not raw_filename: return
        filename = secure_filename(raw_filename)
        file_path = Path(get_user_dir(session['user_token'])) / filename
        if file_path.is_file():
            content = file_path.read_text(encoding='utf-8')
            emit('file_content', {'filename': filename, 'content': content})
    except Exception as e:
        log(sid, "read_file", f"ERROR: {e}")

@socketio.on('save_file_content')
def handle_save_file_content(data):
    sid = request.sid
    session = sessions.get(sid)
    if not session: return
    try:
        raw_filename = data.get('filename')
        if not raw_filename: return
        filename = secure_filename(raw_filename)
        content = data.get('content', '')
        file_path = Path(get_user_dir(session['user_token'])) / filename
        file_path.write_text(content, encoding='utf-8')
        emit('save_success', {'filename': filename})
    except Exception as e:
        log(sid, "save_file", f"ERROR: {e}")

@socketio.on('create_file')
def handle_create_file(data):
    sid = request.sid
    session = sessions.get(sid)
    if not session: return
    try:
        raw_filename = data.get('filename')
        if not raw_filename: return
        filename = secure_filename(raw_filename)
        if not filename: return
        file_path = Path(get_user_dir(session['user_token'])) / filename
        if not file_path.exists():
            file_path.touch()
            emit_file_list(sid)
    except Exception as e:
        log(sid, "create_file", f"ERROR: {e}")

@socketio.on('delete_file')
def handle_delete_file(data):
    sid = request.sid
    session = sessions.get(sid)
    if not session: return
    try:
        raw_filename = data.get('filename')
        if not raw_filename: return
        filename = secure_filename(raw_filename)
        file_path = Path(get_user_dir(session['user_token'])) / filename
        if file_path.is_file():
            file_path.unlink()
            emit_file_list(sid)
    except Exception as e:
        log(sid, "delete_file", f"ERROR: {e}")

@socketio.on('upload_file')
def handle_upload_file(data):
    sid = request.sid
    session = sessions.get(sid)
    if not session: return

    try:
        # 1. Verileri 'None' kontrolü yaparak güvenli bir şekilde al
        raw_filename = data.get('filename')
        file_data = data.get('filedata') # Bu veri byte dizisi olarak gelir

        if not raw_filename or not file_data:
            log(sid, "upload", "ERROR: Upload request missing filename or filedata.")
            return

        # 2. Diğer fonksiyonlarla tutarlı olarak pathlib kullan
        filename = secure_filename(raw_filename)
        user_dir_path = Path(get_user_dir(session['user_token']))
        file_path = user_dir_path / filename

        log(sid, "upload", f"Receiving binary file '{filename}' to '{file_path}'")

        # 3. EN ÖNEMLİSİ: Binary veriyi yazmak için .write_bytes() kullan
        file_path.write_bytes(file_data)
        
        log(sid, "upload", f"File '{filename}' saved successfully.")
        
        # 4. Dosya listesini güncelle
        emit_file_list(sid)

    except Exception as e:
        log(sid, "upload", f"CRITICAL ERROR during file upload: {e}")
        emit('error', {'data': f"Dosya yüklenemedi: {e}"})
        
@socketio.on('run_code')
def handle_run_code(json_data):
    sid = request.sid
    session = sessions.get(sid)
    if not session: return
    
    cleanup_processes_for_sid(sid)
    user_dir = get_user_dir(session['user_token'])
    try:
        code = wrap_code_with_flush(json_data.get('code', ''))
        env = os.environ.copy()
        env['PYTHONUNBUFFERED'] = '1'
        env['PYTHONIOENCODING'] = 'utf-8'
        is_gui = code_uses_gui(code)
        
        if is_gui:
            emit('run_mode', {'mode': 'gui'})
            display_num = find_free_display()
            display = f":{display_num}"
            env['DISPLAY'] = display
            xvfb_proc = subprocess.Popen(['Xvfb', display, '-screen', '0', '1024x768x24'], preexec_fn=os.setsid)
            session["procs"].append(xvfb_proc)
            time.sleep(0.5)
        else:
            emit('run_mode', {'mode': 'cli'})
        
        master_fd, slave_fd = pty.openpty()
        python_proc = subprocess.Popen(['python3', '-c', code], stdout=slave_fd, stderr=slave_fd, stdin=slave_fd, env=env, preexec_fn=lambda: os.setsid(), cwd=user_dir)
        os.close(slave_fd)
        
        session["procs"].append(python_proc)
        session["pty_master_fd"] = master_fd
        threading.Thread(target=forward_pty_output, args=(master_fd, sid), daemon=True).start()
        threading.Thread(target=wait_for_process, args=(python_proc, sid), daemon=True).start()
        
        if is_gui:
            used_ports = set()
            vnc_port = find_free_port(used_ports=used_ports); used_ports.add(vnc_port)
            websocket_port = find_free_port(used_ports=used_ports)
            
            vnc_proc = subprocess.Popen(['x11vnc', '-display', display, '-rfbport', str(vnc_port), '-nopw', '-once', '-shared'], preexec_fn=os.setsid)
            session["procs"].append(vnc_proc)
            if not wait_for_port(vnc_port): raise Exception(f"VNC port {vnc_port} not ready")
            
            public_host = os.environ.get('COOLIFY_FQDN', 'localhost')
            cert_path = '/app/self.pem'
            if not Path(cert_path).exists():
                subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-keyout', cert_path, '-out', cert_path, '-days', '365', '-nodes', '-subj', f"/CN={public_host}"], check=True)

            websockify_cmd = ['websockify', f'--cert={cert_path}', f'0.0.0.0:{websocket_port}', f'localhost:{vnc_port}']
            websockify_proc = subprocess.Popen(websockify_cmd, preexec_fn=os.setsid)
            session["procs"].append(websockify_proc)
            if not wait_for_port(websocket_port): raise Exception(f"WebSocket port {websocket_port} not ready")

            scheme = 'wss' if os.environ.get('VNC_SCHEME') == 'wss' else 'ws'
            vnc_url = f"{scheme}://{public_host}:{websocket_port}"
            emit('vnc_ready', {'url': vnc_url})
    except Exception as e:
        log(sid, "run_code", f"CRITICAL ERROR: {e}")
        emit('error', {'data': str(e)})

@socketio.on('stdin')
def handle_stdin(json_data):
    sid = request.sid
    session = sessions.get(sid)
    if session and session.get('pty_master_fd'):
        try:
            data = json_data.get('data', '') + ('\n' if json_data.get('append_newline') else '')
            os.write(session['pty_master_fd'], data.encode('utf-8'))
        except OSError as e: log(sid, "stdin", f"Error writing to PTY: {e}")

if __name__ == '__main__':
    threading.Thread(target=cleanup_inactive_users_periodically, daemon=True).start()
    log(None, "main", "Starting Flask-SocketIO server...")
    socketio.run(app, host='0.0.0.0', port=5000)