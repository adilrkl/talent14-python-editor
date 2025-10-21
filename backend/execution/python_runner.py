# backend/execution/python_runner.py (DÜZELTİLMİŞ)
import os
import subprocess
import time
from urllib.parse import urlparse

from .base_runner import BaseRunner, ExecutionResult
# Bu satırı ekleyin:
from services.process_manager import ProcessManager
from utils.system_utils import find_free_display, find_free_port, wait_for_port
from services.vnc_proxy_manager import VNCProxyManager

class PythonRunner(BaseRunner):
    def run(self, code: str, user_dir: str, process_manager: ProcessManager) -> ExecutionResult:
        is_gui = self._code_uses_gui(code)
        wrapped_code = self._wrap_code_with_flush(code)
        
        env = os.environ.copy()
        env['PYTHONUNBUFFERED'] = '1'
        env['PYTHONIOENCODING'] = 'utf-8'

        vnc_url = None
        
        if is_gui:
            display_num = find_free_display()
            display = f":{display_num}"
            env['DISPLAY'] = display
            # HATA BURADAYDI: session_procs.append(...) yerine:
            process_manager.start_process(['Xvfb', display, '-screen', '0', '1024x768x24'])
            time.sleep(0.5)

            vnc_url = self._start_vnc_stack(display, process_manager)

        master_fd, _ = process_manager.start_python_with_pty(wrapped_code, env, user_dir)
        
        return ExecutionResult(
            run_mode='gui' if is_gui else 'cli',
            pty_master_fd=master_fd,
            vnc_url=vnc_url
        )

    def _start_vnc_stack(self, display, process_manager):
        vnc_port = find_free_port()

        # x11vnc'yi başlat
        process_manager.start_process(['x11vnc', '-display', display, '-rfbport', str(vnc_port), '-nopw', '-once', '-shared'])
        if not wait_for_port(vnc_port):
            raise ConnectionError(f"VNC port {vnc_port} did not become available.")

        proxy_manager = VNCProxyManager.instance()

        if proxy_manager.enabled:
            token, url = proxy_manager.register('localhost', vnc_port)
            process_manager.register_vnc_token(token)
            return url

        # VNC_PUBLIC_URL tanımlı değilse, eski yöntem fallback olarak çalışır.
        # Bu kısım artık sadece lokal geliştirme veya özel durumlar için.
        public_host = "localhost"
        vnc_public_url = os.environ.get("VNC_PUBLIC_URL")
        if vnc_public_url:
            try:
                # URL'den sadece hostname'i al (örn: https://editor.com/vnc -> editor.com)
                public_host = urlparse(vnc_public_url).hostname
            except Exception:
                pass # Ayrıştırma başarısız olursa 'localhost' kullanılmaya devam eder.

        websocket_port = find_free_port()
        websockify_cmd = ['websockify', f'0.0.0.0:{websocket_port}', f'localhost:{vnc_port}']
        process_manager.start_process(websockify_cmd)
        if not wait_for_port(websocket_port):
            raise ConnectionError(f"Websocket port {websocket_port} did not become available.")

        return f"wss://{public_host}:{websocket_port}"

    def _code_uses_gui(self, code: str) -> bool:
        c = code.lower()
        return any(ind in c for ind in ['import tkinter', 'from tkinter', 'tk.', 'import turtle', 'from turtle', 'import pygame', 'from pygame', 'pygame.'])

    def _wrap_code_with_flush(self, code: str) -> str:
        wrapper = "import sys\nimport builtins\n_original_print = builtins.print\ndef _flushed_print(*args, **kwargs):\n    kwargs['flush'] = True\n    _original_print(*args, **kwargs)\nbuiltins.print = _flushed_print\nsys.stdout.reconfigure(line_buffering=True)\n"
        return wrapper + code