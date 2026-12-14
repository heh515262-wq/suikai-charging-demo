"""每个 HTTP 服务实例独立的内存状态，调用方持锁执行一次完整请求。"""

from math import isfinite
from time import monotonic
from uuid import uuid4

from .ledger import cutoff_kwh, initial_ledger, meter, settle, stamp, subledger, withdrawal
from .seed import ACCOUNTS, make_stations, tariff
from .views import station_view


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def required(body, key):
    value = body.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, f"请提供有效的 {key}")
    return value.strip()


def money(body, key, maximum=2**46):
    value = body.get(key)
    if (type(value) not in (float, int) or not 0 < value <= maximum or
            not isfinite(value) or round(value, 2) != value):
        raise ApiError(400, f"{key} 必须是合理的正数，最多保留两位小数")
    return value


def find(rows, key, value):
    for row in rows:
        if row[key] == value:
            return row
    raise ApiError(404, "未找到指定记录")


def require_role(user, *roles):
    if user["role"] not in roles:
        raise ApiError(403, "当前角色无权访问此接口")


def check_owner(user, station):
    if user["role"] == "merchant" and user["merchantId"] != station["merchantId"]:
        raise ApiError(403, "无权操作其他商家的场站")


def suggestion(reason):
    if "急停" in reason:
        return "隔离故障车位，核实急停触发原因并查看告警记录。由持证人员确认隐患消除后按规程复位，试充并记录结果。"
    if "扣" in reason or "枪头" in reason:
        return "暂停使用并设置警示。由持证人员按规程断电验电，检查枪头卡扣、插针和锁止反馈，修复后复测绝缘并试充。"
    return "隔离故障车位，记录设备告警码。由持证人员按规程断电验电，检查线缆、连接器和绝缘状态，排除故障后试充。"


class State:
    def __init__(self):
        self.sessions = {}
        self.reset()

    def reset(self):
        self.stations = make_stations()
        self.records, self.withdrawals = initial_ledger(self.stations)
        self.tickets = {}
        self.queue_serial = {k: len(s["queueVehicles"]) for k, s in self.stations.items()}
        self.orders = {}
        self.active = {}
        self.jobs = []
        for station in self.stations.values():
            for gun in station["guns"]:
                if gun["status"] == "fault":
                    self.mark_fault(station, gun, gun["faultReason"])
        return {"reset": True}

    def login(self, body):
        username = body.get("username")
        entry = ACCOUNTS.get(username) if isinstance(username, str) else None
        if not entry or entry[0] != body.get("password"):
            raise ApiError(401, "账号或密码错误")
        user = dict(entry[1], username=username)
        portal = body.get("portal")
        if portal not in ("customer", "enterprise"):
            raise ApiError(400, "登录门户无效")
        if (portal == "customer") != (user["role"] == "customer"):
            raise ApiError(403, "该账号不能登录此门户")
        token = uuid4().hex
        self.sessions[token] = user
        return dict(token=token, user=user)

    def station(self, sid):
        if sid not in self.stations:
            raise ApiError(404, "场站不存在")
        return self.stations[sid]

    def active_queue(self, uid):
        ticket = self.tickets.get(uid)
        if ticket is None:
            return None
        station = self.station(ticket["stationId"])
        ahead = station["queueVehicles"].index(ticket["plateNumber"])
        wait = 0 if station_view(station)["freeTotalGuns"] else (ahead + 1) * 5
        return dict(ticket, aheadCount=ahead, estimatedWaitMinutes=wait)

    def cancel_ticket(self, uid, station):
        if self.tickets.get(uid, {}).get("stationId") != station["id"]:
            raise ApiError(404, "您在此站没有排队记录")
        ticket = self.tickets.pop(uid)
        station["queueVehicles"].remove(ticket["plateNumber"])
        return dict(cancelled=True, stationQueueCount=len(station["queueVehicles"]))

    def queue(self, user, body):
        uid = user["id"]
        sid = required(body, "stationId")
        station = self.station(sid)
        action = required(body, "action")
        if action == "cancel":
            return self.cancel_ticket(uid, station)
        if action != "join":
            raise ApiError(400, "排队操作无效")
        if uid in self.active or uid in self.tickets:
            raise ApiError(409, "您已在排队或充电中")
        if station_view(station)["freeTotalGuns"]:
            raise ApiError(400, "该站有空闲枪，无需排队")
        self.queue_serial[sid] += 1
        station["queueVehicles"].append(user["plateNumber"])
        self.tickets[uid] = dict(ticketId=uuid4().hex, stationId=sid, stationName=station["name"],
                                 queueNo=f"Q{self.queue_serial[sid]:02}",
                                 plateNumber=user["plateNumber"], joinedAt=stamp())
        view = station_view(station)
        return dict(activeQueue=self.active_queue(uid), queueCount=view["queueCount"],
                    estimatedWaitMinutes=view["estimatedWaitMinutes"])

    def start(self, user, body):
        uid = user["id"]
        if uid in self.active:
            raise ApiError(409, "已有充电中的订单")
        station = self.station(required(body, "stationId"))
        gun = find(station["guns"], "gunId", required(body, "gunId"))
        if gun["status"] != "idle":
            raise ApiError(409, "该枪当前不可用")
        prepaid = money(body, "prepayAmount")
        sid = station["id"]
        if self.tickets.get(uid, {}).get("stationId") == sid:
            self.cancel_ticket(uid, station)
        order = dict(orderId=uuid4().hex, stationId=sid, stationName=station["name"],
                     merchantId=station["merchantId"], merchantName=station["merchantName"],
                     gunId=gun["gunId"], gunLabel=gun["label"], plateNumber=user["plateNumber"],
                     prepayAmount=prepaid, elecPrice=station["elecPrice"],
                     servicePrice=station["servicePrice"], totalPrice=station["totalPrice"],
                     status="charging", startedAt=stamp(), endedAt=None, actualAmount=None,
                     refundAmount=None, splitDetail=None)
        meter(order, 0.8)
        gun.update(status="charging", currentSoc=order["currentSoc"])
        self.orders[order["orderId"]] = (uid, order)
        self.active[uid] = (order, gun, monotonic())
        return {"order": order}

    def advance(self, uid, stop=False):
        order, gun, started = self.active[uid]
        # 从起点计量，并按预付金额物理断电上限封顶电量，避免延迟查询导致过充挤占服务费分账。
        raw_kwh = round(0.8 + max(0.0, monotonic() - started) * 0.35, 2)
        capped_kwh = min(raw_kwh, cutoff_kwh(order))
        meter(order, capped_kwh)
        gun["currentSoc"] = order["currentSoc"]
        if stop or order["currentAmount"] >= order["prepayAmount"]:
            self.records.insert(0, settle(order, stamp()))
            gun.update(status="idle", currentSoc=None)
            del self.active[uid]

    def advance_all(self):
        for uid in list(self.active):
            self.advance(uid)

    def stop(self, uid, oid):
        if oid not in self.orders:
            raise ApiError(404, "订单不存在")
        owner, order = self.orders[oid]
        if owner != uid:
            raise ApiError(403, "无权操作他人订单")
        if order["status"] != "charging":
            raise ApiError(409, "订单已结算")
        self.advance(uid, stop=True)
        return {"order": order}

    def customer_state(self, uid):
        if uid in self.active:
            self.advance(uid)
        history = [o for owner, o in reversed(self.orders.values()) if owner == uid]
        return dict(activeQueue=self.active_queue(uid), orders=history,
                    activeOrder=self.active[uid][0] if uid in self.active else None)

    def change_price(self, user, sid, body):
        require_role(user, "merchant", "hq_admin")
        station = self.station(sid)
        check_owner(user, station)
        elec = money(body, "elecPrice", 10)
        service = money(body, "servicePrice", 10)
        station.update(tariff(station["periodLabel"], elec, service))
        return station_view(station)

    def open_job(self, gun):
        return next((job for job in self.jobs if job["gunId"] == gun["gunId"]
                     and job["status"] != "resolved"), None)

    def mark_fault(self, station, gun, reason):
        if gun["status"] == "charging":
            raise ApiError(409, "充电中的枪不能锁定")
        job = self.open_job(gun)
        if job is None:
            job = dict(woId=uuid4().hex, stationId=station["id"], stationName=station["name"],
                       gunId=gun["gunId"], gunLabel=gun["label"], status="pending",
                       assignee=None, createdAt=stamp(), resolvedNote=None,
                       faultReason=reason, suggestAction=suggestion(reason))
            self.jobs.insert(0, job)
            gun.update(status="fault", faultReason=reason, currentSoc=None)
        elif job["status"] == "pending":
            job.update(faultReason=reason, suggestAction=suggestion(reason))
            gun.update(status="fault", faultReason=reason, currentSoc=None)
        return job

    @staticmethod
    def restore(gun, job, user, note):
        gun.update(status="idle", faultReason=None, currentSoc=None)
        if job:
            job.update(status="resolved", resolvedNote=note,
                       assignee=job["assignee"] or user["displayName"])

    def report_fault(self, body):
        station = self.station(required(body, "stationId"))
        gun = find(station["guns"], "gunId", required(body, "gunId"))
        return {"workOrder": self.mark_fault(station, gun, required(body, "reason"))}

    def gun_status(self, user, gid, body):
        station = self.station(gid.partition("_g")[0])
        check_owner(user, station)
        gun = find(station["guns"], "gunId", gid)
        if gun["status"] == "charging":
            raise ApiError(409, "充电中无法更改枪口状态")
        status = required(body, "status")
        reason = body.get("reason", "")
        if not isinstance(reason, str):
            raise ApiError(400, "原因应为文本")
        if status == "fault":
            job = self.mark_fault(station, gun, reason.strip() or "定期检修")
        elif status == "idle":
            job = self.open_job(gun)
            self.restore(gun, job, user, reason.strip() or "已恢复空闲")
        else:
            raise ApiError(400, "枪口状态无效")
        return dict(gun=gun, workOrder=job)

    def act_on_job(self, user, wid, body):
        require_role(user, "ops", "hq_admin")
        job = find(self.jobs, "woId", wid)
        action = required(body, "action")
        note = body.get("note", "")
        if not isinstance(note, str) or action not in ("accept", "resolve"):
            raise ApiError(400, "工单操作或备注无效")
        if job["status"] == "resolved" or (action == "accept" and job["status"] != "pending"):
            raise ApiError(409, "工单当前状态不支持此操作")
        if action == "accept":
            job.update(status="in_progress", assignee=user["displayName"])
        else:
            station = self.station(job["stationId"])
            self.restore(find(station["guns"], "gunId", job["gunId"]), job, user, note)
        return {"workOrder": job}

    def withdraw(self, user, body):
        require_role(user, "merchant")
        mid = user["merchantId"]
        ledger = subledger(mid, self.records, self.withdrawals)
        amount = money(body, "amount", ledger["availableBalance"])
        request = withdrawal(uuid4().hex, mid, amount, stamp())
        self.withdrawals.insert(0, request)
        return {"withdrawal": request}

    def review(self, user, wid, body):
        require_role(user, "hq_admin")
        request = find(self.withdrawals, "wdId", wid)
        if request["status"] != "pending":
            raise ApiError(409, "该提现单已审批")
        decision = required(body, "decision")
        if decision not in ("approve", "reject"):
            raise ApiError(400, "审批决定无效")
        request.update(status="approved" if decision == "approve" else "rejected", reviewedAt=stamp())
        return {"withdrawal": request}
