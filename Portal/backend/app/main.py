"""Portal — AIforEducation 数字艺术长廊: FastAPI app 组装 + 入口。

启动:  cd Portal/backend && uvicorn app.main:app --port 8760
访问:  http://127.0.0.1:8760      (开发期前端走 Vite 5175 + proxy)
"""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .routers import router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("portal")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Portal — AIforEducation",
        version="0.1.0",
        description="全仓介绍主页: 项目/论文元数据 + 本地媒体直供 (缺失优雅降级)",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.get("/")
    def root():
        if config.DIST_DIR.is_dir():
            from fastapi.responses import RedirectResponse
            return RedirectResponse(url="/index.html")
        return {
            "app": "Portal",
            "version": "0.1.0",
            "docs": "/docs",
            "hint": "前端开发: cd Portal/frontend && npm run dev (Vite 5175)",
        }

    # 前端构建产物 (npm run build 后自动托管, 单进程交付)
    if config.DIST_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(config.DIST_DIR), html=True), name="dist")
        logger.info("前端静态托管: %s", config.DIST_DIR)

    return app


app = create_app()


def main() -> None:  # pragma: no cover
    import uvicorn
    uvicorn.run(app, host=config.HOST, port=config.PORT)


if __name__ == "__main__":  # pragma: no cover
    main()
