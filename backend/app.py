# backend/app.py
import eventlet

eventlet.monkey_patch()

# Diğer importlar
import os
import threading
import tempfile
import shutil
from flask import Flask, request, send_from_directory
from flask_socketio import SocketIO

from config import AppConfig
from core.session_manager import SessionManager
from services.file_manager import FileManager
from execution.python_runner import PythonRunner
from database import Base, engine

Base.metadata.create_all(bind=engine)

# --- LOGLAMA YARDIMCISI ---
def log(sid, context, message):
    from datetime import datetime
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
    print(f"{timestamp} | [{sid or 'NO_SID'}][{context}] {message}", flush=True)

# --- UYGULAMA VE SERVİS KURULUMU (DEPENDENCY INJECTION) ---
log(None, "Init", "Application starting...")
app = Flask(__name__, static_folder=AppConfig.STATIC_FOLDER)
socketio = SocketIO(app, **AppConfig.SOCKETIO_SETTINGS)

# Uzman sınıfları (servisleri) oluşturuyoruz.
session_manager = SessionManager(socketio)
file_manager = FileManager(socketio) # Artık base_dir almıyor
code_runner = PythonRunner()

# --- STATİK REACT ARAYÜZÜNÜ SUNMA ---
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    import os
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    else:
        return send_from_directory(app.static_folder, 'index.html')

# --- SOCKET.IO OLAY YÖNLENDİRİCİLERİ ---
# Bu fonksiyonlar artık iş yapmıyor, sadece doğru uzmana delege ediyor.

@socketio.on('connect')
def handle_connect(auth=None): # Olası 'auth' argümanını kabul et
    sid = request.sid
    token = request.args.get('token')
    if not token:
        log(sid, "connect", "Connection rejected: Auth token missing.")
        return False
    
    log(sid, "connect", f"Client connected with token: {token}")
    session_manager.create_session(sid, token)
    file_manager.initialize_user_space(token)
    
    socketio.emit('output', {'data': '[Backend bağlantısı aktif]\n'}, room=sid)
    file_manager.emit_file_list(sid, token)

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    log(sid, "disconnect", "Client disconnected. Cleaning up...")
    session_manager.destroy_session(sid)

@socketio.on('get_file_content')
def handle_get_file_content(data):
    session = session_manager.get_session(request.sid)
    if session: file_manager.handle_get_content(session, data)

@socketio.on('save_file_content')
def handle_save_file_content(data):
    session = session_manager.get_session(request.sid)
    if session: file_manager.handle_save_content(session, data)

@socketio.on('create_file')
def handle_create_file(data):
    session = session_manager.get_session(request.sid)
    if session: file_manager.handle_create_file(session, data)

@socketio.on('delete_file')
def handle_delete_file(data):
    session = session_manager.get_session(request.sid)
    if session: file_manager.handle_delete_file(session, data)

@socketio.on('upload_file')
def handle_upload_file(data):
    session = session_manager.get_session(request.sid)
    if session: file_manager.handle_upload_file(session, data)

@socketio.on('run_code')
def handle_run_code(json_data):
    sid = request.sid
    session = session_manager.get_session(sid)
    if not session: return
    
    # Her çalıştırmadan önce eski süreçleri temizle
    session.process_manager.cleanup_all_processes()
    
    # --- YENİ ÇALIŞTIRMA MANTIĞI ---
    temp_dir = None
    try:
        # 1. Geçici bir çalışma dizini oluştur
        temp_dir = tempfile.mkdtemp(prefix="run_")
        
        # 2. Kullanıcının tüm dosyalarını DB'den al ve bu dizine yaz
        user_files = file_manager.get_all_user_files_for_exec(session.token)
        
        # Text dosyaları yaz
        for filename, content in user_files.get('text_files', {}).items():
            file_path = os.path.join(temp_dir, filename)
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        
        # Binary dosyaları yaz
        for filename, content_bytes in user_files.get('binary_files', {}).items():
            file_path = os.path.join(temp_dir, filename)
            with open(file_path, 'wb') as f:
                f.write(content_bytes)

        # 3. Çalıştırılacak ana kodu al (bu artık editörden gelen anlık kod)
        main_code_content = json_data.get('code', '')
        
        # 4. İşi uzmana devret! Çalışma dizini olarak geçici dizini kullan.
        result = code_runner.run(main_code_content, temp_dir, session.process_manager)
        
        # Sonucu oturuma kaydet ve client'a bildir
        session.pty_master_fd = result.pty_master_fd
        socketio.emit('run_mode', {'mode': result.run_mode}, room=sid)
        if result.run_mode == 'gui':
            socketio.emit('vnc_ready', {'url': result.vnc_url}, room=sid)
            
    except Exception as e:
        log(sid, "run_code", f"CRITICAL ERROR: {e}")
        socketio.emit('error', {'data': f"Kod çalıştırılırken bir hata oluştu: {e}"}, room=sid)
    finally:
        # 5. Her durumda geçici dizini temizle
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            log(sid, "run_code", f"Cleaned up temporary directory: {temp_dir}")

@socketio.on('stdin')
def handle_stdin(json_data):
    session = session_manager.get_session(request.sid)
    if session:
        data = json_data.get('data', '') + ('\n' if json_data.get('append_newline') else '')
        session.write_to_pty(data)

@socketio.on('stop_code')
def handle_stop_code():
    sid = request.sid
    session = session_manager.get_session(sid)
    if not session:
        return
    try:
        session.process_manager.cleanup_all_processes()
        socketio.emit('output', {'data': '\n[Çalışma durduruldu]\n'}, room=sid)
        socketio.emit('process_exit', {'code': -1}, room=sid)
    except Exception as e:
        log(sid, 'stop_code', f'ERROR: {e}')
        socketio.emit('error', {'data': f"Durdurma sırasında hata: {e}"}, room=sid)

# --- ANA GİRİŞ NOKTASI ---
if __name__ == '__main__':
    # Arka plan temizlik servisi artık yok.
    # cleanup = CleanupService(...) # KALDIRILDI
    # threading.Thread(target=cleanup.start, daemon=True).start() # KALDIRILDI
    
    log(None, "main", "Starting Flask-SocketIO server on 0.0.0.0:5000...")
    socketio.run(app, host='0.0.0.0', port=5000)