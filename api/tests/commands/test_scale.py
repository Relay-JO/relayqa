"""What a page reads from the database stays bounded as the round grows."""
from tests.build import proven
from tests.commands.conftest import read_check, read_round_page
from app.views import commands as commands_views


def _tasks_rows(count_rows):
    """Return the rows My tasks reads from the database, warm."""
    commands_views.my_tasks(proven("owner"))
    with count_rows() as rows:
        commands_views.my_tasks(proven("owner"))
    return sum(rows)


def _round_rows(world, count_rows, node: int):
    """Return the rows the round's page reads from the database with the place's card open, warm."""
    read_round_page(world, open_node=node)
    with count_rows() as rows:
        read_round_page(world, open_node=node)
    return sum(rows)


def _check_rows(world, count_rows, code: str):
    """Return the rows the check's page reads from the database, warm."""
    read_check(world, code)
    with count_rows() as rows:
        read_check(world, code)
    return sum(rows)


def _comparison_rows(world, count_rows, first: int, second: int):
    """Return the rows the comparison of two rounds reads from the database, warm."""
    with world("owner") as ctx:
        commands_views.compare(ctx, first, second)
    with count_rows() as rows, world("owner") as ctx:
        commands_views.compare(ctx, first, second)
    return sum(rows)


def test_my_tasks_reads_as_many_rows_with_ten_checks_or_sixty(build, count_rows):
    # A section's row is read from the stored counters, and "Continue" from the person's
    # newest result of each row. One section in a running round, with 10 checks and 5 of them recorded by the person,
    # then with 60 and 30 recorded in the next round: My tasks reads the same rows. Mutation: read the rows a check at
    # a time again (today's `_checks`), or the person's results a check at a time (today's `_own_results`); the
    # second read takes more rows and this fails.
    build.account("owner")
    branch = build.branch(build.section("باب", "SCL").id, "فرع")
    codes = [build.check(branch.id, f"حقل {i}").code for i in range(10)]
    first = build.round()
    for code in codes[:5]:
        build.result(first.id, code)
    ten = _tasks_rows(count_rows)
    build.close(first.id)
    codes += [build.check(branch.id, f"حقل {i}").code for i in range(10, 60)]
    second = build.round()
    for code in codes[:30]:
        build.result(second.id, code)
    assert _tasks_rows(count_rows) == ten


def test_my_tasks_reads_as_many_rows_with_ten_checks_or_sixty_taken_one_by_one(build, count_rows):
    # A tester takes a check at a time; a balance a part read a row a take. As the test above, each
    # result after its check's take. Mutation: `parts._act` writes `kept_part_id=None` always; the second read takes
    # more rows and this fails.
    build.account("owner")
    branch = build.branch(build.section("باب", "SCL").id, "فرع")
    codes = [build.check(branch.id, f"حقل {i}").code for i in range(10)]
    first = build.round()
    for code in codes[:5]:
        build.take(first.id, code)
        build.result(first.id, code)
    ten = _tasks_rows(count_rows)
    build.close(first.id)
    codes += [build.check(branch.id, f"حقل {i}").code for i in range(10, 60)]
    second = build.round()
    for code in codes[:30]:
        build.take(second.id, code)
        build.result(second.id, code)
    assert _tasks_rows(count_rows) == ten


def test_the_round_reads_as_many_rows_with_ten_checks_or_sixty(build, world, count_rows):
    # The round's page carries the open card's window, not the round's tiles. Two
    # branches; the second grows from 10 checks to 60 and the first stays open: the round reads the same rows.
    # Mutation: give each row of the map its tiles again; this fails.
    section = build.section("باب", "SCL")
    first = build.branch(section.id, "فرع أول")
    second = build.branch(section.id, "فرع ثان")
    build.check(first.id, "حقل أول")
    for i in range(10):
        build.check(second.id, f"حقل {i}")
    rnd = build.round()
    ten = _round_rows(world, count_rows, first.id)
    build.close(rnd.id)
    for i in range(10, 60):
        build.check(second.id, f"حقل {i}")
    build.round()
    assert _round_rows(world, count_rows, first.id) == ten


def test_the_check_reads_as_many_rows_with_ten_checks_or_sixty(build, world, count_rows):
    # The check's page carries the places and a window of its own branch, not the
    # round's tiles. The open check is alone in the first branch; the second grows from 10 checks to 60 in the same
    # running round (a second round would add a line to the check's history): the check reads the same rows.
    # Mutation: `check_page` sends the round's every tile again; this fails.
    section = build.section("باب", "SCL")
    first = build.branch(section.id, "فرع أول")
    second = build.branch(section.id, "فرع ثان")
    code = build.check(first.id, "حقل أول").code
    build.round()  # one running round: the sixty join it, and a second round would add a line to the history
    for i in range(10):
        build.check(second.id, f"حقل {i}")
    ten = _check_rows(world, count_rows, code)
    for i in range(10, 60):
        build.check(second.id, f"حقل {i}")
    assert read_check(world, code).round_counts.total == 61  # the new checks joined the round
    assert _check_rows(world, count_rows, code) == ten


def test_the_comparison_reads_the_checks_that_moved_alone(build, world, count_rows):
    # The comparison's default view reads the checks whose result moved, not every check either
    # round recorded. Two environments and 13 checks: on Chrome both rounds record all 13, on Firefox the first 3; on
    # each, the first check is fixed and the others keep their pass. Both comparisons read the same rows. Mutation:
    # put back changed_rows' outer joins over every check for the default view; Chrome's reads 10 rows more and this
    # fails.
    section = build.section("باب", "SCL")
    codes = [build.check(section.id, f"حقل {i}").code for i in range(13)]
    chrome = build.environment("Chrome")
    firefox = build.environment("Firefox")
    recorded = {chrome: codes, firefox: codes[:3]}
    first = dict(zip((chrome, firefox), build.rounds(environments=(chrome, firefox))))
    for environment, rnd in first.items():
        build.result(rnd.id, codes[0], "fail", severity="major")
        for code in recorded[environment][1:]:
            build.result(rnd.id, code)
        build.close(rnd.id)
    second = dict(zip((chrome, firefox), build.rounds(environments=(chrome, firefox))))
    for environment, rnd in second.items():
        for code in recorded[environment]:
            build.result(rnd.id, code)
    rows = {e: _comparison_rows(world, count_rows, first[e].id, second[e].id) for e in (chrome, firefox)}
    assert rows[chrome] == rows[firefox], rows
