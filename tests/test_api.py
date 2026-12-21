"""通过临时端口上的真实 HTTP 服务验证 API_CONTRACT.md。"""

import base64
import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from http.client import HTTPConnection
from unittest.mock import patch
from urllib.parse import urlencode

import server
from backend.views import FINANCE, POWER_TEXT


C1, C2 = "13800138821", "13900139902"
HQ, NORTH, SOUTH, OPS = "hq_admin", "gz_merchant", "panyu_merchant", "site_ops"
PASSWORDS = {C1: "123456", C2: "123456", HQ: "admin123", NORTH: "merch123",
             SOUTH: "merch123", OPS: "ops123"}
ROLES = {C1: "customer", C2: "customer", HQ: "hq_admin", NORTH: "merchant",
         SOUTH: "merchant", OPS: "ops"}
ENT = "/api/enterprise"
DASH = ENT + "/dashboard"
ENERGY = ENT + "/energy"
STOP_GUN = ENT + "/guns/{}/stop"
WITHDRAW = ENT + "/withdrawals"
STATE = "/api/customer/state"
HABITS = "/api/customer/habits"
ASSISTANT = "/api/customer/assistant"
INSIGHTS = ENT + "/ai-insights"
TOPUP = "/api/customer/wallet/topup"
SETTINGS = "/api/customer/settings"
QUEUE = "/api/queue"
START = "/api/orders/start"
FAULT = "/api/customer/report-fault"
PRICE = ENT + "/stations/{}/price"
GUIDE = ENT + "/stations/{}/guide"
REVIEWS = ENT + "/stations/{}/reviews"
# 浏览器画布编码的 1×1 JPEG
PHOTO = ("data:image/jpeg;base64,"
         "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAMCAgICAgMCAgIDAwMDBAYEBAQEBAgGBgUGCQgKCgkICQkKDA8MCg"
         "sOCwkJDRENDg8QEBEQCgwSExIQEw8QEBD/2wBDAQMDAwQDBAgEBAgQCwkLEBAQEBAQEBAQEBAQEBAQEBAQEBAQ"
         "EBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBD/wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAA"
         "AAAAAAAAn/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAAAAAA"
         "AAAAAAAAAAD/2gAMAwEAAhEDEQA/AJVAA//Z")
GUN = ENT + "/guns/{}/status"
JOB = ENT + "/work-orders/{}/action"
REVIEW = WITHDRAW + "/{}/review"
CODES = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN",
         404: "NOT_FOUND", 409: "CONFLICT"}


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        quiet = patch.object(server.Handler, "log_message", lambda *args: None)
        quiet.start()
        cls.addClassCleanup(quiet.stop)
        httpd = server.create_server()
        cls.address = httpd.server_address
        thread = threading.Thread(target=httpd.serve_forever, args=(0.02,))
        thread.start()
        cls.addClassCleanup(httpd.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(httpd.shutdown)

    def setUp(self):
        noon = datetime(2026, 12, 18, 12, tzinfo=timezone(timedelta(hours=8)))
        clock = patch("backend.seed.guangzhou_now", return_value=noon)
        self.now = clock.start()
        self.addCleanup(clock.stop)
        for module in ("backend.guide", "backend.ledger"):
            fixed = patch(module + ".datetime")
            fixed.start().now.return_value = noon
            self.addCleanup(fixed.stop)
        self.tokens = {}
        self.post("/api/demo/reset", HQ)

    def http(self, method, path, token=None, body=None):
        headers = {}
        if token:
            headers["Authorization"] = "Bearer " + token
        if body is not None:
            headers["Content-Type"] = "application/json"
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
        conn = HTTPConnection(*self.address, timeout=5)
        try:
            conn.request(method, path, body, headers)
            response = conn.getresponse()
            return response.status, response.headers, response.read()
        finally:
            conn.close()

    def api(self, method, path, who, body, expected):
        if who and who not in self.tokens:
            self.tokens[who] = self.login(who)["token"]
        status, headers, raw = self.http(method, path, self.tokens.get(who), body)
        self.assertEqual(status, expected, raw[:300])
        self.assertEqual(headers["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(headers["Cache-Control"], "no-store")
        payload = json.loads(raw)
        if status == 200:
            self.assertEqual(set(payload), {"ok", "data"})
            self.assertIs(payload["ok"], True)
            return payload["data"]
        self.assertIs(payload["ok"], False)
        self.assertEqual(payload["error"]["code"], CODES[expected])
        self.assertRegex(payload["error"]["message"], "[一-龥]")

    def get(self, path, who=None, expected=200):
        return self.api("GET", path, who, None, expected)

    def post(self, path, who=None, body=None, expected=200):
        return self.api("POST", path, who, body, expected)

    def login(self, who, portal=None, expected=200):
        portal = portal or ("customer" if who in (C1, C2) else "enterprise")
        return self.post("/api/auth/login", body=dict(portal=portal, username=who,
                                                      password=PASSWORDS[who]), expected=expected)

    def station(self, sid="st_01"):
        return next(s for s in self.get("/api/stations")["stations"] if s["id"] == sid)

    def start(self, who=C1, sid="st_01", gun="g01", amount=50, expected=200):
        data = self.post(START, who, dict(stationId=sid, gunId=sid + "_" + gun,
                                          prepayAmount=amount), expected)
        if data:
            return data["order"]

    def stop(self, order, who=C1, expected=200):
        data = self.post(f"/api/orders/{order['orderId']}/stop", who, expected=expected)
        if data:
            return data["order"]

    def queue(self, who=C1, sid="st_02", action="join", expected=200):
        return self.post(QUEUE, who, dict(stationId=sid, action=action), expected)

    def test_accounts_me_logout_and_independent_tokens(self):
        for who, role in ROLES.items():
            with self.subTest(account=who):
                result = self.login(who)
                user = result["user"]
                self.assertEqual(set(user), {"id", "username", "role", "displayName", "orgName",
                                             "plateNumber", "merchantId", "stationIds"})
                self.assertEqual((user["username"], user["role"]), (who, role))
                self.tokens[who] = result["token"]
                self.assertEqual(self.get("/api/auth/me", who), {"user": user})
                other = self.login(who)["token"]
                self.assertEqual(self.post("/api/auth/logout", who), {"loggedOut": True})
                self.get("/api/auth/me", who, 401)
                self.tokens[who] = other
                self.assertEqual(self.get("/api/auth/me", who)["user"], user)

    def test_cross_portal_and_invalid_credentials(self):
        for who in PASSWORDS:
            self.login(who, "enterprise" if who in (C1, C2) else "customer", 403)
        self.post("/api/auth/login", body=dict(username=HQ, portal="enterprise", password="bad"),
                  expected=401)
        self.tokens["expired"] = "invalid"
        self.get("/api/auth/me", "expired", 401)
        for path in (DASH, STATE, "/api/auth/me"):
            self.get(path, expected=401)
        for path in (START, QUEUE, FAULT, TOPUP, SETTINGS, WITHDRAW, "/api/auth/logout", "/api/demo/reset"):
            self.post(path, expected=401)

    def test_forbidden_across_role_boundaries(self):
        self.get(DASH, C1, 403)
        self.get(ENT + "/unknown", C1, 403)
        for path in (WITHDRAW, PRICE.format("st_01"), GUN.format("st_01_g01"),
                     JOB.format("x"), REVIEW.format("x")):
            self.post(path, C1, expected=403)
        for who in (HQ, NORTH, SOUTH, OPS):
            self.get(STATE, who, 403)
            for path in (QUEUE, START, "/api/orders/x/stop", FAULT, TOPUP, SETTINGS):
                self.post(path, who, expected=403)
        self.post(PRICE.format("st_01"), OPS, expected=403)
        for who in (HQ, OPS):
            self.post(WITHDRAW, who, {"amount": 1}, 403)
        for who in (NORTH, SOUTH, OPS):
            self.post(REVIEW.format("wd_seed_01"), who, {"decision": "approve"}, 403)
        for who in (C1, NORTH, SOUTH, OPS):
            self.post("/api/demo/reset", who, expected=403)
        for who in (NORTH, SOUTH):
            self.post(JOB.format("x"), who, {"action": "accept"}, 403)

    def test_station_seed_and_summary(self):
        result = self.get("/api/stations")
        self.assertEqual(result["summary"], dict(stationCount=12, totalFreeGuns=42, totalGuns=86,
                                                 queuingStationCount=4, totalQueuingCars=11,
                                                 totalLivePowerKw=5621.2, ratedCapacityKw=12366))
        stations = result["stations"]
        keys = ("totalFastGuns", "freeFastGuns", "totalSlowGuns", "freeSlowGuns",
                "chargingGuns", "faultGuns", "queueCount", "totalPrice", "statusTag")
        self.assertEqual([tuple(s[k] for k in keys) for s in stations], [
            (6, 4, 2, 2, 2, 0, 0, 1.10, "idle_ample"), (6, 0, 0, 0, 6, 0, 3, 1.17, "queuing"),
            (4, 0, 0, 0, 3, 1, 2, 1.12, "queuing"), (8, 6, 4, 3, 3, 0, 0, 1.08, "idle_ample"),
            (4, 1, 2, 1, 4, 0, 0, 1.07, "idle_tight"), (6, 0, 0, 0, 6, 0, 4, 0.98, "queuing"),
            (6, 4, 2, 2, 1, 1, 0, 1.08, "idle_ample"),
            (6, 3, 2, 2, 2, 1, 0, 1.14, "idle_ample"), (4, 1, 2, 2, 2, 1, 0, 1.09, "idle_ample"),
            (6, 0, 0, 0, 6, 0, 2, 1.06, "queuing"), (6, 4, 2, 2, 2, 0, 0, 1.05, "idle_ample"),
            (6, 3, 2, 2, 3, 0, 0, 1.10, "idle_ample")])
        self.assertEqual([p["totalPrice"] for p in stations[0]["priceSchedule"]], [0.76, 1.1, 1.43, 1.69])
        self.assertEqual(stations[0]["guns"][0]["gunCode"], "4401060101")
        for station in stations:
            self.assertEqual(len(station["queueVehicles"]), station["queueCount"])
            self.assertEqual(station["estimatedWaitMinutes"], station["queueCount"] * 5)
            self.assertEqual(station["freeTotalGuns"], sum(g["status"] == "idle" for g in station["guns"]))

    @patch("backend.guide.datetime")
    def test_filters_and_keyword(self, clock):
        clock.now.return_value.strftime.return_value = "12:00"
        def ids(**params):
            data = self.get("/api/stations?" + urlencode(params))
            self.assertEqual(data["summary"]["stationCount"], len(data["stations"]))
            return [int(s["id"][-2:]) for s in data["stations"]]
        self.assertEqual(ids(filter="no_queue"), [1, 4, 5, 7, 8, 9, 11, 12])
        self.assertEqual(ids(filter="low_price"), [11, 4, 5, 1, 7, 9, 12, 8, 6, 10, 3, 2])
        self.assertEqual(ids(filter="free_parking"), [1, 2, 4, 5, 6, 7, 8, 9, 10, 11])
        self.assertEqual(ids(keyword="天河区", filter="free_parking"), [1, 2])
        self.assertEqual(ids(keyword="会展"), [4])
        self.assertEqual(ids(keyword="天河路299号"), [1])
        self.assertEqual(ids(keyword="不存在"), [])
        self.get("/api/stations?filter=unknown", expected=400)

    def test_guangzhou_tariff_boundaries(self):
        cases = [
            (6, 1100, "高峰", "10:00-12:00", 1.05),
            (7, 0, "低谷", "00:00-08:00", 0.38),
            (7, 759, "低谷", "00:00-08:00", 0.38),
            (7, 800, "平段", "08:00-10:00", 0.72),
            (7, 1000, "高峰", "10:00-12:00", 1.05),
            (7, 1100, "尖峰", "11:00-12:00", 1.31),
            (7, 1200, "平段", "12:00-14:00", 0.72),
            (8, 1400, "高峰", "14:00-19:00", 1.05),
            (8, 1500, "尖峰", "15:00-17:00", 1.31),
            (9, 1659, "尖峰", "15:00-17:00", 1.31),
            (9, 1700, "高峰", "14:00-19:00", 1.05),
            (9, 1900, "平段", "19:00-24:00", 0.72),
            (9, 2359, "平段", "19:00-24:00", 0.72),
            (10, 1500, "高峰", "14:00-19:00", 1.05),
        ]
        for month, hhmm, label, span, elec in cases:
            with self.subTest(month=month, hhmm=hhmm):
                self.now.return_value = self.now.return_value.replace(month=month, hour=hhmm//100, minute=hhmm%100)
                station = self.station()
                for p in (station, station["fastPricing"], station["slowPricing"],
                          self.get("/api/scan?code=4401060107"), self.get(DASH, NORTH)["stations"][0]):
                    self.assertEqual((p["periodLabel"], p["currentTimeRange"], p["elecPrice"]),
                                     (label, span, elec))
                    self.assertEqual([r["period"] for r in p["priceSchedule"] if r["isCurrent"]], [label])

    def test_station_and_gun_tariffs(self):
        public = self.get("/api/stations")["stations"]
        self.assertEqual(sum(s["slowPricing"] is not None for s in public), 8)
        for who in (HQ, NORTH, SOUTH):
            for s in self.get(DASH, who)["stations"]:
                original = next(row for row in public if row["id"] == s["id"])
                for key in ("fastPricing", "slowPricing", "minTotalPrice"):
                    self.assertEqual(s[key], original[key])
                for gun, public_gun in zip(s["guns"], original["guns"], strict=True):
                    for key in ("gunId", "elecPrice", "servicePrice", "totalPrice"):
                        self.assertEqual(gun[key], public_gun[key])
        for s in public:
            fast, slow = s["fastPricing"], s["slowPricing"]
            fields = ("elecPrice", "servicePrice", "totalPrice")
            for k in (*fields, "priceSchedule", "currentTimeRange", "periodLabel"):
                self.assertEqual(s[k], fast[k])
            self.assertEqual((fast["chargeType"], fast["powerKw"]), ("fast", 180))
            self.assertIs(slow is None, s["totalSlowGuns"] == 0)
            if slow:
                self.assertEqual((slow["chargeType"], slow["powerKw"]), ("slow", 7))
                self.assertTrue(0.15 <= slow["servicePrice"] <= 0.22 < fast["servicePrice"])
                self.assertEqual([r["elecPrice"] for r in slow["priceSchedule"]],
                                 [r["elecPrice"] for r in fast["priceSchedule"]])
            self.assertEqual(s["minTotalPrice"], (slow or fast)["totalPrice"])
            for g in s["guns"]:
                price = fast if g["type"] == "fast" else slow
                for k in fields:
                    self.assertEqual(g[k], price[k])

    @patch("backend.state.monotonic", return_value=0)
    def test_slow_scan_price_guards_and_wallet_split(self, clock):
        scan = self.get("/api/scan?code=4401060107")
        self.assertEqual(scan["priceSchedule"], self.station()["slowPricing"]["priceSchedule"])
        self.assertEqual((scan["servicePrice"], scan["totalPrice"]), (0.18, 0.90))
        body = dict(stationId="st_01", gunId=scan["gun"]["gunId"], payMode="wallet",
                    expectedTotalPrice=0.90, expectedElecPrice=0.72, expectedServicePrice=0.18)
        for key, value in (("expectedTotalPrice", 1.10), ("expectedServicePrice", 0.38),
                           ("expectedElecPrice", 0.71)):
            self.post(START, C1, {**body, key: value}, 409)
        self.now.return_value = self.now.return_value.replace(hour=14)
        self.post(START, C1, body, 409)
        self.assertEqual(self.get(STATE, C1)["wallet"]["transactions"], [])
        self.now.return_value = self.now.return_value.replace(hour=13)
        order = self.post(START, C1, body)["order"]
        self.assertEqual((order["chargeType"], order["ratedPowerKw"], order["periodLabel"]), ("slow", 7, "平段"))
        self.post(PRICE.format("st_01"), HQ, dict(elecPrice=0.80, fastServicePrice=0.4, slowServicePrice=0.2))
        self.now.return_value = self.now.return_value.replace(month=7, hour=15)
        clock.return_value = 10
        done = self.stop(order)
        self.assertEqual((done["elecPrice"], done["servicePrice"], done["totalPrice"]), (0.72, 0.18, 0.90))
        self.assertEqual((done["kwh"], done["elecFee"], done["serviceFee"], done["actualAmount"],
                          done["refundAmount"]), (4.30, 3.10, 0.77, 3.87, 46.13))
        self.assertEqual(done["splitDetail"], dict(gridElecAmount=3.10, platformFeeAmount=0.08,
                                                   merchantShareAmount=0.69))
        self.assertEqual(self.get(STATE, C1)["wallet"]["balance"], 124.63)
        self.assert_split(done)
        for who in (HQ, NORTH):
            record = self.get(DASH, who)["clearingLedger"]["records"][0]
            self.assertEqual(record["orderId"], done["orderId"])
            self.assertEqual({k: record[k] for k in done["splitDetail"]}, done["splitDetail"])
            self.assert_split(record)

    def test_enterprise_tariffs_and_ops_redaction(self):
        path = PRICE.format("st_01")
        change = dict(elecPrice=0.81, fastServicePrice=0.41, slowServicePrice=0.21)
        for who in (OPS, SOUTH):
            self.post(path, who, change, 403)
        for field in ("fastServicePrice", "slowServicePrice"):
            self.post(path, NORTH, {**change, field: 0.123}, 400)
        self.assertEqual(self.station()["totalPrice"], 1.10)
        changed = self.post(path, NORTH, change)
        self.assertEqual((changed["totalPrice"], changed["slowPricing"]["totalPrice"]), (1.22, 1.02))
        self.assertEqual(self.get("/api/scan?code=4401060107")["totalPrice"], 1.02)
        self.now.return_value = self.now.return_value.replace(hour=10)
        self.assertEqual(self.station()["minTotalPrice"], 1.26)
        self.post(path, HQ, dict(elecPrice=1.02, servicePrice=0.35))
        self.now.return_value = self.now.return_value.replace(hour=19)
        s = self.station()
        self.assertEqual((s["elecPrice"], s["servicePrice"], s["minTotalPrice"]), (0.81, 0.35, 1.02))
        self.assertEqual([r["elecPrice"] for r in s["priceSchedule"]], [0.38, 0.81, 1.02, 1.31])
        self.assertIsNone(self.post(PRICE.format("st_02"), HQ, dict(elecPrice=0.82))["slowPricing"])
        self.assert_ops_redacted(self.get(DASH, OPS))
        response = self.post(GUN.format("st_01_g07"), OPS, dict(status="fault", reason="slowPricing"))
        self.assert_ops_redacted(response)
        self.assert_ops_redacted(self.get(DASH, OPS))

    def test_merchant_row_isolation(self):
        for who, mid, ids, other in (
            (NORTH, "m_tianhe", {"st_01", "st_02", "st_03", "st_08", "st_11"}, "st_04"),
            (SOUTH, "m_south", {"st_04", "st_05", "st_06", "st_07", "st_09", "st_10", "st_12"}, "st_01"),
        ):
            data = self.get(DASH, who)
            self.assertEqual(data["roleView"], "merchant")
            self.assertEqual(self.get("/api/auth/me", who)["user"]["stationIds"], sorted(ids))
            self.assertEqual({s["id"] for s in data["stations"]}, ids)
            self.assertTrue(all(w["stationId"] in ids for w in data["workOrders"]))
            ledger = data["clearingLedger"]
            self.assertEqual(set(ledger), {"records", "myLedger", "withdrawals"})
            self.assertEqual(ledger["myLedger"]["merchantId"], mid)
            for row in ledger["records"] + ledger["withdrawals"]:
                self.assertEqual(row["merchantId"], mid)
            self.assertTrue(all(r["stationId"] in ids for r in ledger["records"]))
            self.assertEqual(data["metrics"]["orderCount"], len(ledger["records"]))
            self.assertEqual(data["metrics"]["stationCount"], len(ids))
            for key in ("escrowTotalAmount", "platformFeeTotal", "gridPoolAmount"):
                self.assertNotIn(key, json.dumps(data))
            self.post(PRICE.format(other), who, dict(elecPrice=1, servicePrice=1), 403)
            self.post(GUN.format(other + "_g01"), who, {"status": "fault"}, 403)
            self.assertEqual(self.station(other)["guns"][0]["status"], "idle")

    def test_ops_has_only_hardware_and_jobs(self):
        data = self.get(DASH, OPS)
        self.assertIsNone(data["clearingLedger"])
        self.assertEqual(set(data["metrics"]), {"stationCount", "totalGuns", "idleGuns", "chargingGuns",
                                               "faultGuns", "totalQueuingCars", "openWorkOrderCount",
                                               "faultStationCount"})
        self.assert_ops_redacted(data)
        self.assertEqual(len(data["stations"]), 12)
        self.assertNotRegex(json.dumps([data["stations"], data["metrics"]], ensure_ascii=False).lower(),
                            "price|amount|fee|revenue|balance|ledger|settle|withdraw|¥|元|分账")
        self.assertEqual({w["stationId"] for w in data["workOrders"]}, {"st_03", "st_07", "st_08", "st_09"})
        for job in data["workOrders"]:
            self.assertEqual(job["status"], "pending")
            self.assertGreater(len(job["suggestAction"]), 12)
            self.assertEqual(job["gunId"], next(g["gunId"] for g in self.station(job["stationId"])["guns"]
                                                if g["status"] == "fault"))

    def assert_ops_redacted(self, data):
        self.assertNotRegex(json.dumps(data, ensure_ascii=False),
                            r"(?i)livePowerKw|ratedCapacityKw|loadPercent|overload|voltageV|currentA|"
                            r"chargeSessionId|gridElecAmount|elecFee|实时功率|负载率|price|pricing|"
                            r"periodLabel|timeRange|isCurrent|nextLowPeriodTip|电价|服务费|单价|¥")

    def test_ops_restricted_mutations_and_portals(self):
        gun = GUN.format("st_01_g01")
        for status in ("fault", "idle"):
            data = self.post(gun, OPS, dict(status=status, reason="负载率很高，显示实时功率"))
            self.assert_ops_redacted(data)
            self.assert_ops_redacted(self.get(DASH, OPS))
        for who in (OPS, NORTH, SOUTH, HQ):
            self.get("/api/stations", who, 403)
            self.get("/api/scan?code=4401060101", who, 403)
        self.assertIn("livePowerKw", self.get("/api/scan?code=4401060101", C1)["gun"])

    def test_join_cancel_and_position_updates(self):
        self.queue(sid="st_01", expected=400)
        first = self.queue()
        self.assertEqual(first["activeQueue"]["queueNo"], "Q04")
        self.assertEqual((first["queueCount"], first["estimatedWaitMinutes"]), (4, 20))
        self.queue(expected=409)
        self.queue(sid="st_06", expected=409)
        self.assertEqual(self.queue(C2)["activeQueue"]["aheadCount"], 4)
        self.assertEqual(self.get(DASH, OPS)["metrics"]["totalQueuingCars"], 13)
        self.assertEqual(self.queue(action="cancel"), {"cancelled": True, "stationQueueCount": 4})
        self.assertIsNone(self.get(STATE, C1)["activeQueue"])
        self.assertEqual(self.get(STATE, C2)["activeQueue"]["aheadCount"], 3)
        self.queue(C2, action="cancel")
        self.assertEqual(self.station("st_02")["queueCount"], 3)
        self.assertEqual(self.get("/api/stations")["summary"]["totalQueuingCars"], 11)

    def test_start_redeems_ticket_after_repair(self):
        self.queue(sid="st_03")
        job = next(w for w in self.get(DASH, HQ)["workOrders"] if w["stationId"] == "st_03")
        self.post(JOB.format(job["woId"]), HQ, {"action": "resolve"})
        self.start(sid="st_03", gun="g04")
        self.assertIsNone(self.get(STATE, C1)["activeQueue"])
        self.assertEqual(self.station("st_03")["queueCount"], 2)

    def test_charging_conflicts_and_ownership(self):
        order = self.start()
        self.queue(expected=409)
        self.start(gun="g02", expected=409)
        self.start(who=C2, expected=409)
        self.stop(order, C2, 403)
        self.assertEqual(self.get(STATE, C2)["orders"], [])
        self.post(FAULT, C2, dict(stationId="st_01", gunId=order["gunId"], reason="卡扣异常"), 409)
        self.post(GUN.format(order["gunId"]), OPS, {"status": "fault"}, 409)
        self.stop(order)
        self.stop(order, expected=409)

    def assert_split(self, row):
        split = row.get("splitDetail", row)
        self.assertEqual(round(row["actualAmount"] + row["refundAmount"], 2), row["prepayAmount"])
        self.assertEqual(round(split["gridElecAmount"] + split["merchantShareAmount"]
                               + split["platformFeeAmount"], 2), row["actualAmount"])
        if "serviceFee" in row:
            self.assertEqual(split["gridElecAmount"], row["elecFee"])
            platform = (Decimal(str(row["serviceFee"])) / 10).quantize(Decimal("0.01"), ROUND_HALF_UP)
            self.assertEqual(split["platformFeeAmount"], float(platform))
            self.assertEqual(row["serviceFee"], round(split["merchantShareAmount"]
                                                      + split["platformFeeAmount"], 2))

    def test_seed_ledger_reconciliation(self):
        data = self.get(DASH, HQ)
        ledger, metrics = data["clearingLedger"], data["metrics"]
        records = ledger["records"]
        self.assertGreaterEqual(len(records), 4)
        self.assertEqual(len(ledger["withdrawals"]), 1)
        request = ledger["withdrawals"][0]
        self.assertEqual((request["merchantId"], request["status"]), ("m_tianhe", "pending"))
        for row in records:
            self.assert_split(row)
        for key, field in (("escrowTotalAmount", "actualAmount"), ("gridPoolAmount", "gridElecAmount"),
                           ("platformFeeTotal", "platformFeeAmount")):
            self.assertEqual(metrics[key], round(sum(r[field] for r in records), 2))
        for sub in ledger["merchantSubLedgers"]:
            rows = [r for r in records if r["merchantId"] == sub["merchantId"]]
            frozen = request["amount"] if request["merchantId"] == sub["merchantId"] else 0
            self.assertEqual(sub["availableBalance"], round(sum(r["merchantShareAmount"] for r in rows)
                                                            - frozen, 2))
            self.assertEqual(sub["gridElecTotal"], round(sum(r["gridElecAmount"] for r in rows), 2))
            self.assertEqual(sub["totalSettled"], 0)
        self.assertEqual(metrics["merchantAvailableTotal"],
                         round(sum(s["availableBalance"] for s in ledger["merchantSubLedgers"]), 2))

    @patch("backend.state.monotonic")
    def test_meter_locked_prices_and_refund(self, clock):
        before = self.get(DASH, HQ)["metrics"]
        south = self.get(DASH, SOUTH)
        clock.return_value = 100
        order = self.start()
        self.assertEqual((order["kwh"], order["currentSoc"]), (0.8, 35))
        self.assertEqual(self.get("/api/stations")["summary"]["totalFreeGuns"], 41)
        self.assertEqual(self.get(DASH, OPS)["metrics"]["chargingGuns"], 41)
        changed = self.post(PRICE.format("st_01"), NORTH, dict(elecPrice=0.81, servicePrice=0.42))
        self.assertEqual(changed["totalPrice"], 1.23)
        clock.return_value = 110
        live = self.get(STATE, C1)["activeOrder"]
        self.assertEqual((live["kwh"], live["currentSoc"]), (4.3, 39.2))
        self.assertEqual((live["livePowerKw"], live["voltageV"], live["currentA"],
                          live["estimatedRemainingMinutes"]), (157.6, 683.1, 230.7, 16))
        self.assertEqual((live["elecFee"], live["serviceFee"], live["currentAmount"]), (3.10, 1.63, 4.73))
        self.assertEqual(self.station()["guns"][0]["currentSoc"], live["currentSoc"])
        clock.return_value = 120
        done = self.stop(order)
        self.assertEqual(done["kwh"], 7.8)
        self.assertEqual((done["elecPrice"], done["servicePrice"]), (0.72, 0.38))
        self.assertEqual((done["actualAmount"], done["refundAmount"]), (8.58, 41.42))
        self.assert_split(done)
        self.assertIsNone(self.get(STATE, C1)["activeOrder"])
        self.assertEqual(self.station()["freeTotalGuns"], 6)
        after = self.get(DASH, HQ)
        self.assertEqual(after["metrics"]["orderCount"], before["orderCount"] + 1)
        self.assertEqual(after["clearingLedger"]["records"][0]["orderId"], done["orderId"])
        for key, field in (("merchantAvailableTotal", "merchantShareAmount"),
                           ("gridPoolAmount", "gridElecAmount"), ("platformFeeTotal", "platformFeeAmount")):
            self.assertEqual(after["metrics"][key], round(before[key] + done["splitDetail"][field], 2))
        self.assertEqual(self.get(DASH, SOUTH), south)
        self.assertEqual(self.start()["totalPrice"], 1.23)

    @patch("backend.state.monotonic", return_value=1)
    def test_actual_kwh_and_fee_cap(self, clock):
        for amount in (0.01, 1.08, 1.33, 1.65, 50):
            order = self.start(amount=amount)
            self.assertEqual(order["payMode"], "prepay")
            self.assertEqual(order["kwh"], 0.01 if amount == 0.01 else 0.8)
            done = self.stop(order)
            self.assertEqual(done["kwh"], order["kwh"])
            self.assertEqual(done["actualAmount"], min(0.88, amount))
            self.assertEqual(done["elecFee"], min(0.58, amount))
            self.assert_split(done)
        self.assertEqual(self.get(STATE, C1)["wallet"], dict(balance=128.50, transactions=[]))

    @patch("backend.state.monotonic")
    def test_multiple_tariffs_and_merchant_credits(self, clock):
        from backend.ledger import cutoff_kwh, fee_decimals
        clock.return_value = 0
        for sid, gid, who in (("st_01", "g07", NORTH), ("st_04", "g01", SOUTH),
                              ("st_05", "g05", SOUTH), ("st_07", "g01", SOUTH)):
            for elapsed, amount in ((3.5, 1.99), (17, 50.01), (108.6, 36.85)):
                with self.subTest(station=sid, seconds=elapsed, prepay=amount):
                    before = self.get(DASH, who)["metrics"]
                    order = self.start(sid=sid, gun=gid, amount=amount)
                    clock.return_value += elapsed
                    done = self.stop(order)
                    self.assert_split(done)
                    raw = Decimal("0.8") + Decimal(str(elapsed)) * Decimal("0.35")
                    expected_kwh = min(float(raw.quantize(Decimal(".01"), ROUND_HALF_UP)), cutoff_kwh(order))
                    self.assertEqual(done["kwh"], expected_kwh)
                    elec_d, service_d = fee_decimals(done["kwh"], order["elecPrice"], order["servicePrice"])
                    elec, service = float(elec_d), float(service_d)
                    self.assertEqual(done["actualAmount"], min(amount, round(elec + service, 2)))
                    self.assertEqual(done["elecFee"], min(elec, amount))
                    after = self.get(DASH, who)
                    self.assertEqual(after["metrics"]["merchantAvailableBalance"],
                                     round(before["merchantAvailableBalance"] +
                                           done["splitDetail"]["merchantShareAmount"], 2))
                    self.assert_split(after["clearingLedger"]["records"][0])

    @patch("backend.state.monotonic")
    def test_half_up_rounding_and_late_query_deterministic_split(self, clock):
        # 1) 验证标准人民币四舍五入：2.25度 * 0.38元/度 = 0.855 -> 0.86元
        clock.return_value = 0
        order = self.start(sid="st_01", gun="g01", amount=50.0)
        clock.return_value = round((2.25 - 0.8) / 0.35, 6)
        done = self.stop(order)
        self.assertEqual(done["kwh"], 2.25)
        self.assertEqual((done["elecFee"], done["serviceFee"], done["actualAmount"], done["refundAmount"]),
                         (1.62, 0.86, 2.48, 47.52))
        self.assert_split(done)

        # 2) 验证关闭车主页后分别在 128s 与 300s 仅通过公共场站或后台接口查询，满额停充与三方清分分毫不差
        splits = []
        for query_sec in (128, 300):
            self.post("/api/demo/reset", HQ)
            clock.return_value = 0
            ord_cap = self.start(sid="st_01", gun="g01", amount=50.0)
            clock.return_value = query_sec
            # 不访问 /api/customer/state，直接由后台或公共地图触发推进结算
            self.assertEqual(self.station("st_01")["guns"][0]["status"], "idle")
            latest = self.get(DASH, HQ)["clearingLedger"]["records"][0]
            self.assertEqual(latest["orderId"], ord_cap["orderId"])
            self.assertEqual(latest["actualAmount"], 50.0)
            self.assertGreater(latest["merchantShareAmount"], 15.0)
            self.assert_split(latest)
            splits.append((latest["kwh"], latest["gridElecAmount"],
                           latest["merchantShareAmount"], latest["platformFeeAmount"]))
        self.assertEqual(splits[0], splits[1])

    @patch("backend.state.monotonic")
    def test_auto_stop_only_once_and_soc_cap(self, clock):
        clock.return_value = 0
        order = self.start(amount=2)
        count = self.get(DASH, NORTH)["metrics"]["orderCount"]
        clock.return_value = 4
        state = self.get(STATE, C1)
        self.assertIsNone(state["activeOrder"])
        self.assertEqual(state["orders"][0]["actualAmount"], 2)
        self.assert_split(state["orders"][0])
        self.assertEqual(self.get(STATE, C1), state)
        self.stop(order, expected=409)
        self.assertEqual(self.get(DASH, NORTH)["metrics"]["orderCount"], count + 1)
        self.assertEqual(self.station()["guns"][0]["status"], "idle")
        self.post(SETTINGS, C1, dict(autoStopOnTargetSoc=False))
        self.start(amount=100)
        clock.return_value = 184
        self.assertEqual(self.get(STATE, C1)["activeOrder"]["currentSoc"], 99)

    def test_withdraw_review_and_reject(self):
        def mine():
            return self.get(DASH, NORTH)["clearingLedger"]["myLedger"]
        original = mine()
        balance = original["availableBalance"]
        for amount in (0, -1, balance + 0.01, True, 0.001):
            self.post(WITHDRAW, NORTH, {"amount": amount}, 400)
        wd = self.post(WITHDRAW, NORTH, {"amount": 200, "merchantId": "m_south"})["withdrawal"]
        self.assertEqual(wd["merchantId"], "m_tianhe")
        self.assertEqual(mine()["availableBalance"], round(balance - 200, 2))
        self.assertEqual(self.get(DASH, HQ)["metrics"]["pendingWithdrawalCount"], 2)
        url = REVIEW.format(wd["wdId"])
        self.post(url, HQ, {"decision": "invalid"}, 400)
        approved = self.post(url, HQ, {"decision": "approve"})["withdrawal"]
        self.assertEqual(approved["status"], "approved")
        self.post(url, HQ, {"decision": "reject"}, 409)
        paid = mine()
        self.assertEqual(paid["totalSettled"], original["totalSettled"] + 200)
        self.assertEqual(paid["availableBalance"], round(balance - 200, 2))
        pending = self.post(WITHDRAW, NORTH, {"amount": paid["availableBalance"]})["withdrawal"]
        self.assertEqual(mine()["availableBalance"], 0)
        rejected = self.post(REVIEW.format(pending["wdId"]), HQ, {"decision": "reject"})["withdrawal"]
        self.assertEqual(rejected["status"], "rejected")
        self.assertEqual(mine(), paid)
        self.assertEqual(self.get(DASH, SOUTH)["clearingLedger"]["withdrawals"], [])

    def test_fault_dedup_accept_resolve(self):
        url = GUN.format("st_01_g01")
        for who in (NORTH, OPS):
            self.post(url, who, {"status": "fault", "reason": "急停触发"})
        self.assertEqual(self.station()["freeTotalGuns"], 5)
        data = self.get(DASH, OPS)
        self.assertEqual(data["metrics"]["openWorkOrderCount"], 5)
        self.assertEqual(data["metrics"]["faultGuns"], 5)
        job = next(w for w in data["workOrders"] if w["gunId"] == "st_01_g01")
        self.assertEqual(job["status"], "pending")
        self.start(expected=409)
        path = JOB.format(job["woId"])
        accepted = self.post(path, OPS, {"action": "accept"})["workOrder"]
        self.assertEqual(accepted["status"], "in_progress")
        self.assertTrue(accepted["assignee"])
        note = "已完成绝缘复测"
        done = self.post(path, OPS, {"action": "resolve", "note": note})["workOrder"]
        self.assertEqual((done["status"], done["resolvedNote"]), ("resolved", note))
        self.assertEqual(self.station()["freeTotalGuns"], 6)
        self.assertIsNone(self.station()["guns"][0]["faultReason"])
        self.start()
        self.post(path, HQ, {"action": "resolve"}, 409)
        self.assertEqual(self.station()["guns"][0]["status"], "charging")

    def test_customer_report_and_manual_restore(self):
        body = dict(stationId="st_04", gunId="st_04_g02", reason="枪头卡扣异常无法启动")
        job = self.post(FAULT, C1, body)["workOrder"]
        self.assertEqual(self.station("st_04")["freeTotalGuns"], 8)
        self.assertIn("卡扣", job["suggestAction"])
        self.post(GUN.format(body["gunId"]), SOUTH, {"status": "idle"})
        jobs = self.get(DASH, HQ)["workOrders"]
        self.assertEqual(next(w for w in jobs if w["woId"] == job["woId"])["status"], "resolved")
        self.assertEqual(self.station("st_04")["freeTotalGuns"], 9)

    def test_full_station_without_queue_and_reset(self):
        for gid in ("st_05_g01", "st_05_g05"):
            self.post(GUN.format(gid), HQ, {"status": "fault"})
        station = self.station("st_05")
        self.assertEqual((station["statusTag"], station["estimatedWaitMinutes"]), ("queuing", 5))
        self.assertEqual(self.get("/api/stations")["summary"]["queuingStationCount"], 5)
        self.queue(sid="st_05")
        self.start(C2)
        self.post(WITHDRAW, SOUTH, {"amount": 1})
        self.assertEqual(self.post("/api/demo/reset", HQ), {"reset": True})
        self.assertIsNone(self.get(STATE, C1)["activeQueue"])
        self.assertEqual(self.get(STATE, C2)["orders"], [])
        metrics = self.get(DASH, HQ)["metrics"]
        self.assertEqual((metrics["idleGuns"], metrics["faultGuns"], metrics["totalQueuingCars"],
                          metrics["pendingWithdrawalCount"]), (42, 4, 11, 1))

    def test_invalid_payloads_and_not_found(self):
        for body in (b"{", b"[]", b'{"amount":NaN}', b'{"amount":1e999}'):
            self.post(WITHDRAW, NORTH, body, 400)
        for value in (0, -1, "1", True, 999):
            self.post(PRICE.format("st_01"), HQ, dict(elecPrice=value, servicePrice=1), 400)
        self.start(amount=-1, expected=400)
        self.start(sid="st_99", expected=404)
        self.post(START, C1, dict(stationId="st_01", gunId="st_04_g01", prepayAmount=20), 404)
        self.post(JOB.format("bad"), OPS, {"action": "accept"}, 404)
        self.post(REVIEW.format("bad"), HQ, {"decision": "approve"}, 404)
        self.get("/api/unknown", expected=404)
        self.get("/api/unknown", C1, 404)
        self.assertEqual(self.station()["freeTotalGuns"], 6)

    def race(self, path, users, body):
        tokens = [self.tokens[u] for u in users]
        gate = threading.Barrier(len(users), timeout=5)

        def send(token):
            gate.wait()
            return self.http("POST", path, token, body)[0]

        with ThreadPoolExecutor(max_workers=len(users)) as pool:
            return sorted(pool.map(send, tokens))

    def test_concurrent_start_stop(self):
        for who in (C1, C2):
            self.get(STATE, who)
        body = dict(stationId="st_01", gunId="st_01_g01", prepayAmount=50)
        self.assertEqual(self.race(START, [C1, C2], body), [200, 409])
        winner = C1 if self.get(STATE, C1)["activeOrder"] else C2
        order = self.get(STATE, winner)["activeOrder"]
        count = self.get(DASH, HQ)["metrics"]["orderCount"]
        path = f"/api/orders/{order['orderId']}/stop"
        self.assertEqual(self.race(path, [winner, winner], {}), [200, 409])
        self.assertEqual(self.get(DASH, HQ)["metrics"]["orderCount"], count + 1)

    def test_concurrent_withdrawals(self):
        amount = self.get(DASH, SOUTH)["metrics"]["merchantAvailableBalance"]
        self.assertEqual(self.race(WITHDRAW, [SOUTH, SOUTH], {"amount": amount}), [200, 400])
        self.assertEqual(self.get(DASH, SOUTH)["metrics"]["merchantAvailableBalance"], 0)

    def test_energy_scopes_periods_and_totals(self):
        self.get(ENERGY, expected=401)
        for who in (C1, OPS):
            self.get(ENERGY, who, 403)
        for who, foreign in ((NORTH, "st_04"), (SOUTH, "st_01")):
            self.get(ENERGY + "?stationId=" + foreign, who, 403)
        for query in ("period=week", "period=month&date=2025-13", "period=day&date=2025-02-29",
                      "period=day&date=2025-09", "period=history&date=2025-01"):
            self.get(ENERGY + "?" + query, HQ, 400)
        self.get(ENERGY + "?stationId=unknown", HQ, 404)
        empty = self.get(ENERGY + "?period=day&date=2000-02-29", HQ)
        self.assertEqual(empty["totals"], dict(kwh=0, elecFee=0, orderCount=0))
        self.assertEqual(empty["breakdown"], [])
        for who in (HQ, NORTH, SOUTH):
            dash = self.get(DASH, who)
            rows = dash["clearingLedger"]["records"]
            history = self.get(ENERGY, who)
            self.assertGreaterEqual(len(history["breakdown"]), 2)
            self.assertEqual({r["stationId"] for r in history["stations"]},
                             {r["stationId"] for r in rows})
            for period, prefix, width in (("history", "", 7), ("month", rows[0]["settledAt"][:7], 10),
                                           ("day", rows[0]["settledAt"][:10], 13)):
                for sid in ("", rows[0]["stationId"]):
                    report = self.get(ENERGY + "?" + urlencode(dict(period=period, date=prefix, stationId=sid)), who)
                    selected = [r for r in rows if r["settledAt"].startswith(prefix)
                                and (not sid or sid == r["stationId"])]
                    self.assertEqual(report["totals"], dict(orderCount=len(selected),
                        kwh=round(sum(r["kwh"] for r in selected), 2),
                        elecFee=round(sum(r["gridElecAmount"] for r in selected), 2)))
                    self.assertEqual({r["key"] for r in report["breakdown"]},
                                     {r["settledAt"][:width] for r in selected})
                    for group in ("stations", "breakdown"):
                        for key, amount in report["totals"].items():
                            self.assertEqual(round(sum(r[key] for r in report[group]), 2), amount)

    @patch("backend.state.monotonic")
    def test_enterprise_stop_wallet_and_energy(self, clock):
        clock.return_value = 0
        base = self.get(ENERGY + "?stationId=st_01", NORTH)["totals"]
        other = self.get(ENERGY, SOUTH)
        order = self.post(START, C1, dict(stationId="st_01", gunId="st_01_g01", payMode="wallet"))["order"]
        self.post(PRICE.format("st_01"), HQ, dict(elecPrice=1, servicePrice=1))
        self.assertEqual(self.get(ENERGY + "?stationId=st_01", NORTH)["totals"], base)
        clock.return_value = 10
        gun = self.get(DASH, NORTH)["stations"][0]["guns"][0]
        self.assertTrue(gun["hasOrder"])
        path, body = STOP_GUN.format(gun["gunId"]), dict(expectedSessionId=gun["chargeSessionId"])
        self.post(path, expected=401)
        for who in (C1, OPS, SOUTH):
            self.post(path, who, body, 403)
        self.post(path, NORTH, {}, 400)
        done = self.post(path, NORTH, body)
        self.assertEqual((done["orderId"], done["kwh"], done["actualAmount"], done["refundAmount"]),
                         (order["orderId"], 4.3, 4.73, 45.27))
        self.post(path, HQ, body, 409)
        self.stop(order, expected=409)
        state = self.get(STATE, C1)
        self.assertIsNone(state["activeOrder"])
        self.assert_split(state["orders"][0])
        self.assertEqual(state["wallet"]["balance"], 123.77)
        self.assertEqual(len(state["wallet"]["transactions"]), 2)
        totals = self.get(ENERGY + "?stationId=st_01", NORTH)["totals"]
        self.assertEqual(totals, dict(kwh=round(base["kwh"]+4.3, 2), elecFee=round(base["elecFee"]+3.10, 2),
                                      orderCount=base["orderCount"]+1))
        self.assertEqual(self.get(ENERGY, SOUTH), other)

    def test_stop_seed_stale_confirmation_and_race(self):
        before = self.get(ENERGY, HQ)
        gun = self.get(DASH, HQ)["stations"][1]["guns"][0]
        self.assertFalse(gun["hasOrder"])
        path = STOP_GUN.format(gun["gunId"])
        old = dict(expectedSessionId=gun["chargeSessionId"])
        self.assertIsNone(self.post(path, HQ, old)["orderId"])
        self.assertEqual(self.get(ENERGY, HQ), before)
        self.post(path, HQ, old, 409)
        self.post(STOP_GUN.format("st_03_g04"), HQ, old, 409)
        self.post(STOP_GUN.format("st_02_g99"), HQ, old, 404)
        order = self.start(sid="st_02")
        self.post(path, NORTH, old, 409)
        self.assertEqual(self.get(STATE, C1)["activeOrder"]["orderId"], order["orderId"])
        current = self.get(DASH, NORTH)["stations"][1]["guns"][0]["chargeSessionId"]
        self.assertEqual(self.race(path, [HQ, NORTH], dict(expectedSessionId=current)), [200, 409])
        self.assertEqual(self.get(ENERGY, HQ)["totals"]["orderCount"], before["totals"]["orderCount"]+1)
        self.assertEqual(self.station("st_02")["guns"][0]["status"], "idle")
        south = self.start(sid="st_04")
        self.post(STOP_GUN.format("st_04_g01"), HQ, dict(expectedSessionId=south["orderId"]))
        self.assertEqual(self.get(STATE, C1)["orders"][0]["stoppedByRole"], "hq_admin")

    def test_static_get_head_mime_and_traversal(self):
        for rel, url, mime in (
            ("index.html", "/", "text/html"),
            ("styles.css", "/styles.css?v=1", "text/css"),
            ("app.js", "/app.js", "application/javascript"),
        ):
            content = (server.PUBLIC / rel).read_bytes()
            for method in ("GET", "HEAD"):
                status, headers, raw = self.http(method, url)
                self.assertEqual(status, 200)
                self.assertEqual(headers["Content-Type"], mime + "; charset=utf-8")
                self.assertEqual(int(headers["Content-Length"]), len(content))
                self.assertEqual(raw, content if method == "GET" else b"")
        self.assertEqual(self.http("GET", "/missing.file")[0], 404)
        for path in ("/../server.py", "/%2e%2e%2fserver.py", "/..%5Cserver.py", "/C:/test"):
            self.assertEqual(self.http("GET", path)[0], 403)
            self.assertEqual(self.http("HEAD", path)[0], 403)

    def test_scan(self):
        for code in ("4401060101", "st_01_g01", "SUICHONG://GUN/4401060101"):
            data = self.get("/api/scan?" + urlencode(dict(code=code)))
            self.assertEqual(data, dict(
                stationId="st_01", stationName="天河体育中心超充站", district="天河区",
                periodLabel="平段", elecPrice=0.72, servicePrice=0.38, totalPrice=1.1,
                currentTimeRange="12:00-14:00", priceSchedule=self.station()["priceSchedule"],
                parkingRule="充电免停2小时", healthStatus="normal", gun=self.station()["guns"][0]))
        for code, status in (("st_03_g04", "fault"), ("st_01_g05", "charging"), ("4401060107", "idle")):
            self.assertEqual(self.get("/api/scan?code=" + code)["gun"]["status"], status)
        for query, error in (("", 400), ("?code=%20", 400), ("?code=404", 404), ("?code=14401060101", 404)):
            self.get("/api/scan" + query, expected=error)

    def assert_power(self, data, public=False):
        total = capacity = 0
        for station in data["stations"]:
            for gun in station["guns"]:
                soc = gun["currentSoc"]
                if gun["status"] != "charging":
                    self.assertIsNone(soc)
                    power = voltage = amps = 0
                else:
                    self.assertTrue(35 <= soc <= 99)
                    if gun["type"] == "slow":
                        power, voltage = 6.6, 220
                    else:
                        power = round(145 + (55 - soc) * .8 if soc < 55 else
                                      95 + (80 - soc) * 2 if soc < 80 else 24 + (99 - soc) * 3.5, 1)
                        voltage = round(640 + soc * 1.1, 1)
                    amps = round(power * 1000 / voltage, 1)
                self.assertEqual((gun["livePowerKw"], gun["voltageV"], gun["currentA"]), (power, voltage, amps))
            live = round(sum(g["livePowerKw"] for g in station["guns"]), 1)
            rated = sum(g["powerKw"] for g in station["guns"])
            self.assertEqual((station["totalLivePowerKw"], station["ratedCapacityKw"], station["loadPercent"]),
                             (live, rated, round(live / rated * 100, 1)))
            total += live
            capacity += rated
        metrics = data["summary" if public else "metrics"]
        self.assertEqual((metrics["totalLivePowerKw"], metrics["ratedCapacityKw"]), (round(total, 1), capacity))
        if not public:
            self.assertEqual(metrics["loadPercent"], round(round(total, 1) / capacity * 100, 1))

    @patch("backend.state.monotonic")
    def test_live_power_all_roles(self, clock):
        clock.return_value = 0
        self.start(amount=100)
        self.start(C2, gun="g07", amount=100)
        for sec in (10, 60, 110):
            clock.return_value = sec
            self.assert_power(self.get("/api/stations"), public=True)
            self.assert_power(self.get("/api/stations?filter=no_queue"), public=True)
            for who in (HQ, NORTH, SOUTH):
                self.assert_power(self.get(DASH, who))
            self.assert_ops_redacted(self.get(DASH, OPS))
            for who in (C1, C2):
                order = self.get(STATE, who)["activeOrder"]
                gun = self.get("/api/scan?code=" + order["gunCode"])["gun"]
                self.assertEqual(order["ratedPowerKw"], gun["powerKw"])
                for k in ("currentSoc", "voltageV", "currentA", "livePowerKw"):
                    self.assertEqual(order[k], gun[k])
                self.assertGreater(order["estimatedRemainingMinutes"], 0)

    def test_ops_free_text_redaction(self):
        cases = (
            ("余额 ¥345.67 元 fee", ("345.67", "fee")),
            ("冻结了 50.00，桩没反应", ("50.00", "冻结")),
            ("付了五十块，充电枪没反应", ("五十块",)),
            ("扫码显示 1.10 每度", ("1.10",)),
            ("枪头发热，营业额损失三百", ("营业额", "损失", "三百")),
            ("枪头发热，电压四百伏，电流八十安", ("电压", "电流", "四百伏", "八十安")),
            ("模块异常，赔付壹佰伍拾", ("赔付", "壹佰")),
            ("platformFeeAmount=37", ("platformFeeAmount",)),
            ("totalPrice mismatch", ("totalPrice",)),
            ("ratedCapacityKw mismatch", ("ratedCapacityKw",)),
            ("欠款200", ("欠款", "200")),
            ("每度2", ("每度",)),
        )
        for text, forbidden_words in cases:
            self.post(SETTINGS, C1, dict(plateNumber=text))
            self.queue()
            job = self.post(FAULT, C2, dict(stationId="st_01", gunId="st_01_g01", reason=text))["workOrder"]
            ops_dump = json.dumps(self.get(DASH, OPS), ensure_ascii=False)
            for forbidden in forbidden_words:
                self.assertNotIn(forbidden, ops_dump)
            self.post(JOB.format(job["woId"]), HQ, dict(action="resolve", note=text))
            after_dump = json.dumps(self.get(DASH, OPS), ensure_ascii=False)
            for forbidden in forbidden_words:
                self.assertNotIn(forbidden, after_dump)
            self.queue(action="cancel")

    def test_duplicate_plate_cannot_corrupt_queue(self):
        # 花城汇预置首车为 粤A·D61920，含省略分隔点的 粤AD61920 均禁止重复入队破坏前车排位
        for dup in ("粤A·D61920", "粤AD61920", "粤a-d61920"):
            self.post(SETTINGS, C1, dict(plateNumber=dup), 409)
        self.queue(C1, sid="st_02")
        self.post(SETTINGS, C2, dict(plateNumber="粤AD88621"), 409)
        self.queue(C1, sid="st_02", action="cancel")
        self.assertEqual(self.station("st_02")["queueVehicles"][0], "粤A·D61920")
        # 校验扫码确认期间商家调价（含总价相同但电费/服务费拆分变更）均触发 409 重新确认保护
        self.post(START, C1, dict(stationId="st_01", gunId="st_01_g01", payMode="wallet",
                                  expectedTotalPrice=0.99), 409)
        self.post(PRICE.format("st_01"), NORTH, dict(elecPrice=0.71, servicePrice=0.39))
        self.post(START, C1, dict(stationId="st_01", gunId="st_01_g01", payMode="wallet",
                                  expectedTotalPrice=1.10, expectedElecPrice=0.72,
                                  expectedServicePrice=0.38), 409)
        # 校验关闭免密支付后，钱包支付必须校验密码
        self.post(SETTINGS, C1, dict(passwordlessPay=False))
        self.post(START, C1, dict(stationId="st_01", gunId="st_01_g01", payMode="wallet"), 403)
        self.post(START, C1, dict(stationId="st_01", gunId="st_01_g01", payMode="wallet",
                                  payPassword="wrong"), 403)
        started = self.post(START, C1, dict(stationId="st_01", gunId="st_01_g01", payMode="wallet",
                                            payPassword=PASSWORDS[C1]))["order"]
        self.stop(started, C1)

    @patch("backend.state.monotonic", return_value=0)
    def test_wallet_reconciliation(self, clock):
        self.assertEqual(self.get(STATE, C1)["wallet"]["balance"], 128.50)
        for amount in (0, -1, True, 5000.01, "100", 0.001):
            self.post(TOPUP, C1, dict(amount=amount), 400)
        wallet = self.post(TOPUP, C1, dict(amount=100.01))["wallet"]
        self.assertEqual(wallet["balance"], 228.51)
        body = dict(stationId="st_01", gunId="st_01_g01", payMode="wallet")
        self.assertEqual(self.race(START, [C1, C1], body), [200, 409])
        state = self.get(STATE, C1)
        order = state["activeOrder"]
        self.assertEqual((order["payMode"], order["prepayAmount"], state["wallet"]["balance"]),
                         ("wallet", 50, 178.51))
        clock.return_value = 10
        path = f"/api/orders/{order['orderId']}/stop"
        self.assertEqual(self.race(path, [C1, C1], {}), [200, 409])
        state = self.get(STATE, C1)
        done = state["orders"][0]
        self.assert_split(done)
        self.assertEqual((done["actualAmount"], done["refundAmount"]), (4.73, 45.27))
        self.assertEqual(state["wallet"]["balance"], 223.78)
        transactions = state["wallet"]["transactions"]
        self.assertEqual([(t["type"], t["direction"], t["amount"], t["balanceAfter"]) for t in transactions],
                         [("charge_refund", "in", 45.27, 223.78), ("charge_freeze", "out", 50, 178.51),
                          ("topup", "in", 100.01, 228.51)])
        self.assertEqual([t["relatedOrderId"] for t in transactions], [order["orderId"]]*2 + [None])
        record = self.get(DASH, NORTH)["clearingLedger"]["records"][0]
        self.assertEqual(record["orderId"], order["orderId"])
        self.assert_split(record)
        self.assertEqual(self.get(STATE, C2)["wallet"], dict(balance=86, transactions=[]))

    @patch("backend.state.monotonic")
    def test_wallet_limits_and_no_refund(self, clock):
        clock.return_value = 0
        base = dict(stationId="st_01", gunId="st_01_g01")
        for options in ({}, dict(payMode="other"), dict(payMode="wallet", prepayAmount=86.01),
                        dict(payMode="wallet", prepayAmount=0), dict(prepayAmount=1.111)):
            self.post(START, C2, dict(base, **options), 400)
        base["payMode"] = "wallet"
        self.post(SETTINGS, C2, dict(autoStopOnTargetSoc=False))
        self.post(START, C2, dict(base, prepayAmount=80))
        clock.return_value = 300
        self.assertEqual(self.post(START, C2, base)["order"]["prepayAmount"], 6)
        clock.return_value = 600
        self.post(START, C2, base, 400)
        wallet = self.get(STATE, C2)["wallet"]
        self.assertEqual((wallet["balance"], len(wallet["transactions"])), (0, 2))

    @patch("backend.state.monotonic")
    def test_target_auto_stop_and_settings_in_flight(self, clock):
        clock.return_value = 0
        self.post(START, C1, dict(stationId="st_01", gunId="st_01_g01", payMode="wallet"))
        clock.return_value = 3
        self.post(SETTINGS, C1, dict(targetSoc=50, autoStopOnTargetSoc=False))
        clock.return_value = 40
        live = self.get(STATE, C1)["activeOrder"]
        self.assertGreater(live["currentSoc"], 50)
        self.post(SETTINGS, C1, dict(targetSoc=65, autoStopOnTargetSoc=True))
        self.assertEqual(self.get(STATE, C1)["activeOrder"]["targetSoc"], 65)
        clock.return_value = 1000
        self.assertEqual(self.get("/api/scan?code=4401060101")["gun"]["status"], "idle")
        state = self.get(STATE, C1)
        self.assertIsNone(state["activeOrder"])
        done = state["orders"][0]
        self.assertEqual((done["kwh"], done["currentSoc"], done["actualAmount"]), (25.8, 65, 28.38))
        self.assert_split(done)
        self.assertEqual(state["wallet"]["balance"], 100.12)
        self.assertEqual(state["wallet"]["transactions"][0]["amount"], 21.62)
        self.assertEqual(self.get(STATE, C1), state)
        self.start()
        clock.return_value += 60
        self.post(SETTINGS, C1, dict(targetSoc=50))
        self.assertEqual(self.get(STATE, C1)["orders"][0]["kwh"], 21.8)

    @patch("backend.state.monotonic")
    def test_soc_cutoff_first_meter_reading_and_99_ceiling(self, clock):
        clock.return_value = 0
        for target, kwh in ((50, 13.3), (51, 14.13), (52, 14.97), (95, 50.8), (99, 54.13), (100, 54.97)):
            self.post(SETTINGS, C1, dict(targetSoc=target, autoStopOnTargetSoc=True))
            self.start(amount=100)
            clock.return_value += 300
            state = self.get(STATE, C1)
            self.assertIsNone(state["activeOrder"])
            order = state["orders"][0]
            self.assertEqual((order["kwh"], order["currentSoc"]), (kwh, target))
            self.assert_split(order)
        # 验证琶洲站 (¥0.78/度) 钱包冻结 ¥50 且设 100% 自动停充时，54.97 度精准实扣 ¥42.88、退差 ¥7.12
        self.post(SETTINGS, C1, dict(targetSoc=100, autoStopOnTargetSoc=True))
        with patch("backend.seed.guangzhou_now", return_value=self.now.return_value.replace(hour=7)):
            self.post(START, C1, dict(stationId="st_04", gunId="st_04_g01", payMode="wallet"))
        clock.return_value += 300
        pazhou_done = self.get(STATE, C1)["orders"][0]
        self.assertEqual((pazhou_done["kwh"], pazhou_done["actualAmount"], pazhou_done["refundAmount"]),
                         (54.97, 42.88, 7.12))
        # 关闭目标自动停充时，电量继续累计至预付封顶，显示 SOC 上限为 99%
        self.post(SETTINGS, C1, dict(targetSoc=100, autoStopOnTargetSoc=False))
        self.start(amount=100)
        clock.return_value += 180
        self.assertEqual(self.get(STATE, C1)["activeOrder"]["currentSoc"], 99)
        clock.return_value += 180
        self.assertEqual(self.get(STATE, C1)["orders"][0]["actualAmount"], 100)

    def test_settings_validation_sessions_queue_reset(self):
        initial = self.get(STATE, C1)
        other = self.login(C1)["token"]
        for patch_body in (dict(targetSoc=49), dict(targetSoc=101), dict(targetSoc=51.5),
                           dict(batteryCapacityKwh=19), dict(batteryCapacityKwh=201),
                           dict(defaultPayMode="cash"), dict(autoStopOnTargetSoc="false"), dict(notifyOnQueue=0)):
            self.post(SETTINGS, C1, patch_body, 400)
        changes = dict(plateNumber="粤A·D10101", vehicleModel="AION", batteryCapacityKwh=75.5,
                       targetSoc=100, defaultPayMode="prepay", notifyOnQueue=False)
        result = self.post(SETTINGS, C1, changes)
        self.assertEqual(result["settings"], dict(initial["settings"], **changes))
        self.assertEqual(result["user"]["plateNumber"], changes["plateNumber"])
        self.tokens[C1] = other
        self.assertEqual(self.get("/api/auth/me", C1)["user"], result["user"])
        self.assertEqual(self.login(C1)["user"], result["user"])
        self.queue()
        self.post(SETTINGS, C1, dict(plateNumber="粤A·D88888", targetSoc=55), 409)
        self.assertEqual(self.get(STATE, C1)["settings"], result["settings"])
        self.post(SETTINGS, C1, dict(targetSoc=50))
        self.post(TOPUP, C1, dict(amount=5000))
        self.post("/api/demo/reset", HQ)
        self.assertEqual(self.get(STATE, C1), initial)
        self.assertEqual(self.get("/api/auth/me", C1)["user"]["plateNumber"], "粤A·D88621")

    def test_health_priority_and_station_jobs(self):
        stations = self.get("/api/stations")["stations"]
        self.assertEqual(len({s["district"] for s in stations}), 7)
        self.assertEqual([s["healthStatus"] for s in stations],
                         "normal overload fault normal normal overload fault fault fault overload normal normal".split())
        codes = {g["gunCode"] for s in stations for g in s["guns"]}
        self.assertEqual(len(codes), 86)
        for s in stations:
            self.assertNotIn("openWorkOrderCount", s)
            scan = self.get("/api/scan?code=" + s["guns"][0]["gunCode"])
            self.assertEqual((scan["stationId"], scan["healthStatus"]), (s["id"], s["healthStatus"]))
        for who, faults, overloads in ((HQ, 4, 3), (OPS, 4, None), (NORTH, 2, 1), (SOUTH, 2, 2)):
            dash = self.get(DASH, who)
            m = dash["metrics"]
            self.assertEqual((m["faultStationCount"], m.get("overloadStationCount")), (faults, overloads))
            if who == OPS:
                self.assertNotIn("overloadStationCount", m)
                self.assertEqual(dash["stations"][1]["healthStatus"], "queuing")
            self.assertEqual(m["openWorkOrderCount"], faults)
            for s in dash["stations"]:
                self.assertEqual(s["openWorkOrderCount"], s["faultGuns"])
        self.post(GUN.format("st_08_g01"), OPS, dict(status="fault"))
        dash = self.get(DASH, OPS)
        self.assertEqual(dash["metrics"]["faultStationCount"], 4)
        self.assertEqual(dash["stations"][7]["openWorkOrderCount"], 2)
        self.post(GUN.format("st_03_g04"), OPS, dict(status="idle"))
        self.assertEqual(self.station("st_03")["healthStatus"], "queuing")
        self.assertEqual(self.get(DASH, OPS)["stations"][2]["openWorkOrderCount"], 0)

    def test_health_load_boundary(self):
        from backend.seed import make_stations
        from backend.views import station_view
        station = make_stations()["st_02"]
        with patch("backend.views.power_summary") as summary:
            summary.return_value = dict(loadPercent=79.9)
            self.assertEqual(station_view(station)["healthStatus"], "queuing")
            station["queueVehicles"].clear()
            self.assertEqual(station_view(station)["healthStatus"], "queuing")
            summary.return_value = dict(loadPercent=80.0)
            self.assertEqual(station_view(station)["healthStatus"], "overload")
            station["guns"][0].update(status="fault", currentSoc=None)
            self.assertEqual(station_view(station)["healthStatus"], "fault")

    def test_password_and_devices(self):
        devices, password = "/api/auth/sessions", "/api/auth/password"
        self.get(devices, expected=401)
        self.post(password, expected=401)
        self.post(devices + "/missing/revoke", expected=401)
        def current(who):
            rows = self.get(devices, who)["sessions"]
            self.assertEqual(sum(s["current"] for s in rows), 1)
            return next(s for s in rows if s["current"])
        first = current(C1)
        self.assertEqual(set(first), {"sessionId", "device", "location", "loginAt", "current"})
        self.assertEqual((first["device"], first["location"]), ("Web 浏览器 · 广州", "中国 · 广州"))
        self.assertNotEqual(first["sessionId"], self.tokens[C1])
        for invalid in (None, 123456, "short", " " * 6, "a" * 33):
            self.post(password, C1, dict(oldPassword="123456", newPassword=invalid), 400)
        self.post(password, C1, dict(oldPassword="wrong", newPassword="abcdef"), 400)
        self.assertEqual(self.post(password, C1, dict(oldPassword="123456", newPassword="abcdef")),
                         {"updated": True})
        self.login(C1, expected=401)
        self.tokens["second"] = self.post("/api/auth/login", body=dict(
            username=C1, portal="customer", password="abcdef", device="测试平板"))["token"]
        second = current("second")
        self.assertEqual(second["device"], "测试平板")
        self.assertIn(dict(second, current=False), self.get(devices, C1)["sessions"])
        url = devices + "/" + second["sessionId"] + "/revoke"
        self.post(url, C2, expected=404)
        self.assertEqual(self.post(url, C1), {"revoked": True})
        self.get(STATE, "second", 401)
        self.post(url, C1, expected=404)
        self.post("/api/demo/reset", HQ)
        self.login(C1)
        self.assertEqual(current(C1), first)
        self.post(devices + "/" + first["sessionId"] + "/revoke", C1)
        self.get(STATE, C1, 401)

    def test_extended_settings_atomic_validation(self):
        initial = self.get(STATE, C1)["settings"]
        self.assertEqual(initial, dict(plateNumber="粤A·D88621", vehicleModel="广汽埃安 AION V Plus",
            batteryCapacityKwh=70, targetSoc=95, autoStopOnTargetSoc=True, defaultPayMode="wallet",
            notifyOnQueue=True, notifyOnChargeDone=True, notifyOnPromo=False, passwordlessPay=True,
            invoiceTitle="个人", invoiceTaxNo="", invoiceEmail="chen@example.com",
            locationGranted=True, defaultMapStyle="standard"))
        for key in (k for k in initial if type(initial[k]) is bool):
            self.post(SETTINGS, C1, {key: 1}, 400)
        for key, invalid in (("invoiceTitle", (" ", 42, "字"*65)), ("invoiceTaxNo", (None, "x"*33)),
                             ("invoiceEmail", (False, "no-at")), ("defaultMapStyle", ("dark", []))):
            for value in invalid:
                self.post(SETTINGS, C1, {key: value, "targetSoc": 55}, 400)
        self.assertEqual(self.get(STATE, C1)["settings"], initial)
        changes = dict(invoiceTitle="字"*64, invoiceTaxNo="x"*32, invoiceEmail="", defaultMapStyle="muted",
                       locationGranted=False, passwordlessPay=False, notifyOnChargeDone=False, notifyOnPromo=True)
        self.post(SETTINGS, C1, changes)
        self.tokens[C1] = self.login(C1)["token"]
        self.assertEqual(self.get(STATE, C1)["settings"], dict(initial, **changes))
        self.assertTrue(self.get(STATE, C2)["settings"]["locationGranted"])
        self.post("/api/demo/reset", HQ)
        self.assertEqual(self.get(STATE, C1)["settings"], initial)

    def test_station_management_scope(self):
        for sid, owner, other in (("st_01", NORTH, SOUTH), ("st_04", SOUTH, NORTH)):
            guide = GUIDE.format(sid)
            reviews = REVIEWS.format(sid)
            version = self.get(guide, owner)["guide"]["version"]
            first = self.get(reviews, HQ)["reviews"][0]
            self.assertEqual(self.get(reviews, owner)["reviews"][0], first)
            reply = reviews + "/" + first["reviewId"] + "/reply"
            for who, code in ((None, 401), (OPS, 403), (C1, 403), (other, 403)):
                self.get(guide, who, code)
                self.get(reviews, who, code)
                self.post(guide, who, dict(version=version, mode="paused", merchantId="x"), code)
                self.post(reply, who, dict(text="越权回复"), code)
            self.assertEqual(self.get(guide, HQ)["guide"]["version"], version)
            self.assertNotIn("replies", self.get(reviews, owner)["reviews"][0])
            self.assertNotIn("management", self.get(DASH, OPS)["stations"][0])
        self.get(GUIDE.format("missing"), HQ, 404)
        self.post(REVIEWS.format("st_01") + "/" + first["reviewId"] + "/reply",
                  NORTH, dict(text="其他站的评价"), 404)

    def test_guide_atomic_publish_and_edit_conflict(self):
        path = GUIDE.format("st_01")
        before = self.get(path, HQ)["guide"]
        v = before["version"]
        for bad in (dict(mode="closed"), dict(opensAt="27:00"), dict(closesAt="9:15"),
                    dict(mode="daily", opensAt="12:00", closesAt="12:00"),
                    dict(entrance=" "), dict(entrance="长"*161), dict(facilities="休息区"),
                    dict(facilities=[None]), dict(facilities=["长"*17]), dict(merchantId="m_south"),
                    dict(photos={"other": PHOTO}), dict(photos={"entrance":PHOTO,"bays":"data:text/html,x"}),
                    dict(photos={"entrance":"data:image/jpeg;base64,ZmFrZQ=="})):
            self.post(path, NORTH, dict(bad, version=v), 400)
        self.assertEqual(before, self.get(path, HQ)["guide"])
        saved = self.post(path, NORTH, dict(version=v, entrance="  东门下至 B2 ",
                                           facilities=[" 便利店", "便利店", "洗车点"]))["guide"]
        self.post(path, HQ, dict(version=v, entrance="过时信息"), 409)
        public = self.station()["guide"]
        self.assertEqual(public["entrance"], "东门下至 B2")
        self.assertEqual(public["facilities"], ["便利店", "洗车点"])
        self.assertEqual(saved, self.get(path, HQ)["guide"])
        self.post(path, HQ, dict(version=saved["version"], facilities=[]))
        self.assertEqual(self.station()["guide"]["facilities"], [])

    def test_uploaded_photo_lifecycle(self):
        path = GUIDE.format("st_01")
        def save(photos):
            g = self.get(path, NORTH)["guide"]
            self.post(path, NORTH, dict(version=g["version"], photos=photos))
            return self.station()["guide"]["photos"]
        first = save(dict(entrance=PHOTO, bays=PHOTO, equipment=PHOTO))
        self.assertEqual(set(first), {"entrance","bays","equipment"})
        for url in first.values():
            status, headers, data = self.http("GET", url)
            self.assertEqual((status, headers["Content-Type"]), (200, "image/jpeg"))
            self.assertEqual(data, base64.b64decode(PHOTO.split(",")[1]))
            self.assertEqual(self.http("HEAD", url)[2], b"")
        changed = save(dict(entrance=PHOTO, equipment=None))
        self.assertEqual(changed["bays"], first["bays"])
        self.assertNotIn("equipment", changed)
        self.assertNotEqual(changed["entrance"], first["entrance"])
        for slot in ("entrance", "equipment"):
            self.assertEqual(self.http("GET", first[slot])[0], 404)
        self.assertNotIn("data:image", json.dumps(self.get("/api/stations")))
        self.post("/api/demo/reset", HQ)
        self.assertEqual(self.station()["guide"]["photos"], {})
        self.assertEqual(self.http("GET", changed["entrance"])[0], 404)

    @patch("backend.guide.datetime")
    def test_published_hours_control_scan_queue_and_start(self, clock):
        def change(sid, **patch_body):
            path = GUIDE.format(sid)
            version = self.get(path, HQ)["guide"]["version"]
            self.post(path, HQ, dict(patch_body, version=version))
        at = clock.now.return_value.strftime
        change("st_01", mode="daily", opensAt="21:00", closesAt="06:30")
        for hour, opened in (("21:00", True), ("00:30", True), ("06:29", True),
                             ("06:30", False), ("20:59", False)):
            at.return_value = hour
            self.assertIs(self.station()["guide"]["isOpen"], opened)
        self.start(expected=409)
        self.assertFalse(self.get("/api/scan?code=4401060101")["isOpen"])
        change("st_01", mode="allDay")
        order = self.start()
        change("st_01", mode="paused")
        self.assertEqual(self.stop(order)["status"], "completed")
        self.start(expected=409)
        self.queue()
        change("st_02", mode="paused")
        self.queue(C2, expected=409)
        self.queue(action="cancel")
        self.assertIsNone(self.get(STATE, C1)["activeQueue"])

    def test_public_and_personal_review_replies(self):
        path = REVIEWS.format("st_01")
        public = "/api/stations/st_01/reviews"
        order = self.stop(self.start())
        self.post("/api/orders/" + order["orderId"] + "/review", C1, dict(rating=5, comment="很好"))
        initial = self.get(path, NORTH)
        rid = initial["reviews"][0]["reviewId"]
        reply = path + "/" + rid + "/reply"
        for invalid in (" ", None, 42, "字"*301):
            self.post(reply, HQ, dict(text=invalid), 400)
        self.post(reply, NORTH, dict(text="谢谢支持", role="hq_admin"))
        self.post(reply, HQ, dict(text="平台已收到"))
        self.post(reply, SOUTH, dict(text="越权"), 403)
        self.post(reply, NORTH, dict(text="旧版本"), 409)
        self.post(reply, NORTH, dict(text="已反馈给站点", previous="谢谢支持"))
        current = self.get(public)
        self.assertNotEqual(current["version"], initial["version"])
        row = current["reviews"][0]
        self.assertNotIn("reviewId", row)
        self.assertEqual({r["role"]:r["text"] for r in row["replies"]},
                         {"merchant":"已反馈给站点", "hq_admin":"平台已收到"})
        self.assertEqual(self.get(STATE, C1)["orders"][0]["review"], row)
        self.assertEqual(self.get(STATE, C2)["orders"], [])
        summary = self.get(DASH, NORTH)["stations"][0]["management"]
        self.assertEqual((summary["reviewCount"], summary["pendingCount"]), (2, 1))
        self.assertNotIn("已反馈给站点", json.dumps(self.get(DASH, HQ), ensure_ascii=False))
        self.post("/api/demo/reset", HQ)
        self.post(reply, HQ, dict(text="过期评价"), 404)

    def test_station_guide_and_review_privacy(self):
        path = "/api/stations/st_01/reviews"
        stations = self.get("/api/stations")["stations"]
        for s in stations:
            guide = s["guide"]
            self.assertTrue(guide["facilities"] and guide["entrance"] and guide["hours"])
            self.assertIn(guide["scene"], ("garage", "solar", "hub"))
        self.assertEqual(self.http("GET", "/assets/station-scenes.png")[1]["Content-Type"], "image/png")
        self.assertTrue(self.get(path)["reviews"][0]["sample"])
        self.get("/api/stations/unknown/reviews", expected=404)
        for who in (HQ, NORTH, SOUTH, OPS):
            self.get(path, who, 403)
            self.assertNotIn("guide", self.get(DASH, who)["stations"][0])
            self.post("/api/orders/x/review", who, expected=403)

    @patch("backend.guide.datetime")
    def test_station_opening_boundaries(self, clock):
        at = clock.now.return_value.strftime
        at.return_value = "07:59"
        self.assertFalse(self.station("st_09")["guide"]["isOpen"])
        self.assertTrue(self.station()["guide"]["isOpen"])
        self.start(sid="st_09", expected=409)
        self.queue(sid="st_09", expected=409)
        code = self.station("st_09")["guns"][0]["gunCode"]
        self.assertFalse(self.get("/api/scan?code=" + code)["isOpen"])
        self.assertNotIn("st_09", [s["id"] for s in self.get("/api/stations?filter=no_queue")["stations"]])
        at.return_value = "08:00"
        order = self.start(sid="st_09")
        at.return_value = "22:00"
        self.assertFalse(self.station("st_09")["guide"]["isOpen"])
        self.assertEqual(self.stop(order)["status"], "completed")

    def test_verified_reviews_once_per_completed_order(self):
        order = self.start()
        path = "/api/orders/" + order["orderId"] + "/review"
        body = dict(rating=4, comment="  车位好找  ", stationId="st_02")
        self.post(path, body=body, expected=401)
        self.post(path, C1, body, 409)
        self.stop(order)
        self.post(path, C2, body, 403)
        for invalid in (True, 0, 6, 1.5, "3"):
            self.post(path, C1, dict(rating=invalid), 400)
        for invalid in (None, "评"*201):
            self.post(path, C1, dict(rating=3, comment=invalid), 400)
        self.post(path, C1, body)
        self.post(path, C1, body, 409)
        self.assertEqual(self.station()["guide"]["rating"], 4.5)
        self.assertEqual(self.station("st_02")["guide"]["reviewCount"], 1)
        review = self.get("/api/stations/st_01/reviews")["reviews"][0]
        self.assertEqual(set(review), {"createdAt", "rating", "comment", "sample"})
        self.assertEqual(review["comment"], "车位好找")
        self.assertEqual(self.get(STATE, C1)["orders"][0]["review"], review)
        self.assertNotIn("车位好找", json.dumps(self.get(DASH, HQ), ensure_ascii=False))
        self.post("/api/demo/reset", HQ)
        self.assertEqual(self.station()["guide"]["reviewCount"], 1)

    def test_customer_profile_isolation_validation_and_reset(self):
        path = "/api/customer/profile"
        initial = self.get(STATE, C1)["profile"]
        other = self.get(STATE, C2)["profile"]
        update = dict(displayName="广州车主", avatar="bolt", email="user@example.com")
        self.post(path, body=update, expected=401)
        for who in (HQ, NORTH, SOUTH, OPS):
            self.post(path, who, update, 403)
        for changes in (dict(displayName=" "), dict(displayName="字"*17), dict(avatar="x"),
                        dict(email=True), dict(email="bad@"), dict(displayName="a\nb")):
            self.post(path, C1, dict(update, **changes), 400)
        self.assertEqual(self.get(STATE, C1)["profile"], initial)
        another_token = self.login(C1)["token"]
        self.post(path, C1, dict(update, role="hq_admin", username=C2))
        self.tokens[C1] = another_token
        self.assertEqual(self.get("/api/auth/me", C1)["user"]["displayName"], update["displayName"])
        self.assertEqual(self.get(STATE, C1)["profile"], update)
        self.assertEqual(self.get(STATE, C2)["profile"], other)
        self.assertEqual(self.login(C1)["user"]["displayName"], update["displayName"])
        self.post("/api/demo/reset", HQ)
        self.assertEqual(self.get(STATE, C1)["profile"], initial)
        self.assertEqual(self.get("/api/auth/me", C1)["user"]["displayName"], initial["displayName"])

    def test_offline_map(self):
        html = self.http("GET", "/")[2].decode()
        self.assertIn('viewBox="0 0 800 560"', html)
        for content in (html, self.http("GET", "/app.js")[2].decode(), self.http("GET", "/styles.css")[2].decode()):
            self.assertNotIn("gz_cartoon_map", content)
        self.assertEqual(server.IMAGES, {
            ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".webp": "image/webp", ".ico": "image/x-icon",
        })

    def test_cross_period_and_concurrent_price_edit_conflicts(self):
        # 1) 跨时段提交调价（低谷打开、平段提交）应被服务端拦截，不误改平段电费
        st_before = self.get(DASH, HQ)["stations"][0]
        self.post(PRICE.format("st_01"), HQ, dict(
            elecPrice=0.48, fastServicePrice=0.38, slowServicePrice=0.18,
            expectedPeriod="低谷", priceVersion=st_before["priceVersion"],
        ), 409)
        self.assertEqual(self.station("st_01")["elecPrice"], st_before["elecPrice"])

        # 2) 总控与商家并发调价：总控先改快充服务费后，商家持旧 priceVersion 提交不得覆盖总控改动
        v0 = st_before["priceVersion"]
        updated = self.post(PRICE.format("st_01"), HQ, dict(
            elecPrice=0.72, fastServicePrice=0.45, slowServicePrice=0.18,
            expectedPeriod=st_before["periodLabel"], priceVersion=v0,
        ))
        self.assertNotEqual(updated["priceVersion"], v0)
        self.post(PRICE.format("st_01"), NORTH, dict(
            elecPrice=0.72, fastServicePrice=0.38, slowServicePrice=0.20,
            expectedPeriod=st_before["periodLabel"], priceVersion=v0,
        ), 409)
        latest = self.station("st_01")
        self.assertEqual(latest["fastPricing"]["servicePrice"], 0.45)
        self.assertEqual(latest["slowPricing"]["servicePrice"], 0.18)

    def assert_ops_values(self, response):
        self.assert_ops_redacted(response)

        def check(value):
            if isinstance(value, str):
                self.assertNotRegex(value, FINANCE)
                self.assertNotRegex(value, POWER_TEXT)
            elif isinstance(value, (dict, list)):
                for item in value.values() if isinstance(value, dict) else value:
                    check(item)

        check(response)

    def test_v4_forecast_scope_opening_and_hours(self):
        base = {"level", "peakWindows", "isPeakNow", "predictedQueueCars", "headline"}
        for who in (None, HQ, NORTH, SOUTH, OPS):
            data = self.get(DASH if who else "/api/stations", who)
            stations = {s["id"]: s for s in data["stations"]}
            for sid, s in stations.items():
                p = s["peakForecast"]
                self.assertEqual(set(p), base if who == OPS else
                                 base | {"diversionStationId", "diversionStationName", "diversionTip"})
                self.assertIn(p["level"], ("low", "medium", "high"))
                self.assertTrue(p["peakWindows"])
                self.assertIs(type(p["isPeakNow"]), bool)
                self.assertGreaterEqual(p["predictedQueueCars"], 0)
                if sid in ("st_02", "st_03", "st_06", "st_10"):
                    self.assertEqual(p["level"], "high")
                    self.assertTrue(p["isPeakNow"])
                if p.get("diversionStationId"):
                    other = stations[p["diversionStationId"]]
                    self.assertNotEqual(other["id"], sid)
                    self.assertEqual(other["name"], p["diversionStationName"])
                    self.assertTrue((other.get("guide") or other["management"])["isOpen"])
                    self.assertGreater(other["freeTotalGuns"], 0)
                    self.assertEqual(other["queueCount"], 0)
        self.assertEqual(self.station("st_02")["peakForecast"]["diversionStationId"], "st_01")
        self.now.return_value = self.now.return_value.replace(hour=14)
        path = GUIDE.format("st_01")
        version = self.get(path, HQ)["guide"]["version"]
        self.post(path, HQ, dict(version=version, mode="paused"))
        forecast = self.station("st_02")["peakForecast"]
        self.assertNotEqual(forecast["diversionStationId"], "st_01")
        self.assertFalse(forecast["isPeakNow"])
        self.assertNotEqual(self.get(STATE, C1)["recommendation"]["stationId"], "st_01")

    def test_v4_habits_validation_and_reset(self):
        initial = self.get(STATE, C1)
        self.assertEqual(initial["habitProfile"], dict(completed=False, preferredDistricts=["天河区"],
                         usualTimeSlot="evening", priority="cheapest", usualKwh=40,
                         preferredChargeType="fast", updatedAt=None))
        self.assertFalse(initial["recommendation"]["basedOnHabit"])
        payload = dict(preferredDistricts=["海珠区", "海珠区", "番禺区"], usualTimeSlot="night",
                       priority="free_parking", usualKwh=60, preferredChargeType="slow")
        self.post(HABITS, body=payload, expected=401)
        for who in (HQ, NORTH, SOUTH, OPS):
            self.post(HABITS, who, payload, 403)
        for key, invalid in (
            ("preferredDistricts", [[], "天河区", ["天河"], ["北京"], [[]], ["天河区"] * 4]),
            ("usualTimeSlot", ["dawn", [], None]), ("priority", ["price", {}]),
            ("usualKwh", [9, 121, True, 40.0, "60", None]), ("preferredChargeType", ["dc", 1]),
        ):
            self.post(HABITS, C1, {k: v for k, v in payload.items() if k != key}, 400)
            for v in invalid:
                self.post(HABITS, C1, {**payload, key: v}, 400)
        self.assertEqual(initial, self.get(STATE, C1))
        result = self.post(HABITS, C1, payload)
        self.assertEqual(set(result), {"habitProfile", "recommendation", "monthlyAiInsight"})
        h = result["habitProfile"]
        self.assertTrue(h["completed"] and h["updatedAt"])
        self.assertEqual(h["preferredDistricts"], ["海珠区", "番禺区"])
        rec = result["recommendation"]
        self.assertTrue(rec["basedOnHabit"])
        self.assertEqual((rec["stationId"], rec["recommendedChargeType"], rec["waitMinutes"]), ("st_04", "slow", 0))
        self.assertEqual(rec["unitPrice"], self.station("st_04")["slowPricing"]["totalPrice"])
        self.assertIn("60 度", result["monthlyAiInsight"]["summary"])
        self.assertNotEqual(result["monthlyAiInsight"], initial["monthlyAiInsight"])
        saved = self.get(STATE, C1)
        self.assertEqual(result, {k: saved[k] for k in result})
        self.assertEqual(initial["habitProfile"], self.get(STATE, C2)["habitProfile"])
        for qty in (10, 120):
            self.post(HABITS, C2, dict(payload, usualKwh=qty))
        self.post("/api/demo/reset", HQ)
        for who in (C1, C2):
            self.assertEqual(initial["habitProfile"], self.get(STATE, who)["habitProfile"])

    def test_v4_advice_personal_orders_only(self):
        first = self.get(STATE, C1)
        self.assertEqual(len(first["orders"]), 4)
        self.assertEqual(self.get(STATE, C2)["orders"], [])
        self.assertEqual(len({o["endedAt"][:7] for o in first["orders"]}), 2)
        self.assertEqual(first["wallet"], dict(balance=128.5, transactions=[]))
        self.assertEqual(self.get(DASH, HQ)["metrics"]["orderCount"], 60)
        for o in first["orders"]:
            self.assertEqual(o["status"], "completed")
            self.assertTrue(o["review"])
            self.assert_split(o)
        for key in ("recommendation", "monthlyAiInsight"):
            basis = " ".join(first[key]["dataBasis"])
            for value in ("本人历史 4 笔", "43.5 度", "峰段 75%", "快充 75%", "负载", "评分", "历史结算 5 笔"):
                self.assertIn(value, basis)
            self.assertNotIn("问卷", basis)
        self.assertEqual(first["recommendation"]["recommendedChargeType"], "fast")
        order = self.start(sid="st_04", gun="g09")
        self.assertEqual(first["monthlyAiInsight"], self.get(STATE, C1)["monthlyAiInsight"])
        self.stop(order)
        data = self.get(STATE, C1)
        self.assertIn(order["stationName"], data["monthlyAiInsight"]["summary"])
        self.assertIn("本人历史 5 笔", data["recommendation"]["dataBasis"][0])
        self.assertEqual(data["recommendation"]["recommendedChargeType"], "fast")
        other = self.get(STATE, C2)
        self.assertEqual(other["orders"], [])
        self.assertIn("暂无本人", other["monthlyAiInsight"]["dataBasis"][0])
        self.post("/api/demo/reset", HQ)
        self.assertEqual(len(self.get(STATE, C1)["orders"]), 4)
        self.assertEqual(self.get(STATE, C2)["orders"], [])

    def test_v4_three_levels_and_combined_advice(self):
        groups = {"high": (2, 3, 6, 10), "medium": (5, 8, 9, 12), "low": (1, 4, 7, 11)}
        for who in (None, HQ, OPS):
            stations = self.get(DASH if who else "/api/stations", who)["stations"]
            self.assertEqual({s["id"]: s["peakForecast"]["level"] for s in stations},
                             {f"st_{n:02}": k for k, ids in groups.items() for n in ids})
        result = self.post(HABITS, C1, dict(preferredDistricts=["海珠区"], usualTimeSlot="night",
                           priority="cheapest", usualKwh=60, preferredChargeType="slow"))
        self.assertEqual(result["recommendation"]["stationId"], "st_04")
        self.assertEqual(result["recommendation"]["recommendedChargeType"], "slow")
        for key in ("recommendation", "monthlyAiInsight"):
            basis = " ".join(result[key]["dataBasis"])
            for value in ("本人历史 4 笔", "问卷", "60 度", "空闲 9 枪", "历史结算 5 笔", "评分"):
                self.assertIn(value, basis)
        self.stop(self.start(C2, "st_04", "g09"), C2)
        basis = " ".join(self.get(STATE, C1)["recommendation"]["dataBasis"])
        self.assertIn("本人历史 4 笔", basis)
        self.assertIn("历史结算 6 笔", basis)
        for gid in ("g09", "g10", "g11"):
            self.post(GUN.format("st_04_" + gid), HQ, dict(status="fault"))
        rec = self.get(STATE, C1)["recommendation"]
        self.assertNotEqual((rec["stationId"], rec["recommendedChargeType"]), ("st_04", "slow"))

    def test_v4_full_station_early_close(self):
        for s in self.get("/api/stations")["stations"]:
            path = GUIDE.format(s["id"])
            update = dict(mode="daily", opensAt="09:00", closesAt="17:00") if s["id"] == "st_02" else dict(mode="paused")
            self.post(path, HQ, dict(version=s["guide"]["version"], **update))
        result = self.get(STATE, C1)
        rec = result["recommendation"]
        self.assertEqual(rec["stationId"], "st_02")
        self.assertGreater(rec["waitMinutes"], 0)
        self.assertIn("09:00-10:00", rec["recommendedTimeWindow"])
        self.assertNotIn("20:00", self.station("st_02")["peakForecast"]["diversionTip"])

    def test_v4_advice_respects_daily_hours(self):
        path = GUIDE.format("st_01")
        version = self.get(path, NORTH)["guide"]["version"]
        self.post(path, NORTH, dict(version=version, mode="daily", opensAt="09:00", closesAt="21:00"))
        payload = dict(preferredDistricts=["天河区"], usualTimeSlot="night",
                       priority="cheapest", usualKwh=40, preferredChargeType="fast")
        r = self.post(HABITS, C1, payload)
        self.assertEqual(r["recommendation"]["stationId"], "st_01")
        self.assertEqual(r["monthlyAiInsight"]["suggestedWindow"], "20:00-21:00 平段")
        self.assertEqual(r["monthlyAiInsight"]["potentialMonthlySavingYuan"], 30.18)

    def test_v4_assistant_intents_and_limits(self):
        for value in ("", "  ", "找" * 121, False, 2, [], None):
            self.post(ASSISTANT, body=dict(query=value), expected=400)
        self.post(ASSISTANT, body=dict(query="  " + "桩" * 120 + " "))
        for who in (HQ, NORTH, SOUTH, OPS):
            self.post(ASSISTANT, who, dict(query="找桩"), 403)
        for who in (None, C1):
            result = self.post(ASSISTANT, who, dict(query="帮我找天河附近免费停车不排队的快充站"))
            self.assertEqual(result["intent"], "find_station")
            self.assertEqual([s["id"] for s in result["matchedStations"]], ["st_01"])
            self.assertEqual(set(result["matchedStations"][0]), {"id", "name", "district", "distanceKm",
                             "totalPrice", "slowTotalPrice", "freeFastGuns", "freeSlowGuns", "queueCount",
                             "parkingRule", "highlight"})
            self.assertTrue(result["suggestedPrompts"])
            for q, expected in (("怎么排队", "取号"), ("快慢充怎么计价", "服务费"), ("多扣怎么退", "原路"),
                                ("怎么报修", "报修"), ("发票和免密设置", "设置中心"), ("习惯怎么改", "问卷")):
                faq = self.post(ASSISTANT, who, dict(query=q))
                self.assertEqual((faq["intent"], faq["matchedStations"]), ("help_faq", []))
                self.assertIn(expected, faq["answer"])
        self.post(HABITS, C1, dict(preferredDistricts=["番禺区"], usualTimeSlot="morning",
                                   priority="fastest", usualKwh=20, preferredChargeType="any"))
        rows = self.post(ASSISTANT, C1, dict(query="附近空闲的快充"))["matchedStations"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["district"], "番禺区")
        rows = self.post(ASSISTANT, body=dict(query="海珠低价慢充有雨棚和休息区"))["matchedStations"]
        self.assertEqual([s["id"] for s in rows], ["st_04"])

    @patch.dict("os.environ", SUIKAI_LLM_API_URL="")
    def test_v4_reports_scope_and_settlements(self):
        self.get(INSIGHTS, expected=401)
        self.get(INSIGHTS, C1, 403)
        self.post(HABITS, C1, dict(preferredDistricts=["天河区"], usualTimeSlot="noon",
                                   priority="cheapest", usualKwh=40, preferredChargeType="fast"))
        order = self.stop(self.start())
        self.post("/api/orders/" + order["orderId"] + "/review", C1, dict(rating=2, comment="入口难找 st_04"))
        all_ids = {s["id"] for s in self.get("/api/stations")["stations"]}
        for who, n in ((HQ, 12), (NORTH, 5), (SOUTH, 7)):
            r = self.get(INSIGHTS, who)
            doc = r["summaryDoc"]
            self.assertEqual(set(doc), {"title", "updatedAt", "markdown", "statsJson"})
            self.assertIn(doc["title"], doc["markdown"])
            stats = doc["statsJson"]
            dash = self.get(DASH, who)
            ids = {s["id"] for s in dash["stations"]}
            self.assertEqual(stats["stationCount"], n)
            self.assertEqual({s["stationId"] for s in stats["stations"]}, ids)
            self.assertEqual(stats["totals"]["orderCount"], dash["metrics"]["orderCount"])
            self.assertEqual(stats["totals"]["kwh"], self.get(ENERGY, who)["totals"]["kwh"])
            self.assertEqual(stats["totals"]["revenue"], round(sum(s["revenue"] for s in dash["stations"]), 2))
            for key in ("peakPredictions", "deploymentAdvice"):
                self.assertEqual({s["stationId"] for s in r[key]}, ids)
            raw = json.dumps(r, ensure_ascii=False)
            self.assertNotIn(order["orderId"], raw)
            self.assertNotIn("入口难找 st_04", raw)
            if who == HQ:
                self.assertEqual(r["habitStats"]["completedCount"], 1)
                self.assertEqual(r["llmStatus"]["mode"], "builtin")
                self.assertFalse(r["llmStatus"]["configured"])
                self.assertEqual(len(r["faultReport"]), 4)
            else:
                for key in (all_ids - ids) | {"platformFeeTotal", "escrowTotalAmount", "gridPoolAmount",
                                              "merchantAvailableTotal", "habitStats"}:
                    self.assertNotIn(key, raw)
                self.assertTrue(r["reviewInsights"] and r["pricingAdvice"])
                for item in r["pricingAdvice"]:
                    self.assertIn(item["stationId"], ids)
                    self.assertGreater(item["currentFastServicePrice"], item["suggestedFastServicePrice"])

    def test_v4_ops_diagnosis_and_string_redaction(self):
        dash = self.get(DASH, OPS)
        self.assert_ops_values(dash)
        self.assertEqual(len({j["aiDiagnosis"]["category"] for j in dash["workOrders"]}), 4)
        for job in dash["workOrders"]:
            self.assertEqual(set(job["aiDiagnosis"]), {"category", "suspectedPart", "spareParts", "preventiveTip"})
            self.assertNotIn("已隐藏", job["aiDiagnosis"].values())
        gun = GUN.format("st_01_g01")
        result = self.post(gun, OPS, dict(status="fault", reason="通信控制单元 50 元 90 kW 负载"))
        self.assert_ops_values(result)
        job = result["workOrder"]
        self.assertEqual(job["faultReason"], "已隐藏")
        self.assertIn("通信", job["aiDiagnosis"]["category"])
        path = JOB.format(job["woId"])
        self.assert_ops_values(self.post(path, OPS, dict(action="accept")))
        self.assert_ops_values(self.post(path, OPS, dict(action="resolve", note="timeRange overload")))
        self.assert_ops_values(self.post(gun, OPS, dict(status="idle")))
        self.post(SETTINGS, C1, dict(plateNumber="财务 €"))
        self.queue()
        self.assertNotIn("财务", json.dumps(self.get(DASH, OPS), ensure_ascii=False))
        self.assert_ops_values(self.get(DASH, OPS))
        r = self.get(INSIGHTS, OPS)
        self.assert_ops_values(r)
        self.assertEqual(set(r), {"briefing", "peakPredictions", "faultReport", "summaryDoc"})
        self.assertEqual(len(r["peakPredictions"]), 12)
        self.assertEqual(r["summaryDoc"]["statsJson"]["stationCount"], 12)
        self.assertEqual(r["faultReport"][0]["count"], 2)
        self.assertEqual(len(r["faultReport"][0]["locations"]), 2)

    @patch.dict("os.environ", SUIKAI_LLM_API_URL="https://example.invalid/v1/chat/completions",
                SUIKAI_LLM_API_KEY="test-key", SUIKAI_LLM_MODEL="test-model")
    @patch("backend.ai_engine.urllib.request.urlopen")
    def test_v4_llm_summary_and_fallback(self, request):
        request.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "建议关注繁忙场站。"}}]}).encode()
        r = self.get(INSIGHTS, HQ)
        request.assert_called_once()
        self.assertLessEqual(request.call_args.kwargs["timeout"], 3)
        payload = json.loads(request.call_args.args[0].data)
        self.assertEqual(payload["messages"][-1]["content"], r["summaryDoc"]["markdown"])
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(r["briefing"], "建议关注繁忙场站。")
        request.side_effect = TimeoutError
        r = self.get(INSIGHTS, HQ)
        self.assertEqual(r["llmStatus"]["mode"], "builtin")
        self.assertIn("排队", r["briefing"])
        self.get(INSIGHTS, NORTH)
        self.get(INSIGHTS, OPS)
        self.assertEqual(request.call_count, 2)

    def test_v4_draft_permissions_and_no_publish(self):
        base = REVIEWS.format("st_01")
        initial = self.get(base, NORTH)
        rid = initial["reviews"][0]["reviewId"]
        path = f"{base}/{rid}/ai-draft"
        self.post(path, expected=401)
        for who in (SOUTH, OPS, C1):
            self.post(path, who, expected=403)
        self.post(base + "/bad/ai-draft", NORTH, expected=404)
        self.post(REVIEWS.format("missing") + "/bad/ai-draft", HQ, expected=404)
        self.post(REVIEWS.format("st_02") + f"/{rid}/ai-draft", NORTH, expected=404)
        for who, identity in ((HQ, "平台"), (NORTH, "本站")):
            draft = self.post(path, who)["draft"]
            self.assertIn(identity, draft)
            self.assertIn("入口", draft)
            self.assertLessEqual(len(draft), 120)
        self.assertEqual(initial, self.get(base, NORTH))

    def test_v4_ai_script(self):
        status, headers, raw = self.http("GET", "/ai-assistant.js")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/javascript; charset=utf-8")
        self.assertEqual(raw, (server.PUBLIC / "ai-assistant.js").read_bytes())
        page = self.http("GET", "/")[2].decode()
        self.assertLess(page.index('src="/ai-assistant.js"'), page.index('src="/app.js"'))
