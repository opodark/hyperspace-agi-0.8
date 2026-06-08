from fastapi import Header, HTTPException, status
from hyperspace_node.infrastructure.settings import Settings
settings = Settings()
async def require_api_key(authorization: str | None = Header(default=None)) -> None:
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='missing bearer token')
    if authorization.replace('Bearer ', '', 1) != settings.api_key: raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='invalid api key')
