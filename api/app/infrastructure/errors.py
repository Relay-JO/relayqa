"""The rejection message catalog.

Every rejection has a fixed code and an English and Arabic text, here alone; the engines raise the code, not the text.
The router translates DomainError into an HTTP response of always the same shape, {"code", "message", "params"}, with
the text in the request's language (Accept-Language, English by default). The code and the params never change with the
language: a param that names a value carries its code, not its name. `require_code` refuses a code that its lookup
table lacks.
"""
from sqlalchemy.orm import Session

from app.infrastructure.assembly import Assembled
from app.infrastructure.i18n import LIST_SEPARATORS, label, parse_lang

# Code -> (HTTP status, English text, Arabic text): two templates filled from params. The rows here are the shared ones
# and those of the modules not yet in a package of their own; a module's package adds its own (`app/<module>/copy.py`).
ERROR_CATALOG = Assembled("ERROR_CATALOG", {
    "NOT_FOUND": (404, "Not found",
                       "غير موجود"),
    "SERVER_BUSY": (503, "The server is busy: try again in a moment",
                         "الخادم مشغول: حاول بعد قليل"),
    "REQUEST_LIMIT_REACHED": (429, "Too many requests. Try again in {seconds} seconds",
                                   "طلبات كثيرة. حاول بعد {seconds} ثانية"),
    "REQUEST_TOO_LARGE": (413, "What you sent is larger than {megabytes} MB",
                               "ما أرسلته أكبر من {megabytes} ميغابايت"),
    "INPUT_INVALID": (422, "Invalid input: {fields}",
                           "مدخلات غير صالحة: {fields}"),
    "REQUEST_UNREADABLE": (400, "The server could not read what you sent",
                                "تعذّر على الخادم قراءة ما أرسلته"),
    "METHOD_NOT_ALLOWED": (405, "This address does not take this kind of request",
                                "هذا العنوان لا يقبل هذا النوع من الطلبات"),
    "REPEAT_KEY_REUSED": (409, "This repeat key was sent with another request: send a new key for a new write",
                               "مفتاح التكرار هذا أُرسل مع كتابة أخرى: أرسل مفتاحًا جديدًا لكل كتابة جديدة"),
    "EMAIL_INVALID": (422, "This is not an email address",
                           "هذا ليس عنوان بريد"),
    "SIGN_IN_REQUIRED": (401, "Sign in first",
                              "ادخل إلى حسابك أولاً"),
    "ORIGIN_MISMATCH": (403, "This request came from another site",
                             "هذا الطلب جاء من موقع آخر"),
    "AGENT_USES_MCP": (403, "An agent reaches the tool through its MCP door at /mcp, never through /api: connect your "
                            "MCP client there with the same token",
                       "الوكيل يصل إلى الأداة من باب MCP على ‎/mcp‎، لا من ‎/api‎: صِل عميل MCP هناك بالرمز نفسه"),
    "ADMIN_ONLY": (403, "Only the tool's admin may do this",
                        "هذا لمدير الأداة وحده"),
    "PERMISSION_DENIED": (403, "To {command} you need one of these roles in this project: {roles}",
                               "{command} يحتاج أحد هذه الأدوار في هذا المشروع: {roles}"),
    "PERMISSION_DENIED_RELATION": (403, "To {command} you need one of these roles in this project: {roles}, or to be "
                                        "{relations}",
                                        "{command} يحتاج أحد هذه الأدوار في هذا المشروع: {roles}، أو أن تكون {relations}"),
    "AGENT_NOT_ALLOWED": (403, "An agent may not {command}",
                               "الوكيل لا يفعل ما يلي: {command}"),
    "AGENT_ONLY": (403, "Only an agent may {command}: a person opens My tasks",
                   "الوكيل وحده يفعل ما يلي: {command}، والشخص يفتح مهامي"),
    "RESULT_VALUE_UNKNOWN": (422, "Unknown result \"{result}\"",
                                "النتيجة «{result}» غير معروفة"),
    "SEVERITY_UNKNOWN": (422, "Unknown severity \"{severity}\"",
                              "الخطورة «{severity}» غير معروفة"),
    "PRIORITY_UNKNOWN": (422, "Unknown priority \"{priority}\"",
                              "الأولوية «{priority}» غير معروفة"),
    "ATTACHMENT_NOT_FOUND": (404, "Attachment {attachment_id} does not exist",
                                  "المرفق {attachment_id} غير موجود"),
    "ATTACHMENT_TYPE": (415, "File type not accepted; images only (PNG · JPG · WEBP · GIF)",
                             "نوع الملف غير مقبول؛ الصور فقط (PNG · JPG · WEBP · GIF)"),
    "ATTACHMENT_TOO_LARGE": (413, "The attachment is larger than {megabytes} MB",
                                  "المرفق أكبر من {megabytes} ميغابايت"),
    "ATTACHMENT_EMPTY": (422, "The file is empty",
                              "الملف فارغ"),
})

# Params that carry a value code shown by its name in the request's language: {rejection code: {param: table in
# i18n.LABELS}}. The rows here are the shared ones and those of the modules not yet in a package of their own; a
# module's package adds its own.
LABELLED_PARAMS = Assembled("LABELLED_PARAMS", {
    "RESULT_BETTER_THAN_STEP": {"step_result": "result_values"},
    "PERMISSION_DENIED": {"command": "commands", "roles": "roles"},
    "PERMISSION_DENIED_RELATION": {"command": "commands", "roles": "roles", "relations": "relations"},
    "AGENT_NOT_ALLOWED": {"command": "commands"},
    "AGENT_ONLY": {"command": "commands"},
})


class DomainError(Exception):
    """A named rejection from an engine: the code comes from the catalog, and the params fill its text."""
    def __init__(self, error_code: str, /, **params):
        """Check that the code is in the catalog.

        Raises:
            KeyError: when the code is not in ERROR_CATALOG.
        """
        if error_code not in ERROR_CATALOG:
            raise KeyError(f"error code not in catalog: {error_code}")
        super().__init__(error_code)
        self.code = error_code
        self.params = params

    @property
    def status(self) -> int:
        """Return the HTTP status of the code."""
        return ERROR_CATALOG[self.code][0]

    def message(self, lang: str) -> str:
        """Return the text in a language, with the template filled.

        A value code becomes its name, and a list is joined with the language's separator.
        """
        template = ERROR_CATALOG[self.code][2 if lang == "ar" else 1]
        tables = LABELLED_PARAMS.get(self.code, {})
        values = {}
        for name, value in self.params.items():
            if name in tables and isinstance(value, list):
                value = LIST_SEPARATORS[lang].join(label(tables[name], v, lang) for v in value)
            elif name in tables:
                value = label(tables[name], value, lang)
            elif isinstance(value, list):
                value = LIST_SEPARATORS[lang].join(str(v) for v in value)
            values[name] = value
        return template.format(**values)

    def answer(self, accept_language: str | None) -> dict:
        """Return the HTTP answer every entry gives this refusal, as a JSON response's arguments, in the request's language.

        Its status, and a body of its code, text and params; the request limit's refusal also carries `Retry-After`, its
        seconds. An entry wraps it (`JSONResponse(**refused.answer(...))`): the logic under the entries imports no web
        framework.
        """
        headers = {"Retry-After": str(self.params["seconds"])} if self.code == "REQUEST_LIMIT_REACHED" else {}
        return {"status_code": self.status, "headers": headers, "content": {
            "code": self.code, "message": self.message(parse_lang(accept_language)), "params": self.params}}


def require_code(session: Session, model, code: str, error: str, param: str) -> None:
    """Check that the code exists in a lookup table.

    Raises:
        DomainError: the named error code, with the param name, when the code is not in the table.
    """
    if session.get(model, code) is None:
        raise DomainError(error, **{param: code})
