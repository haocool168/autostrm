import os
import sqlite3
import time
import subprocess
import logging
import yaml
import shutil
from pathlib import Path
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from zoneinfo import ZoneInfo  # ✅ 使用标准时区模块
from logging.handlers import RotatingFileHandler


# ===== 读取配置文件（使用相对路径） =====
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / 'config/config.yml'
with open(CONFIG_PATH, 'r') as f:
    config = yaml.safe_load(f)

# 监控目录
WATCH_DIR = config['WATCH_DIR']
THRESHOLD_MB = config['THRESHOLD_MB']
MEDIA_EXTENSIONS = config['MEDIA_EXTENSIONS']
CHECK_INTERVAL = config.get('CHECK_INTERVAL', 60)
CHECK_ALIST = config.get('CHECK_ALIST', 300)
CLEANUP_SATAE = config['CLEANUP_SATAE']

DAYS = config['DAYS']
HOURS = config['HOURS']
MINUTES = config['MINUTES']
# 清理目录
DEST_PATH = config['DEST_PATH']

DB_PATH = BASE_DIR / 'config/mrdir.db'
LOG_FILE = BASE_DIR / 'config/mrdir.log'
STREAM_SCRIPT = BASE_DIR / 'ln.py'

# 设置最大文件大小（5MB），最多保留3个旧文件
file_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=5 * 1024 * 1024,
    backupCount=3,
    encoding='utf-8'
)

file_handler.setFormatter(logging.Formatter(
    "%(asctime)s - %(levelname)s - %(message)s"
))

# 控制台输出
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter(
    "%(asctime)s - %(levelname)s - %(message)s"
))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format= "%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        file_handler,         # ✅ 改为使用轮转日志
        console_handler
    ]
)

# 屏蔽 APScheduler executor 的成功日志
logging.getLogger("apscheduler.executors.default").setLevel(logging.WARNING)

# ===== 初始化数据库 =====
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS processed_files (
            path TEXT PRIMARY KEY,
            size_mb REAL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()
# ===== 清空数据库记录 =====
def clear_database():
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('DELETE FROM processed_files')
        conn.commit()
        conn.close()
        logging.info("数据库记录已清空")
    except Exception as e:
        logging.error(f"清空数据库失败：{str(e)}")

# ===== 定时清空文件夹内容 =====
def delete_directory_contents():
    target_dir = DEST_PATH
    logging.info(f"开始清理目录：{target_dir}")
    time.sleep(10)
    try:
        if not os.path.exists(target_dir):
            logging.error(f"目录不存在：{target_dir}")
            return

        for filename in os.listdir(target_dir):
            file_path = os.path.join(target_dir, filename)
            if os.path.isfile(file_path) or os.path.islink(file_path):
                os.unlink(file_path)
                logging.info(f"已删除文件：{file_path}")
            elif os.path.isdir(file_path):
                shutil.rmtree(file_path)
                logging.info(f"已删除目录：{file_path}")
        logging.info("目录清理完成")

        # ✅ 清空数据库
        clear_database()

        # ✅ 执行 alist.py 脚本
        logging.info(f"清理完成后执行：{STREAM_SCRIPT}")
        subprocess.run(['python3', STREAM_SCRIPT])

    except Exception as e:
        logging.error(f"清理失败：{str(e)}")

# ===== 判断是否是大文件并且是媒体类型 =====
def is_large_media_file(file_path):
    if not os.path.isfile(file_path):
        return False
    ext = os.path.splitext(file_path)[1].lower()
    if ext in MEDIA_EXTENSIONS:
        size_mb = os.path.getsize(file_path) / (1024 * 1024)
        return size_mb >= THRESHOLD_MB
    return False

# ===== 检查数据库中是否已有记录 =====
def is_already_processed(file_path):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT 1 FROM processed_files WHERE path = ?', (file_path,))
    result = c.fetchone()
    conn.close()
    return result is not None

# ===== 添加记录到数据库 =====
def mark_as_processed(file_paths):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    for path in file_paths:
        if os.path.exists(path):
            try:
                size_mb = os.path.getsize(path) / (1024 * 1024)
                c.execute(
                    'INSERT OR IGNORE INTO processed_files (path, size_mb) VALUES (?, ?)',
                    (path, size_mb)
                )
            except Exception as e:
                logging.warning(f"处理文件出错：{path}，错误信息：{e}")
        else:
            logging.warning(f"文件不存在，跳过处理：{path}")
    conn.commit()
    conn.close()


# ===== 主要监控逻辑 =====
def scan_and_trigger():
    new_files = []
    for root, _, files in os.walk(WATCH_DIR):
        for file in files:
            full_path = os.path.join(root, file)
            if is_large_media_file(full_path) and not is_already_processed(full_path):
                new_files.append(full_path)

    if new_files:
        logging.info(f"发现 {len(new_files)} 个新大文件，稍等 {CHECK_ALIST} 秒 执行 {STREAM_SCRIPT}")
        time.sleep(CHECK_ALIST)

        # ✅ 二次确认文件仍然存在
        confirmed_files = []
        for f in new_files:
            if os.path.exists(f):
                confirmed_files.append(f)
            else:
                logging.warning(f"文件在等待期间被删除或移动，跳过：{f}")

        if confirmed_files:
            logging.info(f"确认存在 {len(confirmed_files)} 个文件，开始执行 {STREAM_SCRIPT}")
            subprocess.run(['python3', STREAM_SCRIPT])
            mark_as_processed(confirmed_files)
            logging.info(f"已处理 {len(confirmed_files)} 个文件")
            logging.info("开始扫描监控目录...")
        else:
            logging.warning("等待后所有新文件都已不存在，取消本轮处理")
            logging.info("开始扫描监控目录...")

if __name__ == '__main__':
    init_db()
    logging.info("启动监控服务")
    logging.info("开始扫描监控目录...")
    

    tz = ZoneInfo("Asia/Shanghai")  # ✅ 设置时区变量
    scheduler = BlockingScheduler(timezone=tz)

    
    #是否要定时清除目录
    if CLEANUP_SATAE:
        logging.info("定时清除目录:开启")
        logging.info(f"每月: {DAYS} 日 {HOURS} 小时 {MINUTES} 分钟")
        # 每月1号 1:10 清理目录
        scheduler.add_job(
            delete_directory_contents,
            trigger=CronTrigger(day=DAYS, hour=HOURS, minute=MINUTES, timezone=tz),  # ✅ 明确时区
            name="Monthly_Cleanup"
        )
    else:
        logging.info("定时清除目录:关闭")

    # 定期扫描文件
    scheduler.add_job(
        scan_and_trigger,
        'interval',
        seconds=CHECK_INTERVAL,
        name="File_Scan",
        max_instances=2
    )

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        logging.info("服务已停止")
