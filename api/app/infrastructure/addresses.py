"""The UI's pages the server links to, from a message or the command line: each a row of `web/src/lib/pages.ts`.

`pages.ts` is the one table of the UI's pages. The server builds a link to a page only through `address_of`, from the
path that table gives the page; `tests/guards/test_addresses.py` holds the two equal and finds a link written by hand anywhere
else in `api/app`.
"""
import re

# The pages a server's link opens, by their row's name in `web/src/lib/pages.ts`, each with the path that row gives.
PAGES = {
    "home": "home",
    "accountInvitations": "account/invitations",
    "resetByLink": "reset/:token",
    "confirmEmail": "confirm-email/:token",
    "emailOff": "email-off/:token",
    "inviteByLink": "invite/:token",
}

# The server's route a mail client posts to, to turn a person's notifications email off in one click (RFC 8058).
UNSUBSCRIBE_ROUTE = "/api/email-off/{link}"


def address_of(tool_address: str, page: str, **values: str) -> str:
    """Return the address of a page of `PAGES` at the tool's address, each `:name` of its path filled from `values`."""
    path = re.sub(r":(\w+)", lambda name: values[name.group(1)], PAGES[page])
    return f"{tool_address}/{path}"
