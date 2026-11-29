"""The workflow that creates a project: projects writes the row, the read side answers it as the list shows it."""
from app.infrastructure import config
from app.projects import registry
from app.views import dashboard
from app.identity.proven import ProvenPerson, signed_in
from app.projects.shapes import ProjectCreate
from app.views.shapes import ProjectOut


def create_project(proven: ProvenPerson, data: ProjectCreate) -> ProjectOut:
    """Create a project owned by the person who asks, and its attachments folder; answer it as the list shows it.

    It runs in the one session that sees every project (`sessions.across_projects`).
    """
    with signed_in(proven, "create_project", across=True) as (session, person):
        registry.create_project(session, person, data.slug, data.name.strip(), data.description, data.repo_url)
        created = next(p for p in dashboard.summaries(session, person.id) if p.slug == data.slug)
    # The folder follows the saved row: a refused or failed save leaves no folder behind.
    config.project_attachments_dir(data.slug).mkdir(parents=True, exist_ok=True)
    return created
