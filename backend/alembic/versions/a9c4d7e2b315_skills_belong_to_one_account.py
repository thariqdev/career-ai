"""skills belong to one account

Revision ID: a9c4d7e2b315
Revises: f2b7c1d9e450
Create Date: 2026-12-15 12:00:00.000000

Stage 103: every account gets its own skill list (before, one list was shared, so names
leaked between accounts and a skill two accounts used could not be renamed by either).

Data: a skill used by ONE account is handed to it. A skill used by several is COPIED, one
copy per account (with its nicknames), and each account's claims, CV marks, learning
progress, saved links and job requirements move to its own copy. A skill nobody uses goes
to the oldest account (it was probably added before accounts existed); with no accounts at
all it is deleted, since nothing could ever see it. Ids of existing rows never change, so
claims, evidence and comparison history are untouched.

Downgrade restores one shared list: copies with the same name are merged into the oldest.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'a9c4d7e2b315'
down_revision: Union[str, None] = 'f2b7c1d9e450'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (table, how the table knows its account): "user_id" directly, or through its job.
_PER_USER = ("user_skills", "cv_skill_presences", "learning_progress", "learning_resources")
_PER_JOB = ("job_requirements", "dismissed_requirements")


def _owners(bind, skill_id: int) -> list[int]:
    found: set[int] = set()
    for table in _PER_USER:
        found.update(r[0] for r in bind.execute(sa.text(f"SELECT DISTINCT user_id FROM {table} WHERE skill_id = :s"), {"s": skill_id}))
    for table in _PER_JOB:
        found.update(
            r[0]
            for r in bind.execute(
                sa.text(
                    f"SELECT DISTINCT j.user_id FROM {table} t JOIN job_descriptions j "
                    "ON t.job_description_id = j.id WHERE t.skill_id = :s"
                ),
                {"s": skill_id},
            )
        )
    return sorted(found)


def upgrade() -> None:
    op.add_column('skills', sa.Column('user_id', sa.Integer(), nullable=True))
    # First: copies of a shared skill keep its name, so the app-wide unique name must go.
    op.drop_constraint('skills_name_key', 'skills', type_='unique')
    bind = op.get_bind()

    first_user = bind.execute(sa.text("SELECT MIN(id) FROM users")).scalar()
    skills = bind.execute(sa.text("SELECT id, name, category FROM skills ORDER BY id")).fetchall()
    for skill_id, name, category in skills:
        owners = _owners(bind, skill_id)
        if not owners:
            if first_user is None:  # no accounts at all: nobody could ever see this skill
                bind.execute(sa.text("DELETE FROM skill_aliases WHERE skill_id = :s"), {"s": skill_id})
                bind.execute(sa.text("DELETE FROM skills WHERE id = :s"), {"s": skill_id})
                continue
            owners = [first_user]
        bind.execute(sa.text("UPDATE skills SET user_id = :u WHERE id = :s"), {"u": owners[0], "s": skill_id})
        aliases = [r[0] for r in bind.execute(sa.text("SELECT alias FROM skill_aliases WHERE skill_id = :s ORDER BY id"), {"s": skill_id})]
        for owner in owners[1:]:  # a copy for every other account that uses it
            new_id = bind.execute(
                sa.text("INSERT INTO skills (user_id, name, category) VALUES (:u, :n, :c) RETURNING id"),
                {"u": owner, "n": name, "c": category},
            ).scalar()
            for alias in aliases:
                bind.execute(sa.text("INSERT INTO skill_aliases (skill_id, alias) VALUES (:s, :a)"), {"s": new_id, "a": alias})
            for table in _PER_USER:
                bind.execute(sa.text(f"UPDATE {table} SET skill_id = :new WHERE skill_id = :old AND user_id = :u"), {"new": new_id, "old": skill_id, "u": owner})
            for table in _PER_JOB:
                bind.execute(
                    sa.text(
                        f"UPDATE {table} SET skill_id = :new WHERE skill_id = :old AND job_description_id "
                        "IN (SELECT id FROM job_descriptions WHERE user_id = :u)"
                    ),
                    {"new": new_id, "old": skill_id, "u": owner},
                )

    op.alter_column('skills', 'user_id', nullable=False)
    op.create_foreign_key('fk_skills_user_id_users', 'skills', 'users', ['user_id'], ['id'])
    op.create_index(op.f('ix_skills_user_id'), 'skills', ['user_id'], unique=False)
    op.create_unique_constraint('uq_skills_user_id_name', 'skills', ['user_id', 'name'])


def downgrade() -> None:
    bind = op.get_bind()
    # One shared list again: the oldest copy of each name stays; the others fold into it.
    rows = bind.execute(sa.text("SELECT id, name FROM skills ORDER BY id")).fetchall()
    keep: dict[str, int] = {}
    for skill_id, name in rows:
        if name not in keep:
            keep[name] = skill_id
            continue
        target = keep[name]
        for table in ("user_skills", "cv_skill_presences", "learning_progress", "learning_resources", "job_requirements", "dismissed_requirements"):
            bind.execute(sa.text(f"UPDATE {table} SET skill_id = :t WHERE skill_id = :s"), {"t": target, "s": skill_id})
        bind.execute(sa.text("DELETE FROM skill_aliases WHERE skill_id = :s"), {"s": skill_id})
        bind.execute(sa.text("DELETE FROM skills WHERE id = :s"), {"s": skill_id})
    op.drop_constraint('uq_skills_user_id_name', 'skills', type_='unique')
    op.drop_index(op.f('ix_skills_user_id'), table_name='skills')
    op.drop_constraint('fk_skills_user_id_users', 'skills', type_='foreignkey')
    op.drop_column('skills', 'user_id')
    op.create_unique_constraint('skills_name_key', 'skills', ['name'])
