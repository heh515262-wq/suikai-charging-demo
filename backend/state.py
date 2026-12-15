"""每个 HTTP 服务实例独立的内存状态，调用方持锁执行一次完整请求。"""

import re
from math import isfinite
from time import monotonic
from uuid import uuid4

from .ledger import (cutoff_kwh, dec, initial_ledger, live_meter, rmb_dec, settle,
                     stamp, subledger, target_kwh, withdrawal)
from .power import gun_view
from .seed import ACCOUNTS, BALANCES, customer_settings, make_stations, tariff
from .views import ops_job, ops_gun, station_view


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
            not isfinite(value) or rmb_dec(value) != dec(value)):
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


def norm_plate(plate):
    return re.sub(r"[\s·•.\-]", "", str(plate or "")).upper()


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
        self.passwords = {name: password for name, (password, _) in ACCOUNTS.items()}
        self.wallets = {uid: dict(balance=value, transactions=[]) for uid, value in BALANCES.items()}
        self.settings = {u["id"]: customer_settings(u["plateNumber"], u["id"])
                         for _, u in ACCOUNTS.values() if u["role"] == "customer"}
        for session in self.sessions.values():
            user = session["user"]
            if user["role"] == "customer":
                user["plateNumber"] = self.settings[user["id"]]["plateNumber"]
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
        if not entry or self.passwords[username] != body.get("password"):
            raise ApiError(401, "账号或密码错误")
        user = dict(entry[1], username=username)
        if user["role"] == "customer":
            user["plateNumber"] = self.settings[user["id"]]["plateNumber"]
        portal = body.get("portal")
        if portal not in ("customer", "enterprise"):
            raise ApiError(400, "登录门户无效")
        if (portal == "customer") != (user["role"] == "customer"):
            raise ApiError(403, "该账号不能登录此门户")
        token = uuid4().hex
        device = body.get("device", "Web 浏览器 · 广州")
        if not isinstance(device, str):
            raise ApiError(400, "设备名须为字符串")
        self.sessions[token] = dict(user=user, sessionId=uuid4().hex,
                                    device=device.strip() or "Web 浏览器 · 广州", loginAt=stamp())
        return dict(token=token, user=user)

    def change_password(self, user, body):
        name = user["username"]
        if body.get("oldPassword") != self.passwords[name]:
            raise ApiError(400, "旧密码不正确")
        password = body.get("newPassword")
        if not isinstance(password, str) or not password.strip() or not 6 <= len(password) <= 32:
            raise ApiError(400, "新密码须为 6 至 32 位且不能全为空白")
        self.passwords[name] = password
        return {"updated": True}

    def devices(self, user, token):
        return {"sessions": [
            dict(sessionId=s["sessionId"], device=s["device"], location="中国 · 广州",
                 loginAt=s["loginAt"], current=key == token)
            for key, s in self.sessions.items() if s["user"]["id"] == user["id"]
        ]}

    def revoke(self, user, session_id):
        for key, session in self.sessions.items():
            if session["user"]["id"] == user["id"] and session["sessionId"] == session_id:
                del self.sessions[key]
                return {"revoked": True}
        raise ApiError(404, "未找到指定登录设备")

    def station(self, sid):
        if sid not in self.stations:
            raise ApiError(404, "场站不存在")
        return self.stations[sid]

    def scan(self, code):
        if not code:
            raise ApiError(400, "请输入枪口编号")
        match = re.search(r"(?<![0-9])([0-9]{10}|st_[0-9]+_g[0-9]+)$", code)
        if match:
            for station in self.stations.values():
                for gun in station["guns"]:
                    if match[1] in (gun["gunId"], gun["gunCode"]):
                        keys = ("district", "periodLabel", "elecPrice", "servicePrice",
                                "totalPrice", "parkingRule")
                        return dict(stationId=station["id"], stationName=station["name"],
                                    healthStatus=station_view(station)["healthStatus"],
                                    gun=gun_view(gun), **{k: station[k] for k in keys})
        raise ApiError(404, "未找到对应的充电枪")

    def transact(self, uid, kind, amount, oid=None):
        titles = {"topup": "钱包余额充值", "charge_freeze": "充电预付冻结", "charge_refund": "充电退差"}
        wallet = self.wallets[uid]
        debit = kind == "charge_freeze"
        change = rmb_dec(amount)
        wallet["balance"] = float(dec(wallet["balance"]) + (-change if debit else change))
        wallet["transactions"].insert(0, dict(
            txId=uuid4().hex, type=kind, title=titles[kind], amount=float(change),
            direction="out" if debit else "in", balanceAfter=wallet["balance"],
            relatedOrderId=oid, createdAt=stamp()))

    def topup(self, uid, body):
        self.transact(uid, "topup", money(body, "amount", 5000))
        return {"wallet": self.wallets[uid]}

    def update_settings(self, user, body):
        uid = user["id"]
        settings = self.settings[uid].copy()
        for key in settings.keys() & body.keys():
            settings[key] = required(body, key) if key in ("plateNumber", "vehicleModel") else body[key]
        soc, capacity = settings["targetSoc"], settings["batteryCapacityKwh"]
        if type(soc) is not int or not 50 <= soc <= 100:
            raise ApiError(400, "目标电量须为 50 至 100 的整数")
        if type(capacity) not in (int, float) or not 20 <= capacity <= 200:
            raise ApiError(400, "电池容量须在 20 至 200 度之间")
        if settings["defaultPayMode"] not in ("prepay", "wallet"):
            raise ApiError(400, "扣费方式无效")
        if settings["defaultMapStyle"] not in ("standard", "muted"):
            raise ApiError(400, "地图图层无效")
        title, tax, email = (settings[k] for k in ("invoiceTitle", "invoiceTaxNo", "invoiceEmail"))
        if not isinstance(title, str) or not title.strip() or len(title) > 64:
            raise ApiError(400, "发票抬头须为 1 至 64 个字符")
        if not isinstance(tax, str) or len(tax) > 32:
            raise ApiError(400, "税号须为不超过 32 个字符的文本")
        if not isinstance(email, str) or (email and "@" not in email):
            raise ApiError(400, "发票邮箱格式无效")
        switches = ("autoStopOnTargetSoc", "notifyOnQueue", "notifyOnChargeDone",
                    "notifyOnPromo", "passwordlessPay", "locationGranted")
        if any(type(settings[k]) is not bool for k in switches):
            raise ApiError(400, "开关值必须是布尔值")
        if uid in self.tickets and settings["plateNumber"] != user["plateNumber"]:
            raise ApiError(409, "排队期间不能修改车牌")
        if settings["plateNumber"] != user["plateNumber"] and any(
            norm_plate(settings["plateNumber"]) == norm_plate(p)
            for s in self.stations.values() for p in s["queueVehicles"]
        ):
            raise ApiError(409, "该车牌已在排队队列中")
        self.settings[uid] = settings
        for session in self.sessions.values():
            if session["user"]["id"] == uid:
                session["user"]["plateNumber"] = settings["plateNumber"]
        if uid in self.active:
            self.active[uid][0].update(targetSoc=soc, autoStopOnTargetSoc=settings["autoStopOnTargetSoc"])
            self.advance(uid)
        return dict(settings=settings, user=user)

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
        if any(norm_plate(user["plateNumber"]) == norm_plate(p)
               for s in self.stations.values() for p in s["queueVehicles"]):
            raise ApiError(409, "该车牌已在排队队列中")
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
        if "expectedTotalPrice" in body:
            expected_price = money(body, "expectedTotalPrice", 20)
            if expected_price != station["totalPrice"]:
                raise ApiError(409, "场站电价已变更，请重新确认最新价格后再启动")
        if "expectedElecPrice" in body:
            if money(body, "expectedElecPrice", 10) != station["elecPrice"]:
                raise ApiError(409, "场站电费单价已变更，请重新确认后再启动")
        if "expectedServicePrice" in body:
            if money(body, "expectedServicePrice", 10) != station["servicePrice"]:
                raise ApiError(409, "场站服务费单价已变更，请重新确认后再启动")
        mode = body.get("payMode", "prepay")
        if mode not in ("wallet", "prepay"):
            raise ApiError(400, "扣费方式无效")
        settings = self.settings[uid]
        if mode == "wallet" and not settings["passwordlessPay"]:
            pay_pwd = body.get("payPassword")
            if not isinstance(pay_pwd, str) or pay_pwd != self.passwords[user["username"]]:
                raise ApiError(403, "已关闭免密支付，请输入正确的账号密码确认钱包扣款")
        balance = self.wallets[uid]["balance"]
        if mode == "wallet" and "prepayAmount" not in body:
            if balance < 5:
                raise ApiError(400, "钱包余额不足，请先充值")
            prepaid = min(balance, 50.0)
        else:
            prepaid = money(body, "prepayAmount")
            if mode == "wallet" and prepaid > balance:
                raise ApiError(400, "钱包余额不足")
        sid = station["id"]
        if self.tickets.get(uid, {}).get("stationId") == sid:
            self.cancel_ticket(uid, station)
        order = dict(orderId=uuid4().hex, stationId=sid, stationName=station["name"],
                     merchantId=station["merchantId"], merchantName=station["merchantName"],
                     gunId=gun["gunId"], gunLabel=gun["label"], plateNumber=user["plateNumber"],
                     gunCode=gun["gunCode"], ratedPowerKw=gun["powerKw"], payMode=mode,
                     targetSoc=settings["targetSoc"], autoStopOnTargetSoc=settings["autoStopOnTargetSoc"],
                     prepayAmount=prepaid, elecPrice=station["elecPrice"],
                     servicePrice=station["servicePrice"], totalPrice=station["totalPrice"],
                     status="charging", startedAt=stamp(), endedAt=None, actualAmount=None,
                     refundAmount=None, splitDetail=None)
        live_meter(order, min(0.8, cutoff_kwh(order)), settings["batteryCapacityKwh"])
        if mode == "wallet":
            self.transact(uid, "charge_freeze", prepaid, order["orderId"])
        gun.update(status="charging", currentSoc=order["currentSoc"])
        self.orders[order["orderId"]] = (uid, order)
        self.active[uid] = (order, gun, monotonic())
        return {"order": order}

    def advance(self, uid, stop=False):
        order, gun, started = self.active[uid]
        # 从起点计量，并按预付金额物理断电上限封顶电量，避免延迟查询导致过充挤占服务费分账。
        raw_kwh = dec("0.8") + dec(max(0, monotonic() - started)) * dec("0.35")
        limit = cutoff_kwh(order)
        if order["autoStopOnTargetSoc"]:
            limit = min(limit, target_kwh(order["targetSoc"]))
        # 中途调低目标时，已经交付的电量不回退。
        kwh = max(order["kwh"], min(raw_kwh, limit))
        live_meter(order, kwh, self.settings[uid]["batteryCapacityKwh"])
        gun["currentSoc"] = order["currentSoc"]
        reached_target = order["autoStopOnTargetSoc"] and order["currentSoc"] >= order["targetSoc"]
        if stop or order["currentAmount"] >= order["prepayAmount"] or reached_target:
            self.records.insert(0, settle(order, stamp()))
            if order["payMode"] == "wallet" and order["refundAmount"] > 0:
                self.transact(uid, "charge_refund", order["refundAmount"], order["orderId"])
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
                    wallet=self.wallets[uid], settings=self.settings[uid],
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
        if user["role"] == "ops":
            return dict(gun=ops_gun(gun), workOrder=ops_job(job) if job else None)
        return dict(gun=gun_view(gun), workOrder=job)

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
        return {"workOrder": ops_job(job) if user["role"] == "ops" else job}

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
