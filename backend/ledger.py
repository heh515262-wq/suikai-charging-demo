"""订单计费、三方清分和按流水推导的商家子账本（统一使用 Decimal 四舍五入到分）。"""

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import ceil

from .power import telemetry
from .seed import MERCHANTS

CENT = Decimal("0.01")


def stamp(when=None):
    return (when or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")


def dec(value):
    return Decimal(str(value))


def rmb_dec(value):
    return dec(value).quantize(CENT, rounding=ROUND_HALF_UP)


def cents(amount):
    return int((rmb_dec(amount) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def total(rows, key):
    return sum(cents(row[key]) for row in rows) / 100


def fee_decimals(kwh, elec_price, service_price):
    k = dec(kwh)
    elec = (k * dec(elec_price)).quantize(CENT, rounding=ROUND_HALF_UP)
    service = (k * dec(service_price)).quantize(CENT, rounding=ROUND_HALF_UP)
    return elec, service


def cutoff_kwh(order):
    """二分查找价费分别取整后首次达到封顶的 0.01 度读数。"""
    prepaid = rmb_dec(order["prepayAmount"])
    unit_total = dec(order["elecPrice"]) + dec(order["servicePrice"])
    lo, hi = 0, ceil((prepaid + CENT) * 100 / unit_total)
    while lo < hi:
        mid = (lo + hi) // 2
        elec, service = fee_decimals(mid * CENT, order["elecPrice"], order["servicePrice"])
        if elec + service >= prepaid:
            hi = mid
        else:
            lo = mid + 1
    return lo / 100


def target_kwh(target):
    """按 SOC 与电量均保留两位小数的口径，取首次显示目标值的读数。"""
    kwh = Decimal("0.8") + (target - 35) / Decimal("1.2")
    return float(kwh.quantize(CENT, rounding=ROUND_HALF_UP))


def meter(order, kwh):
    kwh = dec(kwh).quantize(CENT, rounding=ROUND_HALF_UP)
    elec, service = fee_decimals(kwh, order["elecPrice"], order["servicePrice"])
    actual = min(dec(order["prepayAmount"]), elec + service)
    elec = min(elec, actual)
    soc = 35 + max(0, kwh - Decimal("0.8")) * Decimal("1.2")
    soc_cap = 100 if (order.get("autoStopOnTargetSoc") and order.get("targetSoc") == 100) else 99
    order.update(
        kwh=float(kwh),
        currentSoc=float(min(soc_cap, soc.quantize(CENT, rounding=ROUND_HALF_UP))),
        elecFee=float(elec),
        serviceFee=float(actual - elec),
        currentAmount=float(actual),
    )


def live_meter(order, kwh, capacity):
    meter(order, kwh)
    order.update(telemetry(order["ratedPowerKw"], order["currentSoc"]))
    stop_kwh = cutoff_kwh(order)
    if order["autoStopOnTargetSoc"]:
        stop_kwh = min(stop_kwh, target_kwh(order["targetSoc"]))
    stop_soc = min(100 if (order["autoStopOnTargetSoc"] and order["targetSoc"] == 100) else 99,
                   float((35 + max(Decimal("0"), dec(stop_kwh) - Decimal("0.8")) * Decimal("1.2")).quantize(CENT, rounding=ROUND_HALF_UP)))
    effective_target = min(order["targetSoc"], stop_soc) if order["autoStopOnTargetSoc"] else stop_soc
    remaining = max(0, effective_target - order["currentSoc"]) * capacity / 100
    # 预计时间按先触发的停充终点（目标电量或预付上限）与当前功率估算。
    order["estimatedRemainingMinutes"] = ceil(60 * remaining / (order["livePowerKw"] * 0.85)) if remaining > 0 else 0


def settle(order, ended_at):
    meter(order, order["kwh"])
    if "ratedPowerKw" in order:
        order.update(estimatedRemainingMinutes=0, **telemetry(order["ratedPowerKw"], None))
    prepaid = cents(order["prepayAmount"])
    actual = min(prepaid, cents(order["currentAmount"]))
    elec = min(actual, cents(order["elecFee"]))
    service = actual - elec
    platform_dec = (Decimal(service) / Decimal(100) * Decimal("0.10")).quantize(CENT, rounding=ROUND_HALF_UP)
    platform_cents = int((platform_dec * 100).to_integral_value(rounding=ROUND_HALF_UP))
    split = dict(
        gridElecAmount=elec / 100,
        platformFeeAmount=platform_cents / 100,
        merchantShareAmount=(service - platform_cents) / 100,
    )
    order.update(
        status="completed",
        endedAt=ended_at,
        currentAmount=actual / 100,
        actualAmount=actual / 100,
        elecFee=elec / 100,
        serviceFee=service / 100,
        refundAmount=(prepaid - actual) / 100,
        splitDetail=split,
    )
    fields = (
        "orderId",
        "stationId",
        "stationName",
        "merchantId",
        "merchantName",
        "plateNumber",
        "kwh",
        "prepayAmount",
        "actualAmount",
        "refundAmount",
    )
    return {**{k: order[k] for k in fields}, **split, "settledAt": ended_at}


def withdrawal(wid, mid, amount, created_at):
    return dict(
        wdId=wid,
        merchantId=mid,
        merchantName=MERCHANTS[mid],
        amount=amount,
        status="pending",
        createdAt=created_at,
        reviewedAt=None,
    )


def initial_ledger(stations):
    # 保留每站五笔的原金额和顺序，覆盖当日、近日及往月。
    now = datetime.now()
    records = []
    for n, days in enumerate((0, 1, 6, 31, 62)):
        for i, station in enumerate(stations.values(), 1):
            kwh = round(47.5 + (n * 13 + i * 7) % 17 + i * 0.1, 2)
            order = dict(
                orderId=f"ord_seed_{n}{i}",
                stationId=station["id"],
                stationName=station["name"],
                merchantId=station["merchantId"],
                merchantName=station["merchantName"],
                plateNumber=f"粤A·D{62170 + n * 10 + i}",
                elecPrice=station["rates"]["seedElecPrice"],
                servicePrice=station["rates"]["fast"],
                prepayAmount=100.0,
                kwh=kwh,
            )
            day = now - timedelta(days=days)
            at = min(now, day.replace(hour=7 + i, minute=i * 3))
            records.append(settle(order, stamp(at)))
    pending = withdrawal("wd_seed_01", "m_tianhe", 50.0, stamp(now - timedelta(hours=1)))
    return records, [pending]


def subledger(mid, records, withdrawals):
    rows = [r for r in records if r["merchantId"] == mid]
    requests = [w for w in withdrawals if w["merchantId"] == mid]
    # 待审和已支付的资金都不可提现，驳回后自动恢复。
    available = sum(cents(r["merchantShareAmount"]) for r in rows)
    available -= sum(cents(w["amount"]) for w in requests if w["status"] != "rejected")
    paid = total((w for w in requests if w["status"] == "approved"), "amount")
    return dict(
        merchantId=mid,
        merchantName=MERCHANTS[mid],
        availableBalance=available / 100,
        totalSettled=paid,
        gridElecTotal=total(rows, "gridElecAmount"),
    )
