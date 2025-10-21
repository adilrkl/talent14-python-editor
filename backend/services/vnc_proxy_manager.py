from __future__ import annotations

import os
import subprocess
import threading
import uuid
from pathlib import Path

from utils.system_utils import wait_for_port


class VNCProxyManager:
    """Tek bir websockify instance'ını yönetir ve token -> hedef port eşleşmesi sağlar."""

    _instance: VNCProxyManager | None = None
    _instance_lock = threading.Lock()

    def __init__(self) -> None:
        self._enabled = False
        self._process_lock = threading.Lock()
        self._file_lock = threading.Lock()
        self._tokens: dict[str, tuple[str, int]] = {}
        self._process: subprocess.Popen | None = None

        public_url = os.environ.get("VNC_PUBLIC_URL")
        if not public_url:
            return

        self._public_url = public_url.rstrip('/')
        self._listen_host = os.environ.get("VNC_PROXY_HOST", "0.0.0.0")
        self._listen_port = int(os.environ.get("VNC_PROXY_PORT", "6100"))
        token_file_path = os.environ.get("VNC_TOKEN_FILE", "/tmp/websockify_tokens.txt")
        self._token_file = Path(token_file_path)
        self._token_file.parent.mkdir(parents=True, exist_ok=True)
        self._token_file.write_text("")

        self._enabled = True

    @classmethod
    def instance(cls) -> VNCProxyManager:
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def public_url(self) -> str:
        if not self._enabled:
            raise RuntimeError("VNC proxy etkin değil; VNC_PUBLIC_URL tanımlanmadı.")
        return self._public_url

    def register(self, host: str, port: int) -> tuple[str, str]:
        """Yeni bir hedef VNC portu için token üretir ve paylaşılacak URL'yi döner."""
        if not self._enabled:
            raise RuntimeError("VNC proxy etkin değil; VNC_PUBLIC_URL tanımlanmadı.")

        self._ensure_process()

        token = uuid.uuid4().hex
        with self._file_lock:
            self._tokens[token] = (host, port)
            self._rewrite_token_file()

        url = f"{self._public_url}?token={token}"
        return token, url

    def unregister(self, token: str | None) -> None:
        if not token or not self._enabled:
            return
        with self._file_lock:
            if token in self._tokens:
                self._tokens.pop(token)
                self._rewrite_token_file()

    def _rewrite_token_file(self) -> None:
        content = "".join(f"{token}: {host}:{port}\n" for token, (host, port) in self._tokens.items())
        self._token_file.write_text(content)

    def _ensure_process(self) -> None:
        with self._process_lock:
            if self._process and self._process.poll() is None:
                return

            cmd = [
                "websockify",
                "--token-plugin",
                "TokenFile",
                "--token-source",
                str(self._token_file),
                f"{self._listen_host}:{self._listen_port}",
            ]
            self._process = subprocess.Popen(cmd, preexec_fn=os.setsid)

        if not wait_for_port(self._listen_port):
            raise ConnectionError(f"Websockify {self._listen_port} portunda başlatılamadı.")
