FROM python:3.10-slim

# 设置环境变量
ENV PYTHONUNBUFFERED=1

# 创建所需目录
RUN mkdir -p /opt/autostrm/config

# 设置工作目录
WORKDIR /opt/autostrm

# 拷贝文件
COPY requirements.txt .
COPY mrdir.py .
COPY ln.py .
COPY config/config.yml ./config/

# 拷贝 entrypoint 脚本
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# 安装依赖
RUN pip install --no-cache-dir -r requirements.txt

# 默认启动监控脚本
#CMD ["python3", "mrdir.py"]
# 默认入口为 entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
