"""每个 HTTP 服务实例独立的内存状态，调用方持锁执行一次完整请求。"""

import re
from datetime import date, datetime, timedelta
from math import isfinite
from time import monotonic
from uuid import uuid4

from . import ai_engine as ai
from .guide import average_rating, edited_guide, initial_guides, initial_reviews, opening
from .ledger import (cutoff_kwh, dec, initial_ledger, live_meter, rmb_dec, settle,
                     stamp, subledger, target_kwh, withdrawal)
from .power import gun_view
from .seed import ACCOUNTS, BALANCES, DISTRICT_CODES, current_period, customer_settings, make_stations, tariff
from .views import PRICE_FIELDS, TARIFF_FIELDS, energy_report, ops_job, ops_gun, public_stations, station_view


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
        self.guides = initial_guides()
        self.photos = {}
        self.reviews = initial_reviews()
        self.review_versions = {sid: uuid4().hex for sid in self.reviews}
        self.profiles = {u["id"]: dict(displayName=u["displayName"], avatar="user", email="")
                         for _, u in ACCOUNTS.values() if u["role"] == "customer"}
        self.settings = {u["id"]: customer_settings(u["plateNumber"], u["id"])
                         for _, u in ACCOUNTS.values() if u["role"] == "customer"}
        self.habits = {uid: dict(completed=False, preferredDistricts=["天河区"], usualTimeSlot="evening",
                                 priority="cheapest", usualKwh=40, preferredChargeType="fast", updatedAt=None)
                       for uid in self.settings}
        for session in self.sessions.values():
            user = session["user"]
            if user["role"] == "customer":
                self.sync_profile(user)
        self.stations = make_stations()
        # 每次占枪对应一个会话。预置在充枪没有客户订单，也需要防止旧确认误停下一单。
        self.charge_sessions = {g["gunId"]: uuid4().hex for s in self.stations.values()
                                for g in s["guns"] if g["status"] == "charging"}
        self.records, self.withdrawals = initial_ledger(self.stations)
        self.tickets = {}
        self.queue_serial = {k: len(s["queueVehicles"]) for k, s in self.stations.items()}
        self.orders = {}
        self.seed_customer_history()
        self.active = {}
        self.jobs = []
        for station in self.stations.values():
            for gun in station["guns"]:
                if gun["status"] == "fault":
                    self.mark_fault(station, gun, gun["faultReason"])
        return {"reset": True}

    def seed_customer_history(self):
        """个人示例账单复用计费与清分计算，不入企业流水或钱包。"""
        uid = "u_cust_1"
        now = datetime.fromisoformat(stamp())
        first = now.replace(day=1, hour=0, minute=0, second=0)
        last = first - timedelta(days=1)
        samples = [
            ("st_04", "slow", 36, last.replace(day=8, hour=8), 330, "平段"),
            ("st_08", "fast", 42, last.replace(day=18, hour=14), 32, "高峰"),
            ("st_02", "fast", 50, first.replace(day=min(5, now.day), hour=10), 35, "高峰"),
            ("st_01", "fast", 46, first.replace(day=min(12, now.day), hour=17), 30, "高峰"),
        ]
        for sid, kind, units, start, minutes, period in samples:
            # 月初不足两次充电时，将尚未到来的时段移至上月底。
            if start + timedelta(minutes=minutes) > now:
                start -= timedelta(days=1)
            station = self.stations[sid]
            gun = next(g for g in station["guns"] if g["type"] == kind)
            if sid == "st_01" and start < first:
                start, period = first - timedelta(minutes=minutes), "平段"
            price = tariff(station, kind, (period, ""))
            order = dict(orderId=f"history_{uid}_{sid}", stationId=sid, stationName=station["name"],
                         merchantId=station["merchantId"], merchantName=station["merchantName"],
                         gunId=gun["gunId"], gunCode=gun["gunCode"], gunLabel=gun["label"],
                         plateNumber=self.settings[uid]["plateNumber"], ratedPowerKw=gun["powerKw"],
                         payMode="prepay", chargeType=kind, periodLabel=period, prepayAmount=100,
                         startedAt=stamp(start), kwh=units, **{k: price[k] for k in PRICE_FIELDS})
            settle(order, stamp(start + timedelta(minutes=minutes)))
            order["review"] = dict(rating=5, comment="", sample=True, createdAt=order["endedAt"])
            self.orders[order["orderId"]] = (uid, order)

    def sync_profile(self, user):
        settings = self.settings[user["id"]]
        user.update(plateNumber=settings["plateNumber"],
                    displayName=self.profiles[user["id"]]["displayName"])

    def update_profile(self, user, body):
        name = body.get("displayName")
        avatar = body.get("avatar")
        email = body.get("email", "")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 16 or not name.strip().isprintable():
            raise ApiError(400, "昵称须为 1 至 16 个可显示字符")
        if avatar not in ("user", "bolt", "battery", "plug"):
            raise ApiError(400, "请选择有效的头像")
        if not isinstance(email, str) or len(email) > 120 or (
                email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)):
            raise ApiError(400, "请填写有效的联系邮箱")
        uid = user["id"]
        self.profiles[uid] = dict(displayName=name.strip(), avatar=avatar, email=email)
        for session in self.sessions.values():
            if session["user"]["id"] == uid:
                self.sync_profile(session["user"])
        return dict(profile=self.profiles[uid], user=user)

    def login(self, body):
        username = body.get("username")
        entry = ACCOUNTS.get(username) if isinstance(username, str) else None
        if not entry or self.passwords[username] != body.get("password"):
            raise ApiError(401, "账号或密码错误")
        user = dict(entry[1], username=username)
        if user["role"] == "customer":
            self.sync_profile(user)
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
                        view = station_view(station)
                        price = view[gun["type"] + "Pricing"]
                        hours = opening(self.guides[station["id"]])
                        return dict(stationId=station["id"], stationName=station["name"],
                                    district=station["district"], parkingRule=station["parkingRule"],
                                    healthStatus=view["healthStatus"],
                                    gun=find(view["guns"], "gunId", gun["gunId"]),
                                    **({} if hours["isOpen"] else hours),
                                    **{k: price[k] for k in TARIFF_FIELDS})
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
                self.sync_profile(session["user"])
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

    def require_open(self, sid):
        hours = opening(self.guides[sid])
        if not hours["isOpen"]:
            if self.guides[sid]["mode"] == "paused":
                raise ApiError(409, "该站暂停营业，请选择其他场站")
            raise ApiError(409, "场站休息中，营业时间为 " + hours["hours"])

    def queue(self, user, body):
        uid = user["id"]
        sid = required(body, "stationId")
        station = self.station(sid)
        action = required(body, "action")
        if action == "cancel":
            return self.cancel_ticket(uid, station)
        if action != "join":
            raise ApiError(400, "排队操作无效")
        self.require_open(sid)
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
        self.require_open(station["id"])
        if gun["status"] != "idle":
            raise ApiError(409, "该枪当前不可用")
        price = tariff(station, gun["type"], current_period())
        if "expectedTotalPrice" in body:
            expected_price = money(body, "expectedTotalPrice", 20)
            if expected_price != price["totalPrice"]:
                raise ApiError(409, "场站电价已变更，请重新确认最新价格后再启动")
        if "expectedElecPrice" in body:
            if money(body, "expectedElecPrice", 10) != price["elecPrice"]:
                raise ApiError(409, "场站电费单价已变更，请重新确认后再启动")
        if "expectedServicePrice" in body:
            if money(body, "expectedServicePrice", 10) != price["servicePrice"]:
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
                     prepayAmount=prepaid, chargeType=gun["type"], periodLabel=price["periodLabel"],
                     **{k: price[k] for k in PRICE_FIELDS},
                     status="charging", startedAt=stamp(), endedAt=None, actualAmount=None,
                     refundAmount=None, splitDetail=None)
        live_meter(order, min(0.8, cutoff_kwh(order)), settings["batteryCapacityKwh"])
        if mode == "wallet":
            self.transact(uid, "charge_freeze", prepaid, order["orderId"])
        gun.update(status="charging", currentSoc=order["currentSoc"])
        self.charge_sessions[gun["gunId"]] = order["orderId"]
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
            del self.charge_sessions[gun["gunId"]]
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

    def rate_station(self, uid, oid, body):
        if oid not in self.orders:
            raise ApiError(404, "订单不存在")
        owner, order = self.orders[oid]
        if owner != uid:
            raise ApiError(403, "只能评价自己的订单")
        if order["status"] != "completed" or "review" in order:
            raise ApiError(409, "仅限已结算且未评价的订单")
        rating, comment = body.get("rating"), body.get("comment", "")
        if type(rating) is not int or not 1 <= rating <= 5:
            raise ApiError(400, "请选择 1 至 5 星")
        if not isinstance(comment, str) or len(comment) > 200:
            raise ApiError(400, "评价内容不能超过 200 个字")
        review = dict(rating=rating, comment=comment.strip(), createdAt=stamp(), sample=False)
        order["review"] = review
        sid = order["stationId"]
        self.reviews[sid][uuid4().hex] = review
        self.review_versions[sid] = uuid4().hex
        return {"review": review}

    def check_manager(self, user, sid):
        require_role(user, "hq_admin", "merchant")
        check_owner(user, self.station(sid))

    def station_guide(self, user, sid, body=None):
        self.check_manager(user, sid)
        current = self.guides[sid]
        if body is not None:
            if body.get("version") != current["version"]:
                raise ApiError(409, "场站资料已更新，请重新打开后编辑")
            try:
                draft, uploads = edited_guide(current, body)
            except ValueError as exc:
                raise ApiError(400, str(exc)) from None
            self.photos.update(uploads)
            self.guides[sid] = draft
            for url in current["photos"].values():
                if url not in draft["photos"].values():
                    del self.photos[url]
        return {"guide": self.guides[sid]}

    def station_reviews(self, sid, user=None):
        if user is not None:
            self.check_manager(user, sid)
        else:
            self.station(sid)
        reviews = self.reviews[sid]
        rows = [dict(row, reviewId=rid) if user else row for rid, row in reversed(reviews.items())]
        return dict(reviews=rows, rating=average_rating(reviews), version=self.review_versions[sid])

    def managed_review(self, user, sid, rid):
        self.check_manager(user, sid)
        row = self.reviews[sid].get(rid)
        if row is None:
            raise ApiError(404, "该场站没有这条评价")
        return row

    def reply_review(self, user, sid, rid, body):
        row = self.managed_review(user, sid, rid)
        text = body.get("text")
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 300:
            raise ApiError(400, "回复内容须为 1 至 300 字")
        # 同一条评价允许商家与平台分别回应，身份从会话取得。
        role = user["role"]
        replies = row.get("replies", [])
        old = next((r for r in replies if r["role"] == role), None)
        if body.get("previous", "") != (old["text"] if old else ""):
            raise ApiError(409, "回复已被更新，请重新打开评价")
        reply = dict(role=role, text=text.strip(), updatedAt=stamp())
        row["replies"] = [r for r in replies if r["role"] != role] + [reply]
        self.review_versions[sid] = uuid4().hex
        return {"reply": reply}

    def energy(self, user, query):
        require_role(user, "hq_admin", "merchant")
        period = query.get("period", ["history"])[0]
        sid = query.get("stationId", [""])[0]
        if sid:
            check_owner(user, self.station(sid))
        if period not in ("history", "month", "day"):
            raise ApiError(400, "请选择历史、月或日统计")
        selected = query.get("date", [""])[0]
        if period == "history":
            if selected:
                raise ApiError(400, "全部历史无需指定日期")
        else:
            width = 7 if period == "month" else 10
            selected = selected or stamp()[:width]
            day = selected + "-01" if period == "month" else selected
            try:
                if date.fromisoformat(day).isoformat() != day:
                    raise ValueError
            except ValueError:
                raise ApiError(400, "请选择有效的月份或日期") from None
        return energy_report(self, user, period, selected, sid)

    def stop_gun(self, user, gid, body):
        require_role(user, "hq_admin", "merchant")
        station = self.station(gid.partition("_g")[0])
        check_owner(user, station)
        gun = find(station["guns"], "gunId", gid)
        if gun["status"] != "charging":
            raise ApiError(409, "该枪已不在充电，请刷新场站")
        session_id = required(body, "expectedSessionId")
        if session_id != self.charge_sessions[gid]:
            raise ApiError(409, "充电会话已变更，请重新确认枪口")
        if session_id in self.orders:
            owner, order = self.orders[session_id]
            self.stop(owner, session_id)
            order["stoppedByRole"] = user["role"]
            return dict(gunId=gid, status="idle", orderId=session_id, kwh=order["kwh"],
                        actualAmount=order["actualAmount"], refundAmount=order["refundAmount"])
        # 预置车辆只演示占用，不生成不存在的交易和资金流水。
        gun.update(status="idle", currentSoc=None)
        del self.charge_sessions[gid]
        return dict(gunId=gid, status="idle", orderId=None)

    def customer_advice(self, uid):
        completed = [o for owner, o in self.orders.values() if owner == uid and o["status"] == "completed"]
        return ai.customer_advice(self.habits[uid], completed, public_stations(self, "all", "")["stations"],
                                  self.records)

    def save_habits(self, uid, body):
        areas, slot, priority, units, kind = (body.get(k) for k in (
            "preferredDistricts", "usualTimeSlot", "priority", "usualKwh", "preferredChargeType"))
        if (not isinstance(areas, list) or not 1 <= len(areas) <= 3 or
                any(not isinstance(a, str) or a not in DISTRICT_CODES for a in areas) or
                slot not in ai.SLOTS or priority not in ai.PRIORITIES or
                type(units) is not int or not 10 <= units <= 120 or kind not in ("fast", "slow", "any")):
            raise ApiError(400, "请检查常去区域、时段、偏好和单次电量")
        self.habits[uid] = dict(completed=True, preferredDistricts=list(dict.fromkeys(areas)),
                                usualTimeSlot=slot, priority=priority, usualKwh=units,
                                preferredChargeType=kind, updatedAt=stamp())
        return self.customer_advice(uid)

    def customer_state(self, uid):
        if uid in self.active:
            self.advance(uid)
        history = [o for owner, o in reversed(self.orders.values()) if owner == uid]
        history.sort(key=lambda o: o["endedAt"] or "9999", reverse=True)
        return dict(activeQueue=self.active_queue(uid), orders=history, today=stamp()[:10],
                    profile=self.profiles[uid], **self.customer_advice(uid),
                    wallet=self.wallets[uid], settings=self.settings[uid],
                    activeOrder=self.active[uid][0] if uid in self.active else None)

    def change_price(self, user, sid, body):
        require_role(user, "merchant", "hq_admin")
        station = self.station(sid)
        check_owner(user, station)
        elec = money(body, "elecPrice", 10)
        rates = station["rates"]
        changes = {}
        for field, kind in (("servicePrice", "fast"), ("fastServicePrice", "fast"),
                            ("slowServicePrice", "slow")):
            if field in body:
                if rates[kind] is None:
                    raise ApiError(400, "本站无慢充枪")
                changes[kind] = money(body, field, 10)
        current = current_period()
        if "expectedPeriod" in body:
            expected_period = required(body, "expectedPeriod")
            if expected_period != current[0]:
                raise ApiError(409, "当前计价时段已切换，请重新打开调价窗口确认后再保存")
        if "priceVersion" in body:
            if required(body, "priceVersion") != rates["version"]:
                raise ApiError(409, "价格已被其他管理员更新，请刷新后重新调整")
        rates["electricity"][current[0]] = elec
        rates.update(changes)
        rates["version"] = uuid4().hex
        return station_view(station, current=current)

    def open_job(self, gun):
        return next((job for job in self.jobs if job["gunId"] == gun["gunId"]
                     and job["status"] != "resolved"), None)

    def mark_fault(self, station, gun, reason):
        if gun["status"] == "charging":
            raise ApiError(409, "充电中的枪不能锁定")
        job = self.open_job(gun)
        if job is None:
            # 避免随机十六进制工单号偶然包含运维响应禁止的 fee 字样。
            wid = uuid4().hex
            while "fee" in wid:
                wid = uuid4().hex
            job = dict(woId=wid, stationId=station["id"], stationName=station["name"],
                       gunId=gun["gunId"], gunLabel=gun["label"], status="pending",
                       assignee=None, createdAt=stamp(), resolvedNote=None,
                       faultReason=reason, suggestAction=suggestion(reason))
            self.jobs.insert(0, job)
            gun.update(status="fault", faultReason=reason, currentSoc=None)
        elif job["status"] == "pending":
            job.update(faultReason=reason, suggestAction=suggestion(reason))
            gun.update(status="fault", faultReason=reason, currentSoc=None)
        job["aiDiagnosis"] = ai.diagnosis(job["faultReason"])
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
