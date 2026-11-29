"""main — FastAPI 应用工厂 + lifespan 装配."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from .config import AlgoHubConfig, load_config
from .platform import Platform
from .routers import (artifacts, catalog, flow, hosts, plans, skills, tasks,
                      uploads)


def create_app(cfg: AlgoHubConfig | None = None,
               config_path: str | Path | None = None) -> FastAPI:
    if cfg is None:
        cfg = load_config(config_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        plat = Platform(cfg)
        plat.load_adapters()
        app.state.platform = plat
        yield
        plat.close()

    app = FastAPI(title="AlgoHub", version=__import__("algohub").__version__,
                  lifespan=lifespan)
    for r in (catalog.router, uploads.router, plans.router, tasks.router,
              artifacts.router, flow.router, hosts.router, skills.router):
        app.include_router(r)
    return app


def main() -> None:  # py -m algohub
    import argparse

    import uvicorn

    parser = argparse.ArgumentParser(description="AlgoHub 算法中台")
    parser.add_argument("-c", "--config", default=None,
                        help="algohub.yaml 路径 (缺省用内置默认)")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()

    cfg = load_config(args.config)
    host = args.host or cfg.host
    port = args.port or cfg.port
    app = create_app(cfg)
    print(f"AlgoHub → http://{host}:{port}/docs  (data_dir={cfg.data_dir})")
    uvicorn.run(app, host=host, port=port, log_level="info")
