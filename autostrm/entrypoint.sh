#!/bin/bash

CONFIG_PATH="/opt/autostrm/config/config.yml"

# 如果 config.yml 不存在，则创建默认配置
if [ ! -f "$CONFIG_PATH" ]; then
  echo "创建默认 config.yml ..."
  cat > "$CONFIG_PATH" <<EOF
# ===== mrdir配置 =====
#监控目录 注意不要修改 如要修改 影响挂载目录
WATCH_DIR: "/mnt/sda1/downloads"
#监控大于M多媒体
THRESHOLD_MB: 200
#多媒体类型
MEDIA_EXTENSIONS:
  - '.mp4'
  - '.mkv'
  - '.avi'
  - '.mp3'
  - '.flac'
  - '.mov'
#执行alist.py等待时间秒 默认300s
CHECK_ALIST: 180

#是否定时删除目标目录更新全类目true清除 flase 不删除
CLEANUP_SATAE: true  
#每月的哪一日 1-28
DAYS: 24
#小时数0-24
HOURS: 21
#分钟数0-60
MINUTES: 05

#监控频率秒 默认120s
CHECK_INTERVAL: 240

# ===== ln.py配置 =====
#目录目录地址  注意不要修改 如要修改 影响挂载目录
DEST_PATH: "/mnt/sda1/data/media"

#Alist地址: 要关闭签名 路径-设置-全局-签名所有(v3.440)
ALIST_DIR: "http://127.0.0.1:5244/p/"


#源下载的目录  - "/mnt/sdc1/link"  - "/tianyiyun5023/我的视频/常用"
SOURCE_PATHS:
  sdb1: "/mnt/sdb1/media"
  sdc1: "/mnt/sdc1/link"
  tianyiyun5023: "/tianyiyun5023/我的视频/常用"

# 要下载的文件扩展名
DOWNLOAD_EXTS:
  - '.jpg'
  - '.png'
  - '.nfo'
  - '.srt'
  - '.ass'
  - '.txt'
  - '.jpeg'
#要转为.strm 扩展名多媒体
STRM_EXTS:
  - '.mp4'
  - '.mkv'
  - '.avi'
  - '.mp3'
  - '.flac'
  - '.mov'
# Emby
#是否刷新 Emby媒体库 默认是 true
EMBY_REFRESH: true
# Emby 服务器地址
EMBY_SERVER: "http://192.168.31.49:8096"
# Emby API 密钥
EMBY_API_KEY: "b0593f0525e841398d17f7c3e9e73f82"

#是否刷新 Emby媒体库 默认是 true
JELLYFIN_REFRESH: true
# Jellyfin 服务器地址
JELLYFIN_SERVER: "http://192.168.31.49:8098"
# Jellyfin API 密钥
JELLYFIN_API_KEY: "3ff21b3f36ba49d2bb4c6dc8aa9022da"

EOF
fi

# 执行主程序
exec python3 mrdir.py
