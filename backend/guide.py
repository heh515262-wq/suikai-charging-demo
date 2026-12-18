"""场站资料及公开展示。默认资料只在重置时读取，每个服务各自管理修改。"""

import base64
import re
from datetime import datetime, timedelta, timezone
from uuid import uuid4


GUANGZHOU = timezone(timedelta(hours=8))

# 场景、入口指引、配套、演示星级和评价。仅用于演示，不代表真实站点。
GUIDES = {
    "st_01": ("garage", "沿地下车库坡道下至 P2，跟随绿色充电区标志。",
              "地下停车 卫生间 便利店 电梯", 5, "入口有绿色指示牌，找车位很方便。"),
    "st_02": ("garage", "从花城大道一侧驶入，充电区靠近商场电梯厅。",
              "地下停车 卫生间 餐饮 电梯", 4, "吃饭方便，晚高峰建议先看排队情况。"),
    "st_03": ("hub", "进入东站停车场后，沿地面充电标线行驶。",
              "雨棚 卫生间 便利店 休息区", 4, "离候车区近，接人时可以顺路充电。"),
    "st_04": ("solar", "从阅江中路一侧进入，在光伏棚下停车。",
              "光伏雨棚 卫生间 饮水机 休息区", 5, "车位宽，雨天在棚下操作也方便。"),
    "st_05": ("garage", "进入商业广场地库后，留意充电区的绿色立柱。",
              "地下停车 卫生间 餐饮 电梯", 4, "可以坐电梯上楼吃饭，地库转弯稍窄。"),
    "st_06": ("solar", "从云城东路进入，沿光伏棚右侧通道排队。",
              "光伏雨棚 卫生间 便利店 休息区", 4, "有地方休息，中午来需要排队。"),
    "st_07": ("garage", "从汉溪大道东进入地下停车场，沿充电标志前行。",
              "地下停车 卫生间 电梯 便利店", 5, "指引清楚，离电梯口不远。"),
    "st_08": ("garage", "从北京路步行街外围车库入口驶入，沿标线前行。",
              "地下停车 卫生间 餐饮", 4, "附近吃饭选择多，周末车流比较大。"),
    "st_09": ("solar", "从恩宁路一侧驶入，沿车道至充电棚。",
              "光伏雨棚 卫生间 便利店", 4, "入口比较窄，进去后好停车。"),
    "st_10": ("hub", "进入机场南停车场后，沿充电专用标线行驶。",
              "雨棚 休息区 卫生间 饮水机", 5, "等航班时补电很方便，有座位可以休息。"),
    "st_11": ("solar", "从科学大道进入园区，充电区在光伏棚下。",
              "光伏雨棚 卫生间 休息区 自动售货机", 5, "充电区有遮阳棚，车位也很宽。"),
    "st_12": ("hub", "沿西广场停车指引进入，在雨棚下寻找充电位。",
              "雨棚 卫生间 便利店 休息区", 4, "出站口附近车多，跟着标线走就能找到。"),
}

HOURS = {"st_08": ("07:00", "23:30"), "st_09": ("08:00", "22:00"),
         "st_11": ("06:30", "23:00")}


def initial_guides():
    result = {}
    for sid, (scene, entrance, facilities, _, _) in GUIDES.items():
        start, end = HOURS.get(sid, ("08:00", "22:00"))
        result[sid] = dict(scene=scene, entrance=entrance, facilities=facilities.split(),
                           mode="daily" if sid in HOURS else "allDay", opensAt=start, closesAt=end,
                           photos={}, version=uuid4().hex, published=False)
    return result


def opening(info):
    if info["mode"] == "paused":
        return dict(hours="暂停营业", isOpen=False)
    if info["mode"] == "allDay":
        return dict(hours="24 小时营业", isOpen=True)
    start, end = info["opensAt"], info["closesAt"]
    now = datetime.now(GUANGZHOU).strftime("%H:%M")
    if start > end:
        return dict(hours=f"{start}–次日{end}", isOpen=now >= start or now < end)
    return dict(hours=f"{start}–{end}", isOpen=start <= now < end)


def initial_reviews():
    return {sid: {uuid4().hex: dict(rating=stars, comment=comment, sample=True)}
            for sid, (_, _, _, stars, comment) in GUIDES.items()}


def average_rating(reviews):
    return round(sum(r["rating"] for r in reviews.values()) / len(reviews), 1)


def guide(info, reviews, revision):
    return dict(info, rating=average_rating(reviews), reviewCount=len(reviews),
                reviewVersion=revision, **opening(info))


PHOTO_SLOTS = ("entrance", "bays", "equipment")
MAX_PHOTO_BYTES = 224 * 1024
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


def decode_photo(value):
    """浏览器先缩放重编码。仅接收限长 JPEG，校验分段边界、尺寸及扫描段。"""
    prefix = "data:image/jpeg;base64,"
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValueError
    data = base64.b64decode(value[len(prefix):], validate=True)
    if len(data) > MAX_PHOTO_BYTES or not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
        raise ValueError
    pos, sized = 2, False
    while pos + 4 < len(data) and data[pos] == 255:
        marker = data[pos + 1]
        length = int.from_bytes(data[pos + 2:pos + 4], "big")
        end = pos + 2 + length
        if length < 2 or end > len(data) - 2:
            break
        if marker in (0xc0, 0xc2):
            height = int.from_bytes(data[pos + 5:pos + 7], "big")
            width = int.from_bytes(data[pos + 7:pos + 9], "big")
            if length < 11 or sized or not (1 <= width <= 1280 and 1 <= height <= 1280):
                break
            sized = True
        if marker == 0xda:
            if sized and length >= 8 and end < len(data) - 2:
                return data
            break
        pos = end
    raise ValueError


def edited_guide(current, body):
    """完整校验后返回候选资料和新增图片，失败时不改变任何已发布内容。"""
    draft = dict(current, photos=current["photos"].copy())
    allowed = {"version", "mode", "opensAt", "closesAt", "entrance", "facilities", "photos"}
    if body.keys() - allowed or not body.keys() - {"version"}:
        raise ValueError("请提交可编辑的场站资料")
    for key in ("mode", "opensAt", "closesAt", "entrance", "facilities"):
        if key in body:
            draft[key] = body[key]
    if draft["mode"] not in ("allDay", "daily", "paused"):
        raise ValueError("请选择有效的营业方式")
    for key in ("opensAt", "closesAt"):
        if not isinstance(draft[key], str) or not TIME.fullmatch(draft[key]):
            raise ValueError("请填写有效的营业时间")
    if draft["mode"] == "daily" and draft["opensAt"] == draft["closesAt"]:
        raise ValueError("开始和结束时间不能相同，全天开放请选择 24 小时营业")
    entrance = draft["entrance"]
    if not isinstance(entrance, str) or not 1 <= len(entrance.strip()) <= 160:
        raise ValueError("请填写 1 至 160 字的入口指引")
    draft["entrance"] = entrance.strip()
    facilities = draft["facilities"]
    if (not isinstance(facilities, list) or len(facilities) > 16 or
            any(not isinstance(f, str) or not 1 <= len(f.strip()) <= 16 for f in facilities)):
        raise ValueError("最多选择 16 项设施，每项 1 至 16 字")
    draft["facilities"] = list(dict.fromkeys(f.strip() for f in facilities))
    changes = body.get("photos", {})
    if not isinstance(changes, dict) or changes.keys() - set(PHOTO_SLOTS):
        raise ValueError("请选择入口、车位或设备照片")
    uploads = {}
    for slot, value in changes.items():
        if value is None:
            draft["photos"].pop(slot, None)
        else:
            url = f"/api/station-photos/{uuid4().hex}.jpg"
            try:
                uploads[url] = decode_photo(value)
            except ValueError:
                raise ValueError("照片无效或过大，请重新选择图片") from None
            draft["photos"][slot] = url
    draft.update(version=uuid4().hex, published=True)
    return draft, uploads
