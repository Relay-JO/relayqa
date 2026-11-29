"""The workflows of the project's settings: an environment or a product language is written, then answered with its counts.

Projects writes the environment or the product language; the read side answers it with the rounds that checked in it,
or with whether it is in use and how many checks take it. Deleting a product language also makes checks forget it in the
drafts that wait.
"""
from app.projects.world import InProject
from app.infrastructure import permissions
from app.projects.models import Environment, ProductLanguage
from app.projects.shapes import EnvironmentIn, EnvironmentMove, ProductLanguageIn, ProductLanguageMove
from app.views.shapes import EnvironmentOut, ProductLanguageOut
from app.checks import draft_cleanup
from app.projects import environments as engine
from app.projects import product_languages as languages_engine
from app.views import settings_page


def _one(ctx: InProject, environment: Environment) -> EnvironmentOut:
    """Return one environment as the wire shows it."""
    return settings_page.environments_out(ctx.session, [environment])[0]


def add_environment(ctx: InProject, data: EnvironmentIn) -> EnvironmentOut:
    """Add an environment at the end of the list, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "add_environment")
    return _one(ctx, engine.add_environment(ctx.session, ctx.person, data.name))


def rename_environment(ctx: InProject, environment_id: int, data: EnvironmentIn) -> EnvironmentOut:
    """Give an environment another name, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "rename_environment")
    return _one(ctx, engine.rename_environment(ctx.session, environment_id, data.name))


def move_environment(ctx: InProject, environment_id: int, data: EnvironmentMove) -> list[EnvironmentOut]:
    """Put an environment before another (at the end for none), and answer the list in its new order."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "move_environment")
    return settings_page.environments_out(ctx.session, engine.move_environment(ctx.session, environment_id, data.before_id))


def set_environment_active(ctx: InProject, environment_id: int, active: bool) -> EnvironmentOut:
    """Disable an environment or enable it again, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_environment_active")
    return _one(ctx, engine.set_environment_active(ctx.session, environment_id, active))


def _language_out(ctx: InProject, product_language: ProductLanguage) -> ProductLanguageOut:
    """Return one product language with whether it is in use and how many checks take it."""
    return settings_page.languages_out(ctx.session, [product_language])[0]


def add_product_language(ctx: InProject, data: ProductLanguageIn) -> ProductLanguageOut:
    """Add a product language at the end of the list, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "add_product_language")
    return _language_out(ctx, languages_engine.add_product_language(ctx.session, ctx.person, data.name))


def rename_product_language(ctx: InProject, product_language_id: int, data: ProductLanguageIn) -> ProductLanguageOut:
    """Give a product language another name, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "rename_product_language")
    return _language_out(ctx, languages_engine.rename_product_language(ctx.session, product_language_id, data.name))


def move_product_language(ctx: InProject, product_language_id: int, data: ProductLanguageMove
                          ) -> list[ProductLanguageOut]:
    """Put a product language before another (at the end for none), and answer the list in its new order."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "move_product_language")
    return settings_page.languages_out(
        ctx.session, languages_engine.move_product_language(ctx.session, product_language_id, data.before_id))


def set_product_language_active(ctx: InProject, product_language_id: int, active: bool) -> ProductLanguageOut:
    """Disable a product language or enable it again, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_product_language_active")
    return _language_out(ctx, languages_engine.set_product_language_active(ctx.session, product_language_id, active))


def delete_product_language(ctx: InProject, product_language_id: int) -> None:
    """Delete a product language, and forget it in the drafts that wait."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "delete_product_language")
    languages_engine.delete_product_language(ctx.session, product_language_id)
    draft_cleanup.forget_language(ctx.session, product_language_id)
