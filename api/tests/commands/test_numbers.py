"""Race-free numbering: every code and round number comes from project_counters through
app/infrastructure/counters.py, so two writers at the same moment never share a number and never fail one another."""
from app.tickets import commands as ticket_commands
from app.tickets.shapes import TicketCreate
from app.infrastructure import counters
from tests.build import TICKET_STEPS
from tests.commands.conftest import while_the_first_is_held
from app.views import commands as commands_views


def test_codes_continue_per_project_per_kind_and_per_section(build):
    beta = build.project("beta")
    alpha_section, beta_section = build.section(), beta.section()
    assert [build.ticket(node=alpha_section.id, kind=kind) for kind in ("bug", "bug", "enhancement")] == [
        "BUG-001", "BUG-002", "ENH-001"]
    assert beta.ticket(node=beta_section.id) == "BUG-001"
    assert [build.check(alpha_section.id).code for _ in range(2)] == ["USR-001", "USR-002"]
    assert beta.check(beta_section.id).code == "USR-001"
    assert build.round().number == 1
    assert beta.round().number == 1


def test_a_rolled_back_transaction_gives_its_number_back(world):
    with world("owner") as ctx:
        taken = counters.take(ctx.session, "ticket:BUG")
        ctx.session.rollback()
    with world("owner") as ctx:
        assert counters.take(ctx.session, "ticket:BUG") == taken == 1


def test_two_writers_at_once_never_share_a_number(world, monkeypatch):
    # Mutation: in counters.take, read the last value and write the next as two statements; both writers read the
    # same value, and this test fails with (1, 1).
    take = ("owner", lambda ctx: counters.take(ctx.session, "ticket:BUG"))
    assert while_the_first_is_held(world, monkeypatch, counters, "take", take, take) == (1, 2)


def test_two_tickets_created_at_once_get_two_codes(world, build, monkeypatch):
    # Mutation: put next_ticket_code back to "read every code, take the max"; no number is taken from the counter, so the
    # first writer never reaches its stand-in, and this test fails with that message. The project's write lock
    # (`hold_write_lock`) also keeps two codes apart: with it gone and the counter kept, this test stays green.
    section = build.section()
    data = TicketCreate(kind="bug", title="x", severity="major", steps_to_reproduce=TICKET_STEPS, node_id=section.id)
    create = ("owner", lambda ctx: ticket_commands.create_ticket(ctx, data))
    first, second = while_the_first_is_held(world, monkeypatch, counters, "take", create, create)
    assert (first.code, second.code) == ("BUG-001", "BUG-002")


def test_showing_the_next_check_code_does_not_spend_it(world, build):
    section = build.section()
    with world("owner") as ctx:
        shown = commands_views.node_page(ctx, section.id).next_check_code
        assert commands_views.node_page(ctx, section.id).next_check_code == shown == "USR-001"
    assert build.check(section.id).code == shown
