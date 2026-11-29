"""A round, its results and each check’s state.

A person's round in view is session state, and is deleted when they leave the round.
A round's parts are append-only acts.
"""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db import Base, UtcDateTime, utcnow
from app.infrastructure.scope import ProjectScoped


# ── execution: what we found ──


class Round(ProjectScoped, Base):
    """A round: checking a chosen scope of checks on one build, in one environment of the project, under one release or none.

    Rounds run side by side; the engine refuses one that would check the same build in the same environment as a
    running round, with a scope that shares a check with it (`rounds.overlapping_rounds`). The scope is the whole tree,
    sections and branches (`round_scope_nodes`), or hand-picked checks (`round_scope_checks`); a round that existed before
    the scope was stored is over the whole tree.
    """
    __tablename__ = "rounds"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "number"),
        ForeignKeyConstraint(["project_id", "release_id"], ["releases.project_id", "releases.id"]),
        ForeignKeyConstraint(["project_id", "environment_id"], ["environments.project_id", "environments.id"]),
        CheckConstraint("status IN ('running', 'closed')", name="ck_rounds_status"),
        CheckConstraint("scope IN ('tree', 'nodes', 'list')", name="ck_rounds_scope"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(Integer)
    # What the person calls the round, such as "Before the demo"; none when the round is titled by what it checks.
    name: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(10), default="running")
    build: Mapped[str | None] = mapped_column(String(40))
    note: Mapped[str | None] = mapped_column(Text)
    release_id: Mapped[int | None] = mapped_column(Integer)
    environment_id: Mapped[int | None] = mapped_column(Integer)
    scope: Mapped[str] = mapped_column(String(10), default="tree")
    # The person who started the round: its pool's owner.
    started_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    started_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # The total of checks the round closed with, fixed at the close; null while the round runs.
    checks_total: Mapped[int | None] = mapped_column(Integer)


class RoundScopeNode(ProjectScoped, Base):
    """A section or branch a round's scope names: its checks, and those of every branch under it, are in the round."""
    __tablename__ = "round_scope_nodes"
    __table_args__ = (
        UniqueConstraint("round_id", "node_id", name="uq_round_scope_nodes"),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "node_id"], ["nodes.project_id", "nodes.id"]),
        Index("ix_round_scope_nodes_node", "node_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(Integer)
    node_id: Mapped[int] = mapped_column(Integer)


class RoundScopeCheck(ProjectScoped, Base):
    """A check a round's hand-picked scope names."""
    __tablename__ = "round_scope_checks"
    __table_args__ = (
        UniqueConstraint("round_id", "check_id", name="uq_round_scope_checks"),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        Index("ix_round_scope_checks_check", "check_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(Integer)
    check_id: Mapped[int] = mapped_column(Integer)


class RoundLanguage(ProjectScoped, Base):
    """A product language a round is checked in.

    The project's active languages when the round started. The project's settings change no round.
    """
    __tablename__ = "round_languages"
    __table_args__ = (
        UniqueConstraint("round_id", "product_language_id", name="uq_round_languages"),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "product_language_id"],
                             ["product_languages.project_id", "product_languages.id"]),
        Index("ix_round_languages_language", "product_language_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(Integer)
    product_language_id: Mapped[int] = mapped_column(Integer)


class RoundPrerequisite(ProjectScoped, Base):
    """The tick on a prerequisite in one round. The next round starts with none ticked."""
    __tablename__ = "round_prerequisites"
    __table_args__ = (
        UniqueConstraint("round_id", "prerequisite_id", name="uq_round_prerequisites"),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "prerequisite_id"], ["prerequisites.project_id", "prerequisites.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(Integer)
    prerequisite_id: Mapped[int] = mapped_column(Integer, index=True)
    is_ticked: Mapped[bool] = mapped_column(Boolean, default=True)
    ticked_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    ticked_by: Mapped[int] = mapped_column(ForeignKey("people.id"))


class RoundView(ProjectScoped, Base):
    """The round a person works in, in one project: the round in view.

    One row per person per project at most, written when they enter a round and deleted when they leave it. A
    person's session state, like `accounts.last_project_id`: the project file does not carry it.
    """
    __tablename__ = "round_views"
    __table_args__ = (
        UniqueConstraint("project_id", "person_id", name="uq_round_views_project_person"),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    round_id: Mapped[int] = mapped_column(Integer)


class RoundPart(ProjectScoped, Base):
    """An act on a place of a running round: who holds it now, or none for the round's pool.

    The place is the whole round (no node, no check), a section or branch with every check under it, or one check.
    Append-only, as results are: the newest row on the places that hold a check decides who holds it
    (`holders.held`). `act` is how it came there: the round's start, an assignment, a take, a give back (with its
    reason), or its holder leaving the project.
    A give-back of a person's parts (they leave, or lose the tester role) is a row naming each part it ends
    (`ends_part_id`), with no place: a check whose deciding part is ended waits in the pool.
    The parts of a round with one holder, act and `done_by` are one class while it is not ended: the first keeps their
    balance (`kept_part_id`, none for the first), and ending it ends them all.
    """
    __tablename__ = "round_parts"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "ends_part_id"], ["round_parts.project_id", "round_parts.id"]),
        ForeignKeyConstraint(["project_id", "node_id"], ["nodes.project_id", "nodes.id"]),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        ForeignKeyConstraint(["project_id", "kept_part_id"], ["round_parts.project_id", "round_parts.id"],
                             name="fk_round_parts_kept_part"),
        CheckConstraint("kept_part_id IS NULL OR holder_id IS NOT NULL", name="ck_round_parts_kept"),
        CheckConstraint("node_id IS NULL OR check_id IS NULL", name="ck_round_parts_one_place"),
        CheckConstraint("act IN ('start', 'assign', 'take', 'give_back', 'left')", name="ck_round_parts_act"),
        CheckConstraint("(holder_id IS NULL) = (act IN ('give_back', 'left'))", name="ck_round_parts_holder"),
        CheckConstraint("act <> 'give_back' OR reason IS NOT NULL", name="ck_round_parts_reason"),
        CheckConstraint("ends_part_id IS NULL OR (node_id IS NULL AND check_id IS NULL AND holder_id IS NULL "
                        "AND act IN ('give_back', 'left'))", name="ck_round_parts_ends"),
        Index("ix_round_parts_round", "round_id", "id"),
        # a part is given back once
        Index("ix_round_parts_ends", "ends_part_id", unique=True, postgresql_where=text("ends_part_id IS NOT NULL")),
        # a class's open head, found by the next act of the same holder, act and `done_by`
        Index("ix_round_parts_class", "round_id", "holder_id", "act", "done_by",
              postgresql_where=text("kept_part_id IS NULL AND holder_id IS NOT NULL")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(Integer)
    node_id: Mapped[int | None] = mapped_column(Integer)
    check_id: Mapped[int | None] = mapped_column(Integer)
    holder_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    act: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str | None] = mapped_column(Text)
    done_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    ends_part_id: Mapped[int | None] = mapped_column(Integer)
    kept_part_id: Mapped[int | None] = mapped_column(Integer)


class Result(ProjectScoped, Base):
    """A check's result in a round. Every save is a row; the latest counts, and the earlier ones stay as its history.

    The check date and the tester are recorded automatically. One latest row per product language of the check.
    """
    __tablename__ = "results"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        # The target of a ticket's found round: the key that holds it equal to its result's round.
        UniqueConstraint("project_id", "id", "round_id", name="uq_results_id_round"),
        # One latest row per check per round per product language; 0 stands for no language, since NULLs never clash.
        Index("uq_results_latest", "round_id", "check_id", text("coalesce(product_language_id, 0)"), unique=True,
              postgresql_where=text("is_latest")),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "product_language_id"],
                             ["product_languages.project_id", "product_languages.id"]),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        ForeignKeyConstraint(["project_id", "blocked_by_ticket_id"], ["tickets.project_id", "tickets.id"], use_alter=True),
        # a check's results, and its results in one round: the holder's newest at a place an act gives them
        # (`state._holder_acted`), a check's block lifted in a round
        Index("ix_results_check", "check_id", "round_id"),
        # a person's results in a round, and a round's results whoever recorded them: the held balances' last acts over
        # the round (`state._last_acts`)
        Index("ix_results_tester_round", "tester_id", "round_id"),
        # Severity is required with "fail", in the database and not only in the UI.
        CheckConstraint("result <> 'fail' OR severity IS NOT NULL", name="ck_results_fail_has_severity"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(Integer)
    check_id: Mapped[int] = mapped_column(Integer)
    check_version: Mapped[int] = mapped_column(Integer)
    result: Mapped[str] = mapped_column(ForeignKey("result_values.code"))
    severity: Mapped[str | None] = mapped_column(ForeignKey("severities.code"))
    note: Mapped[str | None] = mapped_column(Text)
    tested_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    tester_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    # False once a later result of the same check in the same round is saved; the latest counts.
    is_latest: Mapped[bool] = mapped_column(Boolean, default=True)
    # The open ticket a blocked result waits for; None for a block whose reason is its note.
    blocked_by_ticket_id: Mapped[int | None] = mapped_column(Integer, index=True)
    # When the ticket a blocked result waited for closed: the check counts as not checked again.
    block_lifted_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # The product language this result is for; None when the project had none.
    product_language_id: Mapped[int | None] = mapped_column(Integer)


class StepResult(ProjectScoped, Base):
    """The result of one scenario step, inside the check's result."""
    __tablename__ = "step_results"
    __table_args__ = (
        UniqueConstraint("result_id", "step_no", name="uq_step_results_result_step"),
        ForeignKeyConstraint(["project_id", "result_id"], ["results.project_id", "results.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(Integer)
    step_no: Mapped[int] = mapped_column(Integer)
    result: Mapped[str] = mapped_column(ForeignKey("result_values.code"))
    note: Mapped[str | None] = mapped_column(Text)


class CheckState(ProjectScoped, Base):
    """A check's state in a round, kept as it changes: what every read of the round looks up.

    Written by `rounds/state.py` alone, by the rules over the results' history, at each change that moves it: whether
    the round counts the check, its counted result, its steps, and whether it is partial, walked and finished. A running
    round holds a row for each check with a counted result alone: whether it counts a check with none is the rule
    (`progress.in_running_round`); a closed round keeps the rows its close fixed, with its checks'
    choice of languages as the close found it. The history stays the truth the rows are
    rebuilt from (`state.rebuild`). Who holds a check is `holders.held`, the rule over the parts, not a column.
    """
    __tablename__ = "check_states"
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        ForeignKeyConstraint(["project_id", "result_id"], ["results.project_id", "results.id"]),
        Index("ix_check_states_result", "result_id", unique=True),
        Index("ix_check_states_round_node", "round_id", "node_id"),
        Index("ix_check_states_round_outcome", "round_id", "outcome", "tested_at"),
        Index("ix_check_states_check_tested", "check_id", "tested_at"),
        # a round's newest counted results, newest first (`counted.result_in`)
        Index("ix_check_states_round_tested", "round_id", "tested_at", "result_id"),
    )
    round_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    check_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    node_id: Mapped[int] = mapped_column(Integer)
    # The round counts it: an active check in its scope taking one of its languages; at its close, also any check with a
    # counted result.
    counted: Mapped[bool] = mapped_column(Boolean)
    # Its counted result in the round (`counted.result_by_the_rule`): the row, its value and when; none while unchecked.
    result_id: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[str | None] = mapped_column(String(20))
    tested_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # The steps of its current text, and the steps its counted result recorded.
    steps_total: Mapped[int] = mapped_column(Integer)
    steps_recorded: Mapped[int] = mapped_column(Integer)
    # Partial: a scenario left in the middle, or a language left (`progress.step_progress`). Walked: checked on its current
    # text in every language it takes, which "save and next" skips. Finished: walked and not partial.
    partial: Mapped[bool] = mapped_column(Boolean)
    walked: Mapped[bool] = mapped_column(Boolean)
    finished: Mapped[bool] = mapped_column(Boolean)
    # The check's choice of languages as this row was last written: its choice, and the
    # ids it names when the choice is "some". Written with the row while the round runs; a closed round keeps it as
    # its close found it. NULL on a closed round's row alone, when it closed before the check log began.
    languages: Mapped[str | None] = mapped_column(String(10))
    product_language_ids: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))


class RoundProgress(ProjectScoped, Base):
    """A round's progress at one place, for one holder, kept as a ledger keeps its balances.

    Moved by `rounds/state.py` alone, by the difference between a check's state before and after each change, in the
    change's own transaction; never counted again on a read. The holder is the checks', and the part is the class's
    first part that gave the checks to their holder (`holders.held`'s `kept_part`; both none for the round's pool, and
    in a closed round). `acted_at`, a held balance's alone, is when its newest part came. `last_tested_at` and `since` are not sums: they
    are read again for the places a change touches. `since` is the earliest act on a part its checks carry, when they
    came to their holder or back to the pool.

    A held balance keeps two last acts apart, by the rule of `state._last_acts`: its holder's (`last_act_at`, and
    `last_act_check_id`, the check it was on) and its part's `done_by`'s (`done_by_last_act_at`), each the newest result
    of theirs on its checks, the history included. A result moves them by itself; an act that gives the checks a new
    holder reads them again; the pool keeps none.
    """
    __tablename__ = "round_progress"
    __table_args__ = (
        UniqueConstraint("round_id", "node_id", "holder_id", "part_id", name="uq_round_progress",
                         postgresql_nulls_not_distinct=True),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        ForeignKeyConstraint(["project_id", "node_id"], ["nodes.project_id", "nodes.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(Integer)
    node_id: Mapped[int] = mapped_column(Integer)
    holder_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    part_id: Mapped[int | None] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    tested: Mapped[int] = mapped_column(Integer)
    passed: Mapped[int] = mapped_column(Integer)
    failed: Mapped[int] = mapped_column(Integer)
    noted: Mapped[int] = mapped_column(Integer)
    na: Mapped[int] = mapped_column(Integer)
    unclear: Mapped[int] = mapped_column(Integer)
    blocked: Mapped[int] = mapped_column(Integer)
    partial: Mapped[int] = mapped_column(Integer)
    waiting: Mapped[int] = mapped_column(Integer)
    last_tested_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    since: Mapped[datetime | None] = mapped_column(UtcDateTime)
    acted_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_act_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_act_check_id: Mapped[int | None] = mapped_column(Integer)
    done_by_last_act_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class ResultAttachment(ProjectScoped, Base):
    """Links an attachment to a check's result."""
    __tablename__ = "result_attachments"
    __table_args__ = (
        UniqueConstraint("result_id", "attachment_id", name="uq_result_attachments"),
        ForeignKeyConstraint(["project_id", "result_id"], ["results.project_id", "results.id"]),
        ForeignKeyConstraint(["project_id", "attachment_id"], ["attachments.project_id", "attachments.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(Integer)
    attachment_id: Mapped[int] = mapped_column(Integer, index=True)
