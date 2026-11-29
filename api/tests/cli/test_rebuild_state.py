"""The server's rebuild-state command, as a person types it, on an install that holds no project."""


def test_the_rebuild_of_an_install_with_no_project_runs_and_finds_nothing(run_cli):
    # The one path to the write lock with no project to lock: no command takes it, the rebuild does. Mutation: in
    # `write_lock.hold_write_lock`, raise when `projects` is empty; this test fails by name.
    assert run_cli("rebuild-state") == (0, "rebuilt: 0 states, 0 balances and 0 patterns differed from the history\n")
