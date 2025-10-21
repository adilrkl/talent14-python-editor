# backend/utils/system_utils.py
import os
import socket
import time
from contextlib import closing

def find_free_port(start=40000, end=40100, used_ports=None):
    if used_ports is None:
        used_ports = set()
    for port in range(start, end + 1):
        if port in used_ports:
            continue
        try:
            with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
                s.bind(('', port))
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                return s.getsockname()[1]
        except OSError:
            continue
    raise IOError(f"No free ports in range {start}-{end}")

def find_free_display(start=10):
    display_num = start
    while os.path.exists(f"/tmp/.X11-unix/X{display_num}"):
        display_num += 1
    return display_num

def wait_for_port(port, timeout=5.0):
    start_time = time.time()
    while time.time() < start_time + timeout:
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
            if s.connect_ex(('localhost', port)) == 0:
                return True
        time.sleep(0.1)
    return False