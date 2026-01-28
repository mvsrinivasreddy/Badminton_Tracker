from app import app
import os
import shutil
import threading
import time
from datetime import datetime, timedelta
import logging
from logging.handlers import TimedRotatingFileHandler

BACKUP_DIR = os.path.join(os.getcwd(), 'backup')
os.makedirs(BACKUP_DIR, exist_ok=True)

# Use local database path for local development, production path for deployment
if os.path.exists('/data/app.db'):
    DB_FILE = '/data/app.db'  # Production path
else:
    DB_FILE = os.path.join(os.getcwd(), 'app.db')  # Local development path

BACKUP_KEEP_DAYS = 6
BACKUP_INTERVAL_SECONDS = 24 * 60 * 60  # 24 hours

# --- Setup logging ---
LOG_FILE = os.path.join(BACKUP_DIR, 'backup.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)

# --- Setup server operation logging ---
SERVER_LOG_DIR = 'logs'
SERVER_LOG_FILE = os.path.join(SERVER_LOG_DIR, 'server.log')
if not os.path.exists(SERVER_LOG_DIR):
    os.makedirs(SERVER_LOG_DIR)

server_handler = TimedRotatingFileHandler(SERVER_LOG_FILE, when='midnight', backupCount=7, encoding='utf-8')
server_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
server_handler.setLevel(logging.INFO)

# Attach to root logger and Flask's logger
logging.getLogger().addHandler(server_handler)
logging.getLogger('werkzeug').addHandler(server_handler)

# Optionally, set Flask's logger level
logging.getLogger('werkzeug').setLevel(logging.INFO)

os.makedirs(BACKUP_DIR, exist_ok=True)

def ensure_backup_dir():
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)

def get_backup_files():
    files = []
    for fname in os.listdir(BACKUP_DIR):
        if fname.startswith('app_') and fname.endswith('.db'):
            files.append(os.path.join(BACKUP_DIR, fname))
    return files

def parse_backup_time(fname):
    try:
        base = os.path.basename(fname)
        dtstr = base.replace('app_', '').replace('.db', '')
        return datetime.strptime(dtstr, '%Y%m%d_%H%M%S')
    except Exception:
        return None

def cleanup_old_backups():
    files = get_backup_files()
    files_with_times = [(f, t) for f in files if (t := parse_backup_time(f)) is not None]
    files_with_times.sort(key=lambda ft: ft[1], reverse=True)
    for f, _ in files_with_times[BACKUP_KEEP_DAYS:]:
        try:
            os.remove(f)
            logging.info(f"Deleted old backup: {f}")
        except Exception as e:
            logging.error(f"Failed to delete old backup: {f}", exc_info=True)

def should_backup_now():
    now = datetime.now()
    backups = get_backup_files()
    for f in backups:
        t = parse_backup_time(f)
        if t:
            age = now - t
            if timedelta(hours=24) < age < timedelta(hours=48):
                return False
    return True

def make_backup():
    ensure_backup_dir()
    # Only backup if the database file exists
    if not os.path.exists(DB_FILE):
        logging.warning(f"Database file not found: {DB_FILE}")
        return
        
    now = datetime.now()
    backup_name = f"app_{now.strftime('%Y%m%d_%H%M%S')}.db"
    backup_path = os.path.join(BACKUP_DIR, backup_name)
    try:
        shutil.copy2(DB_FILE, backup_path)
        logging.info(f"Created backup: {backup_path}")
    except Exception as e:
        logging.error(f"Failed to create backup: {backup_path}", exc_info=True)
    cleanup_old_backups()

def periodic_backup():
    while True:
        time.sleep(BACKUP_INTERVAL_SECONDS)
        make_backup()

# --- Startup backup logic ---
ensure_backup_dir()
if should_backup_now():
    make_backup()

# --- Start periodic backup thread ---
threading.Thread(target=periodic_backup, daemon=True).start()

if __name__ == '__main__':
    # For Cloud Run, use port 8080
    port = int(os.environ.get('PORT', 8080))
    app.run(debug=False, host='0.0.0.0', port=port) 