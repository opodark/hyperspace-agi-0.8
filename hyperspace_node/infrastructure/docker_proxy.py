import httpx
class DockerProxyClient:
    def __init__(self, base_url: str) -> None: self.http = httpx.AsyncClient(base_url=base_url, timeout=60.0)
    async def ping(self) -> bool:
        r = await self.http.get('/_ping'); return r.status_code == 200 and r.text == 'OK'
    async def create_container(self, payload: dict, name: str) -> str:
        r = await self.http.post(f'/containers/create?name={name}', json=payload); r.raise_for_status(); return r.json()['Id']
    async def start_container(self, container_id: str) -> None:
        r = await self.http.post(f'/containers/{container_id}/start'); r.raise_for_status()
    async def delete_container(self, container_id: str, force: bool = True) -> None:
        r = await self.http.delete(f'/containers/{container_id}?force={str(force).lower()}'); r.raise_for_status()
    async def aclose(self): await self.http.aclose()
