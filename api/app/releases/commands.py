"""The releases' command that lists their names; the others answer with rounds and are `workflows.releases`."""
from app.infrastructure import permissions
from app.projects.shapes import Ref
from app.projects.world import InProject
from app.releases import releases


def release_names(ctx: InProject) -> list[Ref]:
    """Return every release of the project by its id and name, newest first, for a form's menu."""
    permissions.require(ctx.person, ctx.roles, "release_names")
    return releases.release_names(ctx.session)
