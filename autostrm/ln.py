import os
import shutil
import logging
import yaml
import requests
import urllib.parse
from pathlib import Path

# ===== 读取配置文件（使用相对路径） =====
BASE_DIR_ALIST = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR_ALIST / 'config/config.yml'
with open(CONFIG_PATH, 'r') as f:
    config_alist = yaml.safe_load(f)

# === 配置项 ===
#源目录
SOURCE_PATHS = config_alist['SOURCE_PATHS']
# 要下载的文件扩展名
DOWNLOAD_EXTS = config_alist['DOWNLOAD_EXTS']
#要创建软链接多媒体扩展名
STRM_EXTS = config_alist['STRM_EXTS']

#生成文件目录地址
DEST_PATH = config_alist['DEST_PATH']

#Alist地址
ALIST_DIR = config_alist['ALIST_DIR']

# Emby
#是否刷新 Emby媒体库 默认是 true
EMBY_REFRESH = config_alist['EMBY_REFRESH']
# Emby 服务器地址
EMBY_SERVER = config_alist['EMBY_SERVER']
# Emby API 密钥
EMBY_API_KEY = config_alist['EMBY_API_KEY']

# Jellyfin
#是否刷新 Emby媒体库 默认是 true
JELLYFIN_REFRESH = config_alist['JELLYFIN_REFRESH']
# Jellyfin 服务器地址
JELLYFIN_SERVER = config_alist['JELLYFIN_SERVER']
# Jellyfin API 密钥
JELLYFIN_API_KEY = config_alist['JELLYFIN_API_KEY']

# API 刷新库的端点
API_ENDPOINT = "/Library/Refresh"

def refresh_jellyfin_library():
    """刷新 Jellyfin 媒体库"""
    url = f"{JELLYFIN_SERVER}{API_ENDPOINT}"
    headers = {
        "X-Emby-Token": JELLYFIN_API_KEY # 使用 API 密钥进行身份验证
    }
    # 发送 POST 请求以触发库刷新
    response = requests.post(url, headers=headers)
    if response.status_code == 204:
        logging.info(f"Jellyfin 媒体库刷新成功！")
    else:
        logging.info(f"Jellyfin 媒体库 刷新失败，状态码: {response.status_code}, 错误信息: {response.text}")

# 刷新媒体库
def refresh_emby_library():
    """刷新 emby 媒体库"""
    refresh_url = f"{EMBY_SERVER}/Library/Refresh"
    headers = {
        "X-Emby-Token": EMBY_API_KEY
    }
    response = requests.post(refresh_url, headers=headers)
    if response.status_code == 204:
        logging.info(f"emby 媒体库刷新成功！")
    else:
        logging.info(f"emby 媒体库 刷新失败:", response.text)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

def copy_small_files_and_symlink_large(source_map, dest_root, download_exts, strm_exts, alisturl):
    for prefix, source_dir in source_map.items():
        source_dir = os.path.abspath(source_dir)

        for root, dirs, files in os.walk(source_dir):
            for file in files:
                src_file_path = os.path.join(root, file)
                file_ext = os.path.splitext(file)[1].lower()

                # 相对路径从 source_dir 开始计算
                relative_path = os.path.relpath(src_file_path, source_dir)
                # 拼接前缀（如 tv/movie）+ 相对路径
                full_relative_path = os.path.join(prefix, relative_path)

                dest_file_path = os.path.join(dest_root, full_relative_path)
                dest_file_dir = os.path.dirname(dest_file_path)
                os.makedirs(dest_file_dir, exist_ok=True)

                if os.path.exists(dest_file_path):
                    logging.debug(f"已存在，跳过: {dest_file_path}")
                    continue

                try:
                    if file_ext in download_exts:
                        shutil.copy2(src_file_path, dest_file_path)
                        logging.info(f"📄 已复制: {dest_file_path}")
                    elif file_ext in strm_exts:
                        # 找到匹配的源路径前缀
                        matched_source = next((src for src in source_dir if src_file_path.startswith(src)), None)
                        if not matched_source:
                            logging.warning(f"⚠️ 找不到匹配的源目录，跳过: {src_file_path}")
                            continue

                        # 构建完整路径
                        rel_path_with_source = os.path.join(matched_source.strip('/'), os.path.relpath(src_file_path, matched_source))

                        # 网页编码
                        encoded_url = urllib.parse.quote(rel_path_with_source)

                        # 拼接最终 URL
                        full_url = os.path.join(alisturl.rstrip('/'), encoded_url)

                        # 生成 .strm 文件路径
                        strm_file_path = os.path.splitext(dest_file_path)[0] + '.strm'

                        try:
                            with open(strm_file_path, 'w', encoding='utf-8') as f:
                                f.write(full_url + '\n')
                            logging.info(f"📄 已创建 .strm 文件: {strm_file_path} → {full_url}")
                        except Exception as e:
                            logging.warning(f"⚠️ 创建 .strm 文件失败: {strm_file_path}: {e}")
                    else:
                        logging.info(f"❌ 未知扩展名，跳过: {src_file_path}")
                except Exception as e:
                    logging.warning(f"⚠️ 处理文件失败: {src_file_path}: {e}")

def main():
    logging.info(f"开始执行同步任务...")
    try:
        copy_small_files_and_symlink_large(
            config_alist['SOURCE_PATHS'], DEST_PATH, DOWNLOAD_EXTS, STRM_EXTS, ALIST_DIR
            )
        if EMBY_REFRESH:
            # 在完成所有文件操作后，调用 emby  API 刷新媒体库
            refresh_emby_library()
        if JELLYFIN_REFRESH:
            # 在完成所有文件操作后，调用 Jellyfin API 刷新媒体库
            refresh_jellyfin_library()
        logging.info(f"✅ 所有任务完成。")
    except Exception as e:
        logging.error(f"🔥 发生致命错误: {e}")

if __name__ == "__main__":
    main()