"""AnnouncementRead 模型：记录某用户对某条公告的已读状态。"""

from datetime import datetime

from sqlalchemy import (
    Column, Integer, DateTime, ForeignKey, UniqueConstraint,
)

from models_rev.db import Base


class AnnouncementRead(Base):
    __tablename__ = "announcement_reads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    announcement_id = Column(Integer, ForeignKey("announcements.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    read_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # 同一用户对同一公告只保留一条已读记录
    __table_args__ = (
        UniqueConstraint("announcement_id", "user_id", name="uq_announcement_read"),
    )
