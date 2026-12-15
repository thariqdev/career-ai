from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base



class Skill(Base):
    """One account's own skill. Every account has its own list (stage 103): nobody else can
    see, rename or block it. The name is unique per account, not across the app."""

    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_skills_user_id_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str | None] = mapped_column(String, nullable=True)

    aliases: Mapped[list["SkillAlias"]] = relationship(
        "SkillAlias", back_populates="skill"
    )
    user_skills: Mapped[list["UserSkill"]] = relationship("UserSkill", back_populates="skill")
    job_requirements: Mapped[list["JobRequirement"]] = relationship(
        "JobRequirement", back_populates="skill"
    )
    cv_skill_presences: Mapped[list["CVSkillPresence"]] = relationship(
        "CVSkillPresence", back_populates="skill"
    )
    learning_resources: Mapped[list["LearningResource"]] = relationship(
        "LearningResource", back_populates="skill"
    )
    learning_progress: Mapped[list["LearningProgress"]] = relationship(
        "LearningProgress", back_populates="skill"
    )

