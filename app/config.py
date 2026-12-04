"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_ENV: str = "development"
    DATABASE_URL: str | None = None

    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = "password"
    MYSQL_DATABASE: str = "healthflow"

    MILVUS_HOST: str = "localhost"
    MILVUS_PORT: int = 19530

    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"

    VLLM_HOST: str = "localhost"
    VLLM_PORT: int = 8000
    VLLM_MODEL: str = "qwen-vl-plus"
    VLLM_API_BASE: str = ""
    VLLM_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    OPENAI_RESPONSES_URL: str = ""

    ADVISOR_LLM_API_BASE: str = ""
    ADVISOR_LLM_API_KEY: str = ""
    ADVISOR_LLM_MODEL: str = ""
    ADVISOR_MODEL_LABEL: str = ""
    ADVISOR_LLM_TIMEOUT_SECONDS: float = 25.0
    ADVISOR_MALL_PUBLIC_BASE_URL: str = ""
    ADVISOR_MALL_PUBLIC_TENANT_ID: str = ""
    ADVISOR_MALL_PUBLIC_GOODS_PATH: str = "/mallapi/goodsspu/page"
    ADVISOR_MALL_SPU_MAP: str = ""
    ADVISOR_MALL_SPU_MAP_PATH: str = ""
    # 视觉抽取的**输出**预算。报告页要逐行转录观测项、每项还带 bbox 与原文片段，
    # 一页的 JSON 轻松上 4k token。8192 会把输出截断在 JSON 中间——解析失败后
    # 报的是「VLM 未返回 JSON」，看起来像模型不配合，实际是预算不够。
    #
    # 用推理模型时这个值还要更高：它们先输出一段 reasoning 再给正文，**两者共用
    # 这一个预算**。实测（deepseek-v4.1-flash，单页检验单）8192 被 reasoning 吃光，
    # 16384 才够。上限不是免费的——它同时是失控请求的成本上限——所以做成配置项，
    # 由部署方按所用模型定。
    REPORT_EXTRACTION_MAX_TOKENS: int = 16384

    MINIMAX_API_KEY: str = ""
    MINIMAX_MODEL: str = "MiniMax-M2.7"
    EMBEDDING_MODEL: str = "BAAI/bge-large-zh-v1.5"
    EMBEDDING_OFFLINE: bool = True

    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8080
    # 跨源放行的源**只来自配置**（ADR 0026）。生产里它是商城 H5 的源，一个逗号分隔的
    # 白名单；开发里是本地 Vite 的两个端口。写死在代码里的源没法随商城域名调整，而
    # 这个列表一旦配宽，多出来的每个源都是一个能带令牌访问患者报告的页面。
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    ROUTER_CONFIDENCE_THRESHOLD: float = 0.55
    MAX_RECURSION: int = 3
    # 健康数据同意的**当前要求的文本版本**（GLOSSARY.md 的「健康数据同意」）。
    # 患者表的是对某一版文本的态度，版本一变，此前的表态不再有效、须重新征求。
    # 它必须由配置给出而不是写死在代码里：法务定稿时改的是这里，不是一次发布。
    # 两项分开是刻意的 —— 改「报告解读」的文本不该顺带作废患者对「商品推荐」的表态。
    # 开发阶段用草稿版本号（PRD 的发布闸门：正式文本由法务定稿后替换）。
    CONSENT_REPORT_INTERPRETATION_VERSION: str = "draft-2026-10-27"
    CONSENT_PRODUCT_RECOMMENDATION_VERSION: str = "draft-2026-10-27"

    MAX_UPLOAD_BYTES: int = 20 * 1024 * 1024
    MAX_UPLOAD_TOTAL_BYTES: int = 50 * 1024 * 1024
    MAX_UPLOAD_FILES: int = 20
    REPORT_PARSE_WORKERS: int = 4
    REPORT_PARSE_TIMEOUT_SECONDS: float = 180.0
    REPORT_JOB_STALE_SECONDS: float = 1200.0
    REPORT_JOB_MAX_ATTEMPTS: int = 3
    REPORT_FILES_DIR: str = "data/report-files"

    GENESIS_EVIDENCE_API_URL: str = "http://127.0.0.1:8125/api/evidence/matches"
    GENESIS_EVIDENCE_METRICS_URL: str = ""
    GENESIS_EVIDENCE_API_KEY: str = ""
    GENESIS_EVIDENCE_TIMEOUT_SECONDS: float = 30.0

    # 商城第三方只读商品端点（genesis-evidence #167）。密钥只从环境注入，不进仓库；
    # 缺任一项即视为未配置，读取商品时降级为"暂无推荐"而不是发出无效请求。
    MALL_WEBAPI_BASE_URL: str = ""
    MALL_WEBAPI_GOODS_PATH: str = "/mallapi/webapi/goods/read"
    # 按 (标签名, 取值) 取货走商城**已有的** C 端接口，它自己做了可售性过滤。
    # 与只读端点各管一条路径：无标签时用前者，有标签时用这条。
    MALL_WEBAPI_LABELS_PATH: str = "/mallapi/goodsspu/getGoodsByLabels"
    MALL_WEBAPI_APP_ID: str = ""
    MALL_WEBAPI_APP_SECRET: str = ""
    MALL_WEBAPI_TENANT_ID: str = ""
    MALL_WEBAPI_TIMEOUT_SECONDS: float = 10.0
    MALL_WEBAPI_PAGE_SIZE: int = 100

    # 商城签发的登录票据（genesis-evidence #168 签发、#171 验签）。
    # 公钥由商城侧离线交付；两项任一缺失都视为未配置，服务**拒绝启动**——
    # 一个"验不了签但照常放行"的配置比没有这道门更危险，因为它看起来是有的。
    MALL_TICKET_PUBLIC_KEY_PATH: str = ""
    MALL_TICKET_AUDIENCE: str = ""
    # 验签方强制的票据寿命上限。票面约定 120 秒，这里默认 10 分钟——比约定宽，
    # 正常票据永远撞不到，但 `exp` 在三年后的票据会被拒。
    MALL_TICKET_MAX_TTL_SECONDS: int = 600
    # 加购深链（genesis-evidence #175）。前台地址与入口路径在部署时确定；
    # 契约只定了 H5 内部的详情页路由名，外层前缀是部署事实，本仓不猜。
    MALL_STOREFRONT_BASE_URL: str = ""
    MALL_STOREFRONT_CART_PATH: str = ""
    MALL_DEEP_LINK_SECRET: str = ""

    SERVE_FRONTEND: bool = False
    FRONTEND_DIST: str = "frontend/dist"
    # Basic Auth is an optional operator compatibility gate, not the patient login.
    HEALTHFLOW_BASIC_AUTH_ENABLED: bool | None = None
    HEALTHFLOW_BASIC_USER: str = "healthflow"
    HEALTHFLOW_BASIC_PASSWORD: str = ""
    REPORT_ACCOUNT_REQUIRED: bool | None = None
    AUTH_COOKIE_SECURE: bool | None = None

    # 本进程加载的那份 env 文件在磁盘上的位置，**由 unit 显式声明**（unit 里同时有
    # `EnvironmentFile=` 与本变量）。用途只有一个：/ready 比对「已加载的配置是否仍等于
    # 磁盘」，见 app/config_freshness.py。
    #
    # 为什么不让应用去读 unit 的 `EnvironmentFile=` 行：那要在进程内解析 unit 文本，脆且绕；
    # 显式变量是另一个由 unit 声明的真值，且**未设置时**能如实回答 unknown，而不是伪造
    # 一个「大概是这个路径」的猜测 —— 猜错方向会让过期检测静默失效（#201）。
    HEALTHFLOW_ENV_FILE: str = ""

    @property
    def mysql_url(self) -> str:
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}@"
            f"{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )

    @property
    def database_url(self) -> str:
        """Use SQLite for development; production can set DATABASE_URL."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        if self.APP_ENV.lower() in {"prod", "production"}:
            return self.mysql_url
        return "sqlite:///./data/healthflow.db"

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def llm_api_base(self) -> str:
        if self.VLLM_API_BASE.strip():
            return self.VLLM_API_BASE.rstrip("/")
        if self.OPENAI_RESPONSES_URL.strip():
            return self.OPENAI_RESPONSES_URL.rstrip("/").removesuffix("/responses")
        return f"http://{self.VLLM_HOST}:{self.VLLM_PORT}/v1"

    @property
    def mall_ticket_configured(self) -> bool:
        """公钥路径与受众都配齐才算配置。缺一即未配置（服务应拒绝启动）。"""
        return bool(self.MALL_TICKET_PUBLIC_KEY_PATH.strip() and self.MALL_TICKET_AUDIENCE.strip())

    def mall_deep_link_configured(self) -> bool:
        """三项齐备才认为深链可用；缺任一项即拒绝构造链接，不发注定被拒的 URL。"""
        return bool(
            self.MALL_STOREFRONT_BASE_URL.strip()
            and self.MALL_STOREFRONT_CART_PATH.strip()
            and self.MALL_DEEP_LINK_SECRET.strip()
        )

    @property
    def mall_webapi_configured(self) -> bool:
        """All four mall read settings present; anything less stays unconfigured."""
        return all(
            value.strip()
            for value in (
                self.MALL_WEBAPI_BASE_URL,
                self.MALL_WEBAPI_APP_ID,
                self.MALL_WEBAPI_APP_SECRET,
                self.MALL_WEBAPI_TENANT_ID,
            )
        )

    @property
    def llm_api_key(self) -> str:
        return self.VLLM_API_KEY or self.OPENAI_API_KEY or "EMPTY"

    @property
    def report_account_required(self) -> bool:
        if self.REPORT_ACCOUNT_REQUIRED is not None:
            return self.REPORT_ACCOUNT_REQUIRED
        return self.APP_ENV.casefold() in {"prod", "production"}

    @property
    def basic_auth_enabled(self) -> bool:
        """Basic Auth is only an explicit operator compatibility gate."""
        if self.HEALTHFLOW_BASIC_AUTH_ENABLED is not None:
            return self.HEALTHFLOW_BASIC_AUTH_ENABLED
        return False

    @property
    def auth_cookie_secure(self) -> bool:
        if self.AUTH_COOKIE_SECURE is not None:
            return self.AUTH_COOKIE_SECURE
        return self.APP_ENV.casefold() in {"prod", "production"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
