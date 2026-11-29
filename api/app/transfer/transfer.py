"""Export one project to a plain dictionary and import it back as a new project.

The format is `project.json`, version 2 (version 1 had no memberships, and a role on each person): every row of every project table as the table's own columns, linked by the
source's numbers, which the import replaces with new ones. A file one export wrote is read by any later import, so the
format and this function are a contract. No FastAPI here, and no commit:
the caller owns the transaction. An export reads in the session `world.project_snapshot` opens, and nowhere else.
"""
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import Date, Table, select, text
from sqlalchemy.orm import Session

from app.infrastructure import config
from app.projects import registry
from app.infrastructure.db import UtcDateTime, utcnow
from app.infrastructure.models import Attachment
from app.tickets.models import EventAttachment, Ticket, TimelineEvent
from app.rounds.models import (
    Result,
    ResultAttachment,
    Round,
    RoundLanguage,
    RoundPart,
    RoundPrerequisite,
    RoundScopeCheck,
    RoundScopeNode,
    StepResult,
)
from app.checks.models import (
    Check,
    CheckEvent,
    CheckEventLanguage,
    CheckLanguage,
    CheckVersion,
    DraftBatch,
    DraftCheck,
    Node,
    Prerequisite,
    Step,
)
from app.releases.models import ReadinessVerdict, Release
from app.projects.models import Environment, Membership, MembershipRole, ProductLanguage, Project
from app.identity.models import Person
from app.infrastructure.scope import scope_project
from app.infrastructure import counters
from app.tickets import stability_patterns
from app.rounds import state
from app.checks import tree
from app.checks.tree import path_ids
from app.projects.write_lock import hold_write_lock

FORMAT_NAME = "relayqa-project"
# 20: the item is the ticket: the tables `tickets`, `ticket_kinds` and `ticket_statuses`, and the columns
# `parent_ticket_id`, `ticket_id`, `related_ticket_id` and `blocked_by_ticket_id`.
# 21: a member's state, `away_since` and `away_set_by`.
# 22: the round's parts, `round_parts`.
# 23: a ticket's holder, `assignee_id`.
# 24: a ticket's `answer_assignee_id`.
# 25: a retest verdict's `build` on its timeline event, and the close reason `done`.
# 26: a ticket's joined steps, `joined_steps`.
# 27: the members a ticket's question mentioned, `asked_ids`.
# 28: the check log, `check_events` and `check_event_languages`.
# 29: the agent's drafts.
# 30: the project's fixer_does_not_judge, a ticket's ready_by_id.
# 31: the release a bug says it was found in, a ticket's found_in_release_id.
# 32: the round a ticket was found in, a ticket's found_round_id.
# 33: a closed round's languages are read by its check log alone.
# 34: the person who did an act is `done_by`, in `check_events`, `round_parts` and `timeline_events`.
# 35: the values a 1.0.0 database never holds are refused: the old verdict names, `ticket_linked`, and a check log line with no `done_by`.
FORMAT_VERSION = 35

# Every project table in the order rows are inserted: a table comes after every table it points to, except the links
# resolved in a second pass (DEFERRED). project_counters is not here: the import computes it again. Nor are the invitations
# and the owner grants: they wait for a person of the tool that made them, and an invitation link's hash must not live twice.
# Nor is round_views: the round a person has in view is their session's state, like the last project they opened, and
# a person of another tool has none of it. Nor is ticket_followers: a follow only brings bell lines, and the bell's lines
# stay in the tool that wrote them.
TABLES = [Membership, MembershipRole, Environment, Release, ReadinessVerdict, ProductLanguage, Node, Prerequisite, Check, CheckLanguage,
          CheckVersion, CheckEvent, CheckEventLanguage, Step, Round, RoundScopeNode, RoundScopeCheck, RoundLanguage, RoundPrerequisite, RoundPart,
          Result, StepResult, Ticket, TimelineEvent, Attachment, ResultAttachment, EventAttachment, DraftBatch, DraftCheck]

# Links inserted empty and filled after their target table: a table that points to itself, or to a later one.
DEFERRED = {(Check, "related_ticket_id"), (Ticket, "parent_ticket_id"), (Ticket, "duplicate_of_id"),
            (Result, "blocked_by_ticket_id")}

# The person a column points to, in place of a project table.
PEOPLE = "people"

# What a person is in the file: the key matches a person of the database, the name is for a human reading the file.
# Their roles in the project travel in its memberships, like any other project table.
PERSON_FIELDS = ("id", "key", "name")


class ImportRefusedError(Exception):
    """The file cannot be imported, with every reason found in `errors`; nothing was written."""

    def __init__(self, errors: list[str]):
        """Keep the reasons, one line each."""
        super().__init__("; ".join(errors))
        self.errors = errors


class ExportSnapshotMissingError(RuntimeError):
    """An export read in a session that is not one read-only snapshot — a bug, never a user error."""


class ExportInconsistentError(Exception):
    """The rows an export read point outside its own file, with every reason in `errors`; no file is written."""

    def __init__(self, errors: list[str]):
        """Keep the reasons, one line each."""
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class ImportReport:
    """What an import created."""
    slug: str
    rows: dict[str, int]
    attachments: int


def _columns(model) -> list[str]:
    """Return the names of the table's columns that travel in the file: all of them but project_id."""
    return [c.name for c in model.__table__.columns if c.name != "project_id"]


def _links(model) -> dict[str, Any]:
    """Return what each column of a table points to: "people", a project table, or None (a lookup code or a plain value).

    Read from the foreign keys alone, so a column or a table added later is exported and imported with no change here.
    A project table is returned as its model. An element that points at a column other than its table's `id` is an
    agreement, not a link: a ticket's `found_round_id` is held equal to its result's `round_id`, and is a round's id
    by its own key to `rounds`.
    """
    models = {m.__tablename__: m for m in TABLES}
    links: dict[str, Any] = {name: None for name in _columns(model)}
    for constraint in model.__table__.foreign_key_constraints:
        for element in constraint.elements:
            target, column = element.column.table.name, element.parent.name
            if column == "project_id" or (target in models and element.column.name != "id"):
                continue
            if target == "people":
                links[column] = PEOPLE
            elif target in models:
                links[column] = models[target]
    return links


def _lookup_tables(model) -> dict[str, Table]:
    """Return the fixed lookup table each lookup column of a table points to, by column name."""
    project_tables = {m.__tablename__ for m in TABLES}
    return {element.parent.name: element.column.table
            for constraint in model.__table__.foreign_key_constraints for element in constraint.elements
            if element.column.table.name not in project_tables | {PEOPLE, "projects"}}


def _date_columns(model) -> list[str]:
    """Return the names of the table's date columns."""
    return [c.name for c in model.__table__.columns if isinstance(c.type, UtcDateTime)]


def _day_columns(model) -> list[str]:
    """Return the names of the table's columns that hold a day with no time, such as a release's target date."""
    return [c.name for c in model.__table__.columns if isinstance(c.type, Date)]


def _parse_day(value: Any) -> date | None:
    """Return the day a file value holds.

    Raises:
        ValueError: when the text is not an ISO 8601 day.
    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("not a text")
    return date.fromisoformat(value)


def _name(model) -> str:
    """Return the table's name, which is also its key in the file."""
    return model.__tablename__


def _require_snapshot(session: Session) -> None:
    """Refuse a session whose transaction is not the read-only snapshot `world.project_snapshot` opens.

    Raises:
        ExportSnapshotMissingError: when the transaction reads at another level, or may write.
    """
    level = tuple(session.execute(text("SELECT current_setting('transaction_isolation'), "
                                       "current_setting('transaction_read_only')")).one())
    if level != ("repeatable read", "on"):
        raise ExportSnapshotMissingError(f"an export reads in project_snapshot's session, not at {level}")


def export_project(session: Session, slug: str) -> tuple[dict, list[Path]]:
    """Return the project as the dictionary of `project.json`, and the paths of its attachment files.

    The session is the one `world.project_snapshot(slug)` opens: scoped to the project, so each query returns its own rows
    alone, and one snapshot, so every link of the file points inside it.

    Raises:
        ExportSnapshotMissingError: when the session is not that snapshot.
        ExportInconsistentError: when a row points to a row, a person or a code the file does not hold.
    """
    _require_snapshot(session)
    project = session.scalar(select(Project).where(Project.slug == slug))
    tables: dict[str, list[dict]] = {}
    person_ids: set[int] = set()
    for model in TABLES:
        links = _links(model)
        rows = []
        for row in session.scalars(select(model).order_by(model.id)):
            values = {}
            for column in _columns(model):
                value = getattr(row, column)
                values[column] = value.isoformat() if isinstance(value, (date, datetime)) else value
                if links[column] == PEOPLE and value is not None:
                    person_ids.add(value)
            rows.append(values)
        tables[_name(model)] = rows
    people = [{field: getattr(p, field) for field in PERSON_FIELDS}
              for p in session.scalars(select(Person).where(Person.id.in_(person_ids)).order_by(Person.id))]
    data = {
        "format": FORMAT_NAME,
        "format_version": FORMAT_VERSION,
        "exported_at": utcnow().isoformat(),
        "project": {"slug": project.slug, "name": project.name, "description": project.description,
                    "fixer_does_not_judge": project.fixer_does_not_judge,
                    "created_at": project.created_at.isoformat()},
        "people": people,
        "tables": tables,
    }
    errors: list[str] = []
    _value_errors(session, data, errors)
    if errors:
        raise ExportInconsistentError(errors)
    folder = config.project_attachments_dir(slug)
    return data, [folder / row["stored_name"] for row in tables[_name(Attachment)]]


def _parse_date(value: Any) -> datetime | None:
    """Return the date a file value holds.

    Raises:
        ValueError: when the text is not an ISO 8601 date, or has no time zone.
    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("not a text")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("no time zone")
    return parsed.astimezone(timezone.utc)


def _structure_errors(data: dict, errors: list[str]) -> bool:
    """Add what is wrong with the file's shape, and return whether its values can be read at all.

    The shape is the format, the tables, the columns of every row, the people and the project.
    """
    if data.get("format") != FORMAT_NAME:
        errors.append(f"format must be \"{FORMAT_NAME}\", got {data.get('format')!r}")
    if data.get("format_version") != FORMAT_VERSION:
        errors.append(f"format_version must be {FORMAT_VERSION}, got {data.get('format_version')!r}")
    tables = data.get("tables")
    if not isinstance(tables, dict):
        errors.append("tables must be an object")
        return False
    tables_sound = _table_shape_errors(tables, errors)
    return _header_errors(data, errors) and tables_sound


def _table_shape_errors(tables: dict, errors: list[str]) -> bool:
    """Add the missing and foreign tables and the rows whose columns differ; return whether the tables can be read."""
    sound = True
    expected = {_name(m) for m in TABLES}
    for missing in sorted(expected - set(tables)):
        errors.append(f"tables is missing \"{missing}\"")
        sound = False
    for extra in sorted(set(tables) - expected):
        errors.append(f"tables has \"{extra}\", which is not a project table")
    for model in TABLES:
        wanted = set(_columns(model))
        for row in tables.get(_name(model)) or []:
            if set(row) != wanted:
                errors.append(f"{_name(model)} row {row.get('id')}: columns differ from the table's "
                              f"(missing {sorted(wanted - set(row))}, extra {sorted(set(row) - wanted)})")
                sound = False
    return sound


def _header_errors(data: dict, errors: list[str]) -> bool:
    """Add what is wrong with the people list and the project, and return whether both can be read."""
    sound = True
    if not isinstance(data.get("people"), list):
        errors.append("people must be a list")
        sound = False
    project = data.get("project")
    if not isinstance(project, dict) or not {"slug", "name", "created_at"} <= set(project):
        errors.append("project must have a slug, a name and created_at")
        sound = False
    return sound


@dataclass
class _KnownValues:
    """What a file's links may point to: its people's ids, its row ids by table, and the database's lookup codes."""
    session: Session
    people: set[int]
    ids: dict[str, set[int]]
    codes: dict[str, set] = field(default_factory=dict)

    def lookup_codes(self, table: Table) -> set:
        """Return the codes of a lookup table, read from the database once per table."""
        if table.name not in self.codes:
            self.codes[table.name] = set(self.session.scalars(select(table.c.code)))
        return self.codes[table.name]


def _value_errors(session: Session, data: dict, errors: list[str]) -> None:
    """Add what is wrong with the values: people, lookup codes, links, dates, attachment names and the tree."""
    people = _people_errors(session, data["people"], errors)
    known = _KnownValues(session, people, {_name(m): {row["id"] for row in data["tables"][_name(m)]} for m in TABLES})
    for model in TABLES:
        _table_value_errors(model, data["tables"][_name(model)], known, errors)
    _draft_language_errors(data, known, errors)
    _tree_errors(data["tables"][_name(Node)], errors)
    _stored_name_errors(data["tables"][_name(Attachment)], errors)


def _draft_language_errors(data: dict, known: _KnownValues, errors: list[str]) -> None:
    """Check the draft's JSON language references, which have no database foreign key."""
    for row in data["tables"][_name(DraftCheck)]:
        ids = row["product_language_ids"]
        if not isinstance(ids, list) or any(not isinstance(i, int) or i not in known.ids[_name(ProductLanguage)] for i in ids):
            errors.append(f"draft_checks row {row['id']}: product_language_ids must name exported product languages")


def _people_errors(session: Session, people: list[dict], errors: list[str]) -> set[int]:
    """Add the people whose key is not in the database, and return the ids the file gives its people."""
    known_keys = set(session.scalars(select(Person.key)))
    for person in people:
        if person.get("key") not in known_keys:
            errors.append(f"person {person.get('key')!r} does not exist in the database")
    return {person.get("id") for person in people}


def _table_value_errors(model, rows: list[dict], known: _KnownValues, errors: list[str]) -> None:
    """Add the links that point to nothing and the dates that do not read, for every row of one table."""
    links, lookups, dates = _links(model), _lookup_tables(model), _date_columns(model)
    for row in rows:
        where = f"{_name(model)} row {row['id']}"
        for column, target in links.items():
            problem = _link_error(row[column], target, lookups.get(column), known)
            if problem:
                errors.append(f"{where}: {column} {problem}")
        for column in dates:
            try:
                _parse_date(row[column])
            except ValueError as error:
                errors.append(f"{where}: {column} {row[column]!r} is not a date in UTC ({error})")
        for column in _day_columns(model):
            try:
                _parse_day(row[column])
            except ValueError as error:
                errors.append(f"{where}: {column} {row[column]!r} is not a day ({error})")


def _link_error(value: Any, target: Any, lookup: Table | None, known: _KnownValues) -> str | None:
    """Return why a column's value points to nothing, or None when it is empty, found, or a plain value.

    Args:
        target: what the column points to, as `_links` returns it.
        lookup: the lookup table the column points to, when it is a lookup code.
    """
    if value is None:
        return None
    if target == PEOPLE:
        return None if value in known.people else f"{value} is not in people"
    if isinstance(target, type):
        return None if value in known.ids[_name(target)] else f"{value} does not exist in {_name(target)}"
    if lookup is not None and value not in known.lookup_codes(lookup):
        return f"{value!r} is not a code of {lookup.name}"
    return None


def _stored_name_errors(attachments: list[dict], errors: list[str]) -> None:
    """Add the attachments whose stored name is not a plain file name, which could write outside their folder."""
    for row in attachments:
        name = row["stored_name"]
        if not name or Path(name).name != name or name in (".", ".."):
            errors.append(f"attachments row {row['id']}: stored_name {name!r} is not a plain file name")


def _tree_errors(nodes: list[dict], errors: list[str]) -> None:
    """Add the nodes whose path does not fit their parent's: the import orders nodes by the depth of their path."""
    by_id = {n["id"]: n for n in nodes}
    depths: dict[int, int] = {}
    for node in nodes:
        try:
            depths[node["id"]] = len(path_ids(node["path"]))
        except (ValueError, AttributeError):
            errors.append(f"nodes row {node['id']}: path {node['path']!r} is not a path of node ids")
    for node in nodes:
        parent = by_id.get(node["parent_id"])
        if parent is not None and node["id"] in depths and parent["id"] in depths \
                and depths[node["id"]] != depths[parent["id"]] + 1:
            errors.append(f"nodes row {node['id']}: path {node['path']!r} is not one level under its parent's")


def _validate(session: Session, data: dict, files: Callable[[str], bytes], slug: str) -> None:
    """Check the whole file before anything is written.

    Raises:
        ImportRefusedError: with every reason found, when anything is wrong.
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        raise ImportRefusedError(["the file is not a project export"])
    if not registry.slug_is_valid(slug):
        errors.append(f"slug {slug!r} is not valid: lowercase letters, digits and hyphens, "
                      f"{config.SLUG_MIN} to {config.SLUG_MAX} characters")
    else:
        if not registry.slug_is_free(session, slug):
            errors.append(f"a project with the slug \"{slug}\" already exists")
        folder = config.project_attachments_dir(slug)
        if folder.exists() and any(folder.iterdir()):
            errors.append(f"the attachments folder of \"{slug}\" already holds files")
    if _structure_errors(data, errors):
        _value_errors(session, data, errors)
        for row in data["tables"][_name(Attachment)]:
            try:
                files(row["stored_name"])
            except Exception:  # whatever the source says, the file cannot be read
                errors.append(f"attachments row {row['id']}: the file {row['stored_name']!r} is missing")
        try:
            _parse_date(data["project"]["created_at"])
        except ValueError as error:
            errors.append(f"project created_at {data['project']['created_at']!r} is not a date in UTC ({error})")
    if errors:
        raise ImportRefusedError(errors)


def _insert_order(model, rows: list[dict]) -> list[dict]:
    """Return the table's rows in the order they are inserted: by id, and nodes by the depth of their path first.

    Ordering nodes by id does not guarantee that a parent comes before its child.
    """
    if model is Node:
        return sorted(rows, key=lambda r: (len(path_ids(r["path"])), r["id"]))
    return sorted(rows, key=lambda r: r["id"])


def import_project(session: Session, data: dict, files: Callable[[str], bytes], slug: str) -> ImportReport:
    """Create a new project from an exported dictionary, and write its attachment files.

    The session is new and has no scope: the function creates the project in it and then scopes it to the project. It
    commits nothing: the caller commits, and deletes the attachments folder if the commit fails. `files` returns an
    attachment's bytes from its stored name.

    Raises:
        ImportRefusedError: with every reason, before anything is written, when the file or the slug is not valid.
    """
    _validate(session, data, files, slug)
    project = registry.add_project(session, slug, data["project"]["name"], data["project"].get("description"),
                                   fixer_does_not_judge=data["project"]["fixer_does_not_judge"],
                                   created_at=_parse_date(data["project"]["created_at"]))
    scope_project(session, project.id)
    # Imported memberships participate in the same boundary as invitation acceptance and membership removal.
    hold_write_lock(session)

    people = {p["id"]: session.scalar(select(Person.id).where(Person.key == p["key"])) for p in data["people"]}
    new_ids: dict[str, dict[int, int]] = {_name(m): {} for m in TABLES}
    objects: dict[str, dict[int, Any]] = {_name(m): {} for m in TABLES}
    report_rows = {_name(model): _insert_table(session, model, data["tables"][_name(model)], people, new_ids, objects)
                   for model in TABLES}
    _fill_deferred_links(session, data, new_ids, objects)
    _analyze(session)
    state.rebuild(session, closed=True)
    stability_patterns.rebuild(session)  # from the states just written
    counters.rebuild(session)
    attachments = _write_files(data, files, slug)
    return ImportReport(slug=slug, rows=report_rows, attachments=attachments)


def _analyze(session: Session) -> None:
    """Read the planner's statistics of the tables the import has just filled, before its rebuild reads them.

    In the import's own transaction, which ANALYZE counts. Planned on the statistics from before the insert, the
    state's rebuild of a large project ran past 32 minutes.
    """
    session.execute(text("ANALYZE " + ", ".join(model.__tablename__ for model in TABLES)))


def _insert_table(session: Session, model, rows: list[dict], people: dict[int, int],
                  new_ids: dict[str, dict[int, int]], objects: dict[str, dict[int, Any]]) -> int:
    """Insert one table's rows with their new ids, record each old id's new id and object, and return how many.

    Args:
        people: the database's person id for each person id of the file.
        new_ids: the new id of each old id, by table; this table's are added.
        objects: the inserted object of each old id, by table; this table's are added.
    """
    links, dates = _links(model), set(_date_columns(model))
    ordered = _insert_order(model, rows)
    for row in ordered:
        values = {column: _new_value(model, column, value, links[column], dates, people, new_ids)
                  for column, value in row.items() if column != "id"}
        if model is Node:
            values["path"] = ""
        obj = model(**values)
        session.add(obj)
        # One flush per row: the new ids follow the old ones' order, and many pages sort by id.
        session.flush()
        if model is Node:
            parent = objects[_name(Node)].get(row["parent_id"])
            obj.path = tree.path_under(parent, obj.id)
        new_ids[_name(model)][row["id"]] = obj.id
        objects[_name(model)][row["id"]] = obj
    return len(ordered)


def _new_value(model, column: str, value: Any, target: Any, dates: set[str], people: dict[int, int],
               new_ids: dict[str, dict[int, int]]) -> Any:
    """Return the value a column takes in the new project: a link renumbered, a date parsed, a deferred link empty.

    Args:
        target: what the column points to, as `_links` returns it.
    """
    if (model, column) in DEFERRED:
        return None
    if model is DraftCheck and column == "product_language_ids":
        return [new_ids[_name(ProductLanguage)][each] for each in value]
    if target == PEOPLE and value is not None:
        return people[value]
    if isinstance(target, type) and value is not None:
        return new_ids[_name(target)][value]
    if column in dates:
        return _parse_date(value)
    if isinstance(model.__table__.c[column].type, Date):
        return _parse_day(value)
    return value


def _fill_deferred_links(session: Session, data: dict, new_ids: dict, objects: dict) -> None:
    """Fill the links that were inserted empty, now that every table has its new ids."""
    links = {model: _links(model) for model in TABLES}
    for model, column in DEFERRED:
        target = _name(links[model][column])
        for row in data["tables"][_name(model)]:
            if row[column] is not None:
                setattr(objects[_name(model)][row["id"]], column, new_ids[target][row[column]])
    session.flush()


def discard_attachments(slug: str) -> None:
    """Delete the attachments folder an import wrote, and the project's folder when nothing else is in it.

    Only for a slug the import validated: its attachments folder did not exist or was empty before the import.
    """
    shutil.rmtree(config.project_attachments_dir(slug), ignore_errors=True)
    try:
        config.project_dir(slug).rmdir()
    except OSError:
        pass  # the folder holds something else, or is already gone


def _write_files(data: dict, files: Callable[[str], bytes], slug: str) -> int:
    """Write every attachment file in the project's folder, and return how many.

    A failure half way leaves no folder behind.
    """
    folder = config.project_attachments_dir(slug)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        for row in data["tables"][_name(Attachment)]:
            (folder / row["stored_name"]).write_bytes(files(row["stored_name"]))
    except Exception:
        discard_attachments(slug)
        raise
    return len(data["tables"][_name(Attachment)])

