# 🐳 Docker 单容器基础部署实战练习

这个项目专门为你设计了 **5 个循序渐进的实验关卡**。服务本身是一个轻量级的 Python FastAPI 应用，自带一个可视化网页，每改一个 Docker 参数都能在网页上**立刻看到变化**。

---

## 目录结构

```text
docker_training/
├── app/
│   └── main.py        # FastAPI 服务（展示容器 ID、环境变量、持久化留言板）
├── Dockerfile         # 镜像构建说明书（带详细注释）
├── .dockerignore      # 构建时排除无关文件
├── .env.example       # 环境变量示例文件
└── requirements.txt   # Python 依赖
```

---

## 第 1 关：构建镜像与最基础运行（`build` & `run`）

在当前目录（`e:\project_1\docker_training`）打开终端（PowerShell），执行：

```powershell
# 1. 构建镜像，命名为 training-app，标签为 v1（注意最后有个英文句号 . 代表构建上下文是当前目录）
docker build -t training-app:v1 .

# 2. 查看刚刚构建出来的镜像
docker images training-app

# 3. 启动容器：
#    -d 表示后台运行 (detached)
#    --name 给容器起个好记的名字
#    -p 8080:8000 把【宿主机 8080 端口】映射到【容器内 8000 端口】
docker run -d --name my-app -p 8080:8000 training-app:v1
```

**验证效果：**
- 浏览器打开 http://localhost:8080 （或在终端运行 `curl http://localhost:8080/api/info`）。
- 观察网页上的 **当前主机名 (容器 ID)**，再运行 `docker ps` 对比一下 `CONTAINER ID`，你会发现它们一模一样！

---

## 第 2 关：同一镜像、不同端口多开（理解 `-p 宿主机:容器`）

容器内部的程序始终监听 `8000` 端口，互不干扰；只要**宿主机端口**不冲突，你可以用同一个镜像瞬间拉起多个实例：

```powershell
# 再启动第二个实例，映射到宿主机的 9090 端口
docker run -d --name my-app-2 -p 9090:8000 training-app:v1

# 查看正在运行的两个容器
docker ps
```

- 打开 http://localhost:9090 ，对比它和 `8080` 页面的容器 ID 和访问计数——两个容器是完全隔离的。
- 练完顺手清理第二个容器：
  ```powershell
  docker rm -f my-app-2
  ```

---

## 第 3 关：环境变量注入（`-e` 与 `--env-file`）

实际部署时，绝不会把数据库密码或环境配置写死在镜像里，而是启动容器时通过环境变量传入。

### 方式 A：命令行用 `-e` 传参
```powershell
# 先删掉旧容器
docker rm -f my-app

# 用 -e 传入自定义欢迎语、环境和主题色（紫色）
docker run -d --name my-app -p 8080:8000 `
  -e APP_ENV=testing `
  -e WELCOME_MSG="我正在练习 -e 注入环境变量！" `
  -e THEME_COLOR="#7c3aed" `
  training-app:v1
```
刷新 http://localhost:8080 ，你会看到顶部横幅变成了紫色，文字和环境也变了！

### 方式 B：用 `--env-file` 批量加载配置文件
```powershell
# 复制一份 .env 文件
Copy-Item .env.example .env

# 重建容器并加载 .env 文件
docker rm -f my-app
docker run -d --name my-app -p 8080:8000 --env-file .env training-app:v1
```
刷新网页，横幅会变成绿色（`#10b981`），配置来自 `.env` 文件。

---

## 第 4 关：数据卷挂载与持久化（理解容器的“无状态”与 `-v`）

### 对比实验 1：不挂卷时，删容器 = 数据灰飞烟灭
1. 在 http://localhost:8080 的留言框里随便写 2 条记录，刷新几次页面增加访问次数。
2. 删除并重新创建容器：
   ```powershell
   docker rm -f my-app
   docker run -d --name my-app -p 8080:8000 training-app:v1
   ```
3. 刷新页面：**访问次数变回 1，刚才写的留言全部消失了！**（因为容器自己的读写层会随容器删除而销毁）。

### 对比实验 2：目录挂载（Bind Mount）——宿主机直接可见
```powershell
docker rm -f my-app

# 把当前目录下的 data 文件夹挂载到容器内的 /app/data
docker run -d --name my-app -p 8080:8000 `
  -v "${PWD}/data:/app/data" `
  training-app:v1
```
1. 打开网页，写入几条留言。
2. 看看你电脑上的 `e:\project_1\docker_training\data\records.json` 文件——数据已经实时写在宿主机硬盘上了！
3. **验证持久化**：执行下面的命令删掉旧容器、换个新容器启动：
   ```powershell
   docker rm -f my-app
   docker run -d --name my-app-new -p 8080:8000 -v "${PWD}/data:/app/data" training-app:v1
   ```
4. 刷新网页：你会看到**容器 ID 变了**（说明确实是个全新容器），但**之前的留言和访问计数全部都在**（而且每条留言还记录了它是被哪个旧容器 ID 写进去的）！

> **补充：命名卷（Named Volume）**  
> 生产环境如果你不关心文件具体放在宿主机哪个路径，也可以交给 Docker 托管：
> ```powershell
> docker volume create app-data
> docker run -d --name my-app-vol -p 8080:8000 -v app-data:/app/data training-app:v1
> ```

---

## 第 5 关：日常运维排错必背三板斧 + 开发热更新

### 1. 日常排错最常用的 4 条命令
```powershell
# 查看容器实时日志（加 -f 持续追踪，按 Ctrl+C 退出查看）
docker logs -f my-app-new

# 进入正在运行的容器内部“探查”（进去后可执行 ls, cat /app/data/records.json, env, exit 退出）
docker exec -it my-app-new /bin/bash

# 查看容器占用 CPU / 内存情况
docker stats my-app-new

# 查看容器完整底层配置（IP、挂载点、环境变量全在这里）
docker inspect my-app-new
```

### 2. 进阶小技巧：挂载源码实现开发热更新（免重复 build）
开发调试时，我们可以把本地 `app` 代码目录挂载进容器，并覆盖默认启动命令加上 `--reload`：

```powershell
docker rm -f my-app-new

docker run -d --name my-app-dev -p 8080:8000 `
  -v "${PWD}/app:/app/app" `
  -v "${PWD}/data:/app/data" `
  training-app:v1 `
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
此时直接用编辑器修改 `app/main.py` 里的文字并保存，不用重新 `docker build`，刷新浏览器就能看到修改生效！

---

## 第 6 关：挂载 `src` 和 `config` 目录 + `docker restart` 自动验证实验

项目中已经新增了 `src/handler.py`（业务代码）和 `config/settings.json`（配置文件），并在网页内置了**自动检测器**，能实时告诉你“修改文件后是否需要 restart”以及“restart 后修改是否成功生效”。

```powershell
# 1. 重新打一个 v2 镜像（包含最新的验证面板）
docker build -t training-app:v2 .

# 2. 删掉旧容器，启动新容器并挂载 src、config、data 三个目录
docker rm -f my-app
docker run -d --name my-app -p 8080:8000 `
  -v "${PWD}/src:/app/src" `
  -v "${PWD}/config:/app/config" `
  -v "${PWD}/data:/app/data" `
  training-app:v2
```

**三步体验完整闭环：**
1. 打开 http://localhost:8080 ，页面会提示 **`🚀 容器首次启动成功`**。
2. 用编辑器打开 `src/handler.py`（修改 `CODE_VERSION` 或返回文字）或 `config/settings.json`（修改 `announcement` 或 `theme_color`）并保存。**先不要重启容器**，直接刷新网页——你会看到**橙色提示框**：`⏳ 检测到挂载目录里的文件已修改，但你还没有执行 docker restart！`
3. 在终端执行：
   ```powershell
   docker restart my-app
   ```
   再次刷新网页——提示框立刻变成**绿色**：`✅ 修改代码/配置 + docker restart 验证成功！`，并清晰列出你刚才改前 vs 改后的内容对比（同时你会发现**容器 ID 没变**，只有**进程启动时间**更新了）！

---

## 练习结束后的大扫除

```powershell
# 删除练习容器
docker rm -f my-app my-app-new my-app-dev 2>$null

# 如果想连构建的练习镜像一起删掉
docker rmi training-app:v1
```
