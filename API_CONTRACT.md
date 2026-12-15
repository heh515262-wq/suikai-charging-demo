# 广州千桩级公共充电与清分平台 Demo (V2) — 前后端固定接口契约

所有接口与字段已锁定，前后端严格按本契约对齐，禁止擅自增删或改名核心字段。

## 1. 运行与静态服务约定
- 入口文件：`server.py`（仅使用 Python 3 标准库：`http.server.ThreadingHTTPServer`、`json`、`decimal`、`urllib.parse`、`threading`、`time`、`uuid`、`pathlib`、`mimetypes` 等，不安装第三方包）。
- 启动命令：`python -X utf8 server.py`（默认监听 `127.0.0.1:8765`，支持 `--host` 与 `--port`，并暴露 `create_server(host="127.0.0.1", port=0)` 供单元测试调用）。
- 静态资源路由：非 `/api/` 开头的 `GET`/`HEAD` 请求从 `./public` 目录返回静态文件（`/` 返回 `./public/index.html`，支持 `.html/.css/.js/.svg/.json` 的 UTF-8 MIME 及 `.png/.jpg/.jpeg/.webp/.ico` 二进制图片 MIME；路径穿越请求返回 `403`）。
- API 响应统一包装：
  - 成功：HTTP `200`，`{"ok": true, "data": ...}`
  - 失败：HTTP `400 | 401 | 403 | 404 | 409`，`{"ok": false, "error": {"code": "...", "message": "中文原因"}}`
  - 响应头统一带 `Content-Type: application/json; charset=utf-8` 与 `Cache-Control: no-store`。

## 2. 四角色账号与登录鉴权 (`/api/auth/*`)

### 2.1 预置账号（禁止更改账号与密码）
1. **客户门户 (`portal: "customer"`)**：
   - `13800138821` / `123456` -> `role: "customer"`, `id: "u_cust_1"`, `displayName: "陈先生"`, `plateNumber: "粤A·D88621"`, `orgName: "个人车主"`（初始钱包余额 `128.50` 元）
   - `13900139902` / `123456` -> `role: "customer"`, `id: "u_cust_2"`, `displayName: "林女士"`, `plateNumber: "粤A·F30928"`, `orgName: "个人车主"`（初始钱包余额 `86.00` 元）
2. **企业管理门户 (`portal: "enterprise"`)**：
   - `hq_admin` / `admin123` -> `role: "hq_admin"`, `id: "u_hq_1"`, `displayName: "林总控"`, `orgName: "穗充网联平台总控中心"`, `merchantId: null`, `stationIds: ["*"]`
   - `gz_merchant` / `merch123` -> `role: "merchant"`, `id: "u_mch_1"`, `displayName: "周站主"`, `orgName: "广州天河智充运营有限公司"`, `merchantId: "m_tianhe"`, `stationIds: ["st_01", "st_02", "st_03"]`
   - `panyu_merchant` / `merch123` -> `role: "merchant"`, `id: "u_mch_2"`, `displayName: "梁站主"`, `orgName: "广州江南番禺新能源合作商"`, `merchantId: "m_south"`, `stationIds: ["st_04", "st_05", "st_06", "st_07"]`
   - `site_ops` / `ops123` -> `role: "ops"`, `id: "u_ops_1"`, `displayName: "张工（驻站运维）"`, `orgName: "广州城区巡检运维班组"`, `merchantId: null`, `stationIds: ["*"]`

### 2.2 鉴权规则
- 请求头：`Authorization: Bearer <token>`
- `POST /api/auth/login`：输入 `{"portal": "customer" | "enterprise", "username": "...", "password": "..."}`；跨门户登录返回 `403 FORBIDDEN`，账密错误返回 `401 UNAUTHORIZED`。
- `GET /api/auth/me` -> 返回 `{"user": ...}`。
- `POST /api/auth/logout` -> 注销当前 token，返回 `{"loggedOut": true}`。

## 3. 广州场站点位、实时功率遥测、扫码识别与排队接口

### 3.1 预置 7 座广州真实坐标场站
预置 7 座广州场站（`st_01`～`st_03` 归属 `m_tianhe`，`st_04`～`st_07` 归属 `m_south`），初始共 `50` 枪（`23` 空闲、`25` 在充、`2` 故障）、`9` 辆排队车（`st_02` 3车、`st_03` 2车、`st_06` 4车）。

### 3.2 充电枪与场站实时功率遥测计算规则（四端通用硬件字段）
- 每把枪对象固定包含：
  - `gunId`, `gunCode`（10位编码如 `"4401060101"`）, `label`, `type` (`"fast"|"slow"`), `powerKw`（额定功率：快充 `180`，慢充 `7`）, `status` (`"idle"|"charging"|"fault"`), `currentSoc`（在充时为 `35~99` 的数值，开启 100% 目标自动停充到达终点结算瞬间可达 `100`，非在充为 `null`）, `faultReason`
  - **新增实时电参字段**：
    - `livePowerKw`：非 `"charging"` 时固定为 `0.0`；`"charging"` 时：慢充固定为 `6.6`；快充随 `soc = currentSoc` 模拟真实 BMS 功率曲线：`soc < 55` 为 `round(145.0 + (55 - soc) * 0.8, 1)`，`55 <= soc < 80` 为 `round(95.0 + (80 - soc) * 2.0, 1)`，`soc >= 80` 为 `round(24.0 + (99 - soc) * 3.5, 1)`（上限不超过 `powerKw`）。
    - `voltageV`：非 `"charging"` 为 `0`；慢充为 `220.0`；快充为 `round(640.0 + soc * 1.1, 1)`。
    - `currentA`：非 `"charging"` 为 `0.0`；在充为 `round(livePowerKw * 1000 / voltageV, 1)`。
- 每座场站视图固定包含功率汇总（含运维端 `hardware_only` 视图亦保留，因功率属硬件电参而非财务金额）：
  - `totalLivePowerKw`: `round(sum(g["livePowerKw"] for g in guns), 1)`
  - `ratedCapacityKw`: `sum(g["powerKw"] for g in guns)`
  - `loadPercent`: `round(totalLivePowerKw / ratedCapacityKw * 100, 1)`

### 3.3 `GET /api/stations`（公开读）
- 查询参数：`filter`（`all` | `no_queue` | `low_price` | `free_parking`），`keyword`（站名、行政区或地址模糊匹配）。
- 输出 `data`：`{"summary": {"stationCount", "totalFreeGuns", "totalGuns", "queuingStationCount", "totalQueuingCars", "totalLivePowerKw", "ratedCapacityKw"}, "stations": [...]}`。

### 3.4 `GET /api/scan`（公开读，供车主端扫码取景器识别）
- 查询参数：`code`（支持传入 10 位 `gunCode` 如 `"4401060101"`、`gunId` 如 `"st_01_g01"`，或带前缀二维码文本如 `"SUICHONG://GUN/4401060101"` 自动提取末尾编号）。
- 校验：`code` 为空返回 `400`；未匹配到任何充电枪返回 `404`。
- 输出 `data`：
  ```json
  {
    "stationId": "st_01",
    "stationName": "天河体育中心超充站",
    "district": "天河区",
    "periodLabel": "平段",
    "elecPrice": 0.72,
    "servicePrice": 0.38,
    "totalPrice": 1.10,
    "parkingRule": "充电免停2小时",
    "gun": {
      "gunId": "st_01_g01",
      "gunCode": "4401060101",
      "label": "01号直流A枪",
      "type": "fast",
      "powerKw": 180,
      "status": "idle",
      "livePowerKw": 0.0,
      "voltageV": 0,
      "currentA": 0.0,
      "currentSoc": null,
      "faultReason": null
    }
  }
  ```

## 4. 客户专属接口：排队、充多少算多少、我的钱包与设置 (`/api/customer/*`, `/api/orders/*`, `/api/queue`)

仅限 `role == "customer"` 访问，未登录返回 `401`，企业角色返回 `403`。金额统一使用 `Decimal` 标准四舍五入（`ROUND_HALF_UP`）到 `0.01` 元。

- `GET /api/customer/state`
  - 推进当前客户的在充订单进度（每秒 `+0.35` 度电，SOC 从初始 `35%` 按每度 `+1.2%` 递增，上限 `99%`）。若达到预付封顶金额 `prepayAmount`，**或当 `order["autoStopOnTargetSoc"] == True` 且 `currentSoc >= order["targetSoc"]` 时**，自动精确截断电量并执行停充结算与退差！
  - 返回 `data`：
    ```json
    {
      "activeQueue": {...} | null,
      "activeOrder": {
        "orderId": "...",
        "stationId": "st_01",
        "stationName": "天河体育中心超充站",
        "gunId": "st_01_g01",
        "gunLabel": "01号直流A枪",
        "gunCode": "4401060101",
        "plateNumber": "粤A·D88621",
        "payMode": "wallet" | "prepay",
        "prepayAmount": 50.0,
        "kwh": 4.3,
        "currentSoc": 39.2,
        "targetSoc": 95,
        "autoStopOnTargetSoc": true,
        "ratedPowerKw": 180,
        "livePowerKw": 157.6,
        "voltageV": 683.1,
        "currentA": 230.7,
        "estimatedRemainingMinutes": 18,
        "elecPrice": 0.72,
        "servicePrice": 0.38,
        "totalPrice": 1.10,
        "elecFee": 3.10,
        "serviceFee": 1.63,
        "currentAmount": 4.73,
        "status": "charging",
        "startedAt": "..."
      } | null,
      "orders": [...],
      "wallet": {
        "balance": 128.50,
        "transactions": [
          {
            "txId": "...",
            "type": "topup" | "charge_freeze" | "charge_refund",
            "title": "钱包余额充值",
            "amount": 100.00,
            "direction": "in" | "out",
            "balanceAfter": 128.50,
            "relatedOrderId": null,
            "createdAt": "..."
          }
        ]
      },
      "settings": {
        "plateNumber": "粤A·D88621",
        "vehicleModel": "广汽埃安 AION V Plus",
        "batteryCapacityKwh": 70,
        "targetSoc": 95,
        "autoStopOnTargetSoc": true,
        "notifyOnQueue": true,
        "defaultPayMode": "wallet"
      }
    }
    ```
- `POST /api/queue`：输入 `{"stationId": "st_02", "action": "join" | "cancel"}`，逻辑同 V1。
- `POST /api/orders/start`
  - 输入：`{"stationId": "st_01", "gunId": "st_01_g01", "payMode"?: "wallet" | "prepay", "prepayAmount"?: 50.0}`
  - 兼容与扣费规则：
    - `payMode` 缺省时默认为 `"prepay"`（保持旧测试用例 100% 兼容；前端页面默认按用户 `settings.defaultPayMode` 即 `"wallet"` 发起）。
    - 当 `payMode == "prepay"` 时：`prepayAmount` 必填（正数，最多两位小数），模拟单次微信预付冻结。
    - 当 `payMode == "wallet"` 时：若未传 `prepayAmount`，默认冻结 `min(wallet.balance, 50.0)`（要求钱包当前余额 `>= 5.00` 元，否则返回 `400` 提示余额不足）；若传了 `prepayAmount`，须 `0 < prepayAmount <= wallet.balance`（超出余额返回 `400`）。启动时从 `wallet.balance` 扣减 `prepayAmount` 并记录一条 `type: "charge_freeze"` (`direction: "out"`) 钱包流水。
    - 启动初始电量为 `min(0.8, cutoff_kwh(order))` 度（**取消 1.5 度最低保底限制，严格充多少算多少**！），同步锁定客户当前的 `targetSoc` 与 `autoStopOnTargetSoc`。
- `POST /api/orders/{orderId}/stop`
  - **充多少算多少（无最低保底度数）**：按停止当刻的实际累计度数 `kwh` 结算：
    - `elecFee = round_half_up(kwh * elecPrice, 2)`
    - `serviceFee = round_half_up(kwh * servicePrice, 2)`
    - `actualAmount = min(prepayAmount, elecFee + serviceFee)`（若封顶则 `elecFee = min(actualAmount, elecFee)`，`serviceFee = round(actualAmount - elecFee, 2)`）
    - `refundAmount = round(prepayAmount - actualAmount, 2)`（**恒等式：`actualAmount + refundAmount == prepayAmount`**）
    - 若 `order["payMode"] == "wallet"` 且 `refundAmount > 0`，自动将 `refundAmount` 退回 `wallet.balance` 并写入一条 `type: "charge_refund"` (`direction: "in"`) 钱包流水！
    - 三方清分恒等式不变：`gridElecAmount + merchantShareAmount + platformFeeAmount == actualAmount`（电费归集 + 商家90%服务费 + 平台10%服务费）。
- `POST /api/customer/wallet/topup`
  - 输入：`{"amount": 100.0}`（正数且 `<= 5000`），增加当前客户 `wallet.balance`，写入 `type: "topup"` (`direction: "in"`) 流水，返回 `{"wallet": ...}`。
- `POST /api/customer/settings`
  - 输入（支持部分字段更新）：`{"plateNumber"?, "vehicleModel"?, "batteryCapacityKwh"?, "targetSoc"?, "autoStopOnTargetSoc"?, "notifyOnQueue"?, "defaultPayMode"?}`。
  - 校验：`targetSoc` 须为 `50..100` 之间整数；`batteryCapacityKwh` 为 `20..200` 数值；`defaultPayMode` 为 `"wallet"` 或 `"prepay"`；若客户正在排队中不允许修改 `plateNumber`（返回 `409`）。若存在进行中的订单，同步更新该在充订单的 `targetSoc` 与 `autoStopOnTargetSoc`。返回 `{"settings": ..., "user": ...}`。
- `POST /api/customer/report-fault`：逻辑同 V1。

## 5. 企业管理门户 RBAC、实时功率看板与多租户隔离 (`/api/enterprise/*`)

- `GET /api/enterprise/dashboard`
  - 三类企业角色（`hq_admin`、`merchant`、`ops`）的 `metrics` 均新增硬件功率汇总字段：`totalLivePowerKw`、`ratedCapacityKw`、`loadPercent`，且各自 `stations` 列表中的场站与每把枪均返回 `totalLivePowerKw`、`ratedCapacityKw`、`loadPercent` 及枪级 `livePowerKw`、`voltageV`、`currentA`、`currentSoc`！
  - **`ops`（驻站运维）铁律不变**：`clearingLedger` 为 `null`，`metrics` 与 `stations` 严禁出现任何金额、价格、账本、分账、营收或 `¥/元` 财务字样！
  - **`merchant`（分站商家）铁律不变**：仅返回归属 `user.merchantId` 的场站、功率、工单、分账流水与本商户提现单。
- 其余调价、锁枪/解锁、工单接单/办结、商家提现、总控审批、`POST /api/demo/reset`（仅限 `hq_admin`，重置业务与客户钱包/设置回初始种子，保留登录会话）接口路径与权限规则保持不变。
