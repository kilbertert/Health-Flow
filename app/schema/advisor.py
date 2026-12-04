"""商品顾问：商品资料与商城实时字段分开出域。"""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

MallStatus = Literal["linked", "empty", "unconfigured", "unavailable"]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class AdvisorProductResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    name: str
    short_name: str
    source_kind: Literal["carecon_catalog", "mall_live"] = "carecon_catalog"
    brand: str | None = None
    origin: str | None = None
    specification: str | None = None
    shelf_life: str | None = None
    usage: str | None = None
    direction: str | None = None
    scenarios: tuple[str, ...] = ()
    ingredients: tuple[str, ...] = ()
    source_claims: tuple[str, ...] = ()
    contraindications: str | None = None
    source_discrepancy_notes: tuple[str, ...] = ()
    mall_aliases: tuple[str, ...] = ()
    mall_linked: bool = False
    mall_spu_id: str | None = None
    mall_name: str | None = None
    detail_path: str | None = None
    price_down: Decimal | None = None
    price_up: Decimal | None = None
    image: str | None = None
    stock: int | None = None


class AdvisorCatalogResponse(BaseModel):
    brand_title: str = "CARECON"
    assistant_title: str = "营养选购助手"
    model_label: str = "商品资料检索"
    disclaimer: str = "回复供选购参考，不构成医疗诊断或治疗建议，请勿输入个人信息。"
    quick_prompts: list[str] = Field(default_factory=list)
    products: list[AdvisorProductResponse]
    mall_status: MallStatus


class AdvisorHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: Message


class AdvisorChatRequest(BaseModel):
    message: Message
    history: list[AdvisorHistoryMessage] = Field(default_factory=list, max_length=12)
    product_key: Message | None = None


class AdvisorChatResponse(BaseModel):
    reply: str
    model_label: str
    source_mode: Literal["llm", "catalog_fallback"]
    attribution: str
    disclaimer: str
    mall_status: MallStatus
    recommended_products: list[AdvisorProductResponse]
    follow_up_questions: list[str]
