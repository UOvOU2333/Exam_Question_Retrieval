"""公告服务：发送 / 修改 / 删除 / 可见性过滤 / 已读状态。"""

from datetime import datetime

from models_rev.Announcement import Announcement
from models_rev.AnnouncementRead import AnnouncementRead
from models_rev.User import User
from models_rev.db import get_session
from utils_rev.dto import AnnouncementDTO
from utils_rev.exceptions import ValidationError, NotFoundError, PermissionError
from utils_rev.permissions import ROLE_ADMIN, ALL_ROLES

LEVELS = ("普通", "重要", "紧急")


def _parse_roles(value):
    """把逗号分隔的可见角色字符串解析成列表。"""
    return [r.strip() for r in (value or "").split(",") if r.strip()]


def _roles_str(roles):
    """归一化可见角色：只保留合法角色并按 ALL_ROLES 顺序输出，避免脏值。"""
    chosen = set(roles or [])
    return ",".join(r for r in ALL_ROLES if r in chosen)


def _is_visible(role, roles):
    """管理员始终可见全部公告；其他角色需在可见范围内。"""
    return role == ROLE_ADMIN or role in roles


def _require_admin(s, operator_id):
    op = s.query(User).filter_by(id=operator_id).first()
    if op is None or op.role != ROLE_ADMIN:
        raise PermissionError("仅管理员可管理公告")


def _to_dto(ann, read_ids, creator):
    return AnnouncementDTO(
        id=ann.id,
        title=ann.title,
        content=ann.content or "",
        level=ann.level,
        is_pinned=bool(ann.is_pinned),
        visible_roles=_parse_roles(ann.visible_roles),
        creator_username=creator.username if creator else "",
        creator_display_name=creator.display_name if creator else "",
        created_at=ann.created_at,
        updated_at=ann.updated_at,
        is_read=ann.id in read_ids,
    )


def list_announcements_for_user(user_id, role):
    """返回当前用户可见的公告（置顶优先、创建时间倒序），并附带已读状态。"""
    with get_session() as s:
        anns = s.query(Announcement).filter_by(is_deleted=False).all()
        read_ids = {
            r.announcement_id
            for r in s.query(AnnouncementRead).filter_by(user_id=user_id).all()
        }
        items = []
        for ann in anns:
            if not _is_visible(role, _parse_roles(ann.visible_roles)):
                continue
            creator = s.query(User).filter_by(id=ann.created_by_id).first()
            items.append(_to_dto(ann, read_ids, creator))
        # 置顶优先，其次按创建时间倒序（最新在前）
        items.sort(key=lambda a: (a.is_pinned, a.created_at), reverse=True)
        return items


def get_unread_for_user(user_id, role):
    """当前用户可见且未读的公告，顺序同列表。"""
    return [a for a in list_announcements_for_user(user_id, role) if not a.is_read]


def get_announcement_by_id(ann_id):
    with get_session() as s:
        ann = s.query(Announcement).filter_by(id=ann_id, is_deleted=False).first()
        if ann is None:
            return None
        creator = s.query(User).filter_by(id=ann.created_by_id).first()
        return _to_dto(ann, set(), creator)


def mark_read(ann_id, user_id):
    """把某条公告标记为当前用户已读（幂等）。"""
    if not ann_id or not user_id:
        return
    with get_session() as s:
        exists = s.query(AnnouncementRead).filter_by(
            announcement_id=ann_id, user_id=user_id
        ).first()
        if exists is None:
            s.add(AnnouncementRead(
                announcement_id=ann_id, user_id=user_id, read_at=datetime.utcnow(),
            ))


def mark_all_read(user_id, role):
    """把当前用户可见的所有公告标记为已读。"""
    with get_session() as s:
        read_ids = {
            r.announcement_id
            for r in s.query(AnnouncementRead).filter_by(user_id=user_id).all()
        }
        anns = s.query(Announcement).filter_by(is_deleted=False).all()
        for ann in anns:
            if not _is_visible(role, _parse_roles(ann.visible_roles)):
                continue
            if ann.id in read_ids:
                continue
            s.add(AnnouncementRead(
                announcement_id=ann.id, user_id=user_id, read_at=datetime.utcnow(),
            ))


def create_announcement(title, content, level, is_pinned, visible_roles, operator_id):
    """发布公告（仅管理员）。返回新公告 id。"""
    title = (title or "").strip()
    if not title:
        raise ValidationError("公告标题不可为空")
    if level not in LEVELS:
        raise ValidationError("非法公告等级")
    roles = [r for r in (visible_roles or []) if r in ALL_ROLES]
    if not roles:
        raise ValidationError("请至少选择一个可见角色")

    with get_session() as s:
        _require_admin(s, operator_id)
        now = datetime.utcnow()
        ann = Announcement(
            title=title, content=content or "", level=level,
            is_pinned=bool(is_pinned), visible_roles=_roles_str(roles),
            created_by_id=operator_id, created_at=now, updated_at=now,
        )
        s.add(ann)
        s.flush()
        return ann.id


def update_announcement(ann_id, title, content, level, is_pinned, visible_roles, operator_id):
    """修改公告（仅管理员）。"""
    title = (title or "").strip()
    if not title:
        raise ValidationError("公告标题不可为空")
    if level not in LEVELS:
        raise ValidationError("非法公告等级")
    roles = [r for r in (visible_roles or []) if r in ALL_ROLES]
    if not roles:
        raise ValidationError("请至少选择一个可见角色")

    with get_session() as s:
        _require_admin(s, operator_id)
        ann = s.query(Announcement).filter_by(id=ann_id, is_deleted=False).first()
        if ann is None:
            raise NotFoundError("公告不存在")
        ann.title = title
        ann.content = content or ""
        ann.level = level
        ann.is_pinned = bool(is_pinned)
        ann.visible_roles = _roles_str(roles)
        ann.updated_at = datetime.utcnow()
        return True


def delete_announcement(ann_id, operator_id):
    """软删除公告（仅管理员）。"""
    with get_session() as s:
        _require_admin(s, operator_id)
        ann = s.query(Announcement).filter_by(id=ann_id, is_deleted=False).first()
        if ann is None:
            raise NotFoundError("公告不存在")
        ann.is_deleted = True
        ann.updated_at = datetime.utcnow()
        return True
