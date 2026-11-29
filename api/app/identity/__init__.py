"""Identity, the first module above infrastructure (ADR 0008): who a person is and how they sign in.

It owns the people and their accounts, the sessions, the agents' tokens, the reset and sign-up links, the email
confirmations, the tool's settings and the mail outbox, with their commands, shapes, routes, wording and permission
rows. It imports infrastructure alone; its `_` names stay inside it.
"""
