"""独立商品咨询，不读取报告、会话主体或健康数据。"""

from fastapi import APIRouter, HTTPException

from app.schema.advisor import AdvisorCatalogResponse, AdvisorChatRequest, AdvisorChatResponse, AdvisorProductResponse
from app.service import product_advisor

router = APIRouter()


@router.get("/products", response_model=AdvisorCatalogResponse)
async def products():
    return await product_advisor.list_products()


@router.get("/products/{product_key:path}", response_model=AdvisorProductResponse)
async def product(product_key: str):
    item = await product_advisor.get_product(product_key)
    if item is None:
        raise HTTPException(status_code=404, detail="没有找到该商品资料")
    return item


@router.post("/chat", response_model=AdvisorChatResponse)
async def chat(request: AdvisorChatRequest):
    return await product_advisor.chat(request.message, [m.model_dump() for m in request.history], request.product_key)
