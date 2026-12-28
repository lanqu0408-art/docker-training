# 1. 选择官方轻量级 Python 基础镜像
FROM python:3.12-slim

# 2. 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production

# 3. 设置容器内的工作目录
WORKDIR /app

# 4. 先单独拷贝 requirements.txt 并安装依赖（利用构建缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. 拷贝主程序、业务逻辑目录 src、默认配置目录 config
#    启动容器时如果用 -v 挂载宿主机 src 和 config，宿主机目录会直接覆盖镜像里的这两个目录
COPY app ./app
COPY src ./src
COPY config ./config

# 6. 声明容器监听端口
EXPOSE 8000

# 7. 默认启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
