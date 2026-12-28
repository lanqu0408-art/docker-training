FROM docker:cli AS docker-cli

FROM jenkins/jenkins:lts-jdk17

# 使用 root 用户以便在容器内直接调用挂载进来的宿主机 docker.sock
USER root

# 从官方 docker:cli 镜像直接提取静态编译的 docker 客户端（免 apt 下载，秒级构建）
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
