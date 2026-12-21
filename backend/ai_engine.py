"""按可见范围计算预测与建议。对外摘要仅使用匿名统计快照。"""

import json
import os
import re
import urllib.request
from collections import Counter, defaultdict

from . import seed
from .ledger import cents, stamp, total

SLOTS = ("morning", "noon", "evening", "night")
PRIORITIES = ("cheapest", "fastest", "free_parking")
LABELS = dict(zip(SLOTS + PRIORITIES + ("fast", "slow", "any"),
                  ("早上", "中午", "傍晚", "夜间", "省钱优先", "快充免排队", "免费停车", "快充", "慢充", "均可")))
HOT = {"st_02", "st_03", "st_06", "st_10"}


def open_spans(guide):
    if guide["mode"] == "paused":
        return []
    if guide["mode"] == "allDay":
        return [("00:00", "24:00")]
    a, b = guide["opensAt"], guide["closesAt"]
    return [(a, b)] if a < b else [(a, "24:00"), ("00:00", b)]


def quiet_spans(guide, windows):
    """从营业区间中扣除预计繁忙时段，跨日营业拆成两段计算。"""
    spans = open_spans(guide)
    for window in windows:
        a, b = window.split("-")
        spans = [(l, r) for start, end in spans
                 for l, r in ((start, min(a, end)), (max(b, start), end)) if l < r]
    return sorted(spans)


def add_forecasts(stations, records, guides, hardware_only=False):
    """先限定可见范围。历史热度只修正车流判断，不向运维输出流水。"""
    now = seed.guangzhou_now().strftime("%H:%M")
    counts = Counter(r["stationId"] for r in records)
    for s in stations:
        sid = s["id"]
        busy = sid in HOT or counts[sid] >= 8
        windows = ["12:00-14:00", "17:30-20:00"] if busy else ["18:00-20:00"]
        queue = s["queueCount"]
        usage = s["chargingGuns"] / max(1, s["totalGuns"] - s["faultGuns"])
        # 北京路商圈及历史到站较多的场站，接近三成占用时提前提示。
        commercial = usage >= .28 and (sid == "st_08" or counts[sid] >= 7)
        high = queue > 0 or usage >= .8
        level = "high" if high else "medium" if commercial or usage >= .35 else "low"
        peak = level != "low" and any(w[:5] <= now < w[-5:] for w in windows)
        expected = max(queue, queue + (2 if busy else 1) - s["freeTotalGuns"]) if high else 0
        headline = "车流平稳" if level == "low" else ("当前车流繁忙" if peak else windows[-1] + " 车流较多")
        forecast = dict(level=level, peakWindows=windows, isPeakNow=peak,
                        predictedQueueCars=expected, headline=f"{headline} · 预计排队 {expected} 车")
        s["peakForecast"] = forecast
        if hardware_only:
            continue

        def rank(t):
            distance = ((s["lat"] - t["lat"]) ** 2 + (s["lng"] - t["lng"]) ** 2) ** .5
            return (s["district"] != t["district"], distance * 3 + t["minTotalPrice"], -t["freeTotalGuns"])

        candidates = [t for t in stations if t != s and (t.get("guide") or t["management"])["isOpen"]
                      and not t["queueCount"] and t["freeTotalGuns"] >= 2 and t["freeFastGuns"]]
        target = min(candidates, key=rank, default=None) if level != "low" else None
        quiet = quiet_spans(guides[sid], windows)
        tip = "关注空闲枪口变化"
        if quiet:
            a, b = next(((a, b) for a, b in quiet if a >= now), quiet[0])
            tip = f"建议 {a}-{b} 错峰到站"
        if not (s.get("guide") or s["management"])["isOpen"]:
            tip = "当前未营业"
        elif level == "low":
            tip = "空闲充足，可承接周边车流" if s["freeTotalGuns"] else "暂无可用枪，请先检修"
        if target:
            tip += f"，也可去{target['name']}（空闲 {target['freeTotalGuns']} 枪）"
        forecast.update(diversionStationId=target and target["id"],
                        diversionStationName=target and target["name"], diversionTip=tip)


def diagnosis(reason):
    for pattern, category, part, spare, tip in (
        ("急停", "急停安全回路类", "急停按钮和回路", "急停开关组件", "定期核查急停记录和防护罩"),
        ("锁扣|枪头|卡扣", "枪头锁扣机械类", "枪头锁止机构", "锁扣组件", "交班时检查锁扣磨损情况"),
        ("绝缘|漏电", "电气绝缘类", "线缆及绝缘监测模块", "绝缘监测模块", "雨后安排持证人员复核绝缘记录"),
        ("通信|通讯|离线|控制", "通信与控制模块类", "通信接口", "通信模块及线束", "定期核查掉线记录"),
        ("", "其他设备异常", "枪线及连接器", "连接器组件", "交班时核对设备告警记录"),
    ):
        if re.search(pattern, reason):
            return dict(category=category, suspectedPart=part, spareParts=spare, preventiveTip=tip)


def preference(s, habit):
    if not habit or not habit["completed"]:
        return ()
    kind = habit["preferredChargeType"]
    priority = habit["priority"]
    return (s["district"] not in habit["preferredDistricts"],
            priority == "free_parking" and not s["freeParking"],
            kind != "any" and not s["free" + kind.title() + "Guns"],
            priority == "fastest" and not s["freeFastGuns"])


def saving_window(s, kind, slot):
    """返回营业且避开预计繁忙的低价区间。没有交集时不承诺低价或免排队。"""
    price = s[kind + "Pricing"]
    rates = {r["period"]: r["totalPrice"] for r in price["priceSchedule"]}
    spans = quiet_spans(s["guide"], s["peakForecast"]["peakWindows"])
    preferred = {"morning": ("07:00", "11:00"), "noon": ("11:00", "15:00"),
                 "evening": ("17:00", "21:00")}.get(slot)
    choices = []
    for label in ("低谷", "平段"):
        for start, end in seed.PERIODS[label]:
            for opens, closes in spans:
                a, b = max(f"{start:02}:00", opens), min(f"{end:02}:00", closes)
                if a < b:
                    match = (a < "07:00" or b > "22:00") if slot == "night" else (
                        preferred and a < preferred[1] and b > preferred[0])
                    # 夜间偏好遇到提前打烊时，同价优先靠近夜间的晚间窗口。
                    priority = 0 if match else 1 if slot == "night" and b > "20:00" else 2
                    choices.append((rates[label], priority, f"{a}-{b} {label}"))
    if choices and min(choices)[0] <= price["totalPrice"]:
        rate, _, window = min(choices)
        return rate, window
    return price["totalPrice"], "当前营业时段"


def customer_advice(habit, orders, stations, records):
    surveyed = habit["completed"]
    slot = habit["usualTimeSlot"] if surveyed else None
    visits = Counter(o["stationId"] for o in orders)
    districts = Counter()
    for s in stations:
        districts[s["district"]] += visits[s["id"]]
    kinds = Counter(o["chargeType"] for o in orders)
    n = len(orders)
    volume = total(orders, "kwh")
    average = volume / n if n else 0
    paid = total(orders, "actualAmount") / volume if volume else 0
    peaks = sum(o["periodLabel"] in ("高峰", "尖峰") for o in orders) / max(n, 1)
    units = habit["usualKwh"] if surveyed else round(average, 2) if n else 40
    heat = Counter(r["stationId"] for r in records)
    basis = []
    if n:
        basis.append(f"本人历史 {n} 笔订单 · 均充 {average:.1f} 度 · 峰段 {peaks:.0%}")
        basis.append(f"实付均价 ¥{paid:.2f}/度 · 快充 {kinds['fast']/n:.0%} · 慢充 {kinds['slow']/n:.0%}")
    else:
        basis.append("暂无本人已结算订单" + ("" if surveyed else " · 按 40 度试算"))
    if surveyed:
        basis.append(f"问卷 · {'、'.join(habit['preferredDistricts'])} · {LABELS[slot]} · "
                     f"{LABELS[habit['priority']]} · {units} 度 · {LABELS[habit['preferredChargeType']]}")
    options = []
    for s in stations:
        if not s["guide"]["isOpen"]:
            continue
        sid = s["id"]
        # 先区分能否立即充电，再比较个人到站规律、实时运行状态与预期花费。
        station_score = (s["freeTotalGuns"] * .3 + s["guide"]["rating"] * 1.5
                         - s["loadPercent"] * .04 - s["faultGuns"] * 1.5
                         - min(heat[sid], 30) * .15 - s["distanceKm"] * .25 - s["queueCount"] * 3)
        if n:
            station_score += (visits[sid] * 10 + districts[s["district"]] * 14) / n
        if surveyed:
            station_score += 20 * (s["district"] in habit["preferredDistricts"])
            station_score += 14 * (habit["priority"] == "free_parking" and s["freeParking"])
        for k in ("fast", "slow"):
            if not any(g["type"] == k and g["status"] != "fault" for g in s["guns"]):
                continue
            free = s["free" + k.title() + "Guns"]
            price = s[k + "Pricing"]["totalPrice"]
            low, suggested = saving_window(s, k, slot)
            score = station_score + min(free, 4) * .5
            if n:
                score += 14 * kinds[k] / n + max(0, paid - low) * average * peaks * .15
            if surveyed:
                score += 18 * (k == habit["preferredChargeType"])
                score += 12 * (habit["priority"] == "fastest" and k == "fast")
            cheap = surveyed and habit["priority"] == "cheapest"
            rate = low if cheap and slot in ("night", "morning") else price
            score -= rate * units * (.45 if cheap else .18)
            ready = bool(free and not s["queueCount"])
            options.append(((ready, score), s, k, low, suggested))
    if not options:
        insight = dict(headline="暂无可用场站", summary="请稍后再查看空闲枪口。出发前请确认营业时间。",
                       potentialMonthlySavingYuan=0, suggestedWindow="营业后",
                       dataBasis=basis + [f"已检查 {len(stations)} 站营业与枪口状态"])
        return dict(habitProfile=habit, recommendation=None, monthlyAiInsight=insight)

    (ready, _), s, k, low, suggested = max(options, key=lambda item: item[0])
    price = s[k + "Pricing"]
    current = price["totalPrice"]
    wait = 0 if ready else max(5, s["estimatedWaitMinutes"], 5 * s["queueCount"])
    window = "现在前往（免排队）"
    if not ready:
        spans = quiet_spans(s["guide"], s["peakForecast"]["peakWindows"])
        if suggested != "当前营业时段":
            window = suggested + " 预计较闲"
        elif spans:
            a, b = spans[-1]
            window = f"{a}-{b} 错峰，出发前确认余位"
        else:
            window = s["guide"]["hours"] + " 内请先确认余位"
    elif surveyed and habit["priority"] == "cheapest" and low < current and slot in ("night", "morning"):
        window = suggested
    basis.extend([f"本站负载 {s['loadPercent']:g}% · 空闲 {s['freeTotalGuns']} 枪 · 评分 {s['guide']['rating']:.1f}★",
                  f"排队 {s['queueCount']} 车 · 故障 {s['faultGuns']} 枪 · 历史结算 {heat[s['id']]} 笔",
                  f"广州分时电价 · {LABELS[k]}现价 ¥{current:.2f} · {suggested} ¥{low:.2f}/度"])
    reference = paid if volume else next(r["totalPrice"] for r in price["priceSchedule"] if r["period"] == "高峰")
    saving = max(0, cents((reference - current) * units)) / 100
    reason = (f"{s['district']} · {LABELS[k]}空闲 {s['free'+k.title()+'Guns']} 枪，"
              f"按现价充 {units:g} 度比{'本人历史均价' if volume else '本站高峰价'}预计省 ¥{saving:.2f}")
    rec = dict(basedOnHabit=surveyed, stationId=s["id"], stationName=s["name"],
               district=s["district"], recommendedTimeWindow=window, recommendedChargeType=k,
               unitPrice=current, estimatedSavingYuan=saving, waitMinutes=wait, reason=reason, dataBasis=basis)
    month_key = stamp()[:7]
    month = [o for o in orders if o["endedAt"].startswith(month_key)]
    used = total(month, "kwh") if month else units
    cost = cents(total(month, "actualAmount")) if month else cents((paid or current) * used)
    potential = max(0, cost - (cents(low) * cents(used) + 50) // 100) / 100
    history = ""
    if n:
        favorite = Counter(o["stationName"] for o in reversed(orders)).most_common(1)[0][0]
        history = f"常去{districts.most_common(1)[0][0]}，到过{favorite}，峰段占 {peaks:.0%}。"
    amount = f"本月已充 {used:g} 度" if month else f"按每月充一次 {units:g} 度估算"
    note = f"您偏好{LABELS[slot]}充 {units} 度。" if surveyed else ""
    summary = (f"{history}{note}{amount}，按{s['name']} {suggested}的{LABELS[k]}价 "
               f"¥{low:.2f}/度测算，出发前请确认空闲枪口。")
    insight = dict(headline=f"错峰充电预计每月可省 ¥{potential:.2f}", summary=summary,
                   potentialMonthlySavingYuan=potential, suggestedWindow=suggested, dataBasis=basis)
    return dict(habitProfile=habit, recommendation=rec, monthlyAiInsight=insight)


PROMPTS = ["天河免费停车不排队的快充站", "附近便宜的慢充", "快慢充怎么计价？", "预付多扣怎么退？", "怎么排队取号？"]
HELP = (
    ("退|预付|冻结|多扣|钱包", "启动时先冻结预付金额，停充后按实际电量结算。多扣的差额自动退回钱包，单次预付原路退回，可在「我的 → 充电统计与账单」查看退差。"),
    ("故障|报修|坏了", "打开场站详情，在空闲枪口旁点「报修」，填写故障现象并提交，运维会收到维修工单。"),
    ("习惯|问卷", "登录后在「我的 → 充电习惯问卷」填写四题，也可在找桩推荐条点「习惯设置」修改。"),
    ("发票|开票|免密", "在「我的 → 设置中心 → 支付与发票」填写发票抬头、税号和邮箱，或切换免密支付，再点保存设置。"),
    ("计价|收费|费用|分时|电费|服务费|怎么算|电价|区别|多少钱", "打开场站详情，点快充或慢充查看分时计价表。每度合计为当时电费加对应服务费，启动后按确认的单价结算。"),
    ("排队|取号|叫号", "登录后在没有空闲枪的营业站点点击「取号排队」，到「充电」查看前方车辆或取消排队。有空闲枪时可直接选枪。"),
)


def assistant(query, stations, habit):
    areas = [d for d in seed.DISTRICT_CODES if d[:-1] in query]
    facilities = [f for f in ("卫生间", "便利店", "休息区", "饮水机", "餐饮", "雨棚", "电梯",
                               "地下停车", "无线网络", "无障碍车位", "自动售货机") if f in query]
    free = bool(re.search("免停|免费停|停车免费|不收停车费", query))
    idle = bool(re.search("不排队|免排队|不用排|不需要排|无需排|空闲|有空枪|有空位", query))
    cheap = bool(re.search("便宜|低价|低谷|省钱|划算", query))
    faq = next((a for pattern, a in HELP if re.search(pattern, query)), None)
    search = areas or facilities or free or idle or cheap or re.search("附近|找桩|找站|推荐|哪里有|营业", query)
    if (faq and re.search("怎么|如何|流程|规则|退差|报修|免密|发票|问卷", query)) or (
            not search and (faq or not re.search("充电站|快充|慢充|充电桩", query))):
        return dict(intent="help_faq", answer=faq or "可以问我怎么计价、退费、取号或报修，也可以说出想去的区和快慢充偏好。",
                    matchedStations=[], suggestedPrompts=PROMPTS)
    kind = "slow" if "慢充" in query else "fast" if "快充" in query else None
    matches = []
    for s in stations:
        g = s["guide"]
        if (not g["isOpen"] or (areas and s["district"] not in areas) or (free and not s["freeParking"])
                or any(not any(f in item for item in g["facilities"]) for f in facilities)):
            continue
        if not any(gun["status"] != "fault" and (not kind or gun["type"] == kind) for gun in s["guns"]):
            continue
        available = s["free" + (kind or "total").title() + "Guns"]
        if idle and (not available or s["queueCount"]):
            continue
        price = s[kind + "Pricing"]["totalPrice"] if kind else s["minTotalPrice"]
        score = (price if cheap else 0, not available, preference(s, habit), s["queueCount"],
                 price if habit and habit["completed"] and habit["priority"] == "cheapest" else s["distanceKm"])
        row = {key: s[key] for key in ("id", "name", "district", "distanceKm", "totalPrice",
                                       "freeFastGuns", "freeSlowGuns", "queueCount", "parkingRule")}
        hint = ("可直接选枪" if available else "暂无空闲枪") if not s["queueCount"] else f"当前排队 {s['queueCount']} 车"
        row.update(slowTotalPrice=s["slowPricing"] and s["slowPricing"]["totalPrice"],
                   highlight=" · ".join([hint, s["parkingRule"], *facilities]))
        matches.append((score, row))
    rows = [row for _, row in sorted(matches, key=lambda pair: pair[0])[:3]]
    answer = f"找到 {len(rows)} 座营业中的场站，优先看看{rows[0]['name']}。" if rows else "暂时没有符合条件的营业站点，试试放宽区域或设施要求。"
    return dict(intent="find_station", answer=answer, matchedStations=rows, suggestedPrompts=PROMPTS)


TOPICS = {
    "排队": ("排队|等候|车多|拥挤|车流", "核查高峰排队情况，完善错峰引导"),
    "价格": ("贵|价格|电价|收费|服务费", "核对计价公示，让快慢充费用更容易比较"),
    "入口": ("入口|难找|指引|转弯|地库", "复核入口路线和现场指示牌"),
    "故障": ("故障|坏|无法|异常|充不上", "安排检查设备和报修记录"),
    "停车": ("停车|车位", "核对车位标识和停车说明"),
}


def topics(comment):
    return [key for key, (pattern, _) in TOPICS.items() if re.search(pattern, comment)]


def review_draft(row, role):
    who = "穗开充电平台" if role == "hq_admin" else "本站团队"
    intro = "感谢您的认可！" if row["rating"] >= 4 else "很抱歉这次体验没达到您的期待。"
    keys = topics(row["comment"])
    action = TOPICS[keys[0]][1] if keys else "持续跟进站内服务体验"
    return f"{intro}{who}会{action}。谢谢您花时间反馈，祝您出行顺利！"


def fault_report(jobs):
    grouped = {}
    for j in jobs:
        info = j["aiDiagnosis"]
        group = grouped.setdefault(info["category"], dict(**info, count=0, locations=Counter()))
        group["count"] += 1
        group["locations"][j["stationName"] + " · " + j["gunLabel"]] += 1
    for group in grouped.values():
        group["locations"] = [dict(location=k, count=n) for k, n in group["locations"].most_common()]
    return sorted(grouped.values(), key=lambda g: -g["count"])


def sales(records):
    return dict(orderCount=len(records), kwh=total(records, "kwh"), revenue=total(records, "actualAmount"))


def habit_stats(profiles):
    rows = [p for p in profiles if p["completed"]]
    return dict(completedCount=len(rows), districts=Counter(d for p in rows for d in p["preferredDistricts"]),
                **{k: Counter(LABELS.get(p[k], str(p[k])) for p in rows)
                   for k in ("usualTimeSlot", "priority", "preferredChargeType", "usualKwh")})


def station_stats(s):
    def idle(kind):
        count = s["total" + kind + "Guns"]
        return round(100 * s["free" + kind + "Guns"] / count) if count else None

    return dict(stationId=s["id"], stationName=s["name"], totalGuns=s["totalGuns"],
                chargingGuns=s["chargingGuns"], faultGuns=s["faultGuns"], queueCount=s["queueCount"],
                utilizationPercent=round(100 * s["chargingGuns"] / max(1, s["totalGuns"] - s["faultGuns"])),
                fastIdlePercent=idle("Fast"), slowIdlePercent=idle("Slow"),
                openWorkOrderCount=s["openWorkOrderCount"], peakForecast=s["peakForecast"])


def deployment(row):
    if row["faultGuns"]:
        action = "优先修故障枪"
        reason = f"修复 {row['faultGuns']} 把故障枪后再评估缺口"
    elif row["queueCount"] or row["utilizationPercent"] >= 80:
        action = "建议增设快充"
        reason = f"有效枪占用 {row['utilizationPercent']}%，增加快充位可缩短等候"
    elif row["slowIdlePercent"] == 100 and row["fastIdlePercent"] <= 50:
        action = "慢充改快充"
        reason = "慢充全空，快充已用过半，可先改造一个车位"
    else:
        action = "维持并平谷引流"
        reason = f"尚有 {row['totalGuns'] - row['chargingGuns']} 把空闲枪，可引导周边车辆到站"
    return dict(stationId=row["stationId"], stationName=row["stationName"], action=action, reason=reason)


def counts(values):
    return "、".join(f"{k} × {v}" for k, v in values.items()) or "暂无"


def markdown(title, at, stats):
    lines = [f"# {title}", f"更新于 {at}", "## 场站与车流",
             f"{stats['stationCount']} 站 · {stats['totalGuns']} 枪 · 排队 {stats['totalQueuingCars']} 车 · 待办 {stats['openWorkOrderCount']} 单"]
    for r in stats["stations"]:
        fast, slow = r["fastIdlePercent"], r["slowIdlePercent"]
        p = r["peakForecast"]
        lines.extend([f"### {r['stationName']} · {r['stationId']}",
                      f"- 在充 {r['chargingGuns']}/{r['totalGuns']} 枪（{r['utilizationPercent']}%），"
                      f"快充闲置 {fast}%，" + ("无慢充" if slow is None else f"慢充闲置 {slow}%"),
                      f"- 排队 {r['queueCount']} 车，故障 {r['faultGuns']} 枪，待办 {r['openWorkOrderCount']} 单",
                      f"- {p['headline']}，关注 {'、'.join(p['peakWindows'])}"])
        if "revenue" in r:
            lines.extend([f"- 已结算 {r['orderCount']} 笔，{r['kwh']:.2f} 度，实收 ¥{r['revenue']:.2f}",
                          f"- 评价星级分布 {counts(r['ratings'])}，关键词 {counts(r['keywords'])}"])
    if "totals" in stats:
        t = stats["totals"]
        lines.extend(["## 按结算小时汇总", f"共 {t['orderCount']} 笔 · {t['kwh']:.2f} 度 · 实收 ¥{t['revenue']:.2f}"])
        lines.extend(f"- {h}:00 · {r['orderCount']} 笔 · {r['kwh']:.2f} 度 · ¥{r['revenue']:.2f}"
                     for h, r in stats["byHour"].items())
    lines.append("## 故障类型与位置")
    for g in stats["faultReport"]:
        lines.append(f"### {g['category']} · {g['count']} 次")
        lines.extend(f"- {l['location']} · {l['count']} 次" for l in g["locations"])
        lines.append(f"- 备件建议 {g['spareParts']}，{g['preventiveTip']}")
    if "habitStats" in stats:
        h = stats["habitStats"]
        lines.append(f"## 车主习惯 · {h['completedCount']} 份问卷")
        for k, label in (("districts", "区域"), ("usualTimeSlot", "时段"), ("priority", "偏好"),
                         ("preferredChargeType", "枪型"), ("usualKwh", "单次电量（度）")):
            lines.append(f"- {label} {counts(h[k])}")
    return "\n".join(("\n" if line.startswith("#") else "") + line for line in lines).strip() + "\n"


def collect_stats(state, dash):
    """在业务锁内只读取授权范围内的记录，构造独立快照。"""
    role, m = dash["roleView"], dash["metrics"]
    stations = dash["stations"]
    rows = [station_stats(s) for s in stations]
    faults = fault_report(dash["workOrders"])
    stats = {k: m[k] for k in ("stationCount", "totalGuns", "idleGuns", "chargingGuns",
                               "faultGuns", "totalQueuingCars", "openWorkOrderCount")}
    stats.update(stations=rows, faultReport=faults)
    predictions = [dict(stationId=r["stationId"], stationName=r["stationName"], **r["peakForecast"]) for r in rows]
    busy = sum(p["level"] == "high" for p in predictions)
    brief = f"{len(rows)} 座场站中，{busy} 站预计繁忙，当前排队 {m['totalQueuingCars']} 车。故障 {m['faultGuns']} 枪，待办 {m['openWorkOrderCount']} 单。"
    result = dict(peakPredictions=predictions)
    if role != "merchant":
        result["faultReport"] = faults
    if role != "ops":
        records = dash["clearingLedger"]["records"]
        by_hour, by_station = defaultdict(list), defaultdict(list)
        for entry in records:
            by_hour[entry["settledAt"][11:13]].append(entry)
            by_station[entry["stationId"]].append(entry)
        stats.update(totals=sales(records), byHour={h: sales(group) for h, group in sorted(by_hour.items())})
        brief += f"累计结算 {len(records)} 笔，实收 ¥{stats['totals']['revenue']:.2f}。"
        result["deploymentAdvice"] = [deployment(r) for r in rows]
        pricing, reviews = [], []
        for s, row in zip(stations, rows):
            sid = s["id"]
            items = state.reviews[sid].values()
            keywords = Counter(t for item in items for t in topics(item["comment"]))
            row.update(**sales(by_station[sid]), ratings=Counter(str(i["rating"]) for i in items), keywords=keywords)
            if role != "merchant":
                continue
            identity = dict(stationId=sid, stationName=s["name"])
            current = s["fastPricing"]["servicePrice"]
            if s["freeFastGuns"] >= 2 and not s["queueCount"] and current > .01:
                pricing.append(dict(**identity, currentFastServicePrice=current,
                                    suggestedFastServicePrice=max(1, cents(current) - 2) / 100,
                                    reason="吸引平谷客流，提高快充位使用率"))
            issues = Counter(t for item in items if item["rating"] < 5 for t in topics(item["comment"]))
            if issues or any(i["rating"] <= 3 for i in items):
                topic, count = issues.most_common(1)[0] if issues else ("其他反馈", sum(i["rating"] <= 3 for i in items))
                reviews.append(dict(**identity, topic=topic, count=count,
                                    action=TOPICS[topic][1] if issues else "查看低星反馈，逐条跟进"))
        if role == "merchant":
            result.update(pricingAdvice=pricing, reviewInsights=reviews)
        else:
            stats["habitStats"] = result["habitStats"] = habit_stats(state.habits.values())
            result["llmStatus"] = dict(mode="builtin", configured=False,
                label="内置智能统计分析引擎（支持配置 SUIKAI_LLM_API_URL 接入企业大模型自动读取汇总文档）")
    title = {"hq_admin": "全网运营汇总", "merchant": "名下场站经营汇总", "ops": "全网硬件巡检汇总"}[role]
    result.update(briefing=brief, summaryDoc=dict(title=title, updatedAt=stamp(), statsJson=stats))
    return result


def insights(result):
    doc = result["summaryDoc"]
    doc["markdown"] = markdown(doc["title"], doc["updatedAt"], doc["statsJson"])
    enhance_briefing(result)
    return result


def enhance_briefing(result):
    if "llmStatus" not in result:
        return
    url, key, model = (os.getenv("SUIKAI_LLM_" + name, "").strip() for name in ("API_URL", "API_KEY", "MODEL"))
    if not (url and key and model):
        return
    result["llmStatus"]["configured"] = True
    body = dict(model=model, messages=[
        dict(role="system", content="仅依据汇总文档，用两句中文概括运营情况与巡检重点。"),
        dict(role="user", content=result["summaryDoc"]["markdown"])])
    try:
        request = urllib.request.Request(url, json.dumps(body).encode(), headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + key})
        with urllib.request.urlopen(request, timeout=3) as response:
            text = json.loads(response.read(65536))["choices"][0]["message"]["content"].strip()
            text.encode()
            if 0 < len(text) <= 300:
                result.update(briefing=text, llmStatus=dict(mode="external", configured=True, label="企业大模型摘要"))
                return
    except Exception:
        # 第三方协议、网络及解码异常均不得影响内置分析，也不回显密钥。
        pass
    result["llmStatus"]["label"] = "企业大模型暂不可用，已使用内置分析"
