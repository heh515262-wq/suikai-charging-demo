"""从同一份实时明细构建场站和按角色隔离的看板。"""

import re
from collections import Counter

from .ledger import subledger, total
from .power import gun_view, power_summary
from .seed import MERCHANTS


FINANCE = re.compile(
    r"price|amount|fee|revenue|balance|ledger|settle|withdraw|wallet|prepay|refund|freeze|topup|bill|rmb|cny|usd|[¥￥$元圆]|"
    r"分账|金额|余额|价格|电价|收费|费用|电费|服务费|账本|营收|提现|清分|退款|充值|支付|冻结|预付|扣款|扣费|多扣|退差|退回|钱包|账单|实扣|实收|单价|块钱|付了|花了|总计|合计|一共|总共|"
    r"[零一二三四五六七八九十百千万两壹贰叁肆伍陆柒捌玖拾佰仟\d]+\s*[块毛角分元圆钱币]|"
    r"\d+\.\d{1,2}",
    re.I,
)
ANY_NUM = re.compile(r"\d")


def ops_text(value, strict_numbers=False):
    # 工单和车牌来自用户输入，按整段隐藏，避免只移除货币符号而留下金额。
    if not value:
        return value
    if FINANCE.search(value) or (strict_numbers and ANY_NUM.search(value)):
        return "已隐藏"
    return value


def ops_gun(gun):
    return dict(gun_view(gun), faultReason=ops_text(gun["faultReason"], strict_numbers=True))


def ops_job(job):
    return dict(
        job,
        faultReason=ops_text(job["faultReason"], strict_numbers=True),
        resolvedNote=ops_text(job["resolvedNote"], strict_numbers=True),
    )


def station_view(station, hardware_only=False):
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
        result["queueVehicles"] = [ops_text(v) for v in station["queueVehicles"]]
    else:
        result = station.copy()
    result.update(guns=guns, **power_summary(guns, "livePowerKw", "powerKw"))
    if faults:
        health = "fault"
    elif result["loadPercent"] >= 80:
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


def public_stations(stations, mode, keyword):
    rows = [station_view(s) for s in stations
            if any(keyword in s[key] for key in ("name", "district", "address"))]
    if mode == "no_queue":
        rows = [s for s in rows if s["freeTotalGuns"]]
    elif mode == "free_parking":
        rows = [s for s in rows if s["freeParking"]]
    elif mode == "low_price":
        rows.sort(key=lambda s: s["totalPrice"])
    summary = dict(stationCount=len(rows), totalFreeGuns=sum(s["freeTotalGuns"] for s in rows),
                   totalGuns=sum(s["totalGuns"] for s in rows),
                   queuingStationCount=sum(s["statusTag"] == "queuing" for s in rows),
                   totalQueuingCars=sum(s["queueCount"] for s in rows))
    summary.update(totalLivePowerKw=round(sum(s["totalLivePowerKw"] for s in rows), 1),
                   ratedCapacityKw=sum(s["ratedCapacityKw"] for s in rows))
    return dict(stations=rows, summary=summary)


def dashboard(state, user):
    role = user["role"]
    mid = user["merchantId"]
    visible = {sid: s for sid, s in state.stations.items()
               if role != "merchant" or s["merchantId"] == mid}
    stations = [station_view(s, hardware_only=role == "ops") for s in visible.values()]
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
                   overloadStationCount=sum(s["healthStatus"] == "overload" for s in stations),
                   openWorkOrderCount=sum(pending.values()))
    metrics.update(power_summary(stations, "totalLivePowerKw", "ratedCapacityKw"))
    result = dict(roleView=role, metrics=metrics, stations=stations, workOrders=jobs,
                  clearingLedger=None)
    if role == "ops":
        result["workOrders"] = [ops_job(job) for job in jobs]
        return result

    records = [r for r in state.records if r["stationId"] in visible]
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
