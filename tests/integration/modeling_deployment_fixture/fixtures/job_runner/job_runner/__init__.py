"""Small synchronous Job Runner used as a modeling source fixture."""


class JobError(Exception):
    """A stable command diagnostic with a human-readable explanation."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message

    def as_dict(self):
        return {"code": self.code, "message": self.message}
