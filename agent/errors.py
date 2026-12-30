"""MindTrace-Agent 领域异常定义。"""


class ToolError(Exception):
    """工具执行失败时抛出的结构化异常。

    每个错误都携带 code 与 message，便于验证层区分“工具失败”与“模型解释”。
    """

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}
