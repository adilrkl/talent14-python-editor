# backend/execution/base_runner.py (DÜZELTİLMİŞ)
from abc import ABC, abstractmethod
from dataclasses import dataclass
# Bu satırı ekleyin:
from services.process_manager import ProcessManager

@dataclass
class ExecutionResult:
    run_mode: str
    pty_master_fd: int
    vnc_url: str = None

class BaseRunner(ABC):
    @abstractmethod
    # session_procs: list yerine -> process_manager: ProcessManager
    def run(self, code: str, user_dir: str, process_manager: ProcessManager) -> ExecutionResult:
        """
        Verilen kodu çalıştırır.
        Süreçleri başlatmak için ProcessManager nesnesini kullanır.
        """
        pass