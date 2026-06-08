import httpx


class OllamaClient:
    def __init__(self, base_url: str) -> None:
        self.http = httpx.AsyncClient(base_url=base_url, timeout=300.0)

    async def healthy(self) -> bool:
        try:
            r = await self.http.get("/api/tags")
            return r.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        r = await self.http.get("/api/tags")
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", [])]

    async def chat(self, model: str, messages: list[dict], stream: bool = False) -> dict:
        r = await self.http.post(
            "/v1/chat/completions",
            json={
                "model": model,
                "messages": messages,
                "stream": stream,
            },
        )
        r.raise_for_status()
        return r.json()

    async def aclose(self):
        await self.http.aclose()