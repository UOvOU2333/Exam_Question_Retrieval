"""Announcement 模型：审稿库公告。"""

from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, ForeignKey,
)
from sqlalchemy.orm import relationship

from models_rev.db import Base


class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), nullable=False)
    content = Column(Text)
    # 等级：普通 / 重要 / 紧急
    level = Column(String(16), nullable=False, default="普通")
    # 是否置顶：置顶公告在列表和搜索页横幅中优先展示
    is_pinned = Column(Boolean, default=False, nullable=False)
    # 可见角色：逗号分隔（admin,chief,editor,viewer）；管理员始终可见全部公告
    visible_roles = Column(String(128), nullable=False, default="admin,chief,editor,viewer")
    is_deleted = Column(Boolean, default=False, nullable=False)

    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    creator = relationship("User", foreign_keys=[created_by_id])
