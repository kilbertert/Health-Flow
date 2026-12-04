# 34. 产品选购智能体 IM 对话独立挂载 `/api/advisor`，并通过服务端商城目录联动跳往商品详情页

日期：2026-12-04
Status: Accepted

## Context

禅道 `#67555`（莱克福商城 H5）需要提供面向购物者的「产品智能体 IM 对话」能力：用户咨询营养需求或具体产品后，智能体基于商品资料（含《CARECON 六款商品对照表》）给出选购参考并推荐商品卡片，卡片需与商城后台实时联动，能够直接跳转至商城 H5 原生商品详情页（`/shopPackage/pages/goods/goods-detail/index?id=<spu_id>`）。

既有架构已有两条不可破坏的边界：
1. `/api/health/chat` 是一期冻结的旧医疗问答路由，由 `tests/test_scope.py` 守卫保持 `404`。
2. ADR 0005 与 ADR 0026 规定商品可售性与实时价格/主图/库存权威在商城，服务端经 `app/service/mall_goods.py` 的 WebAPI 双重 MD5 签名通道读取，不复制商城审核逻辑，也不伪造商品 ID 或价格；同时，商品选购咨询属于售前公开商品目录问答（页面明确提示「回复供选购参考，请勿输入个人信息」），与体检报告的敏感健康数据存储及健康数据同意（ADR 0027/0028）正交。

## Decision

1. **独立挂载 `/api/advisor` 路由组，不解冻 `/api/health/chat`。**
   新增 `GET /api/advisor/products`、`GET /api/advisor/products/{product_key}` 与 `POST /api/advisor/chat` 三个无状态端点：不落库个人健康信息、不写入体检报告或同意流水，也不影响 `tests/test_scope.py` 冻结路由守卫。
2. **复用 `app/service/mall_goods.py` 提供只读全量目录读取 `fetch_catalog_goods()`，并支持顾问独立的商城租户公开目录源。**
   原有 `fetch_goods()` 对体检报告推荐的按标签取货与空原因语义保持不变；新增 `fetch_catalog_goods()` 在未单独配置 `ADVISOR_MALL_PUBLIC_*` 时复用既有 WebAPI 签名通道读取全量在售商品；当同一 `health-flow` 实例同时服务多租户商城（例如 `hstclub.com` 体检报告推荐走 `MALL_WEBAPI_*`，而 `lkf.h5.mall.qushiyun.com` 的 CARECON 顾问需读取另一租户 `1919664849819013120` 在售商品）时，可通过 `ADVISOR_MALL_PUBLIC_BASE_URL` 与 `ADVISOR_MALL_PUBLIC_TENANT_ID` 独立读取该商城租户的公开商品列表（`/mallapi/goodsspu/page`），仍由商城负责可售性过滤且不干扰既有体检报告推荐租户。
3. **Fail-Closed 确定性商品联动，绝不猜测或伪造 `mall_spu_id`。**
   `app/service/product_advisor_catalog.py` 忠实承载 CARECON 六款商品资料（含原资料差异与计量基准说明），按优先级联动商城在售商品：先读显式运营映射（`ADVISOR_MALL_SPU_MAP` / `ADVISOR_MALL_SPU_MAP_PATH`），再按精确商品名与已知别名（如 `悦龄焕活胶囊` 对应 `CARECON 女性全面抗衰胶囊`）做唯一无歧义匹配；多候选歧义时不绑定。未匹配的实时在售商城商品作为 `mall_live` 条目追加进目录。仅当 `mall_linked=True` 且 `mall_spu_id` 非空时产出 `detail_path="/shopPackage/pages/goods/goods-detail/index?id=<spu_id>"`。
4. **LLM 结构化推荐经服务端目录二次校验，不可用时安全降级为确定性资料检索。**
   `app/service/product_advisor.py` 要求模型输出结构化 `recommended_product_keys`，服务端仅保留真实存在于当前目录中的键，防止模型幻觉编造商品或价格；未配置模型密钥、超时或返回非法结构时降级为确定性商品资料检索（`source_mode="catalog_fallback"`），确保对话链路与合规边界始终可用。
5. **遵循 BCP 47 与 RFC 9110 §12.5.4 的轻量多语言（i18n）展示层。**
   `app/service/product_advisor_i18n.py` 以零外部依赖维护 `zh-CN` / `zh-HK` 文案包与上下文敏感简繁映射：`GET /api/advisor/products`、`GET /api/advisor/products/{product_key}` 支持 `lang` 查询参数及 `Accept-Language` 请求头（响应附带 `Vary: Accept-Language`），`POST /api/advisor/chat` 支持请求体 `lang` 与 `Accept-Language` 回退（显式 `lang` 优先），兼容 `zh-HK` / `zh-TW` / `zh-MO` / `zh-Hant` 统一归一为 `zh-HK`。所有用户输入、历史对话与商城别名均先归一化为简体执行商品匹配、歧义 Fail-Closed 校验与医疗安全守卫，再仅本地化用户可见展示字段与回复文案，绝不改写 `key`、`mall_spu_id`、`detail_path`、价格、库存或已配置的模型名称。

## Alternatives Considered

- **解冻并复用 `/api/health/chat`（LangGraph 医疗分诊图）。** 拒绝：该路由绑定了医疗问诊会话表、Neo4j/Milvus 医学检索与科室分诊语义，既违背售前商品选购「不存个人信息、不做医疗诊断」的边界，也会破坏 `tests/test_scope.py` 既定契约。
- **前端把静态写死的 `spu_id` 编进 H5 页面。** 拒绝：不同租户/环境的主键会随后台上下架变化，静态 ID 会把用户带到失效或下架页；必须由后端实时读取商城目录（并支持显式 SPU 映射覆盖），未关联时显式置灰而非跳转坏链。
- **让模型自由输出商品 URL 或价格文本。** 拒绝：模型幻觉会产出不存在的链接或错误价格；推荐卡片的价格、主图与跳转路由必须全部由服务端目录数据确定性装配。

## Consequences

- 商城 H5（`qumall-uniapp`）的 `reportPackage/pages/advisor` 可通过既有 `CORS_ORIGINS` 跨源调用 `/api/advisor/*`，无需在商城后端额外增加代理层。
- 生产环境只需配齐既有 `MALL_WEBAPI_*`（以及必要时的 `ADVISOR_MALL_SPU_MAP` 显式映射与 `ADVISOR_LLM_*`）即可自动联动在售商品；未配置商城或模型密钥时页面仍可展示商品资料并如实提示「商城暂未上架」/「商品资料检索」。
- 本记录仅覆盖售前产品咨询与跳转商品详情页；报告驱动的健康风险商品推荐仍完全由 ADR 0005 与 ADR 0028 约束。
