import sys 
import os
sys.path.append(os.path.abspath('.'))
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime, timedelta

# === Logging Setup ===


# === Utility to delete logs older than 30 days ===
def clear_log_daily(log_file_path):
    """Delete the log file if it's older than 30 days."""
    if os.path.exists(log_file_path):
        last_modified = datetime.fromtimestamp(os.path.getmtime(log_file_path))
        now = datetime.now()
        # Check if the log file is older than 30 days
        if last_modified < now - timedelta(days=30):
            os.remove(log_file_path)  # Delete the log file


def setup_logger(fileName):
    LOG_DIR = f'logs'
    GENERAL_LOG = os.path.join(LOG_DIR, f"{fileName}.log")
    clear_log_daily(GENERAL_LOG)

    os.makedirs(LOG_DIR, exist_ok=True)
    logger = logging.getLogger(fileName)
    if logger.hasHandlers():
        logger.handlers.clear()
    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(module)s | %(funcName)s:%(lineno)d | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    info_handler = RotatingFileHandler(GENERAL_LOG, maxBytes=5*1024*1024, backupCount=1)
    info_handler.setLevel(logging.INFO)
    info_handler.setFormatter(formatter)
    logger.addHandler(info_handler)

    return logger
