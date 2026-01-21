import os
import requests
import yaml
from pathlib import Path
from urllib.parse import quote
from datetime import datetime



# ===== 读取配置文件（使用相对路径） =====
BASE_DIR_ALIST = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR_ALIST / 'config/config.yml'
with open(CONFIG_PATH, 'r') as f:
    config_alist = yaml.safe_load(f)


# === 配置项 ===
#生成文件目录地址
DEST_PATH = config_alist['DEST_PATH']
#ALIST
ALIST_URL = config_alist['ALIST_URL']
USERNAME = config_alist['USERNAME']
PASSWORD = config_alist['PASSWORD']
#ALIST中要转换下载的目录
SOURCE_PATHS = config_alist['SOURCE_PATHS']
# 要下载的文件扩展名
DOWNLOAD_EXTS = config_alist['DOWNLOAD_EXTS']
#要转为.strm 扩展名多媒体
STRM_EXTS = config_alist['STRM_EXTS']

# Emby
#是否刷新 Emby媒体库 默认是 true
EMBY_REFRESH = config_alist['EMBY_REFRESH']
# Emby 服务器地址
EMBY_SERVER = config_alist['EMBY_SERVER']
# Emby API 密钥
EMBY_API_KEY = config_alist['EMBY_API_KEY']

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
        print("Jellyfin 媒体库刷新成功！")
    else:
        print(f"Jellyfin 媒体库 刷新失败，状态码: {response.status_code}, 错误信息: {response.text}")

# 刷新媒体库
def refresh_emby_library():
    """刷新 emby 媒体库"""
    refresh_url = f"{EMBY_SERVER}/Library/Refresh"
    headers = {
        "X-Emby-Token": EMBY_API_KEY
    }
    
    response = requests.post(refresh_url, headers=headers)
    
    if response.status_code == 204:
        print("emby 媒体库刷新成功！")
    else:
        print("emby 媒体库 刷新失败:", response.text)

def log(msg):
    time_str = datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
    print(f"{time_str} {msg}")

def login():
    url = f"{ALIST_URL}/api/auth/login"
    res = requests.post(url, json={"username": USERNAME, "password": PASSWORD})
    try:
        res.raise_for_status()
        result = res.json()
        if result.get("code") != 200 or result.get("data") is None:
            raise Exception(f"登录失败：{result.get('message', '未知错误')}（响应码：{result.get('code')}）")
        token = result["data"]["token"]
        log("✅ 登录成功")
        return token
    except Exception as e:
        log(f"❌ 登录出错：{e}")
        log(f"响应内容：{res.text}")
        raise

def list_dir(path, token):
    url = f"{ALIST_URL}/api/fs/list"
    headers = {"Authorization": token}
    res = requests.post(url, json={"path": path}, headers=headers)
    res.raise_for_status()
    result = res.json()
    if result.get("code") != 200 or not result.get("data") or not result["data"].get("content"):
        raise Exception(f"列目录失败：{result.get('message', '未知错误')}，路径：{path}")
    return result["data"]["content"]

def get_download_url(path, token):
    url = f"{ALIST_URL}/api/fs/get"
    headers = {"Authorization": token}
    res = requests.post(url, json={"path": path}, headers=headers)
    res.raise_for_status()
    return res.json()["data"]["raw_url"]

def traverse_and_process(base_path, token):
    stack = [base_path]
    while stack:
        current_path = stack.pop()
        try:
            items = list_dir(current_path, token)
        except Exception as e:
            #log(f"❌ 无法访问目录 {current_path}: {e}")
            continue

        for item in items:
            full_path = f"{current_path}/{item['name']}"
            #rel_path = os.path.relpath(full_path, base_path)
            #dest_full_path = os.path.join(DEST_PATH, rel_path)

            rel_path = full_path.lstrip("/")  # 去掉最前面的 `/`，避免路径错乱
            dest_full_path = os.path.join(DEST_PATH, rel_path)

            if item["is_dir"]:
                stack.append(full_path)
            else:
                ext = os.path.splitext(item["name"])[1].lower()
                try:
                    if ext in DOWNLOAD_EXTS:
                        if os.path.exists(dest_full_path):
                            #log(f"⚠️  已存在，跳过下载: {dest_full_path}")
                            continue
                        url = get_download_url(full_path, token)
                        os.makedirs(os.path.dirname(dest_full_path), exist_ok=True)
                        with requests.get(url, stream=True) as r:
                            with open(dest_full_path, "wb") as f:
                                for chunk in r.iter_content(chunk_size=8192):
                                    f.write(chunk)
                        log(f"✅ 已下载: {dest_full_path}")
                    elif ext in STRM_EXTS:
                        strm_path = dest_full_path + ".strm"
                        if os.path.exists(strm_path):
                            #log(f"⚠️  已存在 STRM，跳过: {strm_path}")
                            continue
                        url = get_download_url(full_path, token)
                        strm_path = dest_full_path + ".strm"
                        os.makedirs(os.path.dirname(strm_path), exist_ok=True)
                        with open(strm_path, "w") as f:
                            f.write(url)
                        log(f"🎞️  已创建 STRM 文件: {strm_path}")
                except Exception as e:
                    log(f"❌ 处理文件 {full_path} 时出错: {e}")

def main():
    log("开始执行同步任务...")
    try:
        token = login()
        for path in SOURCE_PATHS:
            traverse_and_process(path, token)
            
        if EMBY_REFRESH:
            # 在完成所有文件操作后，调用 emby  API 刷新媒体库
            refresh_emby_library()
        if JELLYFIN_REFRESH:
            # 在完成所有文件操作后，调用 Jellyfin API 刷新媒体库
            refresh_jellyfin_library()
        
        log("✅ 所有任务完成。")
    except Exception as e:
        log(f"🔥 发生致命错误: {e}")


if __name__ == "__main__":
    main()
