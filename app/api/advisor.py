"""独立商品咨询，不读取报告、会话主体或健康数据。"""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Response

from app.schema.advisor import AdvisorCatalogResponse, AdvisorChatRequest, AdvisorChatResponse, AdvisorProductResponse
from app.service import product_advisor
from app.service.product_advisor_i18n import BUNDLES, normalize_locale

router = APIRouter()
LanguageHeader = Annotated[str | None, Header(alias="Accept-Language")]


@router.get("/products", response_model=AdvisorCatalogResponse)
async def products(response: Response, lang: str | None = None, accept_language: LanguageHeader = None):
    response.headers["Vary"] = "Accept-Language"
    return await product_advisor.list_products(lang=lang if lang is not None else accept_language)


@router.get("/products/{product_key:path}", response_model=AdvisorProductResponse)
async def product(
    product_key: str, response: Response, lang: str | None = None, accept_language: LanguageHeader = None,
):
    locale = normalize_locale(lang if lang is not None else accept_language)
    item = await product_advisor.get_product(product_key, lang=locale)
    if item is None:
        raise HTTPException(status_code=404, detail=BUNDLES[locale].not_found, headers={"Vary": "Accept-Language"})
    response.headers["Vary"] = "Accept-Language"
    return item


@router.post("/chat", response_model=AdvisorChatResponse)
async def chat(request: AdvisorChatRequest, accept_language: LanguageHeader = None):
    return await product_advisor.chat(
        request.message, [m.model_dump() for m in request.history], request.product_key,
        lang=request.lang if request.lang is not None else accept_language,
    )
