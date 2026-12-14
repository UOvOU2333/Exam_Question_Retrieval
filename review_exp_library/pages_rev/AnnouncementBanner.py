"""搜索页顶部公告横幅：展示最新未读公告详情 + 历史未读提醒。

- 当前用户有未读公告时展示该区域，全部已读则不展示；
- 区域展示“最优先的一条未读公告”（置顶优先、创建时间最新）的详细内容，并附“已读”按钮；
- “已读”后该条在搜索页消失，自动展示下一条未读；
- 若仍有历史未读，则提示“还有 N 条历史未读公告”，并提供“查看全部公告”跳转按钮。
"""

import html

import streamlit as st

from services_rev.AnnouncementService import get_unread_for_user, mark_read
from utils_rev.datetime_utils import format_relative_time
from utils_rev.render_utils import render_markdown

_LEVEL_STYLES = {
    "普通": "background:#0d6efd;color:#ffffff;",
    "重要": "background:#fd7e14;color:#ffffff;",
    "紧急": "background:#dc3545;color:#ffffff;",
}
_PIN_STYLE = "background:#6f42c1;color:#ffffff;"


def _tag(text, style):
    return (
        f'<span style="{style}font-size:0.8rem;padding:0.1rem 0.5rem;'
        f'border-radius:0.4rem;margin-right:0.35rem;">{html.escape(text)}</span>'
    )


def render_announcement_banner(user):
    """在搜索页顶部渲染未读公告横幅。"""
    unread = get_unread_for_user(user["id"], user["role"])
    if not unread:
        return

    latest = unread[0]
    history_count = len(unread) - 1

    with st.container(border=True):
        tags = ""
        if latest.is_pinned:
            tags += _tag("置顶", _PIN_STYLE)
        tags += _tag(latest.level, _LEVEL_STYLES.get(latest.level, _LEVEL_STYLES["普通"]))
        st.markdown(
            f'{tags}<span style="font-size:1.1rem;font-weight:700;">'
            f'{html.escape(latest.title)}</span>',
            unsafe_allow_html=True,
        )
        st.caption(
            f"公告 · {latest.creator_display_name or latest.creator_username} · "
            f"{format_relative_time(latest.created_at)}"
        )

        if latest.content:
            render_markdown(latest.content)

        col_read, col_all = st.columns([1, 1])
        with col_read:
            if st.button(
                "已读", key=f"ann_banner_read_{latest.id}",
                type="primary", use_container_width=True,
            ):
                mark_read(latest.id, user["id"])
                st.rerun()
        with col_all:
            if st.button("查看全部公告", key="ann_banner_view_all", use_container_width=True):
                # 子导航 sac.menu 的 key 此时已实例化，不能直接改写；
                # 记录待处理导航，下次运行在 widget 实例化前应用。
                st.session_state["rev_pending_nav"] = "全部公告"
                st.rerun()

        if history_count > 0:
            st.caption(f"还有 {history_count} 条历史未读公告")
