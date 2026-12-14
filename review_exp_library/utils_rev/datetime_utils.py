"""时间显示工具：数据库中的 UTC 时间转本地（UTC+8），并按需展示相对时间文案。"""

from datetime import datetime, timedelta, timezone

# 中国标准时间固定 UTC+8（无夏令时）
_LOCAL_TZ = timezone(timedelta(hours=8))
_WEEKDAY_NAMES = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def to_local(dt):
    """把数据库里 naive 的 UTC 时间转成 UTC+8 本地时间；带时区的按其时区转换。"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(_LOCAL_TZ)


def format_relative_time(dt, now=None):
    """相对时间文案：

    - 今天 → “今天 HH:MM”
    - 昨天 → “昨天 HH:MM”
    - 本周内（周一为起点，且早于今天）→ “周几 HH:MM”
    - 其余 → “YYYY-MM-DD HH:MM”
    """
    local = to_local(dt)
    if local is None:
        return ""

    now = now or datetime.now(_LOCAL_TZ)
    if now.tzinfo is None:
        now = now.replace(tzinfo=_LOCAL_TZ)
    now = now.astimezone(_LOCAL_TZ)

    today = now.date()
    target = local.date()
    hm = local.strftime("%H:%M")

    if target == today:
        return f"今天 {hm}"
    if target == today - timedelta(days=1):
        return f"昨天 {hm}"

    week_start = today - timedelta(days=today.weekday())
    if week_start <= target < today:
        return f"{_WEEKDAY_NAMES[target.weekday()]} {hm}"

    return local.strftime("%Y-%m-%d %H:%M")
