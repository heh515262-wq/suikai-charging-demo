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


def add_forecasts(stations, hardware_only=False):
    """调用方先限定可见站点。车流窗口与电价时段独立。"""
    now = seed.guangzhou_now().strftime("%H:%M")
    for s in stations:
        busy = s["id"] in HOT
        windows = ["12:00-14:00", "17:30-20:00"] if busy else ["18:00-20:00"]
        queue = s["queueCount"]
        usage = s["chargingGuns"] / max(1, s["totalGuns"] - s["faultGuns"])
        high = queue > 0 or usage >= .85 or (busy and usage >= .65)
        level = "high" if high else "medium" if busy or usage >= .5 else "low"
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
        tip = f"建议在 {windows[-1][-5:]} 后错峰充电"
        if target:
            tip = f"可去{target['name']}（空闲 {target['freeTotalGuns']} 枪），或 20:00 后错峰"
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


def saving_window(guide, price, slot):
    """只在营业时间内比较低谷和平段，避开午晚车流高峰。"""
    start, end = guide["opensAt"], guide["closesAt"]
    if guide["mode"] == "allDay":
        hours = [("00:00", "24:00")]
    elif start > end:
        hours = [(start, "24:00"), ("00:00", end)]
    else:
        hours = [(start, end)]
    rates = {r["period"]: r["totalPrice"] for r in price["priceSchedule"]}
    choices = []
    for label, a, b, preferred in (("低谷", "00:00", "08:00", ("night", "morning")),
                                  ("平段", "08:00", "10:00", ("morning",)),
                                  ("平段", "20:00", "24:00", ("evening", "night"))):
        for opens, closes in hours:
            left, right = max(a, opens), min(b, closes)
            if left < right:
                choices.append((rates[label], slot not in preferred, f"{left}-{right} {label}"))
    if not choices or min(choices)[0] > price["totalPrice"]:
        return price["totalPrice"], "当前营业时段"
    rate, _, window = min(choices)
    return rate, window


def customer_advice(habit, orders, stations):
    visits = Counter(o["stationId"] for o in orders)
    kind = habit["preferredChargeType"]
    if orders and not habit["completed"]:
        kind = Counter(o["chargeType"] for o in orders).most_common(1)[0][0]
    cheap = habit["priority"] == "cheapest"
    options = []
    for s in stations:
        if not s["guide"]["isOpen"]:
            continue
        for k in ("fast", "slow"):
            if not any(g["type"] == k and g["status"] != "fault" for g in s["guns"]):
                continue
            free = s["free" + k.title() + "Guns"]
            price = s[k + "Pricing"]["totalPrice"]
            score = (not free or bool(s["queueCount"]), preference(s, habit),
                     kind != "any" and kind != k, habit["priority"] == "fastest" and k != "fast",
                     s["queueCount"], -visits[s["id"]] if not habit["completed"] else 0,
                     price if cheap else -free, -visits[s["id"]], price, s["distanceKm"])
            options.append((score, s, k))
    if not options:
        insight = dict(headline="暂无可用场站", summary="请稍后再查看空闲枪口。出发前请确认营业时间。",
                       potentialMonthlySavingYuan=0, suggestedWindow="营业后")
        return dict(habitProfile=habit, recommendation=None, monthlyAiInsight=insight)

    _, s, k = min(options, key=lambda item: item[0])
    price = s[k + "Pricing"]
    units = habit["usualKwh"]
    slot = LABELS[habit["usualTimeSlot"]]
    wait = s["estimatedWaitMinutes"] or 5 * s["queueCount"]
    window = "20:00 后错峰" if wait else "现在前往（免排队）"
    current = price["totalPrice"]
    peak = price["priceSchedule"][2]["totalPrice"]
    low, suggested = saving_window(s["guide"], price, habit["usualTimeSlot"])
    if cheap and low < current and habit["usualTimeSlot"] in ("night", "morning"):
        window = suggested
    saving = max(0, cents(peak) - cents(current)) * units / 100
    reason = (f"{s['district']} · {LABELS[habit['priority']]}，{LABELS[k]}空闲 {s['free'+k.title()+'Guns']} 枪，"
              f"按现价充 {units} 度比本站高峰价预计省 ¥{saving:.2f}")
    rec = dict(basedOnHabit=habit["completed"], stationId=s["id"], stationName=s["name"],
               district=s["district"], recommendedTimeWindow=window, recommendedChargeType=k,
               unitPrice=current, estimatedSavingYuan=saving, waitMinutes=wait, reason=reason)
    month = [o for o in orders if o["endedAt"].startswith(stamp()[:7])]
    potential = (max(0, cents(total(month, "actualAmount")) - cents(low * total(month, "kwh"))) / 100
                 if month else max(0, cents(current) - cents(low)) * units / 100)
    history = ""
    if orders:
        favorite = Counter(o["stationName"] for o in orders).most_common(1)[0][0]
        usual = Counter(o["periodLabel"] for o in orders).most_common(1)[0][0]
        history = f"常去{favorite}，多在{usual}充电。"
    basis = f"本月已充 {total(month, 'kwh'):g} 度" if month else f"按每月充一次 {units} 度估算"
    note = f"如果您{slot}常充 {units} 度" if habit["completed"] else "如果时间宽松"
    summary = (f"{history}{basis}，可对比{s['name']} {suggested}的{LABELS[k]}价。"
               f"{note}，也可比较慢充价，出发前请确认空闲枪口。")
    insight = dict(headline=f"错峰充电预计每月可省 ¥{potential:.2f}", summary=summary,
                   potentialMonthlySavingYuan=potential, suggestedWindow=suggested)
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
                utilizationPercent=round(100 * s["chargingGuns"] / s["totalGuns"]),
                fastIdlePercent=idle("Fast"), slowIdlePercent=idle("Slow"),
                openWorkOrderCount=s["openWorkOrderCount"], peakForecast=s["peakForecast"])


def deployment(row):
    if row["faultGuns"]:
        action = "先恢复故障枪，再评估加桩"
    elif row["queueCount"] or row["utilizationPercent"] >= 80:
        action = "评估增设 2 把快充枪，优先缓解排队"
    elif row["slowIdlePercent"] == 100 and row["fastIdlePercent"] <= 50:
        action = "评估将 1 个慢充位改为快充位"
    else:
        action = "保持现有配比，引导平谷时段到站"
    reason = f"在充率 {row['utilizationPercent']}% · 排队 {row['queueCount']} 车 · 故障 {row['faultGuns']} 枪"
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
                                    reason=f"快充空闲 {s['freeFastGuns']} 枪，建议小幅下调吸引平谷客流"))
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
