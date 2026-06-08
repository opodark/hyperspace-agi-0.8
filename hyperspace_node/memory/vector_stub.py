class VectorMemoryAdapter:
    async def embed(self, text: str) -> list[float]: return [float(len(text.split())), float(len(text))]
