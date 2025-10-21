# backend/services/process_manager.py
import os
import pty
import select
import signal
import subprocess
import threading

from services.vnc_proxy_manager import VNCProxyManager

class ProcessManager:
    """
    Bir kullanıcı oturumuna ait tüm alt süreçleri (python, xvfb, vnc vb.)
    yönetmekten sorumlu sınıf.
    """
    def __init__(self, sid, socketio):
        self.sid = sid
        self.socketio = socketio
        self.procs = []
        self._log("ProcessManager initialized")
        self.vnc_token: str | None = None

    def _log(self, message):
        print(f"[{self.sid}][ProcessManager] {message}", flush=True)

    def start_process(self, cmd, **kwargs):
        """Genel bir süreç başlatma ve listeye ekleme metodu."""
        # preexec_fn, sürecin kendi process grubunda başlamasını sağlar.
        # Bu, onu ve tüm çocuklarını tek seferde öldürmemizi sağlar.
        proc = subprocess.Popen(cmd, preexec_fn=os.setsid, **kwargs)
        self.procs.append(proc)
        self._log(f"Started process '{' '.join(cmd)}' with PID {proc.pid}")
        return proc

    def start_python_with_pty(self, code, env, cwd):
        master_fd, slave_fd = pty.openpty()
        python_proc = self.start_process(
            ['python3', '-c', code],
            stdout=slave_fd,
            stderr=slave_fd,
            stdin=slave_fd,
            env=env,
            cwd=cwd
        )
        os.close(slave_fd)

        # PTY çıktısını okuyup client'a gönderecek thread'i başlat
        threading.Thread(target=self._forward_pty_output, args=(master_fd,), daemon=True).start()
        # Sürecin bitmesini bekleyecek thread'i başlat
        threading.Thread(target=self._wait_for_process_exit, args=(python_proc,), daemon=True).start()

        return master_fd, python_proc

    def _forward_pty_output(self, master_fd):
        """Bir PTY dosya tanıtıcısından sürekli okur ve socket.io üzerinden yayınlar."""
        try:
            while True:
                r, _, _ = select.select([master_fd], [], [], 0.1)
                if r:
                    try:
                        data = os.read(master_fd, 1024)
                        if not data: break # EOF
                        self.socketio.emit('output', {'data': data.decode('utf-8', 'replace')}, room=self.sid)
                    except OSError: break # FD closed
        finally:
            self._log("PTY forwarder thread finished.")
            try: os.close(master_fd)
            except OSError: pass

    def _wait_for_process_exit(self, proc):
        """Bir sürecin bitmesini bekler ve client'a haber verir."""
        return_code = proc.wait()
        self._log(f"Process {proc.pid} exited with code {return_code}.")
        self.socketio.emit('process_exit', {'code': return_code}, room=self.sid)

    def cleanup_all_processes(self):
        """Bu oturuma ait tüm süreçleri güvenli bir şekilde sonlandırır."""
        self._log(f"Cleaning up {len(self.procs)} processes.")
        for p in self.procs:
            if p.poll() is None: # Süreç hala çalışıyorsa
                try:
                    pgid = os.getpgid(p.pid)
                    os.killpg(pgid, signal.SIGTERM) # Önce kibarca sonlandırmayı dene
                    p.wait(timeout=1)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try: # Olmazsa zorla
                        os.killpg(pgid, signal.SIGKILL)
                    except ProcessLookupError: pass # Zaten ölmüş olabilir
                except Exception as e:
                    self._log(f"Error during cleanup of PID {p.pid}: {e}")
        self.procs = []
        self._log("Cleanup complete.")
        if self.vnc_token:
            VNCProxyManager.instance().unregister(self.vnc_token)
            self.vnc_token = None

    def register_vnc_token(self, token: str) -> None:
        self.vnc_token = token