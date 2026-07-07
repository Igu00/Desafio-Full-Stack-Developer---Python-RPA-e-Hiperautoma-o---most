import logging


def obter_logger(nome: str) -> logging.Logger:
    logger = logging.getLogger(nome)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formato = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%d/%m/%Y %H:%M:%S")
        handler.setFormatter(formato)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger
