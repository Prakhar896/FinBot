import logging, time
from enum import StrEnum

LOG_FORMAT = "%(asctime)s %(levelname)s: %(message)s"

class LogLevels(StrEnum):
    info = "INFO"
    warn = "WARN"
    error = "ERROR"
    debug = "DEBUG"

def configure_logging(level: LogLevels = LogLevels.error):
    level = str(level).upper()
    
    if level not in [str(l) for l in LogLevels]:
        raise Exception("CONFIGURE_LOGGING: Invalid log config level '{}'.".format(level))

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.handlers.clear()

    formatter = logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    formatter.converter = time.gmtime

    file_handler = logging.FileHandler("app.log")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(level)
    stream_handler.setFormatter(formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(stream_handler)
