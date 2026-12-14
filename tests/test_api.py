"""通过临时端口上的真实 HTTP 服务验证 API_CONTRACT.md。"""

import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from unittest.mock import patch
from urllib.parse import urlencode

import server


C1, C2 = "13800138821", "13900139902"
HQ, NORTH, SOUTH, OPS = "hq_admin", "gz_merchant", "panyu_merchant", "site_ops"
PASSWORDS = {C1: "123456", C2: "123456", HQ: "admin123", NORTH: "merch123",
             SOUTH: "merch123", OPS: "ops123"}
ROLES = {C1: "customer", C2: "customer", HQ: "hq_admin", NORTH: "merchant",
         SOUTH: "merchant", OPS: "ops"}
ENT = "/api/enterprise"
DASH = ENT + "/dashboard"
WITHDRAW = ENT + "/withdrawals"
STATE = "/api/customer/state"
QUEUE = "/api/queue"
START = "/api/orders/start"
FAULT = "/api/customer/report-fault"
PRICE = ENT + "/stations/{}/price"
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
        for path in (START, QUEUE, FAULT, WITHDRAW, "/api/auth/logout", "/api/demo/reset"):
            self.post(path, expected=401)

    def test_forbidden_across_role_boundaries(self):
        self.get(DASH, C1, 403)
        self.get(ENT + "/unknown", C1, 403)
        for path in (WITHDRAW, PRICE.format("st_01"), GUN.format("st_01_g01"),
                     JOB.format("x"), REVIEW.format("x")):
            self.post(path, C1, expected=403)
        for who in (HQ, NORTH, SOUTH, OPS):
            self.get(STATE, who, 403)
            for path in (QUEUE, START, "/api/orders/x/stop", FAULT):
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
        self.assertEqual(result["summary"], dict(stationCount=7, totalFreeGuns=23, totalGuns=50,
                                                 queuingStationCount=3, totalQueuingCars=9))
        stations = result["stations"]
        keys = ("totalFastGuns", "freeFastGuns", "totalSlowGuns", "freeSlowGuns",
                "chargingGuns", "faultGuns", "queueCount", "totalPrice", "statusTag")
        self.assertEqual([tuple(s[k] for k in keys) for s in stations], [
            (6, 4, 2, 2, 2, 0, 0, 1.10, "idle_ample"), (6, 0, 0, 0, 6, 0, 3, 1.40, "queuing"),
            (4, 0, 0, 0, 3, 1, 2, 1.12, "queuing"), (8, 6, 4, 3, 3, 0, 0, 0.78, "idle_ample"),
            (4, 1, 2, 1, 4, 0, 0, 1.07, "idle_tight"), (6, 0, 0, 0, 6, 0, 4, 0.98, "queuing"),
            (6, 4, 2, 2, 1, 1, 0, 1.08, "idle_ample")])
        self.assertEqual([p["totalPrice"] for p in stations[0]["priceSchedule"]], [0.76, 1.1, 1.43, 1.69])
        self.assertEqual(stations[0]["guns"][0]["gunCode"], "4401060101")
        for station in stations:
            self.assertEqual(len(station["queueVehicles"]), station["queueCount"])
            self.assertEqual(station["estimatedWaitMinutes"], station["queueCount"] * 5)
            self.assertEqual(station["freeTotalGuns"], sum(g["status"] == "idle" for g in station["guns"]))

    def test_filters_and_keyword(self):
        def ids(**params):
            data = self.get("/api/stations?" + urlencode(params))
            self.assertEqual(data["summary"]["stationCount"], len(data["stations"]))
            return [int(s["id"][-2:]) for s in data["stations"]]
        self.assertEqual(ids(filter="no_queue"), [1, 4, 5, 7])
        self.assertEqual(ids(filter="low_price"), [4, 6, 5, 7, 1, 3, 2])
        self.assertEqual(ids(filter="free_parking"), [1, 2, 4, 5, 6, 7])
        self.assertEqual(ids(keyword="天河区", filter="free_parking"), [1, 2])
        self.assertEqual(ids(keyword="会展"), [4])
        self.assertEqual(ids(keyword="不存在"), [])
        self.get("/api/stations?filter=unknown", expected=400)

    def test_merchant_row_isolation(self):
        for who, mid, ids, other in (
            (NORTH, "m_tianhe", {"st_01", "st_02", "st_03"}, "st_04"),
            (SOUTH, "m_south", {"st_04", "st_05", "st_06", "st_07"}, "st_01"),
        ):
            data = self.get(DASH, who)
            self.assertEqual(data["roleView"], "merchant")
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
                                               "faultGuns", "totalQueuingCars", "openWorkOrderCount"})
        self.assertEqual(len(data["stations"]), 7)
        self.assertNotRegex(json.dumps(data["stations"], ensure_ascii=False).lower(),
                            "price|amount|fee|revenue|balance|ledger|settle|withdraw|¥|元|分账")
        self.assertEqual({w["stationId"] for w in data["workOrders"]}, {"st_03", "st_07"})
        for job in data["workOrders"]:
            self.assertEqual(job["status"], "pending")
            self.assertGreater(len(job["suggestAction"]), 12)
            self.assertEqual(job["gunId"], next(g["gunId"] for g in self.station(job["stationId"])["guns"]
                                                if g["status"] == "fault"))

    def test_join_cancel_and_position_updates(self):
        self.queue(sid="st_01", expected=400)
        first = self.queue()
        self.assertEqual(first["activeQueue"]["queueNo"], "Q04")
        self.assertEqual((first["queueCount"], first["estimatedWaitMinutes"]), (4, 20))
        self.queue(expected=409)
        self.queue(sid="st_06", expected=409)
        self.assertEqual(self.queue(C2)["activeQueue"]["aheadCount"], 4)
        self.assertEqual(self.get(DASH, OPS)["metrics"]["totalQueuingCars"], 11)
        self.assertEqual(self.queue(action="cancel"), {"cancelled": True, "stationQueueCount": 4})
        self.assertIsNone(self.get(STATE, C1)["activeQueue"])
        self.assertEqual(self.get(STATE, C2)["activeQueue"]["aheadCount"], 3)
        self.queue(C2, action="cancel")
        self.assertEqual(self.station("st_02")["queueCount"], 3)
        self.assertEqual(self.get("/api/stations")["summary"]["totalQueuingCars"], 9)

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
            self.assertEqual(split["platformFeeAmount"], round(row["serviceFee"] * 0.10, 2))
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
        self.assertEqual(self.get("/api/stations")["summary"]["totalFreeGuns"], 22)
        self.assertEqual(self.get(DASH, OPS)["metrics"]["chargingGuns"], 26)
        changed = self.post(PRICE.format("st_01"), NORTH, dict(elecPrice=0.81, servicePrice=0.42))
        self.assertEqual(changed["totalPrice"], 1.23)
        clock.return_value = 110
        live = self.get(STATE, C1)["activeOrder"]
        self.assertEqual((live["kwh"], live["currentSoc"]), (4.3, 39.2))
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
    def test_minimum_kwh_and_fee_cap(self, clock):
        for amount in (0.01, 1.08, 1.33, 1.65, 50):
            done = self.stop(self.start(amount=amount))
            self.assertEqual(done["kwh"], 1.5)
            self.assertEqual(done["actualAmount"], min(1.65, amount))
            self.assertEqual(done["elecFee"], min(1.08, amount))
            self.assert_split(done)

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
                    expected_kwh = max(1.5, min(round(0.8 + elapsed * 0.35, 2), cutoff_kwh(order)))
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
        self.assertEqual(data["metrics"]["openWorkOrderCount"], 3)
        self.assertEqual(data["metrics"]["faultGuns"], 3)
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
        self.assertEqual(self.get("/api/stations")["summary"]["queuingStationCount"], 4)
        self.queue(sid="st_05")
        self.start(C2)
        self.post(WITHDRAW, SOUTH, {"amount": 1})
        self.assertEqual(self.post("/api/demo/reset", HQ), {"reset": True})
        self.assertIsNone(self.get(STATE, C1)["activeQueue"])
        self.assertEqual(self.get(STATE, C2)["orders"], [])
        metrics = self.get(DASH, HQ)["metrics"]
        self.assertEqual((metrics["idleGuns"], metrics["faultGuns"], metrics["totalQueuingCars"],
                          metrics["pendingWithdrawalCount"]), (23, 2, 9, 1))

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
