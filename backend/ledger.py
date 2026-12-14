"""订单计费、三方清分和按流水推导的商家子账本（统一使用 Decimal 四舍五入到分）。"""

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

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
    """计算达到预付封顶金额时的精确物理断电电量（0.01 度步进，最低为启动初始 0.80 度）。"""
    prepaid = rmb_dec(order["prepayAmount"])
    unit_total = dec(order["elecPrice"]) + dec(order["servicePrice"])
    est_ticks = int((prepaid / unit_total) * 100) if unit_total > 0 else 80
    ticks = max(80, est_ticks - 120)
    while True:
        kwh_val = Decimal(ticks) / Decimal(100)
        elec, service = fee_decimals(kwh_val, order["elecPrice"], order["servicePrice"])
        if elec + service >= prepaid:
            return float(kwh_val)
        ticks += 1


def meter(order, kwh):
    kwh_clean = float(dec(kwh).quantize(CENT, rounding=ROUND_HALF_UP))
    elec, service = fee_decimals(kwh_clean, order["elecPrice"], order["servicePrice"])
    soc_val = min(Decimal("99"), (Decimal("35") + (dec(kwh_clean) - Decimal("0.8")) * Decimal("1.2")).quantize(CENT, rounding=ROUND_HALF_UP))
    order.update(
        kwh=kwh_clean,
        currentSoc=float(soc_val),
        elecFee=float(elec),
        serviceFee=float(service),
        currentAmount=float(elec + service),
    )


def settle(order, ended_at):
    meter(order, max(1.5, order["kwh"]))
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
    # 每站五笔历史订单，直接用实时订单的封顶、退款和分账规则生成。
    now = datetime.now()
    records = []
    for n in range(5):
        for i, station in enumerate(stations.values(), 1):
            kwh = round(47.5 + (n * 13 + i * 7) % 17 + i * 0.1, 2)
            order = dict(
                orderId=f"ord_seed_{n}{i}",
                stationId=station["id"],
                stationName=station["name"],
                merchantId=station["merchantId"],
                merchantName=station["merchantName"],
                plateNumber=f"粤A·D{62170 + n * 10 + i}",
                elecPrice=station["elecPrice"],
                servicePrice=station["servicePrice"],
                prepayAmount=100.0,
                kwh=kwh,
            )
            records.append(settle(order, stamp(now - timedelta(hours=2 + n * 4, minutes=i * 9))))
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
