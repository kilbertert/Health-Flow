"""《CARECON六款商品对照表》的资料字段；不在这里维护价格、库存或商城 ID。"""

from collections import Counter
from collections.abc import Mapping, Sequence
from urllib.parse import quote

from app.schema.advisor import AdvisorProductResponse as Product
from app.schema.advisor import MallStatus
from app.service.mall_goods import MallGoodsItem

HK_BRAND = "CARECON（中国香港品牌）"
MALL_GOODS_DETAIL_ROUTE = "/shopPackage/pages/goods/goods-detail/index"
CATALOG = (
    Product(
        key="carecon-fucoxanthin", name="铠迩康 岩藻黄素胶囊", short_name="岩藻黄素胶囊",
        brand="铠迩康（FLOUCANTIN）", origin="未标明", specification="10.5 g（0.35 g × 30 粒）",
        shelf_life="未标明", usage="每日 1–2 粒", direction="肝脏养护",
        scenarios=("改善肝脏受损", "高脂饮食", "劳累过度", "饮酒过度", "药物滥用"),
        ingredients=("岩藻黄素（10 mg/粒）", "PQQ", "硒元素"),
        source_claims=("双专利原料协同激活肝动力", "植物溶肠胶囊",
                       "原资料阶段性效果：第 1 周改善睡眠、缓解疲劳；第 4 周改善面部气色、痘痘；"
                       "第 8 周改善肝脏指标；第 12 周提升身体活力",
                       "专利 ZL 202110886878.8 / ZL 202110886892.8", "0 蔗糖/0 酒精/0 重金属/0 过敏原",
                       "资料列有 ISO 9001、ISO 22000、FDA、HACCP、GMP"),
        contraindications="18 岁以下、孕妇及哺乳期妇女、海鲜过敏者不宜。本品不能代替药物。",
        mall_aliases=("岩藻黄素", "岩藻黄素胶囊", "铠迩康岩藻黄素", "护肝宝胶囊"),
    ),
    Product(
        key="carecon-nad-plus", name="CARECON NAD+赋能逆龄胶囊", short_name="NAD+赋能逆龄胶囊",
        brand=HK_BRAND, origin="未标明（香港药房同售）", specification="60 粒/瓶", shelf_life="未标明",
        usage="每日 2 粒", direction="抗初老与精力",
        scenarios=("全面抗初老", "皱纹暗沉", "体力衰退", "代谢变慢", "恢复力下降"),
        ingredients=("NMN（300 mg/2 粒）", "NR（300 mg/2 粒）", "NADH（10 mg/2 粒）",
                     "EGT 麦角硫因", "PQQ（20 mg/2 粒）", "红景天苷", "甜菜根叶酸"),
        source_claims=("三通路黄金矩阵（NMN 快速吸收 + NR 温和滋养 + NADH 直通能量）",
                       "原资料场景体验：BEAUTY 补充能量焕发神采；ACTIVE 提升能量运动加分；FUN 轻松舒压",
                       "资料列有 FDA、GMP，香港药房线下同售"),
        contraindications="原资料未标注具体禁忌，建议参照常规补充剂。本品不能代替药物。",
        mall_aliases=("NAD+", "赋能逆龄", "逆龄胶囊", "焕能逆龄胶囊"),
    ),
    Product(
        key="carecon-eye-care", name="CARECON 铠迩康益视宝片", short_name="铠迩康益视宝片",
        brand=HK_BRAND, origin="法国", specification="60 片/瓶", shelf_life="3 年",
        usage="每日 1–2 次，每次 1 片", direction="日常用眼",
        scenarios=("护眼明目", "干涩红血丝", "熬夜用眼疲劳", "刷手机酸痛肿胀", "视觉下降"),
        ingredients=("叶黄素（资料列 30 mg）", "玉米黄质（资料列 6 mg）", "石斛提取物",
                     "Mirtoselect® 欧洲越橘提取物", "盐藻提取物", "黑枸杞提取物", "综合果蔬粉"),
        source_claims=("5:1 黄金护眼配比",
                       "采用 Mirtoselect® 专利欧洲越橘提取物（原资料称含 15 种以上花青素，VEC/VC 是蓝莓的 4 倍）",
                       "香港药房线下同售"),
        contraindications="未满 18 岁、孕期和哺乳期不宜。本品不能代替药物。",
        source_discrepancy_notes=("叶黄素与玉米黄质所列毫克数的计量基准未说明，请以实物标签为准。",),
        mall_aliases=("益视宝", "益视宝片", "越橘益视宝", "铠迩康益视宝片"),
    ),
    Product(
        key="carecon-inositol", name="CARECON 超级肌醇片", short_name="超级肌醇片",
        brand=HK_BRAND, origin="美国", specification="30 片/瓶", shelf_life="3 年",
        usage="日常保养：每日 2 次，每次 2 片；PCOS 调理：每日 2 次，每次 4 片",
        direction="女性内分泌相关资料",
        scenarios=("女性内分泌调理", "月经不规律", "体重失衡", "爆痘黄褐斑", "备孕困难", "卵巢功能衰退",
                   "多囊卵巢综合征 PCOS"),
        ingredients=("MYO 肌醇（2000 mg）", "DCI 肌醇（50 mg）", "α-乳白蛋白", "姜黄素", "木酚素"),
        source_claims=("40:1 黄金配比（MYO 肌醇 + DCI 肌醇）",
                       "香港药房线下同售"),
        contraindications="18 岁以下、孕妇、哺乳期妇女、患有妇科疾病的人群不宜。本品不能代替药物。",
        mall_aliases=("超级肌醇", "肌醇片", "肌醇", "悦巢片"),
    ),
    Product(
        key="carecon-women-anti-aging", name="CARECON 女性全面抗衰胶囊", short_name="女性全面抗衰胶囊",
        brand=HK_BRAND, origin="美国", specification="60 粒/瓶", shelf_life="3 年", usage="每日 1 次，每次 2 粒",
        direction="女性抗衰",
        scenarios=("多维系统抗衰", "皮肤松弛下垂", "卵巢功能减弱", "肠道便秘消化不良", "情绪易怒焦虑"),
        ingredients=("EGT 麦角硫因", "PQQ", "AKG", "辅酶 Q10", "亚精胺", "胶原蛋白肽", "红球藻（虾青素）",
                     "AKK 菌", "HTP-GABA", "海参肽"),
        source_claims=("系统化细胞抗衰", "0 激素/0 色素/0 防腐/0 人工香料",
                       "原资料实测：弹性 +18.9%、情绪稳定 +13.4%、水润 +16.8%、光泽 +62.4%；"
                       "4 周验证私密弹性 +18.9%、宽度 −16%",
                       "资料列有 HACCP、GMP、ISO 22000，香港药房同售"),
        contraindications="18 岁以上适用；孕妇、哺乳期妇女、婴幼儿及少年儿童不宜。本品不能代替药物。",
        source_discrepancy_notes=("资料标称「8 大核心成分」，实际列出 10 项，请以实物标签为准。",),
        mall_aliases=("女性全面抗衰", "悦龄焕活胶囊", "JOYEES"),
    ),
    Product(
        key="carecon-kids-calcium", name="CARECON 儿童有机钙咀嚼片", short_name="儿童有机钙咀嚼片",
        brand=HK_BRAND, origin="未标明（香港药房同售）", specification="60 片/瓶", shelf_life="3 年",
        usage="每日 1–2 次，每次 2 片", direction="儿童成长期补钙",
        scenarios=("3–13 岁儿童成长期补钙", "长不高长得慢", "出牙慢牙不齐", "睡眠不安稳", "骨骼发育"),
        ingredients=("柠檬酸钙（每片含钙 200 mg）", "维生素 K2（MK-7）", "维生素 D3", "维生素 C",
                     "酪蛋白磷酸肽（CPP）", "木糖醇", "全脂奶粉", "可可粉", "巧克力香精", "硬脂酸镁"),
        source_claims=("补钙三步走：柠檬酸钙（有机钙）温和吸收 + D3 促进肠钙入血 + K2 引钙入骨，可可口味",
                       "香港药房线下同售"),
        contraindications="儿童专用营养品，密封置于阴凉干燥处。本品不能代替药物。",
        source_discrepancy_notes=("原资料配料列有「巧克力香精」，同时纯净承诺写有「无香精」，"
                                  "请以实物包装配料表为准。",),
        mall_aliases=("儿童有机钙", "有机钙咀嚼片", "CARECON儿童有机钙", "儿童钙乐咀嚼片"),
    ),
)


def normalized(name: str) -> str:
    return "".join(name.casefold().split())


def _linked(product: Product, spu: str, item: MallGoodsItem | None) -> Product:
    fields = item.model_dump(include={"image", "stock", "price_down", "price_up"}) if item else {}
    return product.model_copy(update={
        **fields, "mall_linked": True, "mall_spu_id": spu, "mall_name": item.name if item else None,
        "detail_path": f"{MALL_GOODS_DETAIL_ROUTE}?id={quote(spu, safe='')}",
    })


def link_catalog_with_mall(
    mall_items: Sequence[MallGoodsItem], mall_fetch_status: str, spu_map: Mapping[str, str] | None = None,
) -> tuple[list[Product], MallStatus]:
    items = mall_items if mall_fetch_status == "ok" else ()
    counts = Counter(i.id for i in items)
    by_id = {i.id: i for i in items if i.id.strip() and counts[i.id] == 1}
    configured = {p.key: v.strip() for p in CATALOG if (v := (spu_map or {}).get(p.key, "")).strip()}
    reserved = Counter(configured.values())
    used = set()
    products = []
    for product in CATALOG:
        spu = configured.get(product.key)
        if spu:
            if reserved[spu] == 1 and (spu in by_id or not items):
                product = _linked(product, spu, by_id.get(spu))
        else:
            names = {normalized(n) for n in (product.name, product.short_name, *product.mall_aliases)}
            hits = [i for i in items if normalized(i.name) in names]
            if len(hits) == 1 and hits[0].id in by_id and hits[0].id not in reserved:
                product = _linked(product, hits[0].id, hits[0])
        if product.mall_linked:
            used.add(product.mall_spu_id)
        products.append(product)
    for spu, item in by_id.items():
        if spu not in used:
            product = Product(key=f"mall-spu-{spu}", name=item.name, short_name=item.name, source_kind="mall_live")
            products.append(_linked(product, spu, item))
    if mall_fetch_status != "ok":
        return products, "unconfigured" if mall_fetch_status == "unconfigured" else "unavailable"
    return products, "linked" if any(p.mall_linked for p in products) else "empty"
