"""The world the project isolation tests walk: alpha, every text of it marked, and beta, the intruder."""
import os
import re
from types import SimpleNamespace

from sqlalchemy import create_engine, text

from app.infrastructure.db import Base
from app.checks.shapes import StepIn
from tests.build import person_id

MARK = "ALPHA-SECRET"
MISSING_CODE = re.compile(r"_(NOT_FOUND|UNKNOWN)$")


def _ids(build, **ids):
    """Answer one project's ids under the names the guards' rows read, with its build and its slug."""
    return SimpleNamespace(build=build, slug=build.slug, is_beta=build.slug == "beta", **ids)


def build_world(build):
    """Build alpha (the victim: every kind of data, every text marked) and beta (the intruder) through `build` alone; answer each project's ids under the names the guards' rows read."""
    beta = build.project("beta", "Beta")

    section = build.section(f"{MARK} section", "AAA")
    branch = build.branch(section.id, f"{MARK} branch")
    prep = build.prerequisite(section.id, f"{MARK} prep")
    build.check(branch.id, f"{MARK} field", action=f"{MARK} action", expected=f"{MARK} expected", languages="all")
    build.check(branch.id, f"{MARK} scenario", check_kind="scenario", languages="all",
                steps=(StepIn(action=f"{MARK} one", expected=f"{MARK} one"),
                       StepIn(action=f"{MARK} two", expected=f"{MARK} two")))
    # Before the results: a language added later would leave them counting for nothing.
    language = build.product_language(f"{MARK} language")
    rnd = build.round(note=f"{MARK} round")
    build.take(rnd.id)  # the parts' rows give it back first, so its starter holds it
    late_language = build.product_language(f"{MARK} late")
    # after the round starts, so no round has it and it can be deleted; disabled, so the round the
    # table's "start a round" row starts on alpha does not take it either
    spare_language = build.product_language(f"{MARK} spare")
    build.product_language_active(spare_language, False)
    build.tick(rnd.id, prep)
    build.result(rnd.id, "AAA-001", "fail", severity="major", note=f"{MARK} note", product_language_id=language)
    build.result(rnd.id, "AAA-002", "unclear", note=f"{MARK} question", product_language_id=language,
                 steps=[{"step_no": 1, "result": "pass"}, {"step_no": 2, "result": "unclear"}])
    attachment = build.attachment(f"{MARK}.png")
    build.act("BUG-001", "comment", body=f"{MARK} comment", attachment_ids=[attachment])
    build.ticket(title=f"{MARK} child", check="AAA-001", parent_code="BUG-001")

    ids = _members_of_alpha(build, beta)
    environment = build.environment(f"{MARK} environment")
    spare_environment = build.environment(f"{MARK} spare environment")
    beta_environment = beta.environment("Beta environment")
    beta_language = beta.product_language("Beta language")
    release = build.release(f"{MARK} release")
    beta_release = beta.release("Beta release")
    beta_section = beta.section("Beta section", "BBB")
    beta.check(beta_section.id, languages="all")
    beta_prep = beta.prerequisite(beta_section.id, "Beta prep")
    first_round = beta.round(environments=(beta_environment,))
    beta.close(first_round.id)
    beta_round = beta.round(environments=(beta_environment,))
    # a check is recorded on once it is taken; held, beta's own check is refused only for what is
    # alpha's in a result's request
    beta.take(beta_round.id)
    beta_late = beta.product_language("Beta late")
    beta.ticket(kind="enhancement", title="Beta change", node=beta_section.id)

    alpha_drafts, beta_drafts = build.waiting_drafts(section.id), beta.waiting_drafts(beta_section.id)
    return SimpleNamespace(
        alpha=_ids(build, **alpha_drafts, section=section.id, prep=prep, check="AAA-001", round_id=rnd.id,
                   round_number=1, ticket="BUG-001", leaf_ticket="BUG-002", bug_total=2, attachment_id=attachment,
                   environment=environment, spare_environment=spare_environment, product_language=language,
                   spare_language=spare_language, late_language=late_language, release=release, **ids),
        beta=_ids(beta, **beta_drafts, section=beta_section.id, prep=beta_prep, check="BBB-001",
                  round_id=beta_round.id, round_number=2, ticket="ENH-001", leaf_ticket="ENH-001", bug_total=0,
                  attachment_id=None, colleague=None, grant=None, invitation=None, helper=None,
                  environment=beta_environment, spare_environment=None, product_language=beta_language,
                  spare_language=None, late_language=beta_late, release=beta_release))


def _members_of_alpha(build, beta) -> dict:
    """Give alpha the people of the members' rows, every name of alpha's marked, and beta one of them; answer their ids.

    A colleague, an invitation that waits for a person with an account, an owner grant that waits for a member, the
    owner's own agent, and a member of both projects who leaves one.
    """
    colleague = build.person("colleague", "tester", name=f"{MARK} colleague")
    candidate = build.person("candidate", "tester", name=f"{MARK} candidate")
    build.person("invitee", name=f"{MARK} invitee")
    build.person("friend")
    build.person("leaver", "tester")
    beta.person("leaver", "tester")
    for key in ("colleague", "candidate", "invitee", "friend", "leaver"):
        build.account(key)  # an account, so an invitation reaches it
    invitation = build.invite("invitee@example.com", "tester")
    grant = build.grant_owner(candidate)
    helper = person_id(build.agent("owner", "tester", name=f"{MARK} helper"))
    return {"colleague": colleague, "grant": grant, "invitation": invitation, "helper": helper}


def snapshot():
    """Return what alpha holds in the database: a digest of its project's row and of its rows in every table it owns.

    Any change a beta request makes shows as a difference, one no page shows included. The nine pages this read before
    cost 1.5 s together after every row, 98% of the time the guards took.
    """
    owned = [table.name for table in Base.metadata.sorted_tables if "project_id" in table.c]
    assert len(owned) > 20, "the guard found almost no project tables: it read the wrong thing"
    digest = "SELECT md5(string_agg(t::text, '|' ORDER BY t::text)) FROM {} t WHERE {} = (SELECT id FROM projects WHERE slug = 'alpha')"
    engine = create_engine(os.environ["RELAYQA_DATABASE_URL"])
    with engine.connect() as conn:
        digests = {"projects": conn.execute(text(digest.format("projects", "id"))).scalar()}
        digests.update({name: conn.execute(text(digest.format(name, "project_id"))).scalar() for name in owned})
    engine.dispose()
    return digests
