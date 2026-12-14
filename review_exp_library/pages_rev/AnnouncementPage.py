"""全部公告页：所有登录用户按可见范围查看公告；管理员可发送 / 修改 / 删除。"""

import html

import streamlit as st

from services_rev.AnnouncementService import (
    LEVELS, create_announcement, delete_announcement,
    list_announcements_for_user, mark_all_read, mark_read, update_announcement,
)
from services_rev.AuthService import get_current_user, require_login
from utils_rev.datetime_utils import format_relative_time
from utils_rev.exceptions import NotFoundError, PermissionError, ValidationError
from utils_rev.permissions import ALL_ROLES, ROLE_NAMES, is_admin
from utils_rev.render_utils import render_markdown

_LEVEL_STYLES = {
    "普通": "background:#0d6efd;color:#ffffff;",
    "重要": "background:#fd7e14;color:#ffffff;",
    "紧急": "background:#dc3545;color:#ffffff;",
}
_PIN_STYLE = "background:#6f42c1;color:#ffffff;"
_UNREAD_STYLE = "background:#dc3545;color:#ffffff;"
_READ_STYLE = "background:#6c757d;color:#ffffff;"

_ROLE_CHOICES = [(r, ROLE_NAMES[r]) for r in ALL_ROLES]


def _tag(text, style):
    return (
        f'<span style="{style}font-size:0.8rem;padding:0.1rem 0.5rem;'
        f'border-radius:0.4rem;margin-right:0.35rem;">{html.escape(text)}</span>'
    )


@st.dialog("确认删除公告", width="small")
def _delete_confirm(ann_id, title, operator_id):
    st.warning(f"确定要删除公告「{title}」吗？删除后用户将不再看到该公告。")
    col_yes, col_no = st.columns(2)
    with col_yes:
        if st.button("确定删除", key=f"ann_del_yes_{ann_id}", type="primary", use_container_width=True):
            try:
                delete_announcement(ann_id, operator_id)
                st.success("已删除")
                st.rerun()
            except (PermissionError, NotFoundError) as e:
                st.error(str(e))
    with col_no:
        if st.button("取消", key=f"ann_del_no_{ann_id}", use_container_width=True):
            st.rerun()


def _announcement_form(user, editing):
    """公告表单：editing 为 None 时是发布新公告，否则编辑现有公告。"""
    form_key = f"ann_form_{editing.id}" if editing else "ann_form_new"
    with st.form(form_key, clear_on_submit=editing is None):
        title = st.text_input("标题", value=editing.title if editing else "")
        content = st.text_area(
            "内容（支持 Markdown）",
            value=editing.content if editing else "",
            height=180,
        )
        col_lvl, col_pin = st.columns(2)
        with col_lvl:
            level = st.selectbox(
                "等级", LEVELS,
                index=LEVELS.index(editing.level) if editing and editing.level in LEVELS else 0,
            )
        with col_pin:
            is_pinned = st.checkbox("置顶", value=bool(editing.is_pinned) if editing else False)

        default_roles = editing.visible_roles if editing else list(ALL_ROLES)
        default_labels = [ROLE_NAMES[r] for r in default_roles if r in ROLE_NAMES]
        visible_labels = st.multiselect(
            "可见角色",
            [label for _, label in _ROLE_CHOICES],
            default=default_labels,
            help="被选中的角色可以看到该公告；管理员始终可见全部公告。",
        )

        submit_label = "发布" if editing is None else "保存修改"
        submitted = st.form_submit_button(submit_label, type="primary", use_container_width=True)

    if submitted:
        label_to_role = {label: role for role, label in _ROLE_CHOICES}
        roles = [label_to_role[label] for label in visible_labels]
        try:
            if editing:
                update_announcement(
                    editing.id, title, content, level, is_pinned, roles, user["id"],
                )
                st.session_state.pop("ann_editing_id", None)
                st.success("公告已更新")
            else:
                create_announcement(
                    title, content, level, is_pinned, roles, user["id"],
                )
                st.success("公告已发布")
            st.rerun()
        except (ValidationError, PermissionError, NotFoundError) as e:
            st.error(str(e))


def _render_item(it, user, admin_mode):
    with st.container(border=True):
        head_left, head_right = st.columns([7, 3])
        with head_left:
            tags = ""
            if it.is_pinned:
                tags += _tag("置顶", _PIN_STYLE)
            tags += _tag(it.level, _LEVEL_STYLES.get(it.level, _LEVEL_STYLES["普通"]))
            st.markdown(
                f'{tags}<span style="font-size:1.05rem;font-weight:700;">'
                f'{html.escape(it.title)}</span>',
                unsafe_allow_html=True,
            )
        with head_right:
            read_label = "已读" if it.is_read else "未读"
            read_style = _READ_STYLE if it.is_read else _UNREAD_STYLE
            st.markdown(
                f'<div style="text-align:right;padding-top:0.15rem;">'
                f'{_tag(read_label, read_style)}</div>',
                unsafe_allow_html=True,
            )
        st.caption(
            f"创建人：{it.creator_username}（{it.creator_display_name}） · "
            f"创建时间：{format_relative_time(it.created_at)} · "
            f"修改时间：{format_relative_time(it.updated_at)}"
        )
        st.caption("可见角色：" + "、".join(ROLE_NAMES.get(r, r) for r in it.visible_roles))

        if it.content:
            render_markdown(it.content)

        act_cols = st.columns([1, 1, 3, 1])
        if admin_mode:
            with act_cols[0]:
                if st.button("编辑", key=f"ann_edit_{it.id}", use_container_width=True):
                    st.session_state["ann_editing_id"] = it.id
                    st.rerun()
            with act_cols[1]:
                if st.button("删除", key=f"ann_del_{it.id}", use_container_width=True):
                    _delete_confirm(it.id, it.title, user["id"])
        if not it.is_read:
            with act_cols[3]:
                if st.button("标为已读", key=f"ann_mark_{it.id}",
                             type="primary", use_container_width=True):
                    mark_read(it.id, user["id"])
                    st.rerun()


def _render_list(items, user, admin_mode):
    """公告列表：计数 / 批量已读 / 逐条渲染。"""
    unread_count = sum(1 for a in items if not a.is_read)
    col_cnt, col_all = st.columns([3, 1])
    with col_cnt:
        summary = f"共 {len(items)} 条公告"
        if unread_count:
            summary += f"，其中 {unread_count} 条未读"
        st.caption(summary)
    with col_all:
        if unread_count > 0:
            if st.button("全部标为已读", key="ann_mark_all", use_container_width=True):
                mark_all_read(user["id"], user["role"])
                st.rerun()

    if not items:
        st.info("暂无公告")
        return

    for it in items:
        _render_item(it, user, admin_mode)


def _render_admin_panel(user, items):
    """右侧管理面板：发布新公告 / 修改公告（仅管理员可见）。"""
    editing_id = st.session_state.get("ann_editing_id")
    editing = next((a for a in items if a.id == editing_id), None) if editing_id else None
    if editing:
        st.markdown(f"#### 修改公告 #{editing.id}")
        _announcement_form(user, editing)
        if st.button("取消编辑", key="ann_cancel_edit", use_container_width=True):
            st.session_state.pop("ann_editing_id", None)
            st.rerun()
    else:
        st.markdown("#### 发布新公告")
        _announcement_form(user, None)


def announcement_page():
    require_login()
    user = get_current_user()
    admin_mode = is_admin(user["role"])

    st.subheader("全部公告")

    items = list_announcements_for_user(user["id"], user["role"])

    if admin_mode:
        # 管理员：左侧公告列表，右侧发布 / 修改面板
        list_col, form_col = st.columns([3, 2], gap="large")
        with list_col:
            _render_list(items, user, admin_mode)
        with form_col:
            _render_admin_panel(user, items)
    else:
        # 其他用户：只读列表，不显示发布 / 修改列
        _render_list(items, user, admin_mode)
