"""审计日志模块：记录「登录」与「重点操作」触发的用户、时间、动作。

为什么需要针对「服务器不固定时间重启」做特殊处理：
  - 服务器可能被运维/部署/OOM 在任何时刻重启。普通内存日志、或带缓冲、
    依赖进程退出时才落盘的文件日志，一旦进程被强杀（kill -9）就会丢失末尾记录。
  - 本模块采用「追加写（append）+ 每条立即 flush & os.fsync 落盘」：
        * 文件以追加方式打开，重启后继续写入同一文件，绝不覆盖历史；
        * 每条日志写完后强制刷到磁盘，进程被强杀也不会丢已记录的审计事件；
  - 按天滚动（TimedRotatingFileHandler），换日生成 audit.log.YYYY-MM-DD，
    避免单文件无限增长，也便于按天归档；
  - 进程启动时写一条 APP_START（pid / 启动时间 / 工作目录），
    重启发生的时间点与前后分界一目了然；
  - 目录基于本文件所在位置推导为绝对路径，与启动时的 cwd 无关。

日志文件：项目根目录 logs/audit.log
"""
import os
import json
import atexit
import logging
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler

# 基于文件位置推导绝对路径，避免服务器重启后 cwd 变化导致日志写到别处
_LOG_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs"
)
_AUDIT_FILE = os.path.join(_LOG_DIR, "audit.log")

_logger = None
_startup_logged = False


class _DurableTimedRotatingFileHandler(TimedRotatingFileHandler):
    """按天滚动的文件处理器：写完后强制 flush + fsync，保证强杀不丢日志。"""

    def emit(self, record):
        super().emit(record)
        try:
            self.flush()
            os.fsync(self.stream.fileno())
        except Exception:
            # fsync 失败不影响主流程（例如部分 Windows 文件系统不支持）
            pass


def _build_logger():
    """构建 audit logger（全局单例）。"""
    global _logger
    if _logger is not None:
        return _logger

    try:
        os.makedirs(_LOG_DIR, exist_ok=True)
    except Exception:
        pass

    logger = logging.getLogger("eqr.audit")
    if logger.handlers:
        _logger = logger
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = _DurableTimedRotatingFileHandler(
        _AUDIT_FILE,
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
    )
    file_handler.suffix = "%Y-%m-%d"
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 同时输出到 stdout，便于 systemd journal 侧再次留存一份
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    logger.propagate = False
    _logger = logger
    return logger


def get_audit_logger():
    """获取 audit logger。"""
    return _build_logger()


def _fmt_detail(detail):
    if detail is None:
        return "{}"
    if isinstance(detail, dict):
        try:
            return json.dumps(detail, ensure_ascii=False, default=str)
        except Exception:
            return str(detail)
    return str(detail)


def audit(action, detail=None, user=None, user_id=None, role=None, level="info"):
    """记录一条审计事件。

    Args:
        action: 动作标识，如 "login_success" / "create_question"
        detail: 详情，dict 或 str（可空）
        user: 用户名；默认自动从 st.session_state 读取
        user_id: 用户 ID；默认自动读取
        role: 角色；默认自动读取
        level: 日志级别（info / warning / error）
    """
    logger = _build_logger()

    # 未显式传入时，自动从 Streamlit 会话读取当前用户信息
    if user is None and user_id is None and role is None:
        try:
            import streamlit as st

            ss = st.session_state
            user = ss.get("username")
            user_id = ss.get("user_id")
            role = ss.get("role")
        except Exception:
            pass

    msg = "user=%s user_id=%s role=%s action=%s detail=%s" % (
        user if user not in (None, "") else "-",
        user_id if user_id is not None else "-",
        role if role not in (None, "") else "-",
        action,
        _fmt_detail(detail),
    )
    logger.log(getattr(logging, str(level).upper(), logging.INFO), msg)


def log_startup(app="streamlit"):
    """记录进程启动标记，用于识别服务器重启分界（每个进程只记一次）。"""
    global _startup_logged
    if _startup_logged:
        return
    _startup_logged = True
    logger = _build_logger()
    logger.info(
        "APP_START app=%s pid=%s time=%s cwd=%s",
        app,
        os.getpid(),
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        os.getcwd(),
    )


def _log_shutdown():
    """优雅退出时记录停止标记（被强杀时不会触发，由下次 APP_START 反映）。"""
    try:
        _build_logger().info(
            "APP_STOP pid=%s time=%s",
            os.getpid(),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
    except Exception:
        pass


atexit.register(_log_shutdown)
