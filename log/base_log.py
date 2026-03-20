import logging
from .log_utils import criar_json_log


for nome_logger in [
    "urllib3", "urllib3.connectionpool",
    "requests", "asyncio",
    "playwright", "websocket", "websockets",
    "h11", "wsproto", "trio", "trio-websocket",
]:
    logging.getLogger(nome_logger).setLevel(logging.CRITICAL)


class BaseLogger:
    def __init__(self, name="BaseLogger", tribunal=None):
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(message)s',
            force=True
        )
        self.logger = logging.getLogger(name)
        self.logger.propagate = True
        self.tribunal = tribunal

    def _log_json(self, level, message):
        log = criar_json_log(message, self.tribunal)
        getattr(self.logger, level)(log)

    def log_debug(self, message):
        self._log_json('debug', message)

    def log_info(self, message):
        self._log_json('info', message)

    def log_warning(self, message):
        self._log_json('warning', message)

    def log_error(self, message):
        self._log_json('error', message)

    def log_critical(self, message):
        self._log_json('critical', message)
