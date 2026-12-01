"""Stable failures shared by agent operations and their CLI adapter."""


class ToolError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")

    def payload(self) -> dict:
        return {"code": self.code, "detail": self.detail}
