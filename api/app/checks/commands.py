"""Commands for the tree, its prerequisites and rejecting waiting drafts.

A node command answers with the node after the change (`NodeOut`), never with a page; the entry composes the page from
`views.commands.node_page`.
"""
from app.projects.world import InProject
from app.infrastructure import permissions
from app.checks.shapes import DraftIds, NodeCreate, NodeOut, NodeUpdate, PrerequisiteIn, PrerequisiteOut
from app.checks import drafts, tree


def create_node(ctx: InProject, data: NodeCreate) -> NodeOut:
    """Create a section or a node under one, and answer the node as it is now."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "create_node")
    return tree.node_out(ctx.session, tree.create_node(ctx.session, ctx.person, data))


def update_node(ctx: InProject, node_id: int, data: NodeUpdate) -> NodeOut:
    """Edit a node's name, description, icon or position, and answer the node as it is after it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "update_node")
    return tree.node_out(ctx.session, tree.update_node(ctx.session, ctx.person, node_id, data))


def add_prerequisite(ctx: InProject, node_id: int, data: PrerequisiteIn) -> PrerequisiteOut:
    """Add a prerequisite at the end of the node's list, and answer it, unticked."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "add_prerequisite")
    return tree.prerequisite_out(tree.add_prerequisite(ctx.session, ctx.person, node_id, data), ticked=False)


def add_root_prerequisite(ctx: InProject, data: PrerequisiteIn) -> PrerequisiteOut:
    """Add a prerequisite of the project's own, which reaches every section, and answer it, unticked."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "add_root_prerequisite")
    return tree.prerequisite_out(tree.add_prerequisite(ctx.session, ctx.person, None, data), ticked=False)


def update_prerequisite(ctx: InProject, prerequisite_id: int, data: PrerequisiteIn) -> PrerequisiteOut:
    """Edit a prerequisite's text, and answer it as it is after it, unticked as the answer has always been."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "update_prerequisite")
    return tree.prerequisite_out(tree.update_prerequisite(ctx.session, prerequisite_id, data), ticked=False)


def set_prerequisite_active(ctx: InProject, prerequisite_id: int, active: bool) -> None:
    """Deactivate a prerequisite or reactivate it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_prerequisite_active")
    tree.set_prerequisite_active(ctx.session, prerequisite_id, active)


def reject_drafts(ctx: InProject, data: DraftIds) -> None:
    """Delete the person's waiting drafts, whole or not at all."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "reject_drafts")
    drafts.reject(ctx.session, drafts.own_drafts(ctx.session, ctx.person, data.ids))
