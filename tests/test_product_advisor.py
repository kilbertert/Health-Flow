"""商品顾问的可信边界：档案、实时目录、选品与两个既有服务的隔离。"""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.service import product_advisor as advisor
from app.service.mall_goods import MallGoodsItem, fetch_catalog_goods, fetch_goods, sign_payload
from app.service.product_advisor_catalog import CATALOG, link_catalog_with_mall
from app.service.product_advisor_i18n import localize_product, localize_text, normalize_locale, to_simplified_for_match


@pytest.fixture
def settings(monkeypatch):
    value = Settings(_env_file=None, ADVISOR_LLM_API_KEY="", OPENAI_API_KEY="", VLLM_API_KEY="",
                     MALL_WEBAPI_BASE_URL="", ADVISOR_MALL_SPU_MAP="", ADVISOR_MALL_SPU_MAP_PATH="")
    monkeypatch.setattr(advisor, "get_settings", lambda: value)
    return value


def http_mock(monkeypatch, handler):
    factory = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: factory(transport=httpx.MockTransport(handler), **kw))


def mall_config(settings):
    settings.MALL_WEBAPI_BASE_URL = "https://mall.example.test"
    settings.MALL_WEBAPI_APP_ID = "app"
    settings.MALL_WEBAPI_APP_SECRET = "test-only"
    settings.MALL_WEBAPI_TENANT_ID = "tenant"
    return settings


def by_key(products):
    return {p.key: p for p in products}


def test_source_profiles_and_notes():
    assert [(p.key, len(p.ingredients)) for p in CATALOG] == [
        ("carecon-fucoxanthin", 3), ("carecon-nad-plus", 7), ("carecon-eye-care", 7),
        ("carecon-inositol", 5), ("carecon-women-anti-aging", 10), ("carecon-kids-calcium", 10),
    ]
    assert all(p.specification and p.usage and p.scenarios and p.contraindications and p.source_claims
               and p.origin and p.shelf_life and p.mall_aliases and p.brand for p in CATALOG)
    assert "10 mg/粒" in CATALOG[0].ingredients[0]
    assert "300 mg/2 粒" in CATALOG[1].ingredients[0]
    assert "计量基准未说明" in CATALOG[2].source_discrepancy_notes[0]
    assert "8 大核心成分」，实际列出 10 项" in CATALOG[4].source_discrepancy_notes[0]
    assert {"巧克力香精", "全脂奶粉"} <= set(CATALOG[5].ingredients)
    assert "无香精" in CATALOG[5].source_discrepancy_notes[0]
    assert all(not p.mall_linked and p.detail_path is None for p in CATALOG)


@pytest.mark.asyncio
async def test_signed_catalog_reads_every_page_and_report_still_requires_labels(settings, monkeypatch):
    seen = []

    def page(req):
        body = json.loads(req.content)
        assert req.method == "POST" and req.url.path == "/mallapi/webapi/goods/read"
        assert req.headers["tenant-id"] == "tenant" and req.headers["mall-app-id"] == "app"
        assert body["sign"] == sign_payload(body, "test-only")
        seen.append(body["current"])
        ids = (1, 2) if body["current"] == 1 else (3,)
        return httpx.Response(200, json={"code": 0, "data": [{"id": i, "name": f"商品{i}"} for i in ids]})

    http_mock(monkeypatch, page)
    assert await fetch_catalog_goods(settings=settings) == ((), "unconfigured")
    assert seen == []
    mall_config(settings).MALL_WEBAPI_PAGE_SIZE = 2
    items, status = await fetch_catalog_goods(settings=settings)
    assert status == "ok" and [i.id for i in items] == ["1", "2", "3"] and seen == [1, 2]
    report = await fetch_goods(settings=settings)
    assert report.items == () and report.reason == "no_label_data" and seen == [1, 2, 1]


@pytest.mark.asyncio
@pytest.mark.parametrize("status,body", [(502, b""), (200, b'{"code":1}'), (200, b"not JSON"),
                                        (200, b'{"code":0,"data":[{"id":null}]}'), (200, b'{"code":0}')])
async def test_unavailable(status, body, settings, monkeypatch):
    http_mock(monkeypatch, lambda _: httpx.Response(status, content=body))
    assert await fetch_catalog_goods(settings=mall_config(settings)) == ((), "unavailable")


def test_link_priority_conflict_and_live_extras():
    items = [
        MallGoodsItem(id="new", name="平台改名", image="pic", price_down="9.90", price_up="12.50", stock=0),
        MallGoodsItem(id="old", name="悦龄焕活胶囊"), MallGoodsItem(id="eye", name=" 越橘 益视宝 "),
        MallGoodsItem(id="extra/#", name="新商品"),
    ]
    mapping = {"carecon-women-anti-aging": "new"}
    products, status = link_catalog_with_mall(items, "ok", mapping)
    live = by_key(products)
    p = live["carecon-women-anti-aging"]
    assert status == "linked" and (p.mall_spu_id, p.mall_name, p.image, p.stock) == ("new", "平台改名", "pic", 0)
    assert p.model_dump(mode="json")["price_down"] == "9.90" and str(p.price_up) == "12.50"
    assert live["carecon-eye-care"].mall_spu_id == "eye"
    assert [p.key for p in products[6:]] == ["mall-spu-old", "mall-spu-extra/#"]
    assert products[-1].source_kind == "mall_live"
    assert products[-1].detail_path == "/shopPackage/pages/goods/goods-detail/index?id=extra%2F%23"
    assert by_key(link_catalog_with_mall(items, "ok")[0])["carecon-women-anti-aging"].mall_spu_id == "old"

    products, _ = link_catalog_with_mall(items + [MallGoodsItem(id="second", name="益视宝")], "ok")
    assert not products[2].mall_linked and products[2].detail_path is None
    products, _ = link_catalog_with_mall(items, "ok", {"carecon-eye-care": "not-returned"})
    assert not products[2].mall_linked
    p = link_catalog_with_mall([], "unavailable", mapping)[0][4]
    assert p.mall_linked and p.detail_path.endswith("id=new") and p.price_down is p.image is p.stock is None
    products, _ = link_catalog_with_mall([], "unconfigured", {CATALOG[i].key: "same" for i in (2, 4)})
    assert not any(p.mall_linked for p in products)


@pytest.fixture
def api(settings, monkeypatch):
    items = (MallGoodsItem(id="eye-spu", name="越橘益视宝"), MallGoodsItem(id="added", name="商城 酵母粉"))
    fetch = AsyncMock(return_value=(items, "ok"))
    monkeypatch.setattr(advisor, "fetch_catalog_goods", fetch)
    return TestClient(app)


def test_catalog_api_and_validation(api):
    assert api.get("/api/advisor/products").json()["mall_status"] == "linked"
    assert api.get("/api/advisor/products/mall-spu-added").json()["name"] == "商城 酵母粉"
    assert api.get("/api/advisor/products/unknown").status_code == 404
    url = "/api/advisor/chat"
    user = {"role": "user", "content": "hi"}
    for data in ({"message": "  "}, {"message": "a" * 1001}, {"message": "hi", "history": [user] * 13},
                 {"message": "hi", "history": [{**user, "role": "system"}]}):
        assert api.post(url, json=data).status_code == 422
    preflight = api.options(url, headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
                                          "Access-Control-Request-Headers": "content-type"})
    assert preflight.status_code == 200 and preflight.headers["access-control-allow-origin"] == "http://localhost:5173"


@pytest.mark.parametrize("query,index", [("最近喝酒", 0), ("抗初老和精力", 1), ("熬夜戴美瞳", 2),
                                        ("多囊 PCOS", 3), ("皮肤松弛", 4), ("儿童补钙", 5)])
def test_scene_and_cautions(api, query, index):
    data = api.post("/api/advisor/chat", json={"message": query}).json()
    assert data["source_mode"] == "catalog_fallback" and data["model_label"] == "商品资料检索"
    assert [p["key"] for p in data["recommended_products"]] == [CATALOG[index].key]
    assert all(note in data["reply"] for note in CATALOG[index].source_discrepancy_notes)
    assert "本品不能代替药物" in data["reply"]
    assert data["disclaimer"] == "回复供选购参考，不构成医疗诊断或治疗建议，请勿输入个人信息。"


def test_specific_product_live_price_origin_and_extra(api):
    eye = api.post("/api/advisor/chat", json={"message": "请介绍铠迩康益视宝片的主要成分和规格。"}).json()
    p = eye["recommended_products"][0]
    assert p["mall_spu_id"] == "eye-spu" and p["detail_path"].endswith("id=eye-spu") and p["price_down"] is None
    assert all(s in eye["reply"] for s in ("法国", "60 片/瓶", "3 年", "1–2 次", "未满 18 岁", *CATALOG[2].ingredients))
    extra = api.post("/api/advisor/chat", json={"message": "酵母粉成分？"}).json()
    assert extra["recommended_products"][0]["mall_spu_id"] == "added" and "暂无配料" in extra["reply"]
    compare = api.post("/api/advisor/chat", json={"message": "有哪些方向？"}).json()
    assert all(p.short_name in compare["reply"] for p in CATALOG) and compare["follow_up_questions"]


@pytest.mark.parametrize("result", ["valid", "timeout", "invalid", "mentioned"])
def test_model_api_guards_and_fallback(api, settings, monkeypatch, result):
    settings.OPENAI_API_KEY = "test-key"
    settings.VLLM_API_BASE = "https://model.example.test/v1"
    settings.VLLM_MODEL = "test-model"

    def provider(req):
        assert str(req.url) == "https://model.example.test/v1/chat/completions"
        assert req.headers["authorization"] == "Bearer test-key"
        body = json.loads(req.content)
        assert body["model"] == "test-model" and all(p.key in body["messages"][0]["content"] for p in CATALOG)
        assert "mall-spu-added" in body["messages"][0]["content"]
        assert body["messages"][1] == {"role": "user", "content": "看看商品"}
        if result == "timeout":
            raise httpx.ReadTimeout("timeout")
        keys = [] if result == "mentioned" else ["invented", "carecon-eye-care", "carecon-eye-care"]
        content = "{" if result == "invalid" else json.dumps({
            "reply": "益视宝只售 9999 元，可治愈眼疾", "recommended_product_keys": keys,
            "follow_up_questions": ["请提供身份证"],
        })
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    http_mock(monkeypatch, provider)
    query = "看看资料" if result in ("valid", "mentioned") else "护眼"
    request = {"message": query, "history": [{"role": "user", "content": "看看商品"}]}
    data = api.post("/api/advisor/chat", json=request).json()
    assert (data["source_mode"], data["model_label"]) == (
        ("llm", "test-model") if result in ("valid", "mentioned") else ("catalog_fallback", "商品资料检索"))
    assert [p["key"] for p in data["recommended_products"]] == ["carecon-eye-care"]
    assert "计量基准未说明" in data["reply"] and "9999" not in data["reply"] and "治愈" not in data["reply"]
    assert "请提供身份证" not in data["follow_up_questions"]


@pytest.mark.asyncio
async def test_configured_map_and_invalid_file(settings, tmp_path, caplog):
    path = tmp_path / "spu.json"
    settings.ADVISOR_MALL_SPU_MAP_PATH = str(path)
    path.write_text('{"carecon-eye-care":"a/b"}')
    p = await advisor.get_product("carecon-eye-care", settings=settings)
    assert p.detail_path.endswith("id=a%2Fb") and p.image is None
    path.write_text('{"carecon-eye-care":"a","carecon-eye-care":"b"}')
    assert not (await advisor.get_product("carecon-eye-care", settings=settings)).mall_linked
    assert "映射无效" in caplog.text
    settings.ADVISOR_MALL_SPU_MAP = '{"carecon-eye-care":"inline"}'
    assert (await advisor.get_product("carecon-eye-care", settings=settings)).mall_spu_id == "inline"


def test_explicit_product_history_and_price(api):
    request = {"message": "它的库存和价格呢？", "product_key": "carecon-eye-care"}
    data = api.post("/api/advisor/chat", json=request).json()
    assert "未标注库存" in data["reply"] and "暂无完整的实时价格" in data["reply"]
    assert [p["key"] for p in data["recommended_products"]] == ["carecon-eye-care"]
    request = {"message": "它的规格呢？", "history": [{"role": "user", "content": "了解一下肌醇片"}]}
    assert api.post("/api/advisor/chat", json=request).json()["recommended_products"][0]["key"] == "carecon-inositol"
    medical = api.post("/api/advisor/chat", json={"message": "如何治疗多囊？"}).json()["reply"]
    assert "向医生咨询" in medical and "每次 4 片" not in medical


@pytest.mark.asyncio
async def test_public_storefront_catalog_links_all_six_carecon_products(settings, monkeypatch):
    seen_headers = []

    def storefront(req):
        seen_headers.append((req.headers.get("tenant-id"), req.headers.get("client-type")))
        assert req.method == "GET" and req.url.path == "/mallapi/goodsspu/page"
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "records": [
                        {"id": "2126518526471770113", "name": "护肝宝胶囊", "priceDown": "675.0", "priceUp": "675.0"},
                        {"id": "2126518566615453698", "name": "焕能逆龄胶囊", "priceDown": "698.0", "priceUp": "698.0"},
                        {"id": "2126518606083854337", "name": "益视宝片", "priceDown": "598.0", "priceUp": "598.0"},
                        {"id": "2126518657355026434", "name": "悦巢片", "priceDown": "280.0", "priceUp": "280.0"},
                        {"id": "2126518692977250306", "name": "悦龄焕活胶囊", "priceDown": "515.0", "priceUp": "515.0"},
                        {
                            "id": "2126518471274729474",
                            "name": "儿童钙乐咀嚼片",
                            "priceDown": "375.0",
                            "priceUp": "375.0",
                        },
                    ]
                },
            },
        )

    http_mock(monkeypatch, storefront)
    settings.ADVISOR_MALL_PUBLIC_BASE_URL = "https://lkf.h5.mall.qushiyun.com"
    settings.ADVISOR_MALL_PUBLIC_TENANT_ID = "1919664849819013120"
    catalog = await advisor.list_products(settings=settings)
    assert catalog.mall_status == "linked"
    assert seen_headers == [("1919664849819013120", "H5")]
    linked = {p.key: (p.mall_spu_id, str(p.price_down)) for p in catalog.products if p.mall_linked}
    assert linked == {
        "carecon-fucoxanthin": ("2126518526471770113", "675.0"),
        "carecon-nad-plus": ("2126518566615453698", "698.0"),
        "carecon-eye-care": ("2126518606083854337", "598.0"),
        "carecon-inositol": ("2126518657355026434", "280.0"),
        "carecon-women-anti-aging": ("2126518692977250306", "515.0"),
        "carecon-kids-calcium": ("2126518471274729474", "375.0"),
    }



@pytest.mark.parametrize(("raw", "expected"), [
    (None, "zh-CN"), ("", "zh-CN"), ("zh-CN", "zh-CN"), ("en-US,zh-TW;q=0.9", "zh-CN"),
    ("zh-HK", "zh-HK"), ("zh-TW", "zh-HK"), ("zh-MO", "zh-HK"), ("zh-Hant", "zh-HK"),
    (" ZH_hK ", "zh-HK"), ("zh-Hant-TW", "zh-HK"), ("zh-HK,zh;q=0.9", "zh-HK"),
    ("zh-CN;q=0.5,zh-TW;q=0.9", "zh-HK"), ("zh-HK;q=0", "zh-CN"),
])
def test_preferred_locale(raw, expected):
    assert normalize_locale(raw) == expected


def test_script_conversion_keeps_context_and_identity():
    cn = "个人信息 回复 干涩 干燥 发育 焕发 恢复 复配 松弛 面部 全面 标称 实物标签 计量基准"
    hk = "個人資料 回覆 乾澀 乾燥 發育 煥發 恢復 複配 鬆弛 面部 全面 標稱 實物標籤 計量基準"
    assert localize_text(cn, "zh-HK") == hk
    assert localize_text(cn, "zh-CN") == cn
    assert to_simplified_for_match(hk) == cn
    assert localize_product(CATALOG[0], "zh-CN") is CATALOG[0]


def test_http_locale_precedence_and_detail(api):
    url = "/api/advisor/products"
    headers = {"Accept-Language": "zh-TW,zh;q=0.9"}
    response = api.get(url, headers=headers)
    hk = response.json()
    assert "Accept-Language" in response.headers["vary"]
    assert (hk["locale"], hk["assistant_title"], hk["model_label"]) == ("zh-HK", "營養選購助手", "商品資料檢索")
    assert "請勿輸入個人資料" in hk["disclaimer"]
    assert "兒童補鈣" in hk["quick_prompts"][3]
    assert api.get(url, params={"lang": "zh-HK"}).json() == hk
    assert api.get(url, params={"lang": "zh-CN"}, headers=headers).json()["locale"] == "zh-CN"
    assert api.get(f"{url}/{CATALOG[2].key}", headers=headers).json() == hk["products"][2]
    assert api.get(f"{url}/{CATALOG[2].key}?lang=zh-TW").json() == hk["products"][2]
    missing = api.get(f"{url}/unknown", headers=headers)
    assert (missing.status_code, missing.json()["detail"]) == (404, "沒有找到該商品資料")
    url = "/api/advisor/chat"
    assert api.post(url, json={"message": "比較"}, headers=headers).json()["reply"].startswith("可以從這些商品資料")
    assert api.post(url, json={"message": "比較", "lang": "en"}, headers=headers).json()["locale"] == "zh-CN"
    assert api.post(url, json={"message": "比較", "lang": "x" * 33}).status_code == 422


@pytest.mark.parametrize(("hk", "cn", "index"), [
    ("經常熬夜、飲酒高脂飲食，護肝適合哪款？", "经常熬夜、饮酒高脂饮食，护肝适合哪款？", 0),
    ("抗初老和體力", "抗初老和体力", 1), ("葉黃素", "叶黄素", 2), ("益視寶片", "益视宝片", 2),
    ("治療多囊", "治疗多囊", 3), ("皮膚鬆弛", "皮肤松弛", 4), ("兒童補鈣", "儿童补钙", 5),
])
def test_traditional_matches_same_evidence(api, hk, cn, index):
    def ask(message, lang):
        return api.post("/api/advisor/chat", json={"message": message, "lang": lang}).json()

    data, original = ask(hk, "zh-HK"), ask(cn, "zh-CN")
    assert data["locale"] == "zh-HK" and data["model_label"] == "商品資料檢索"
    keys = [p["key"] for p in data["recommended_products"]]
    assert keys == [p["key"] for p in original["recommended_products"]] and keys[0] == CATALOG[index].key
    assert "本品不能代替藥物。" in data["reply"]
    assert data["follow_up_questions"][0] == "可以對比兩款商品的配料嗎？"
    if index == 3:
        assert "請向醫生諮詢" in data["reply"] and "每次 4 片" not in data["reply"]


def test_traditional_guard_and_followup_without_product_name(api):
    history = [{"role": "user", "content": "介紹益視寶片"}]
    for question in ("這款價格和庫存呢？", "規格和食用限制？", "可以替代藥物治療嗎？這款"):
        data = api.post("/api/advisor/chat", json={"message": question, "history": history, "lang": "zh-TW"}).json()
        assert [p["key"] for p in data["recommended_products"]] == ["carecon-eye-care"]
        if "價格" in question:
            assert "暫無完整的實時價格" in data["reply"] and "商城未標註庫存" in data["reply"]
        if "治療" in question:
            assert "向醫生諮詢" in data["reply"] and "每日 1–2 次" not in data["reply"]


def test_six_linked_cards_and_replies_use_hk_spelling(api, monkeypatch):
    names = ("護肝寶膠囊", "焕能逆龄胶囊", "益视宝片", "悅巢片", "悦龄焕活胶囊", "儿童钙乐咀嚼片")
    expected = ("護肝寶膠囊", "煥能逆齡膠囊", "益視寶片", "悅巢片", "悅齡煥活膠囊", "兒童鈣樂咀嚼片")
    items = [MallGoodsItem(id=f"spu/{i}#", name=name, image=f"/商品图/{i}", price_down="19.90",
                           price_up="21.00", stock=0) for i, name in enumerate(names)]
    monkeypatch.setattr(advisor, "fetch_catalog_goods", AsyncMock(return_value=(items, "ok")))
    url = "/api/advisor/products"
    hk = api.get(url, params={"lang": "zh-Hant"}).json()
    cn = api.get(url).json()
    fixed = {"key", "source_kind", "mall_aliases", "mall_linked", "mall_spu_id", "detail_path",
             "price_down", "price_up", "image", "stock"}
    simplified = set("护胶宝龄焕视钙镁药岁资议肤肠脏红麦辅虾黄质叶产国简规库价计标实签称数维"
                     "备妇婴养乐经调请满发复松")
    for i, (product, original, name) in enumerate(zip(hk["products"], cn["products"], expected, strict=True)):
        assert product["mall_name"] == name and original["mall_name"] == names[i]
        assert product["mall_linked"] and product["mall_spu_id"] == items[i].id
        assert product["detail_path"] == f"/shopPackage/pages/goods/goods-detail/index?id=spu%2F{i}%23"
        assert {k: product[k] for k in fixed} == {k: original[k] for k in fixed}
        data = api.post("/api/advisor/chat", json={"message": f"{name}的專利、價格和庫存？", "lang": "zh-HK"}).json()
        assert data["recommended_products"] == [product]
        assert "價格範圍：19.90–21.00 元" in data["reply"] and "庫存：0" in data["reply"]
        display = [v for k, v in product.items() if k not in fixed]
        display.extend([data["reply"], data["attribution"], data["disclaimer"], data["follow_up_questions"]])
        assert not simplified.intersection(json.dumps(display, ensure_ascii=False))


def test_same_script_alias_collisions_still_fail_closed(api, monkeypatch):
    items = [MallGoodsItem(id="first", name="益视宝片"), MallGoodsItem(id="second", name="益視寶片")]
    monkeypatch.setattr(advisor, "fetch_catalog_goods", AsyncMock(return_value=(items, "ok")))
    products = api.get("/api/advisor/products?lang=zh-HK").json()["products"]
    assert products[2]["mall_spu_id"] is None and products[2]["detail_path"] is None
    assert [p["key"] for p in products[6:]] == ["mall-spu-first", "mall-spu-second"]


def test_model_label_is_not_display_copy(api, settings, monkeypatch):
    settings.ADVISOR_LLM_API_KEY = "test-only"
    settings.ADVISOR_LLM_API_BASE = "https://model.example.test/v1"
    settings.ADVISOR_LLM_MODEL = "deepseek-test"
    settings.ADVISOR_MODEL_LABEL = "DeepSeek 商品顾问"

    def provider(req):
        messages = json.loads(req.content)["messages"]
        assert messages[1]["content"] == "还有哪些规格？"
        assert json.loads(messages[-1]["content"])["message"] == "请给建议"
        result = {"reply": "益視寶片可治癒眼疾", "recommended_product_keys": ["invented"],
                  "follow_up_questions": ["资料列出的规格是什么？", "上傳身份證"]}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(result)}}]})

    http_mock(monkeypatch, provider)
    catalog = api.get("/api/advisor/products?lang=zh-HK").json()
    data = api.post("/api/advisor/chat", json={"message": "請給建議", "lang": "zh-MO",
                    "history": [{"role": "user", "content": "還有哪些規格？"}]}).json()
    assert catalog["model_label"] == data["model_label"] == "DeepSeek 商品顾问"
    assert data["source_mode"] == "llm" and data["locale"] == "zh-HK"
    assert [p["key"] for p in data["recommended_products"]] == ["carecon-eye-care"]
    assert "治癒眼疾" not in data["reply"] and "計量基準未說明" in data["reply"]
    assert data["follow_up_questions"] == ["資料列出的規格是甚麼？"]
