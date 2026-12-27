"""Artilus — AI for Art and Education: FastAPI app 组装 + 入口。

启动:  cd Portal/backend && uvicorn app.main:app --port 8760
访问:  http://127.0.0.1:8760      (开发期前端走 Vite 5175 + proxy)

SPA history fallback: 前端使用 vue-router history 模式, 深链接
(/projects /project/x /demo/x) 直刷须回 index.html。做法:
  - /assets 挂 StaticFiles (dist 构建产物)
  - 未匹配的 GET 且非 /api|/media|/pdf 前缀、非静态文件 → index.html
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .routers import artilus, content, dotart, health, market, media, video

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("portal")

# 保留给 API 与媒体的前缀 (fallback 一律不接管)
_RESERVED = ("api/", "media/", "pdf/", "assets/", "artilus/", "docs")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Artilus — AI for Art and Education",
        version="2.0.0",
        description="Artilus 全仓介绍主页: AI for Art and Education 项目/论文元数据 + 本地媒体直供 (缺失优雅降级)",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(artilus.router)
    app.include_router(market.router)
    app.include_router(content.router)
    app.include_router(media.router)
    app.include_router(video.router)
    app.include_router(dotart.router)

    dist = config.DIST_DIR
    index_html = dist / "index.html"
    has_dist = dist.is_dir() and index_html.is_file()

    @app.get("/", include_in_schema=False)
    def root():
        if has_dist:
            return FileResponse(index_html)
        return {
            "app": "Portal",
            "version": "2.0.0",
            "docs": "/docs",
            "hint": "前端开发: cd Portal/frontend && npm run dev (Vite 5175)",
        }

    if has_dist:
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")
        public_artilus = dist / "artilus"
        if public_artilus.is_dir():
            # Keep curated artwork/models separate from the SPA history fallback.
            app.mount("/artilus", StaticFiles(directory=str(public_artilus)), name="artilus")
        logger.info("前端静态托管: %s", dist)

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str):
            # API/媒体前缀与静态文件请求不接管 (它们有自己的 404 语义)
            if any(full_path == p.rstrip("/") or full_path.startswith(p) for p in _RESERVED):
                raise HTTPException(status_code=404, detail="not found")
            if "." in full_path.rsplit("/", 1)[-1]:
                # 看起来是文件名但没命中 → 404, 不回 HTML
                raise HTTPException(status_code=404, detail="not found")
            return FileResponse(index_html)

    return app


app = create_app()


def main() -> None:  # pragma: no cover
    import uvicorn
    uvicorn.run(app, host=config.HOST, port=config.PORT)


if __name__ == "__main__":  # pragma: no cover
    main()
