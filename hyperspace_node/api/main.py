from contextlib import asynccontextmanager
from fastapi import FastAPI
from hyperspace_node.api.routes import health, openai, runtime
from hyperspace_node.application.container import AppContainer
from hyperspace_node.infrastructure.settings import Settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    container = AppContainer(Settings())
    app.state.container = container
    await container.start()
    try:
        yield
    finally:
        await container.aclose()

app = FastAPI(title='HyperSpace Demo v5.8 Full', version='0.5.8', lifespan=lifespan)
app.include_router(health.router)
app.include_router(openai.router)
app.include_router(runtime.router)
