"""从同一份实时明细构建场站和按角色隔离的看板。"""

from .ledger import subledger, total
from .seed import MERCHANTS


def station_view(station, hardware_only=False):
    guns = station["guns"]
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
                  "distanceKm", "lat", "lng", "guns", "queueVehicles")
        result = {k: station[k] for k in fields}
    else:
        result = station.copy()
    result.update(statusTag=tag, freeFastGuns=free_fast, totalFastGuns=fast,
                  freeSlowGuns=free - free_fast, totalSlowGuns=len(guns) - fast,
                  freeTotalGuns=free, totalGuns=len(guns), faultGuns=faults,
                  chargingGuns=len(guns) - free - faults, queueCount=count,
                  estimatedWaitMinutes=0 if free else max(count, 1) * 5)
    return result


def public_stations(stations, mode, keyword):
    rows = [station_view(s) for s in stations
            if keyword in s["name"] or keyword in s["district"]]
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
    return dict(stations=rows, summary=summary)


def dashboard(state, user):
    role = user["role"]
    mid = user["merchantId"]
    visible = {sid: s for sid, s in state.stations.items()
               if role != "merchant" or s["merchantId"] == mid}
    stations = [station_view(s, hardware_only=role == "ops") for s in visible.values()]
    jobs = [w for w in state.jobs if w["stationId"] in visible]
    metrics = dict(stationCount=len(stations), totalGuns=sum(s["totalGuns"] for s in stations),
                   idleGuns=sum(s["freeTotalGuns"] for s in stations),
                   chargingGuns=sum(s["chargingGuns"] for s in stations),
                   faultGuns=sum(s["faultGuns"] for s in stations),
                   totalQueuingCars=sum(s["queueCount"] for s in stations),
                   openWorkOrderCount=sum(w["status"] != "resolved" for w in jobs))
    result = dict(roleView=role, metrics=metrics, stations=stations, workOrders=jobs,
                  clearingLedger=None)
    if role == "ops":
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
