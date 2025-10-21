# backend/services/cleanup_service.py
import shutil
import time
from pathlib import Path

class CleanupService:
    def __init__(self, base_dir, threshold_seconds, interval_seconds):
        self.base_dir = Path(base_dir)
        self.threshold = threshold_seconds
        self.interval = interval_seconds
        print("[CleanupService] Initialized.")

    def _log(self, message):
        print(f"[CleanupThread] {message}", flush=True)

    def start(self):
        self._log(f"Thread started. Checking every {self.interval / 3600:.1f} hour(s).")
        while True:
            time.sleep(self.interval)
            self._log("Running scheduled cleanup...")
            try:
                self._run_cleanup_logic()
            except Exception as e:
                self._log(f"ERROR during scheduled cleanup: {e}")

    def _run_cleanup_logic(self):
        now = time.time()
        if not self.base_dir.is_dir():
            return
        
        for user_dir in self.base_dir.iterdir():
            if not user_dir.is_dir():
                continue
            
            activity_marker = user_dir / ".last_active"
            last_mod_time = 0

            if activity_marker.exists():
                last_mod_time = activity_marker.stat().st_mtime
            else: # Fallback to directory modification time
                last_mod_time = user_dir.stat().st_mtime
            
            if now - last_mod_time > self.threshold:
                self._log(f"'{user_dir.name}' is inactive. Deleting.")
                shutil.rmtree(user_dir)