from __future__ import annotations
from collections import defaultdict
from hyperspace_node.domain.models import ChatMessage
class SessionManager:
    def __init__(self) -> None: self._messages: dict[str, list[ChatMessage]] = defaultdict(list)
    async def append_messages(self, session_id: str, messages: list[ChatMessage]) -> None: self._messages[session_id].extend(messages)
    async def get_messages(self, session_id: str) -> list[ChatMessage]: return list(self._messages.get(session_id, []))
