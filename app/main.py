from contextlib import asynccontextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import socket
import traceback

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_FILE = BASE_DIR / "src" / "handler.py"
CONFIG_FILE = BASE_DIR / "config" / "settings.json"
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
DATA_FILE = DATA_DIR / "records.json"

HOSTNAME = socket.gethostname()
START_TIME = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def file_sha256(path: Path) -> str:
    if not path.exists():
        return "missing"
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


# ==================== 容器进程启动时（含 docker restart）一次性加载 ====================
BOOT_CODE_HASH = file_sha256(SRC_FILE)
BOOT_CODE_VERSION = "unknown"
BOOT_CODE_OUTPUT = ""
BOOT_CODE_ERROR = ""

try:
    from src import handler

    BOOT_CODE_VERSION = getattr(handler, "CODE_VERSION", "未定义")
    BOOT_CODE_OUTPUT = str(handler.get_custom_message())
except Exception:
    BOOT_CODE_ERROR = traceback.format_exc()

BOOT_CONFIG_HASH = file_sha256(CONFIG_FILE)
BOOT_CONFIG: dict = {}
BOOT_CONFIG_ERROR = ""

try:
    if CONFIG_FILE.exists():
        BOOT_CONFIG = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    else:
        BOOT_CONFIG = {
            "site_title": "🐳 Docker 部署练习服务",
            "theme_color": "#sb一个",
            "announcement": "未找到 config/settings.json，使用默认配置",
        }
except Exception:
    BOOT_CONFIG_ERROR = traceback.format_exc()
    BOOT_CONFIG = {
        "site_title": "🐳 Docker 部署练习服务 (配置解析失败)",
        "theme_color": "#dc2626",
        "announcement": "config/settings.json JSON 格式有误",
    }


def load_data() -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    default_payload = {"visits": 0, "notes": [], "boots": []}
    if not DATA_FILE.exists():
        DATA_FILE.write_text(json.dumps(default_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return default_payload
    try:
        payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        payload.setdefault("visits", 0)
        payload.setdefault("notes", [])
        payload.setdefault("boots", [])
        return payload
    except Exception:
        return default_payload


def save_data(payload: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """每次容器启动或 docker restart 时自动记录一次启动快照，用于对比重启前后是否生效"""
    data = load_data()
    boot_num = len(data["boots"]) + 1
    data["boots"].append(
        {
            "boot_num": boot_num,
            "time": START_TIME,
            "container": HOSTNAME,
            "code_hash": BOOT_CODE_HASH,
            "code_version": BOOT_CODE_VERSION,
            "code_output": BOOT_CODE_OUTPUT,
            "code_error": bool(BOOT_CODE_ERROR),
            "config_hash": BOOT_CONFIG_HASH,
            "config_title": BOOT_CONFIG.get("site_title", ""),
            "config_announcement": BOOT_CONFIG.get("announcement", ""),
            "config_error": bool(BOOT_CONFIG_ERROR),
        }
    )
    # 只保留最近 15 次启动记录
    data["boots"] = data["boots"][-15:]
    save_data(data)
    yield


app = FastAPI(title="Docker 挂载与 Restart 验证服务", lifespan=lifespan)


def evaluate_restart_status(boots: list[dict]) -> dict:
    """检查磁盘文件与内存快照，判断修改代码/配置 + docker restart 是否成功生效"""
    disk_code_hash = file_sha256(SRC_FILE)
    disk_config_hash = file_sha256(CONFIG_FILE)

    pending_files = []
    if disk_code_hash != BOOT_CODE_HASH:
        pending_files.append("src/handler.py")
    if disk_config_hash != BOOT_CONFIG_HASH:
        pending_files.append("config/settings.json")

    if BOOT_CODE_ERROR or BOOT_CONFIG_ERROR:
        err_text = BOOT_CODE_ERROR or BOOT_CONFIG_ERROR
        return {
            "state": "error",
            "bg": "#fef2f2",
            "border": "#ef4444",
            "color": "#991b1b",
            "title": "❌ docker restart 已执行，但你修改的代码或配置文件存在语法错误！",
            "detail": f"<pre style='margin:8px 0 0;white-space:pre-wrap;font-size:12px;'>{err_text}</pre>",
        }

    if pending_files:
        files_str = "、".join(f"<code>{f}</code>" for f in pending_files)
        return {
            "state": "pending_restart",
            "bg": "#fffbeb",
            "border": "#f59e0b",
            "color": "#92400e",
            "title": "⏳ 检测到挂载目录里的文件已修改，但你还没有执行 docker restart！",
            "detail": (
                f"容器磁盘已实时同步了 {files_str} 的新内容，但 Python 进程内存里运行的仍是旧版本。<br>"
                f"👉 现在去终端执行：<code>docker restart my-app</code>，然后再刷新本页面！"
            ),
        }

    if len(boots) >= 2 and boots[-1]["container"] == boots[-2]["container"]:
        curr, prev = boots[-1], boots[-2]
        changes = []
        if curr["code_hash"] != prev["code_hash"]:
            changes.append(
                f"<li><b>代码 (<code>src/handler.py</code>) 已更新生效：</b>"
                f"版本 <code>{prev['code_version']}</code> → <code>{curr['code_version']}</code> ｜ "
                f"输出由「{prev['code_output']}」变为「<b>{curr['code_output']}</b>」</li>"
            )
        if curr["config_hash"] != prev["config_hash"]:
            changes.append(
                f"<li><b>配置 (<code>config/settings.json</code>) 已更新生效：</b>"
                f"公告由「{prev['config_announcement']}」变为「<b>{curr['config_announcement']}</b>」</li>"
            )

        if changes:
            return {
                "state": "restart_update_success",
                "bg": "#ecfdf5",
                "border": "#10b981",
                "color": "#065f46",
                "title": f"✅ 修改代码/配置 + docker restart 验证成功！（同一容器 {HOSTNAME}，第 {curr['boot_num']} 次启动）",
                "detail": f"<ul style='margin:6px 0 0;padding-left:20px;'>{''.join(changes)}</ul>",
            }

        return {
            "state": "restarted_no_diff",
            "bg": "#eff6ff",
            "border": "#3b82f6",
            "color": "#1e40af",
            "title": f"🔄 容器已通过 docker restart 重启成功（第 {curr['boot_num']} 次启动，时间更新为 {START_TIME}）",
            "detail": "本次重启前后 <code>src/handler.py</code> 和 <code>config/settings.json</code> 内容未发生变化。",
        }

    return {
        "state": "initial_boot",
        "bg": "#f0f9ff",
        "border": "#0ea5e9",
        "color": "#0c4a6e",
        "title": f"🚀 容器首次启动成功（容器 ID：{HOSTNAME}）",
        "detail": (
            "现在去宿主机修改 <code>src/handler.py</code> 或 <code>config/settings.json</code> 并保存：<br>"
            "1️⃣ 先直接刷新本页（看看未重启时的提示） → 2️⃣ 执行 <code>docker restart my-app</code> 再刷新本页！"
        ),
    }


@app.get("/", response_class=HTMLResponse)
def index():
    data = load_data()
    data["visits"] += 1
    save_data(data)

    status = evaluate_restart_status(data["boots"])

    app_env = os.getenv("APP_ENV", "production")
    theme_color = os.getenv("THEME_COLOR") or BOOT_CONFIG.get("theme_color", "#2563eb")
    site_title = BOOT_CONFIG.get("site_title", "🐳 Docker 部署练习服务")
    announcement = BOOT_CONFIG.get("announcement", "")

    boots_html = "".join(
        f"<li>第 <b>#{b['boot_num']}</b> 次启动 ｜ 时间 <code>{b['time']}</code> ｜ "
        f"容器 <code>{b['container']}</code> ｜ 代码版本 <code>{b['code_version']}</code> ｜ "
        f"代码指纹 <code>{b['code_hash']}</code></li>"
        for b in reversed(data["boots"][-5:])
    )

    notes_html = "".join(
        f"<li><strong>[{item['time']}]</strong> (容器 <code>{item['container']}</code>): {item['content']}</li>"
        for item in reversed(data["notes"])
    ) or "<li style='color:#6b7280;'>暂无留言记录</li>"

    return f"""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8" />
        <title>{site_title}</title>
        <style>
            body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 820px; margin: 32px auto; padding: 0 20px; background: #f8fafc; color: #1e293b; }}
            .banner {{ background: {theme_color}; color: white; padding: 20px 24px; border-radius: 12px; margin-bottom: 16px; }}
            .banner h1 {{ margin: 0 0 6px 0; font-size: 22px; }}
            .banner p {{ margin: 0; opacity: 0.95; font-size: 14px; }}
            .status-box {{ background: {status['bg']}; border: 2px solid {status['border']}; color: {status['color']}; padding: 16px 20px; border-radius: 12px; margin-bottom: 18px; line-height: 1.65; font-size: 14px; }}
            .status-box h3 {{ margin: 0 0 6px 0; font-size: 16px; }}
            .card {{ background: white; border: 1px solid #e2e8f0; border-radius: 12px; padding: 18px 22px; margin-bottom: 16px; box-shadow: 0 1px 2px rgba(0,0,0,0.03); }}
            .card h2 {{ margin-top: 0; font-size: 16px; border-bottom: 1px solid #f1f5f9; padding-bottom: 10px; }}
            .grid {{ display: grid; grid-template-columns: 210px 1fr; row-gap: 10px; font-size: 14px; align-items: center; }}
            code {{ background: rgba(15,23,42,0.07); padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; }}
            form {{ display: flex; gap: 10px; margin-bottom: 12px; }}
            input[type="text"] {{ flex: 1; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 14px; }}
            button {{ background: {theme_color}; color: white; border: none; padding: 8px 18px; border-radius: 8px; cursor: pointer; font-size: 14px; }}
            ul {{ padding-left: 20px; margin: 0; line-height: 1.8; font-size: 14px; }}
        </style>
    </head>
    <body>
        <div class="banner">
            <h1>{site_title}</h1>
            <p>📢 配置文件公告：{announcement}</p>
        </div>

        <div class="status-box">
            <h3>{status['title']}</h3>
            <div>{status['detail']}</div>
        </div>

        <div class="card">
            <h2>1. 挂载目录当前加载状态（<code>src/</code> 与 <code>config/</code>）</h2>
            <div class="grid">
                <div><code>src/handler.py</code> 代码版本：</div><div><code>{BOOT_CODE_VERSION}</code></div>
                <div><code>src/handler.py</code> 函数输出：</div><div><strong>{BOOT_CODE_OUTPUT}</strong></div>
                <div><code>config/settings.json</code> 主题色：</div><div><code>{BOOT_CONFIG.get("theme_color")}</code></div>
                <div>容器 ID (restart 不会变)：</div><div><code>{HOSTNAME}</code></div>
                <div>本次进程启动时间 (restart 会变)：</div><div><code>{START_TIME}</code></div>
                <div>环境变量 <code>APP_ENV</code>：</div><div><code>{app_env}</code></div>
            </div>
        </div>

        <div class="card">
            <h2>2. 最近容器启动 / Restart 历史记录</h2>
            <ul>{boots_html}</ul>
        </div>

        <div class="card">
            <h2>3. 数据卷持久化留言板（累计访问：<strong>{data["visits"]}</strong>）</h2>
            <form action="/notes" method="post">
                <input type="text" name="content" placeholder="输入一条测试留言..." required />
                <button type="submit">写入记录</button>
            </form>
            <ul>{notes_html}</ul>
        </div>
    </body>
    </html>
    """


@app.post("/notes")
def add_note(content: str = Form(...)):
    data = load_data()
    data["notes"].append(
        {
            "time": datetime.now().strftime("%H:%M:%S"),
            "container": HOSTNAME,
            "content": content,
        }
    )
    save_data(data)
    return RedirectResponse(url="/", status_code=303)


@app.get("/api/restart-check")
def restart_check():
    """终端 curl 专用的 Restart 状态验证接口"""
    data = load_data()
    status = evaluate_restart_status(data["boots"])
    return {
        "state": status["state"],
        "message": status["title"],
        "container_id": HOSTNAME,
        "process_start_time": START_TIME,
        "total_boots_recorded": len(data["boots"]),
        "loaded_code_version": BOOT_CODE_VERSION,
        "loaded_code_output": BOOT_CODE_OUTPUT,
        "loaded_config": BOOT_CONFIG,
    }


@app.get("/api/info")
def api_info():
    data = load_data()
    return {
        "hostname": HOSTNAME,
        "app_env": os.getenv("APP_ENV", "production"),
        "start_time": START_TIME,
        "code_version": BOOT_CODE_VERSION,
        "code_output": BOOT_CODE_OUTPUT,
        "visits": data["visits"],
        "boots_count": len(data["boots"]),
    }


@app.get("/health")
def health():
    return {"status": "ok"}
