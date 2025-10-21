# backend/core/session_manager.py
import os
from services.process_manager import ProcessManager

class UserSession:
    """Tek bir kullanıcı oturumuna ait tüm verileri ve durumu yöneten sınıf."""
    def __init__(self, sid, token, socketio):
        self.sid = sid
        self.token = token
        self.pty_master_fd = None
        # Her oturumun kendi süreç yöneticisi vardır. Bu, izolasyon sağlar.
        self.process_manager = ProcessManager(sid, socketio)
        print(f"[{self.sid}] UserSession created for token '{token}'")

    def write_to_pty(self, data: str):
        """Oturumun aktif PTY'sine veri yazar."""
        if self.pty_master_fd is not None:
            try:
                os.write(self.pty_master_fd, data.encode('utf-8'))
            except OSError as e:
                print(f"[{self.sid}][write_to_pty] ERROR: {e}")

class SessionManager:
    """Tüm aktif kullanıcı oturumlarını yöneten merkezi sınıf."""
    def __init__(self, socketio):
        self._sessions = {}
        self._socketio = socketio
        print("[SessionManager] Initialized.")

    def create_session(self, sid, token):
        self._sessions[sid] = UserSession(sid, token, self._socketio)

    def get_session(self, sid) -> UserSession | None:
        return self._sessions.get(sid)

    def destroy_session(self, sid):
        session = self.get_session(sid)
        if session:
            # Oturumu silmeden önce tüm süreçleri temizlemesi kritik.
            session.process_manager.cleanup_all_processes()
            self._sessions.pop(sid, None)
            print(f"[{sid}] Session destroyed.")