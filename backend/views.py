"""从同一份实时明细构建场站和按角色隔离的看板。"""

import re
import unicodedata
from collections import Counter

from .ai_engine import add_forecasts
from .guide import guide, opening
from .ledger import cents, subledger, total
from .power import gun_view, power_summary
from .seed import MERCHANTS, current_period, tariff


CN_DIGITS = "零〇一二三四五六七八九十百千万亿两壹贰叁肆伍陆柒捌玖拾佰仟"
FINANCE = re.compile(
    r"price|pricing|periodLabel|currentTimeRange|isCurrent|amount|fee|revenue|balance|ledger|settle|withdraw|wallet|"
    r"prepay|refund|freeze|topup|bill|rmb|cny|usd|"
    r"\b(?:turnover|profit|margin|cost|loss|income|money|cash|payment|tax|invoice|discount|subsidy|coupon|tariff|quote|hkd|eur)\b|"
    r"[¥￥$€£₩₽元圆]|"
    r"分账|金额|余额|价格|电价|收费|费用|电费|服务费|停车费|手续费|占桩费|超时费|违约金|押金|账本|营收|营业额|交易额|成交额|销售额|"
    r"收入|收益|盈利|利润|毛利|净利|亏损|损失|赔付|赔偿|补贴|返现|优惠|折扣|成本|报价|消费|回款|款项|钱款|账款|欠款|欠费|尾款|余款|补交|抵扣|赊账|挂账|流水|"
    r"财务|资金|收款|付款|结算|调价|计价|费率|转账|提现|清分|退款|充值|支付|冻结|预付|扣款|扣费|多扣|退差|退回|钱包|账单|发票|开票|税率|"
    r"实扣|实收|实付|单价|总价|差价|原价|现价|均价|会员价|每度|/度|度电|块钱|毛钱|分钱|付了|花了|赚了|亏了|赔了|总计|合计|一共|总共|"
    rf"[{CN_DIGITS}\d]+\s*[块毛角分元圆钱币刀](?![钟析配类流开别支])|"
    r"\d+\.\d{1,2}",
    re.I,
)
ANY_NUM = re.compile(
    r"\d|[零〇两二三四五六七八九十百千万亿壹贰叁肆伍陆柒捌玖拾佰仟]|"
    rf"一(?=[{CN_DIGITS}度块毛角分元圆钱币伏安瓦])"
)
POWER_TEXT = re.compile(
    r"功率|负载|负荷|电压|电流|伏特|安培|瓦特|千瓦|兆瓦|千伏|毫安|安时|千伏安|电能|"
    r"kW|livePower|ratedCapacity|loadPercent|overload|voltageV|currentA|chargeSessionId|timeRange|nextLowPeriodTip|"
    r"\b(?:MW|kVA|kV|mA|kWh|voltage|amperage|wattage)\b|"
    rf"(?:[{CN_DIGITS}]+|\d+(?:\.\d+)?)\s*(?:伏特?|安培?|瓦特?|kW|MW|kVA|kV|mA|kWh|[伏瓦]|安(?![全排装稳心静]))|"
    rf"[{CN_DIGITS}]+\s*(?:V|A|W)\b",
    re.I,
)


PLATE_WHITELIST = re.compile(
    r"^[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼港澳使领]"
    r"[A-HJ-NP-Z][·•.\-\s]?[A-HJ-NP-Z0-9]{4,6}[挂学警港澳]?$"
)


def ops_plate(value):
    if not value or not PLATE_WHITELIST.fullmatch(value):
        return "已隐藏"
    return ops_text(value)


def ops_text(value, strict_numbers=False):
    # 工单和车牌来自用户输入，按整段隐藏，避免只移除货币符号而留下金额或实时电气参数。
    if not value:
        return value
    if (FINANCE.search(value) or POWER_TEXT.search(value) or (strict_numbers and ANY_NUM.search(value))
            or any(unicodedata.category(c) == "Sc" for c in value)):
        return "已隐藏"
    return value


def ops_gun(gun):
    # 电压和电流组合可还原实时功率，运维只返回设备标识、额定值、状态和 SOC。
    fields = ("gunId", "gunCode", "label", "type", "powerKw", "status", "currentSoc")
    return dict({k: gun[k] for k in fields}, faultReason=ops_text(gun["faultReason"], strict_numbers=True))


def ops_job(job):
    return dict(
        job,
        faultReason=ops_text(job["faultReason"], strict_numbers=True),
        resolvedNote=ops_text(job["resolvedNote"], strict_numbers=True),
    )


PRICE_FIELDS = ("elecPrice", "servicePrice", "totalPrice")
TARIFF_FIELDS = (*PRICE_FIELDS, "periodLabel", "currentTimeRange", "priceSchedule")


def station_view(station, hardware_only=False, current=None):
    guns = [ops_gun(g) if hardware_only else gun_view(g) for g in station["guns"]]
    fast = sum(g["type"] == "fast" for g in guns)
    idle = [g for g in guns if g["status"] == "idle"]
    free = len(idle)
    free_fast = sum(g["type"] == "fast" for g in idle)
    faults = sum(g["status"] == "fault" for g in guns)
    count = len(station["queueVehicles"])
    if free:
        tag = "idle_ample" if free >= 3 else "idle_tight"
    else:
        tag = "maintenance" if faults == len(guns) else "queuing"

    if hardware_only:
        # 白名单避免运维端带出分时价格、提示中的金额或后续新增的财务字段。
        fields = ("id", "name", "merchantId", "merchantName", "district", "address",
                  "distanceKm", "lat", "lng")
        result = {k: station[k] for k in fields}
        result["queueVehicles"] = [ops_plate(v) for v in station["queueVehicles"]]
    else:
        current = current or current_period()
        fast_price = tariff(station, "fast", current)
        slow_price = tariff(station, "slow", current)
        result = {k: v for k, v in station.items() if k != "rates"}
        result.update({k: fast_price[k] for k in TARIFF_FIELDS})
        result.update(fastPricing=fast_price, slowPricing=slow_price,
                      priceVersion=station["rates"]["version"],
                      minTotalPrice=min(p["totalPrice"] for p in (fast_price, slow_price) if p),
                      nextLowPeriodTip=f"00:00-08:00 低谷电价 ¥{fast_price['priceSchedule'][0]['totalPrice']:.2f}/度")
        for gun in guns:
            price = result[gun["type"] + "Pricing"]
            gun.update({k: price[k] for k in PRICE_FIELDS})
        result.update(power_summary(guns, "livePowerKw", "powerKw"))
    result["guns"] = guns
    if faults:
        health = "fault"
    elif not hardware_only and result["loadPercent"] >= 80:
        health = "overload"
    elif count or not free:
        health = "queuing"
    else:
        health = "normal"
    result.update(healthStatus=health, statusTag=tag, freeFastGuns=free_fast, totalFastGuns=fast,
                  freeSlowGuns=free - free_fast, totalSlowGuns=len(guns) - fast,
                  freeTotalGuns=free, totalGuns=len(guns), faultGuns=faults,
                  chargingGuns=len(guns) - free - faults, queueCount=count,
                  estimatedWaitMinutes=0 if free else max(count, 1) * 5)
    return result


def public_stations(state, mode, keyword):
    current = current_period()
    rows = [station_view(s, current=current) for s in state.stations.values()]
    for row in rows:
        sid = row["id"]
        row["guide"] = guide(state.guides[sid], state.reviews[sid], state.review_versions[sid])
    add_forecasts(rows, state.records, state.guides)
    rows = [s for s in rows if any(keyword in s[key] for key in ("name", "district", "address"))]
    if mode == "no_queue":
        rows = [s for s in rows if s["freeTotalGuns"] and s["guide"]["isOpen"]]
    elif mode == "free_parking":
        rows = [s for s in rows if s["freeParking"]]
    elif mode == "low_price":
        rows.sort(key=lambda s: s["minTotalPrice"])
    summary = dict(stationCount=len(rows), totalFreeGuns=sum(s["freeTotalGuns"] for s in rows),
                   totalGuns=sum(s["totalGuns"] for s in rows),
                   queuingStationCount=sum(s["statusTag"] == "queuing" for s in rows),
                   totalQueuingCars=sum(s["queueCount"] for s in rows))
    summary.update(totalLivePowerKw=round(sum(s["totalLivePowerKw"] for s in rows), 1),
                   ratedCapacityKw=sum(s["ratedCapacityKw"] for s in rows))
    return dict(stations=rows, summary=summary)


def visible_stations(state, user):
    return {sid: s for sid, s in state.stations.items()
            if user["role"] != "merchant" or s["merchantId"] == user["merchantId"]}


def energy_report(state, user, period, selected, station_id):
    """从可见的已结算流水汇总。逐笔按百分之一度、分累加，不按现价重算。"""
    stations = visible_stations(state, user)
    width = {"history": 7, "month": 10, "day": 13}[period]
    by_station = {sid: [] for sid in stations if not station_id or station_id == sid}
    by_time = {}
    rows = []
    for row in state.records:
        sid, at = row["stationId"], row["settledAt"]
        if sid not in by_station or not at.startswith(selected):
            continue
        rows.append(row)
        by_station[sid].append(row)
        by_time.setdefault(at[:width], []).append(row)

    def summary(records):
        return dict(orderCount=len(records), kwh=sum(cents(r["kwh"]) for r in records) / 100,
                    elecFee=total(records, "gridElecAmount"))

    return dict(period=period, date=selected, stationId=station_id, totals=summary(rows),
                breakdown=[dict(key=k, **summary(by_time[k])) for k in sorted(by_time, reverse=True)],
                stations=[dict(stationId=sid, stationName=stations[sid]["name"], **summary(items))
                          for sid, items in by_station.items()])


def dashboard(state, user):
    role = user["role"]
    mid = user["merchantId"]
    visible = visible_stations(state, user)
    current = current_period() if role != "ops" else None
    stations = [station_view(s, hardware_only=role == "ops", current=current) for s in visible.values()]
    jobs = [w for w in state.jobs if w["stationId"] in visible]
    pending = Counter(w["stationId"] for w in jobs if w["status"] != "resolved")
    for station in stations:
        station["openWorkOrderCount"] = pending[station["id"]]
    metrics = dict(stationCount=len(stations), totalGuns=sum(s["totalGuns"] for s in stations),
                   idleGuns=sum(s["freeTotalGuns"] for s in stations),
                   chargingGuns=sum(s["chargingGuns"] for s in stations),
                   faultGuns=sum(s["faultGuns"] for s in stations),
                   totalQueuingCars=sum(s["queueCount"] for s in stations),
                   faultStationCount=sum(s["faultGuns"] > 0 for s in stations),
                   openWorkOrderCount=sum(pending.values()))
    result = dict(roleView=role, metrics=metrics, stations=stations, workOrders=jobs,
                  clearingLedger=None)
    if role == "ops":
        add_forecasts(stations, state.records, state.guides, hardware_only=True)
        result["workOrders"] = [ops_job(job) for job in jobs]
        return result

    metrics.update(power_summary(stations, "totalLivePowerKw", "ratedCapacityKw"))
    metrics["overloadStationCount"] = sum(s["healthStatus"] == "overload" for s in stations)
    for station in stations:
        sid = station["id"]
        reviews = state.reviews[sid]
        station["management"] = dict(**opening(state.guides[sid]), reviewCount=len(reviews),
                                     pendingCount=sum(not r.get("replies") for r in reviews.values()),
                                     reviewVersion=state.review_versions[sid])
        for gun in station["guns"]:
            if gun["status"] == "charging":
                gun["chargeSessionId"] = state.charge_sessions[gun["gunId"]]
                gun["hasOrder"] = gun["chargeSessionId"] in state.orders

    records = [r for r in state.records if r["stationId"] in visible]
    add_forecasts(stations, records, state.guides)
    withdrawals = [w for w in state.withdrawals if role != "merchant" or w["merchantId"] == mid]
    metrics["orderCount"] = len(records)
    for s in stations:
        rows = (r for r in records if r["stationId"] == s["id"])
        s["revenue"] = total(rows, "actualAmount")
    ledger = dict(records=records, withdrawals=withdrawals)
    result["clearingLedger"] = ledger
    if role == "merchant":
        mine = subledger(mid, records, withdrawals)
        ledger["myLedger"] = mine
        metrics.update(merchantAvailableBalance=mine["availableBalance"],
                       merchantTotalSettled=mine["totalSettled"],
                       merchantGridElecTotal=mine["gridElecTotal"])
    else:
        ledgers = [subledger(m, records, withdrawals) for m in MERCHANTS]
        ledger["merchantSubLedgers"] = ledgers
        metrics.update(escrowTotalAmount=total(records, "actualAmount"),
                       gridPoolAmount=total(records, "gridElecAmount"),
                       merchantAvailableTotal=total(ledgers, "availableBalance"),
                       platformFeeTotal=total(records, "platformFeeAmount"),
                       pendingWithdrawalCount=sum(w["status"] == "pending" for w in withdrawals))
    return result
