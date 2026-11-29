"""A message's HTML and its text copy, drawn as design-system § 9.5 draws them.

Mail programs load no stylesheet and no font: the HTML is tables with inline styles in the system's fonts. Every value
a person wrote (a name, a title, an address) is escaped here, never by the caller.
"""
from dataclasses import dataclass, field
from datetime import datetime
from html import escape
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from app.infrastructure.addresses import address_of
from app.infrastructure.catalog import LINES_A_MESSAGE, TOOL_NAME, TOOL_NAME_FIRST, TOOL_NAME_SECOND
from app.infrastructure.i18n import BELL, bell_word, count_text, message_count, message_text
from app.infrastructure.shapes import NotificationFacts, NotificationOut

GREEN, GREEN_LIGHT, GROUND, FRAME, MUTED, INK = "#1e7f5c", "#bfe8d6", "#f5f6f8", "#e5e9ee", "#7b8794", "#1f2933"
FONTS = "-apple-system, 'Segoe UI', Tahoma, Arial, sans-serif"
MONO = "Consolas, 'Courier New', monospace"
# The kinds whose lines of one ticket join into one row, and the words of the row: "3 comments on ENH-014".
JOINED = {"ticket_comment": "bell.commentsOn", "ticket_reply": "bell.repliesIn"}
# A month's short name in an English date, "6 Nov"; an Arabic date is "06/11".
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Body:
    """What an account's message says: its title, its paragraphs (plain text), its roles' names, its button."""
    title: str
    paragraphs: list[str]
    after: str | None = None
    badges: list[str] = field(default_factory=list)
    button: str | None = None
    link: str | None = None


@dataclass(frozen=True)
class Drawn:
    """A message's two copies."""
    html: str
    plain: str


def _badges_html(badges: list[str]) -> str:
    """Return the roles' names as badges, in a paragraph of their own."""
    if not badges:
        return ""
    spans = "".join(
        '<span style="display:inline-block;font-size:12px;border-radius:6px;padding:1px 7px;margin-inline-end:6px;'
        f'background:#eceef1;color:#52606d;border:1px solid #d9dee5">{escape(badge)}</span>' for badge in badges)
    return f'<p style="margin:0 0 10px">{spans}</p>'


def _button_html(lang: str, label: str, link: str) -> str:
    """Return the message's one button, then the same link written out for a mail program that breaks it."""
    href = escape(link, quote=True)
    return (f'<p style="margin:14px 0 10px"><a href="{href}" style="display:inline-block;background:{GREEN};color:#fff;'
            'text-decoration:none;font-weight:600;border-radius:8px;padding:10px 20px;font-size:15px">'
            f'{escape(label)}</a></p>'
            f'<p style="margin:0 0 4px;font-size:12.5px;color:{MUTED}">{escape(message_text("link_fallback", lang))}</p>'
            f'<p dir="ltr" style="margin:0;font-size:12.5px;color:{MUTED};word-break:break-all">{escape(link)}</p>')


def _card_html(lang: str, body: Body) -> str:
    """Return the card of an account's message: the title, the paragraphs, the badges, the after line, the button."""
    parts = [f'<h1 style="font-size:17px;margin:0 0 4px;color:{INK}">{escape(body.title)}</h1>']
    parts += [f'<p style="margin:0 0 10px;font-size:15px;line-height:1.65;color:{INK}">{escape(paragraph)}</p>'
              for paragraph in body.paragraphs]
    parts.append(_badges_html(body.badges))
    if body.after:
        parts.append(f'<p style="margin:0 0 10px;font-size:15px;line-height:1.65;color:{MUTED}">{escape(body.after)}</p>')
    if body.button and body.link:
        parts.append(_button_html(lang, body.button, body.link))
    return "".join(parts)


def _plain(body: Body, foot: str) -> str:
    """Return an account's message as text, in the order of its HTML."""
    lines = [TOOL_NAME, "", body.title, "", *body.paragraphs]
    if body.badges:
        lines.append(" · ".join(body.badges))
    if body.after:
        lines += ["", body.after]
    if body.button and body.link:
        lines += ["", f"{body.button}: {body.link}"]
    lines += ["", "--", foot]
    return "\n".join(lines)


def page(lang: str, reader: str, card_rows: str, foot_html: str) -> str:
    """Return the HTML around a card: the ground, the green head with the tool's name and the reader, the foot.

    `card_rows` are the card's table rows under the head: an account's message is one padded row, a notifications
    message a row each line, edge to edge.
    """
    direction = "rtl" if lang == "ar" else "ltr"
    start, end = ("right", "left") if lang == "ar" else ("left", "right")
    return (
        f'<!doctype html><html lang="{lang}" dir="{direction}"><head><meta charset="utf-8"></head>'
        f'<body style="margin:0;padding:0;background:{GROUND}">'
        f'<table role="presentation" width="100%" dir="{direction}" cellpadding="0" cellspacing="0" '
        f'style="background:{GROUND};font-family:{FONTS}"><tr><td align="center" style="padding:24px 12px">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:540px;background:#fff;'
        f'border:1px solid {FRAME};border-radius:12px;border-collapse:separate;overflow:hidden">'
        f'<tr><td style="background:{GREEN};padding:14px 22px">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
        f'<td align="{start}"><span dir="ltr" style="font-weight:700;font-size:17px;color:#fff">{escape(TOOL_NAME_FIRST)}'
        f'<span style="color:{GREEN_LIGHT}">{escape(TOOL_NAME_SECOND)}</span></span></td>'
        f'<td align="{end}" style="font-size:13px;color:#fff;opacity:.9">{escape(reader)}</td>'
        '</tr></table></td></tr>'
        f'{card_rows}</table>'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:540px"><tr>'
        f'<td align="center" style="padding:14px 22px 0;font-size:12.5px;color:{MUTED}">{foot_html}</td></tr></table>'
        '</td></tr></table></body></html>')


def account_message(lang: str, reader: str, body: Body, why: str, tool_address: str) -> Drawn:
    """Return an account's message: the head with the reader's name, the card, the foot (design-system.md § 9.5)."""
    foot = f'{why} · {message_text("sent_from", lang, address=urlsplit(tool_address).netloc)}'
    card = f'<tr><td style="padding:20px 22px 22px">{_card_html(lang, body)}</td></tr>'
    return Drawn(html=page(lang, reader, card, escape(foot)), plain=_plain(body, foot))


@dataclass(frozen=True)
class Row:
    """One row of a notifications message: a line, or a ticket's comments or replies joined; newest line first."""
    lines: list[NotificationOut]

    @property
    def newest(self) -> NotificationOut:
        """Return the row's newest line: who did it, its time, its project."""
        return self.lines[0]


def kind_key(kind: str, facts: NotificationFacts) -> str:
    """Return the key a line's kind is worded by (`bell.json` `kinds`): its one key, or the one a fact picks."""
    found = BELL["kinds"][kind]
    if isinstance(found, str):
        return found
    value = getattr(facts, found["by"])
    keys = found["keys"]
    return keys.get(value) or (keys.get("*") if value else None) or keys[found["default"]]


def line_words(line: NotificationOut, lang: str) -> str:
    """Return a line's sentence as the bell's pop-up says it with no project (`sentenceWithoutProject`)."""
    facts = line.facts or NotificationFacts()
    key = kind_key(line.kind, facts)
    plural = f"{key}.one" in BELL["words"]["en"]
    words = bell_word(key, lang, (facts.checks or 0) if plural else None, code=facts.code or "",
                      place=facts.place or "", round=facts.round or 0,
                      checks=count_text("checks", lang, facts.checks or 0),
                      tickets=count_text("tickets", lang, facts.tickets or 0))
    if line.kind in BELL["sentences"]:
        return f"{line.done_by_name} {words} {line.subject_name or line.project_name or ''}".strip()
    said = f"{line.done_by_name}{'' if line.kind in BELL['glued'] else ' '}{words}"
    return f"{said} {line.project_name or ''}".strip() if line.kind == BELL["ends_on_project"] else said


def _rows(lines: list[NotificationOut], zone: str) -> list[Row]:
    """Return the lines as rows, newest first: a ticket's comments of one of the reader's days join, as do its replies.

    The day is the reader's, in their zone, as the bell joins them (`bellLines.rowsOf`).
    """
    rows: list[Row] = []
    joined: dict[tuple, Row] = {}
    for line in lines:
        code = line.facts.code if line.facts else None
        day = _local(line.created_at, zone).date()
        key = (line.kind, line.project_slug, code, day) if line.kind in JOINED and code else None
        if key in joined:
            joined[key].lines.append(line)
            continue
        row = Row([line])
        rows.append(row)
        if key:
            joined[key] = row
    return rows


def _row_words(row: Row, lang: str) -> tuple[str | None, str]:
    """Return who did a row, to draw bold, and its words after it: a joined row has no one, "3 comments on ENH-014"."""
    line = row.newest
    if len(row.lines) > 1:
        n = len(row.lines)
        return None, f"{n} {bell_word(JOINED[line.kind], lang, n, code=line.facts.code)}"
    said = line_words(line, lang)
    if said.startswith(line.done_by_name):
        return line.done_by_name, said[len(line.done_by_name):]
    return None, said


def _local(at: datetime, zone: str) -> datetime:
    """Return a time in the reader's zone."""
    return at.astimezone(ZoneInfo(zone))


def _day(at: datetime, today: datetime, lang: str) -> str:
    """Return a day's words for the period: today, yesterday, or its date, "6 Nov" ("06/11" in Arabic)."""
    days = (today.date() - at.date()).days
    if days == 0:
        return message_text("day_today", lang)
    if days == 1:
        return message_text("day_yesterday", lang)
    return f"{at.day:02d}/{at.month:02d}" if lang == "ar" else f"{at.day} {MONTHS[at.month - 1]}"


def period(lines: list[NotificationOut], zone: str, now: datetime, lang: str) -> str:
    """Return when a message's lines came, in the reader's zone: "Received between 10:30 and 10:45".

    Both times take their day when either is not today's: "between 21:00 yesterday and 09:00 today".
    """
    start, end, today = (_local(lines[-1].created_at, zone), _local(lines[0].created_at, zone), _local(now, zone))
    first, last = start.strftime("%H:%M"), end.strftime("%H:%M")
    if start.date() != today.date() or end.date() != today.date():
        first, last = f"{first} {_day(start, today, lang)}", f"{last} {_day(end, today, lang)}"
    return message_text("notifications_period", lang, start=first, end=last)


def _meta(row: Row, lang: str, zone: str) -> str:
    """Return a row's line under its words: its project and its time; a joined row adds who wrote its newest comment."""
    line = row.newest
    said = " · ".join(part for part in (line.project_name, _local(line.created_at, zone).strftime("%H:%M")) if part)
    if len(row.lines) > 1:
        said += f" · {bell_word('bell.latest', lang)} · {line.done_by_name}"
    return said


def _row_html(row: Row, lang: str, zone: str, home: str) -> str:
    """Return one row as design-system.md § 9.5 draws it: its person's initial, its words as a link to Home, its tag, its meta."""
    line = row.newest
    done_by_name, words = _row_words(row, lang)
    circle = ("#efe9fb", "#8250df") if line.done_by_kind == "agent" else ("#e8f3ee", GREEN)
    code = line.facts.code if line.facts else None
    said = escape(words)
    if code:
        said = said.replace(escape(code), f'<span dir="ltr" style="font-family:{MONO}">{escape(code)}</span>', 1)
    if done_by_name:
        said = f"<b>{escape(done_by_name)}</b>{said}"
    tag = (f' <span style="background:#fff4d6;color:#7a5200;border:1px solid #f0d58a;font-size:12px;border-radius:6px;'
           f'padding:1px 7px">{escape(message_text("waits_for_reply", lang))}</span>'
           if any(line.waits_for_reply for line in row.lines) else "")
    return (f'<tr><td style="border-top:1px solid #eef1f4;padding:10px 22px">'
            '<table role="presentation" cellpadding="0" cellspacing="0"><tr>'
            f'<td valign="top" style="padding-inline-end:12px"><div style="width:32px;height:32px;border-radius:50%;'
            f'background:{circle[0]};color:{circle[1]};font-weight:700;font-size:14px;line-height:32px;'
            f'text-align:center">{escape(line.done_by_name[:1])}</div></td>'
            f'<td valign="top" style="font-size:15px;line-height:1.5"><a href="{escape(home, quote=True)}" '
            f'style="color:{INK};text-decoration:none">{said}</a>{tag}'
            f'<div style="color:{MUTED};font-size:12.5px">{escape(_meta(row, lang, zone))}</div></td>'
            '</tr></table></td></tr>')


def _groups(rows: list[Row]) -> list[tuple[str, list[Row]]]:
    """Return the rows in their groups, what waits for the reader first; a group with no row is left out."""
    waits = [row for row in rows if any(line.important for line in row.lines)]
    info = [row for row in rows if not any(line.important for line in row.lines)]
    return [(name, found) for name, found in (("waits_for_you", waits), ("for_your_information", info)) if found]


def _cut(rows: list[Row]) -> tuple[list[tuple[str, list[Row]]], int]:
    """Return the groups of the first `LINES_A_MESSAGE` rows, and how many rows are left for the tool."""
    grouped = _groups(rows)
    kept, left, shown = [], LINES_A_MESSAGE, 0
    for name, found in grouped:
        if left > 0:
            kept.append((name, found[:left]))
            shown += len(found[:left])
            left -= len(found[:left])
    return kept, len(rows) - shown


def notifications_message(lang: str, reader: str, lines: list[NotificationOut], total: int, zone: str, now: datetime,
                          tool_address: str, off_link: str) -> tuple[str, Drawn]:
    """Return a person's notifications message, its subject and its two copies (design-system.md § 9.5).

    `lines` are the reader's newest lines, newest first, worded in their language; `total` counts every line it holds,
    the ones not read too. The subject and "And 12 more" count rows as the reader sees them, a joined row once;
    a line not read counts as one. Every time is in the reader's zone.
    """
    home = address_of(tool_address, "home")
    rows, beyond_read = _rows(lines, zone), total - len(lines)
    groups, more = _cut(rows)
    more += beyond_read
    subject = message_count("new_notifications", lang, len(rows) + beyond_read)
    title, when = message_text("notifications_title", lang), period(lines, zone, now, lang)
    card = [f'<tr><td style="padding:20px 22px 6px"><h1 style="font-size:17px;margin:0 0 4px;color:{INK}">'
            f'{escape(title)}</h1><div style="font-size:13px;color:{MUTED}">{escape(when)}</div></td></tr>']
    for name, rows in groups:
        card.append(f'<tr><td style="font-size:12px;text-transform:uppercase;letter-spacing:.02em;color:{MUTED};'
                    f'font-weight:700;padding:16px 22px 4px">{escape(message_text(name, lang))}</td></tr>')
        card += [_row_html(row, lang, zone, home) for row in rows]
    if more:
        card.append(f'<tr><td style="padding:10px 22px;font-size:13px;color:{MUTED}">'
                    f'{escape(message_text("more_in_the_tool", lang, n=more))}</td></tr>')
    card.append(f'<tr><td style="padding:6px 22px 22px">{_button_html(lang, message_text("open_the_tool", lang), home)}'
                '</td></tr>')
    why, off = message_text("notifications_why", lang), message_text("turn_them_off", lang)
    sent = message_text("sent_from", lang, address=urlsplit(tool_address).netloc)
    foot_html = (f'{escape(why)} <a href="{escape(off_link, quote=True)}" style="color:{MUTED}">{escape(off)}</a>'
                 f' · {escape(sent)}')
    return subject, Drawn(html=page(lang, reader, "".join(card), foot_html),
                          plain=_notifications_plain(lang, groups, more, title, when, home, off_link, zone))


def _notifications_plain(lang: str, groups: list[tuple[str, list[Row]]], more: int, title: str, when: str, home: str,
                         off_link: str, zone: str) -> str:
    """Return a notifications message as text, in the order of its HTML."""
    out = [TOOL_NAME, "", title, when, ""]
    for name, rows in groups:
        out.append(message_text(name, lang))
        for row in rows:
            done_by_name, words = _row_words(row, lang)
            tag = f" [{message_text('waits_for_reply', lang)}]" if any(x.waits_for_reply for x in row.lines) else ""
            out.append(f"- {done_by_name or ''}{words}{tag}  {_meta(row, lang, zone)}")
        out.append("")
    if more:
        out += [message_text("more_in_the_tool", lang, n=more), ""]
    out += [f"{message_text('open_the_tool', lang)}: {home}", "", "--", message_text("notifications_why", lang),
            message_text("sent_from", lang, address=urlsplit(home).netloc),
            f"{message_text('turn_them_off', lang)}: {off_link}"]
    return "\n".join(out)
