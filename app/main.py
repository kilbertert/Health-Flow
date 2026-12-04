"""FastAPI entry point for HealthFlow."""

import base64
import binascii
import hmac
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import ACCESS_REASON_HEADER
from app.config import get_settings
from app.config_freshness import (
    FRESHNESS_STALE,
    config_freshness,
    process_started_at,
)
from app.data.mysql_client import get_mysql_client
from app.service.report_ownership import UNOWNED_SENTINEL, report_owner_kind
from app.service.tickets import TicketError, build_verifier


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动期先确认票据验签器可用。**未配置即拒绝启动**：一个「验不了签但照常放行」
    # 的服务比没有这道门更危险，因为它看起来是有的。这里刻意不做「配不上就先不用」
    # 的降级——那会把这个决定从部署者手里拿走。
    try:
        app.state.ticket_verifier = build_verifier()
    except TicketError as exc:
        raise RuntimeError(f"票据验签未就绪，拒绝启动：{exc}") from exc
    database = get_mysql_client()
    try:
        database.create_tables()
        yield
    finally:
        database.close()


app = FastAPI(
    title="HealthFlow 医疗辅助系统",
    description="面向体检报告理解、证据检索和安全问答的医疗辅助系统。不能替代医生。",
    version="0.1.0",
    lifespan=lifespan,
)
# 跨源只按**最小面**放行（ADR 0026）。三处都是刻意的：
#
# - `allow_credentials=False`：跨源请求**不带凭据**。会话令牌由商城 H5 显式放进
#   `Authorization`，浏览器不替它自动带 Cookie。带凭据的跨源等于把「白名单配错」的
#   后果从「多一个能读令牌的页面」放大成「多一个浏览器会自动附上会话的页面」。
# - `allow_headers` 显式列出，不再用 `*`：实际需要的只有这两个。`*` 让任何新加的
#   自定义头自动获得放行，也就让「这个头该不该跨源」这个问题无人再问。
# - 暴露 `X-Report-Access-Reason`：不暴露的话跨源的前端读不到那个响应头，「会话失效」
#   与「报告不存在」就无法区分，ADR 0018 建立的具名归因会退回猜文本。
# - `allow_methods` 列的是实际用到的方法集：PUT 是生活问卷保存的动词，少了它浏览器
#   预检直接拦截（同域部署测不出来，只有真实跨源才暴露）。
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=[ACCESS_REASON_HEADER],
)


def _valid_basic_auth(authorization: str, username: str, password: str) -> bool:
    if not password:
        return False
    scheme, _, token = authorization.partition(" ")
    if scheme.casefold() != "basic" or not token:
        return False
    try:
        supplied = base64.b64decode(token, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return False
    supplied_user, separator, supplied_password = supplied.partition(":")
    return bool(
        separator and hmac.compare_digest(supplied_user, username) and hmac.compare_digest(supplied_password, password)
    )


@app.middleware("http")
async def basic_auth(request: Request, call_next):
    settings = get_settings()
    auth_configured = bool(settings.HEALTHFLOW_BASIC_USER.strip() and settings.HEALTHFLOW_BASIC_PASSWORD.strip())
    request.state.owner_id = UNOWNED_SENTINEL
    auth_required = bool(settings.basic_auth_enabled and auth_configured)
    if (
        request.url.path not in {"/health", "/ready"}
        and auth_required
        and not _valid_basic_auth(
            request.headers.get("authorization", ""),
            settings.HEALTHFLOW_BASIC_USER,
            settings.HEALTHFLOW_BASIC_PASSWORD,
        )
    ):
        return PlainTextResponse(
            "Unauthorized",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="HealthFlow", charset="UTF-8"'},
        )
    if auth_required:
        request.state.owner_id = settings.HEALTHFLOW_BASIC_USER
    return await call_next(request)


@app.get("/health")
async def health_check():
    settings = get_settings()
    return {
        "status": "healthy",
        "version": "0.1.0",
        "service": "healthflow-python",
        "database": settings.database_url.split(":", 1)[0],
    }


@app.get("/ready")
async def readiness_check():
    settings = get_settings()
    database = get_mysql_client()
    db_ok = False
    try:
        with database.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        db_ok = True
    except SQLAlchemyError:
        db_ok = False

    evidence_configured = bool(
        settings.GENESIS_EVIDENCE_API_URL.strip() and len(settings.GENESIS_EVIDENCE_API_KEY.strip()) >= 24
    )
    provider_configured = bool(
        (settings.VLLM_API_KEY.strip() or settings.OPENAI_API_KEY.strip())
        and settings.llm_api_base.strip()
        and settings.VLLM_MODEL.strip()
    )
    basic_auth_configured = bool(
        settings.basic_auth_enabled
        and settings.HEALTHFLOW_BASIC_USER.strip()
        and settings.HEALTHFLOW_BASIC_PASSWORD.strip()
    )
    report_owner = report_owner_kind(
        account_required=settings.report_account_required,
        operator_configured=basic_auth_configured,
    )
    # 商城配置缺失在**开发环境合法**（推荐区块安静地不出现），但在生产是配置事故：
    # 一个上线了的部署不该把"货架永远是空的"当作正常。所以按环境区分，而不是一律
    # degraded——否则一个刻意不接商城的开发部署会永远报 degraded，真故障被淹没。
    #
    # 这里**不做商城连通性探测**。readiness 是廉价、本地的信号，把第三方拉进来会让
    # 商城的一次抖动把本服务摘出负载均衡——而它只影响一个装饰性区块，报告解读不受影响。
    # 「配置了但商城当前不可达」由 recommendation 端点如实返回的 `mall_unavailable`
    # 与日志表达，那是按需观测，不是每次探针都去打一遍别人的服务。
    configured = settings.mall_webapi_configured
    production = settings.APP_ENV.casefold() in {"prod", "production"}
    mall_status = "configured" if configured else ("unconfigured" if not production else "missing")

    # `report_provider: configured` 只说明键**存在**。它对**不可用**的键一无所知，
    # 也对「这份键比磁盘上的旧」一无所知 —— 2026-10-10 的事故里，本进程一直报 configured，
    # 而报告在全部失败（#201）。所以再加一个「已加载的配置是否仍等于磁盘」的信号。
    #
    # 它不替代机制：让读者必然重读的是 unit 上的 PartOf= 与 .path 监听。这里只是让
    # **机制失效**时可见（restart 失败、或操作者手停了服务）。
    #
    # 只有 `stale` 降级，`unknown` 不降级 —— 这条区别是刻意的：`stale` 是一个**正向观测到
    # 的事实**（文件比进程新），而 `unknown` 只是「我这里没被告知是哪份文件」。把 unknown
    # 也当警报会产生一个部署顺序陷阱：unit 的安装是 PR 合并之后的操作者步骤，而合并就会
    # 触发部署 —— 若 unknown 降级，那次部署会因为自检失败而回滚，于是「装 unit 之前先别
    # 合并」成了一条没人写下来的规则。反过来，stale 检测不依赖 .path 是否装好：文件一动就
    # 会被看出来，所以 unknown 不需要当警报。
    freshness, config_changed_at = config_freshness(settings.HEALTHFLOW_ENV_FILE)
    started = process_started_at()
    core_ready = db_ok and evidence_configured and provider_configured
    degraded = not core_ready or mall_status == "missing" or freshness == FRESHNESS_STALE
    return {
        "status": "degraded" if degraded else "ready",
        "database": "ok" if db_ok else "unavailable",
        "evidence_service": "configured" if evidence_configured else "unconfigured",
        "mall_goods": mall_status,
        "report_provider": "configured" if provider_configured else "unconfigured",
        "report_owner": report_owner,
        "account_auth": "required" if settings.report_account_required else "optional",
        "report_model": settings.VLLM_MODEL if provider_configured else "unconfigured",
        "config_freshness": freshness,
        "config_file_changed_at": config_changed_at.isoformat() if config_changed_at else None,
        "process_started_at": started.isoformat() if started else None,
    }


from app.api import advisor, auth, report

app.include_router(advisor.router, prefix="/api/advisor", tags=["Advisor"])
app.include_router(auth.router, prefix="/api/auth", tags=["Account"])
app.include_router(report.router, prefix="/api/health", tags=["Report"])

settings = get_settings()
if settings.SERVE_FRONTEND:
    frontend_dist = Path(settings.FRONTEND_DIST).expanduser().resolve()
    if not (frontend_dist / "index.html").is_file():
        raise RuntimeError(f"frontend build not found: {frontend_dist}")
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
else:

    @app.get("/")
    async def root():
        return {
            "name": "HealthFlow Medical Assistant",
            "message": "HealthFlow Medical Assistant API",
            "version": "0.1.0",
            "scope": "medical-assistance-only",
            "docs": "/docs",
        }
