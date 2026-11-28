"""FastAPI app của Harness Agent Call Center (bước 17).

Chạy máy chủ (từ thư mục Code/, MỘT worker — pipeline, khóa lượt và kho phiên nằm trong tiến trình):
    uvicorn api.app:app --host 127.0.0.1 --port 8000
Tài liệu tương tác: http://127.0.0.1:8000/docs . Biến môi trường: IDLE_TIMEOUT_S (mặc định 1800, bộ quét nền chốt cuộc bỏ dở), API_TRACE_FILE (mặc định runs/api_session.jsonl).
"""
import asyncio
import os
import tempfile
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from monitoring.metrics import Registry

from .customer_routes import router as customer_router
from .customer_store import CustomerPortalStore
from .incident_routes import router as incident_router
from .call_routes import router as call_router
from .channel_routes import domain_router as channel_domain_router, router as channel_router
from .routes import router
from .sessions import SessionStore
from .staff_routes import router as staff_router, seed_demo_accounts


def _build_pipeline():
    from pipeline import CallCenterHarnessPipeline
    p = CallCenterHarnessPipeline(trace_file=os.environ.get("API_TRACE_FILE") or "runs/api_session.jsonl")
    cap = (os.environ.get("API_MAX_COST_VND") or "").strip()
    if cap:                                                          # trần chi phí cứng cho cả máy chủ (demo): client kiểm trước MỖI lần gọi API
        p.llm_client.cost_tracker.set_hard_cap(float(cap))
    p.start_idle_sweeper(idle_seconds=float(os.environ.get("IDLE_TIMEOUT_S") or 1800))
    return p


def create_app(pipeline=None, customer_db_path=None, kg_paths=None) -> FastAPI:
    """`pipeline=None` → dựng pipeline thật lúc khởi động (và đóng lúc tắt); truyền pipeline vào (test) → API dùng nó và không đóng hộ."""
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        owned = app.state.pipeline is None
        if owned:
            app.state.pipeline = await asyncio.to_thread(_build_pipeline)     # dựng pipeline mở tiến trình MCP — không chạy trên vòng lặp sự kiện
            seed_demo_accounts(app.state.customer_store)
            import threading
            from src.channels import tts

            # nạp VieNeu sẵn (~5 s) SAU khi các tiến trình MCP đã chạy, không tranh lúc khởi động
            threading.Thread(target=tts.is_available, name="tts-warmup", daemon=True).start()
        yield
        if owned:
            # cuộc gọi/chat còn mở lúc tắt server = bị ngắt → chốt kiểu timeout để lần sau có Call Brief của cuộc đó
            await asyncio.to_thread(app.state.pipeline.end_all_calls, "timeout")
        app.state.customer_store.close()
        if owned:
            await asyncio.to_thread(app.state.pipeline.close)

    if pipeline is None:                        # máy chủ thật (không phải test tiêm pipeline): log JSON xoay vòng runs/logs/harness.jsonl
        from src.common.json_log import setup_json_log
        setup_json_log()
    app = FastAPI(title="Harness Agent Call Center API", lifespan=lifespan)
    app.state.pipeline = pipeline
    app.state.sessions = SessionStore()
    app.state.metrics = Registry()
    if kg_paths is not None:
        app.state.kg_paths = kg_paths
    elif pipeline is not None:
        # Test tiêm pipeline tách thư mục Knowledge Gap sang temp để không ghi đè data/knowledge_gaps.json hay bo-sung-tri-thuc.md thật
        kg_tmp = tempfile.TemporaryDirectory(prefix="harness_kg_test_", ignore_cleanup_errors=True)
        app.state._kg_tempdir = kg_tmp
        app.state.kg_paths = {
            "gaps_file": os.path.join(kg_tmp.name, "knowledge_gaps.json"),
            "kb_dir": os.path.join(kg_tmp.name, "kb_supplement"),
            "test_dir": os.path.join(kg_tmp.name, "test_kg"),
        }
    # Test tiêm pipeline (không truyền customer_db_path) dùng SQLite in-memory để tránh làm bẩn data/customer_portal.db
    portal_db = customer_db_path if customer_db_path is not None else (":memory:" if pipeline is not None else None)
    app.state.customer_store = CustomerPortalStore(db_path=portal_db)
    if pipeline is None:                                   # server thật (không phải test tiêm pipeline)
        app.state.customer_store.close_stale_calls()
    app.include_router(router)
    app.include_router(customer_router)
    app.include_router(staff_router)
    app.include_router(incident_router)
    app.include_router(channel_router)
    app.include_router(call_router)
    @app.middleware("http")
    async def _no_cache_ui(request: Request, call_next):
        resp = await call_next(request)
        if request.url.path.startswith("/ui/"):
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    ui_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui")      # giao diện bước 18: cùng origin với API nên không cần CORS
    if os.path.isdir(ui_dir):
        app.mount("/ui", StaticFiles(directory=ui_dir, html=True), name="ui")

        @app.get("/", include_in_schema=False)
        def root():
            return RedirectResponse(os.environ.get("DEFAULT_UI_PATH") or "/ui/customer/")

        @app.get("/customer", include_in_schema=False)
        def customer_portal():
            return RedirectResponse("/ui/customer/")

        @app.get("/staff", include_in_schema=False)
        def staff_portal():
            return RedirectResponse("/ui/staff/")

        @app.get("/incident-history", include_in_schema=False)
        def incident_history_portal():
            return RedirectResponse("/ui/incident/")

        @app.get("/incidents", include_in_schema=False)
        def incidents_portal_alias():
            return RedirectResponse("/ui/incident/")
    app.include_router(channel_domain_router)  # sau cùng: route "/{name}" chỉ bắt file zalo_verifier*.html
    return app


def __getattr__(name):
    # `uvicorn api.app:app` vẫn chạy; app (và DB thật) chỉ được dựng khi có người lấy `app`, không phải lúc import (test import không chạm DB)
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
