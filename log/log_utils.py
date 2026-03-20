import socket
from datetime import datetime

# Cache hostname/IP para evitar I/O de rede a cada log
_hostname = socket.gethostname()
_ip_address = socket.gethostbyname(_hostname)


def criar_json_log(log, tribunal=None):
    return {
        "message": {
            "tribunal": tribunal,
            "timestamp": datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
            "message": log,
            "ip_address": _ip_address,
        }
    }
