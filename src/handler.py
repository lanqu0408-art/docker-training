"""
练习文件：src/handler.py
当容器启动时挂载了 -v "${PWD}/src:/app/src"：
你可以直接修改下面的 CODE_VERSION 或 get_custom_message() 返回值，
保存后执行 `docker restart my-app`，刷新网页即可看到“修改代码 + restart 成功”的验证提示！
"""

CODE_VERSION = "v5.0"
#将这个改成5.0试试效果


def get_custom_message() -> str:
    # 👇 试着把下面这句话改成任意内容，保存后执行 docker restart my-app
    return "你好！这是来自 src/handler.py 的初始业务逻辑 (v5.0)"
print("验证新建分支功能")
##切换分支