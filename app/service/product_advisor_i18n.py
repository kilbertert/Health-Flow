"""商品顾问的展示文案与目录用字；只归一化文字，不处理商品标识。"""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from app.schema.advisor import AdvisorProductResponse

AdvisorLocale = Literal["zh-CN", "zh-HK"]
_LANGUAGE = re.compile(r"(\*|[a-z]{1,8}(?:-[a-z0-9]{1,8})*)(?:\s*;\s*q=(0(?:\.\d{0,3})?|1(?:\.0{0,3})?))?")


def normalize_locale(raw: str | None) -> AdvisorLocale:
    """Use the preferred range (RFC 9110 §12.5.4); ties keep header order."""
    best, preferred = 0.0, ""
    for part in (raw or "").lower().replace("_", "-").split(","):
        match = _LANGUAGE.fullmatch(part.strip())
        if match and (weight := float(match[2] or "1")) > best:
            best, preferred = weight, match[1]
    if preferred in {"zh-hk", "zh-tw", "zh-mo", "zh-hant"} or preferred.startswith("zh-hant-"):
        return "zh-HK"
    return "zh-CN"


# Each pair is simplified + traditional. Ambiguous characters are handled in context below.
_CHAR_PAIRS = """
与與 专專 丝絲 两兩 严嚴 个個 为為 丽麗 么麼 乐樂 买買 亚亞 产產 仅僅 从從 价價 优優 会會 体體 儿兒
关關 养養 内內 写寫 冻凍 净淨 凉涼 减減 别別 剂劑 动動 劳勞 医醫 协協 单單 压壓 双雙 变變 叶葉 吗嗎
员員 响響 园園 围圍 国國 场場 处處 备備 头頭 妇婦 婴嬰 学學 宝寶 实實 宽寬 对對 属屬 岁歲 师師 库庫
应應 开開 弹彈 强強 录錄 护護 报報 担擔 择擇 损損 换換 据據 数數 断斷 无無 时時 暂暫 机機 杀殺 来來
构構 柠檸 标標 检檢 欧歐 气氣 没沒 泽澤 洁潔 测測 浓濃 润潤 涩澀 湿濕 满滿 滥濫 灵靈 焕煥 状狀
独獨 现現 疗療 皱皺 盐鹽 确確 种種 积積 称稱 稳穩 窝窩 红紅 纤纖 级級 纯純 纹紋 线線 组組 细細
绍紹 经經 给給 统統 绪緒 维維 综綜 缓緩 编編 缩縮 网網 肠腸 肤膚 肿腫 胀脹 胶膠 舰艦 节節 荐薦
药藥 营營 蓝藍 蓟薊 虑慮 虾蝦 补補 装裝 规規 视視 觉覺 计計 认認 议議 证證 诊診 试試 话話 询詢
该該 详詳 说說 请請 诺諾 读讀 调調 谢謝 负負 货貨 质質 购購 费費 资資 赋賦 赠贈 车車 软軟 轻輕
较較 辅輔 输輸 过過 运運 这這 进進 迩邇 适適 选選 邮郵 钙鈣 钠鈉 钱錢 钾鉀 铁鐵 铠鎧 销銷 锌鋅
锭錠 键鍵 镁鎂 长長 问問 阴陰 阵陣 阶階 际際 难難 页頁 项項 顾顧 预預 题題 颜顏 饮飲 验驗 鱼魚
鲍鮑 鲜鮮 鲨鯊 鳕鱈 鸡雞 麦麥 黄黃 齐齊 龄齡 悦悅 还還 简簡 图圖 带帶 卖賣 仓倉 贸貿 层層 温溫
"""
_TO_HK = str.maketrans(dict(_CHAR_PAIRS.split()))
_TO_CN = str.maketrans(dict(pair[::-1] for pair in _CHAR_PAIRS.split()))
_TO_CN.update(str.maketrans("發髮復複鬆乾幹臟髒準籤簽參薑採徵於範說説諮裏裡麪麵羣巖註臺",
                            "发发复复松干干脏脏准签签参姜采征于范说说咨里里面面群岩注台"))

# Only phrases whose spelling or wording cannot be decided one character at a time.
_PHRASES = {
    "眼睛/护眼": "護眼", "标注": "標註", "个人信息": "個人資料", "回复": "回覆",
    "干涩": "乾澀", "干燥": "乾燥", "冻干": "凍乾",
    "发育": "發育", "焕发": "煥發", "洗发": "洗髮", "头发": "頭髮",
    "恢复": "恢復", "修复": "修復", "复配": "複配", "复合": "複合", "轻松": "輕鬆", "松弛": "鬆弛",
    "肝脏": "肝臟", "标签": "標籤", "基准": "基準", "为准": "為準", "标准": "標準",
    "参考": "參考", "参照": "參照", "海参": "海參", "采用": "採用", "范围": "範圍",
    "综合征": "綜合徵", "姜黄": "薑黃", "用于": "用於", "置于": "置於", "咨询": "諮詢",
}


def to_simplified_for_match(text: str) -> str:
    return text.replace("個人資料", "个人信息").replace("回覆", "回复").translate(_TO_CN)


def localize_text(text: str, locale: AdvisorLocale) -> str:
    if locale == "zh-CN":
        return text
    for source, target in _PHRASES.items():
        text = text.replace(source, target)
    return text.translate(_TO_HK)


_DISPLAY_FIELDS = (
    "name", "short_name", "brand", "origin", "specification", "shelf_life", "usage", "direction",
    "scenarios", "ingredients", "source_claims", "contraindications", "source_discrepancy_notes", "mall_name",
)


def localize_product(product: "AdvisorProductResponse", locale: AdvisorLocale) -> "AdvisorProductResponse":
    if locale == "zh-CN":
        return product
    changes = {}
    for field in _DISPLAY_FIELDS:
        value = getattr(product, field)
        if isinstance(value, str):
            changes[field] = localize_text(value, locale)
        elif isinstance(value, tuple):
            changes[field] = tuple(localize_text(item, locale) for item in value)
    return product.model_copy(update=changes)


@dataclass(frozen=True)
class AdvisorCopy:
    assistant_title: str
    fallback_model_label: str
    disclaimer: str
    caution: str
    attribution: str
    quick_prompts: tuple[str, ...]
    follow_up_questions: tuple[str, ...]
    not_found: str
    compare: str
    live: str
    profile: str
    ingredients: str
    usage: str
    clinical: str
    restrictions: str
    claims: str
    price_range: str
    price: str
    no_price: str
    stock: str
    no_stock: str


BUNDLES: dict[AdvisorLocale, AdvisorCopy] = {
    "zh-CN": AdvisorCopy(
        assistant_title="营养选购助手", fallback_model_label="商品资料检索",
        disclaimer="回复供选购参考，不构成医疗诊断或治疗建议，请勿输入个人信息。",
        caution="本品不能代替药物。",
        attribution="商品资料：《CARECON六款商品对照表》；在售商品及价格、库存以商城为准。",
        quick_prompts=("请介绍铠迩康益视宝片的主要成分和规格。", "经常熬夜、饮酒高脂饮食，护肝适合哪款？",
                       "女性抗衰和内分泌/多囊调理分别怎么选？", "3-13岁儿童补钙哪款更合适？"),
        follow_up_questions=("可以对比两款商品的配料吗？", "有哪些食用限制？", "资料列出的规格是什么？"),
        not_found="没有找到该商品资料", compare="可以从这些商品资料开始比较：",
        live="{p.name}：此商品来自实时商城目录，暂无配料、用量或认证资料。",
        profile="{p.short_name}：规格 {p.specification}；产地：{p.origin}；保质期：{p.shelf_life}。",
        ingredients="资料列出的成分：{items}。", usage="原资料食用方法（非个人用量建议）：{p.usage}。",
        clinical="商品资料不能判断病情或用于确定治疗剂量，请向医生咨询。", restrictions="食用限制：{text}",
        claims="原资料所列说明（非独立核验）：{items}。",
        price_range="商城返回的价格范围：{p.price_down}–{p.price_up} 元。", price="商城返回的价格：{p.price_down} 元。",
        no_price="暂无完整的实时价格，请以商城详情页为准。",
        stock="商城返回的库存：{p.stock}。", no_stock="商城未标注库存。",
    ),
    "zh-HK": AdvisorCopy(
        assistant_title="營養選購助手", fallback_model_label="商品資料檢索",
        disclaimer="回覆供選購參考，不構成醫療診斷或治療建議，請勿輸入個人資料。",
        caution="本品不能代替藥物。",
        attribution="商品資料：《CARECON六款商品對照表》；在售商品及價格、庫存以商城為準。",
        quick_prompts=("請介紹鎧邇康益視寶片的主要成分和規格。", "經常熬夜、飲酒高脂飲食，護肝適合哪款？",
                       "女性抗衰和內分泌/多囊調理分別怎麼選？", "3-13歲兒童補鈣哪款更合適？"),
        follow_up_questions=("可以對比兩款商品的配料嗎？", "有哪些食用限制？", "資料列出的規格是甚麼？"),
        not_found="沒有找到該商品資料", compare="可以從這些商品資料開始比較：",
        live="{p.name}：此商品來自實時商城目錄，暫無配料、用量或認證資料。",
        profile="{p.short_name}：規格 {p.specification}；產地：{p.origin}；保質期：{p.shelf_life}。",
        ingredients="資料列出的成分：{items}。", usage="原資料食用方法（非個人用量建議）：{p.usage}。",
        clinical="商品資料不能判斷病情或用於確定治療劑量，請向醫生諮詢。", restrictions="食用限制：{text}",
        claims="原資料所列說明（非獨立核驗）：{items}。",
        price_range="商城返回的價格範圍：{p.price_down}–{p.price_up} 元。", price="商城返回的價格：{p.price_down} 元。",
        no_price="暫無完整的實時價格，請以商城詳情頁為準。",
        stock="商城返回的庫存：{p.stock}。", no_stock="商城未標註庫存。",
    ),
}
