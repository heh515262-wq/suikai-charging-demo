# 广州千桩级公共充电与清分平台 Demo — 前后端固定接口契约

所有接口与字段已锁定，前后端严格按本契约对齐，禁止擅自增删或改名核心字段。

## 1. 运行与静态服务约定
- 入口文件：`server.py`（仅使用 Python 3 标准库：`http.server.ThreadingHTTPServer`、`json`、`urllib.parse`、`threading`、`time`、`uuid`、`pathlib`、`mimetypes` 等，不安装第三方包）。
- 启动命令：`python -X utf8 server.py`（默认监听 `127.0.0.1:8765`，支持命令行参数 `--host` 与 `--port`，并暴露 `create_server(host="127.0.0.1", port=0)` 供单元测试调用）。
- 静态资源路由：非 `/api/` 开头的 `GET` 请求从 `./public` 目录返回静态文件（`/` 返回 `./public/index.html`，正确设置 `.html/.css/.js/.svg/.json` 的 UTF-8 MIME 类型；路径穿越请求返回 `403`）。
- API 响应统一包装：
  - 成功：HTTP `200`，`{"ok": true, "data": ...}`
  - 失败：HTTP `400 | 401 | 403 | 404 | 409`，`{"ok": false, "error": {"code": "...", "message": "中文原因"}}`
  - 响应头统一带 `Content-Type: application/json; charset=utf-8` 与 `Cache-Control: no-store`。

## 2. 四角色账号与登录鉴权 (`/api/auth/*`)

### 2.1 预置账号（禁止更改账号与密码）
1. **客户门户 (`portal: "customer"`)**：
   - `13800138821` / `123456` -> `role: "customer"`, `id: "u_cust_1"`, `displayName: "陈先生"`, `plateNumber: "粤A·D88621"`, `orgName: "个人车主"`
   - `13900139902` / `123456` -> `role: "customer"`, `id: "u_cust_2"`, `displayName: "林女士"`, `plateNumber: "粤A·F30928"`, `orgName: "个人车主"`
2. **企业管理门户 (`portal: "enterprise"`)**：
   - `hq_admin` / `admin123` -> `role: "hq_admin"`, `id: "u_hq_1"`, `displayName: "林总控"`, `orgName: "穗充网联平台总控中心"`, `merchantId: null`, `stationIds: ["*"]`
   - `gz_merchant` / `merch123` -> `role: "merchant"`, `id: "u_mch_1"`, `displayName: "周站主"`, `orgName: "广州天河智充运营有限公司"`, `merchantId: "m_tianhe"`, `stationIds: ["st_01", "st_02", "st_03"]`
   - `panyu_merchant` / `merch123` -> `role: "merchant"`, `id: "u_mch_2"`, `displayName: "梁站主"`, `orgName: "广州江南番禺新能源合作商"`, `merchantId: "m_south"`, `stationIds: ["st_04", "st_05", "st_06", "st_07"]`
   - `site_ops` / `ops123` -> `role: "ops"`, `id: "u_ops_1"`, `displayName: "张工（驻站运维）"`, `orgName: "广州城区巡检运维班组"`, `merchantId: null`, `stationIds: ["*"]`

### 2.2 鉴权规则
- 请求头：`Authorization: Bearer <token>`
- `POST /api/auth/login`
  - 输入：`{"portal": "customer" | "enterprise", "username": "...", "password": "..."}`
  - 校验：账号密码错误返回 `401 UNAUTHORIZED`；若 `portal == "customer"` 但账号 `role != "customer"`，或 `portal == "enterprise"` 但账号 `role == "customer"`，返回 `403 FORBIDDEN`（严格隔离客户登录口与企业管理登录口）。
  - 输出 `data`：`{"token": "...", "user": {"id", "username", "role", "displayName", "orgName", "plateNumber", "merchantId", "stationIds"}}`
- `GET /api/auth/me` -> 校验 Bearer token，返回 `{"user": ...}`；无效返回 `401`。
- `POST /api/auth/logout` -> 注销当前 token，返回 `{"loggedOut": true}`。

## 3. 广州场站点位、闲置桩、电价与排队接口（公开读 + 客户写）

### 3.1 预置 7 座广州真实坐标场站
须预置 7 座涵盖“空闲充足、仅剩少量、满桩排队、含故障枪”状态的广州场站（`st_01`～`st_03` 归属 `m_tianhe`，`st_04`～`st_07` 归属 `m_south`）：
- `st_01` 天河体育中心超充站 (`lat: 23.1353, lng: 113.3245`, 天河区)：快充 6 枪（4 闲 2 充）、慢充 2 枪（2 闲），初始排队 `0` 车，平段 电费 `0.72` + 服务费 `0.38` = `1.10`，`freeParking: true`，`parkingRule: "充电免停2小时"`
- `st_02` 珠江新城花城汇快充站 (`lat: 23.1197, lng: 113.3212`, 天河区)：快充 6 枪（0 闲 6 充，满桩）、慢充 0 枪，初始排队 `3` 车（预置 3 条模拟排队车牌），高峰 电费 `0.95` + 服务费 `0.45` = `1.40`，`freeParking: true`，`parkingRule: "凭充电单免停2小时"`
- `st_03` 广州东站枢纽公共快充站 (`lat: 23.1506, lng: 113.3249`, 天河区)：快充 4 枪（0 闲 3 充 1 故障，满桩）、慢充 0 枪，初始排队 `2` 车，平段 电费 `0.72` + 服务费 `0.40` = `1.12`，`freeParking: false`，`parkingRule: "停车场按标准收费"`
- `st_04` 琶洲会展中心光储超充站 (`lat: 23.1012, lng: 113.3615`, 海珠区)：快充 8 枪（6 闲 2 充）、慢充 4 枪（3 闲 1 充），初始排队 `0` 车，低谷特惠 电费 `0.42` + 服务费 `0.36` = `0.78`，`freeParking: true`，`parkingRule: "充电免停3小时"`
- `st_05` 海珠江南西商业广场站 (`lat: 23.0965, lng: 113.2728`, 海珠区)：快充 4 枪（1 闲 3 充）、慢充 2 枪（1 闲 1 充），初始排队 `0` 车，平段 电费 `0.72` + 服务费 `0.35` = `1.07`，`freeParking: true`，`parkingRule: "充电免停1.5小时"`
- `st_06` 白云万达网约车集散充电站 (`lat: 23.1732, lng: 113.2665`, 白云区)：快充 6 枪（0 闲 6 充，满桩）、慢充 0 枪，初始排队 `4` 车，平段 电费 `0.70` + 服务费 `0.28` = `0.98`，`freeParking: true`，`parkingRule: "网约车免停2小时"`
- `st_07` 番禺万博中心地下快充站 (`lat: 23.0058, lng: 113.3396`, 番禺区)：快充 6 枪（4 闲 1 充 1 故障）、慢充 2 枪（2 闲），初始排队 `0` 车，平段 电费 `0.72` + 服务费 `0.36` = `1.08`，`freeParking: true`，`parkingRule: "充电免停2小时"`

### 3.2 `GET /api/stations`（无需登录即可访问）
- 查询参数：`filter`（`all` | `no_queue` [即 `freeTotalGuns > 0`] | `low_price` [按 `totalPrice` 升序] | `free_parking` [即 `freeParking == true`]），`keyword`（站名或区域模糊匹配）。
- 输出 `data`：
  ```json
  {
    "summary": {
      "stationCount": 7,
      "totalFreeGuns": 23,
      "totalGuns": 50,
      "queuingStationCount": 3,
      "totalQueuingCars": 9
    },
    "stations": [
      {
        "id": "st_01",
        "name": "天河体育中心超充站",
        "merchantId": "m_tianhe",
        "merchantName": "广州天河智充运营有限公司",
        "district": "天河区",
        "address": "广州市天河区天河路299号地下P2区",
        "distanceKm": 1.4,
        "lat": 23.1353,
        "lng": 113.3245,
        "statusTag": "idle_ample",
        "freeFastGuns": 4,
        "totalFastGuns": 6,
        "freeSlowGuns": 2,
        "totalSlowGuns": 2,
        "freeTotalGuns": 6,
        "totalGuns": 8,
        "chargingGuns": 2,
        "faultGuns": 0,
        "queueCount": 0,
        "estimatedWaitMinutes": 0,
        "queueVehicles": [],
        "periodLabel": "平段",
        "elecPrice": 0.72,
        "servicePrice": 0.38,
        "totalPrice": 1.10,
        "nextLowPeriodTip": "00:00-08:00 低谷电价 ¥0.76/度",
        "freeParking": true,
        "parkingRule": "充电免停2小时",
        "priceSchedule": [
          {"period": "低谷", "timeRange": "00:00-08:00", "elecPrice": 0.38, "servicePrice": 0.38, "totalPrice": 0.76},
          {"period": "平段", "timeRange": "08:00-10:00 / 12:00-14:00 / 19:00-24:00", "elecPrice": 0.72, "servicePrice": 0.38, "totalPrice": 1.10},
          {"period": "高峰", "timeRange": "10:00-12:00 / 14:00-19:00", "elecPrice": 1.05, "servicePrice": 0.38, "totalPrice": 1.43},
          {"period": "尖峰", "timeRange": "7-9月及≥35℃高温日 11:00-12:00 / 15:00-17:00", "elecPrice": 1.31, "servicePrice": 0.38, "totalPrice": 1.69}
        ],
        "guns": [
          {
            "gunId": "st_01_g01",
            "gunCode": "4401060101",
            "label": "01号直流A枪",
            "type": "fast",
            "powerKw": 180,
            "status": "idle",
            "currentSoc": null,
            "faultReason": null
          }
        ]
      }
    ]
  }
  ```
  - `statusTag` 计算规则：若 `freeTotalGuns >= 3` 为 `"idle_ample"`；若 `1 <= freeTotalGuns <= 2` 为 `"idle_tight"`；若 `freeTotalGuns == 0` 且有枪不是全故障则为 `"queuing"`；若全站枪均故障则为 `"maintenance"`。
  - `estimatedWaitMinutes` 计算规则：`freeTotalGuns > 0` 时固定为 `0`；`freeTotalGuns == 0` 时为 `queueCount * 5`（若 `queueCount == 0` 但无空闲枪则预计等待 `5` 分钟）。

### 3.3 客户专属接口（仅限 `role == "customer"`，其他角色或未登录返回 `401/403`）
- `GET /api/customer/state`
  - 若该客户存在进行中的订单 (`status == "charging"`)，每次查询时按真实流逝秒数推进模拟充电进度（推进速率：每秒增加 `0.35` 度电，SOC 每度电增加约 `1.2%` 上限 `99%`），实时计算 `elecFee = round(kwh * elecPrice, 2)`、`serviceFee = round(kwh * servicePrice, 2)`、`currentAmount = round(elecFee + serviceFee, 2)`；若 `currentAmount >= prepayAmount`，自动执行满额停充结算！
  - 返回 `data`：`{"activeQueue": {"ticketId", "stationId", "stationName", "queueNo", "aheadCount", "estimatedWaitMinutes", "plateNumber", "joinedAt"} | null, "activeOrder": {...} | null, "orders": [...]}`。
- `POST /api/queue`
  - 输入：`{"stationId": "st_02", "action": "join" | "cancel"}`
  - `"join"` 规则：若该客户已在任一场站排队中，返回 `409 CONFLICT`；若该客户正在充电中，返回 `409 CONFLICT`；若目标场站 `freeTotalGuns > 0`，返回 `400 BAD_REQUEST`（提示有空闲枪无需排队）；成功则加入该站排队队列末尾，生成 `queueNo`（如 `"Q04"`），该站 `queueCount + 1`，返回最新 `activeQueue` 与该站 `queueCount`、`estimatedWaitMinutes`。
  - `"cancel"` 规则：移除该客户在该站的排队记录，后续排队车辆的 `aheadCount` 自动减 1，返回 `{"cancelled": true, "stationQueueCount": ...}`。
- `POST /api/orders/start`
  - 输入：`{"stationId": "st_01", "gunId": "st_01_g01", "prepayAmount": 50.0}`
  - 规则：校验客户无其他进行中订单；校验 `gun.status == "idle"`（否则 `409 CONFLICT`）；将该枪置为 `"charging"`（初始 `kwh = 0.8` 度、`currentSoc = 35` 以便启动即有可见初始读数），锁定启动当刻的 `elecPrice` 与 `servicePrice`；若客户在该站有排队票号则自动核销移除。返回 `{"order": ...}`。
- `POST /api/orders/{orderId}/stop`
  - 规则：校验订单归属当前客户且处于 `"charging"`；锁定最终电量（至少 `1.5` 度），精确计算：
    - `elecFee = round(kwh * elecPrice, 2)`
    - `serviceFee = round(kwh * servicePrice, 2)`
    - 若 `elecFee + serviceFee > prepayAmount`，按 `prepayAmount` 封顶（`actualAmount = prepayAmount`，`elecFee = min(elecFee, actualAmount)`，`serviceFee = round(actualAmount - elecFee, 2)`）；否则 `actualAmount = round(elecFee + serviceFee, 2)`
    - `refundAmount = round(prepayAmount - actualAmount, 2)`（**恒等式：`actualAmount + refundAmount == prepayAmount`**）
    - **统一资金清分计算 (`splitDetail`)**：
      - `gridElecAmount = elecFee`（归集至电费专户）
      - `platformFeeAmount = round(serviceFee * 0.10, 2)`（平台技术清分费，按服务费 10% 计）
      - `merchantShareAmount = round(serviceFee - platformFeeAmount, 2)`（商家服务费分成，入账对应 `merchantId` 的可提现子账本）
      - **恒等式：`gridElecAmount + merchantShareAmount + platformFeeAmount == actualAmount`**
  - 释放枪口为 `"idle"`，写入平台清分流水表，返回已完结 `{"order": ...}`。
- `POST /api/customer/report-fault`
  - 输入：`{"stationId": "...", "gunId": "...", "reason": "枪头卡扣异常无法启动"}`
  - 规则：若该枪正在充电中返回 `409`；否则将该枪置为 `"fault"`，创建一条待处理维修工单，返回 `{"workOrder": ...}`。

## 4. 企业管理门户 RBAC 与多租户隔离接口 (`/api/enterprise/*`)

未登录返回 `401`；`customer` 访问任何 `/api/enterprise/*` 一律返回 `403 FORBIDDEN`。预置至少 4 条历史已清分订单流水、1 条待审批商家提现单和 2 条对应初始故障枪（`st_03` 与 `st_07` 的故障枪）的待处理维修工单，使三类企业角色一登录即有饱满真实的业务数据。

- `GET /api/enterprise/dashboard`
  - **`role == "hq_admin"`（平台总控）**：返回全网 7 座场站完整数据：
    - `roleView`: `"hq_admin"`
    - `metrics`: `{"stationCount", "totalGuns", "idleGuns", "chargingGuns", "faultGuns", "totalQueuingCars", "orderCount", "escrowTotalAmount", "gridPoolAmount", "merchantAvailableTotal", "platformFeeTotal", "pendingWithdrawalCount", "openWorkOrderCount"}`
    - `stations`: 全网 7 座场站（含各站累计营收、在充/空闲/排队/枪列表）
    - `clearingLedger`: `{"records": [...全网清分流水...], "merchantSubLedgers": [{"merchantId", "merchantName", "availableBalance", "totalSettled", "gridElecTotal"}], "withdrawals": [...]}`
    - `workOrders`: 全网维修工单列表
  - **`role == "merchant"`（分站商家，严格按 `user.merchantId` 行级隔离）**：
    - `roleView`: `"merchant"`
    - `metrics`: 仅统计 `station.merchantId == user.merchantId` 的场站（`stationCount`, `totalGuns`, `idleGuns`, `chargingGuns`, `faultGuns`, `totalQueuingCars`, `orderCount`, `merchantAvailableBalance`, `merchantTotalSettled`, `merchantGridElecTotal`, `openWorkOrderCount`；**禁止返回 `escrowTotalAmount` 与 `platformFeeTotal` 等全网平台隐私指标**）
    - `stations`: **仅返回归属该商家的场站**
    - `clearingLedger`: `{"records": [...仅本商家场站清分流水...], "myLedger": {"merchantId", "merchantName", "availableBalance", "totalSettled", "gridElecTotal"}, "withdrawals": [...仅本商家提现记录...]}`
    - `workOrders`: 仅本商家名下场站工单
  - **`role == "ops"`（驻站运维，严格屏蔽一切财务与金额数据）**：
    - `roleView`: `"ops"`
    - `metrics`: **仅含设备与工单指标** `{"stationCount", "totalGuns", "idleGuns", "chargingGuns", "faultGuns", "totalQueuingCars", "openWorkOrderCount"}`（**不得包含任何金额、账本、营收或分账字段**）
    - `stations`: 全网场站及枪口硬件状态列表（**单站数据中剔除营收统计字段**）
    - `clearingLedger`: `null`（彻底屏蔽资金账本）
    - `workOrders`: 全网维修工单列表（含 `woId`, `stationId`, `stationName`, `gunId`, `gunLabel`, `faultReason`, `suggestAction`, `status`: `"pending"|"in_progress"|"resolved"`, `assignee`, `createdAt`, `resolvedNote`）

- `POST /api/enterprise/stations/{stationId}/price`
  - 权限：仅允许 `hq_admin` 或归属该站的 `merchant`（其他商家或 `ops` 返回 `403 FORBIDDEN`）。
  - 输入：`{"elecPrice": 0.72, "servicePrice": 0.42}`（校验均为正数且合理），更新该站当前电费与服务费单价（不影响已在充订单锁定的价格），返回更新后的场站对象。

- `POST /api/enterprise/guns/{gunId}/status`
  - 权限：允许 `hq_admin`、`ops` 或归属该站的 `merchant`（跨商家返回 `403`）。
  - 输入：`{"status": "fault" | "idle", "reason": "定期检修 / 急停触发"}`
  - 规则：若该枪当前为 `"charging"`，返回 `409 CONFLICT`；设为 `"fault"` 时若该枪无未完结工单则自动生成一条带排查建议 `suggestAction` 的 `"pending"` 维修工单；设为 `"idle"` 时同步将该枪未完结工单标记为 `"resolved"`。

- `POST /api/enterprise/work-orders/{woId}/action`
  - 权限：**仅允许 `ops` 与 `hq_admin`**（`merchant` 与 `customer` 返回 `403 FORBIDDEN`）。
  - 输入：`{"action": "accept" | "resolve", "note": "已排查接触器并完成绝缘复测"}`
  - `"accept"` -> 工单变更为 `"in_progress"`；`"resolve"` -> 工单变更为 `"resolved"`，并将关联充电枪状态恢复为 `"idle"`（车主端该站闲置桩数同步 +1）。

- `POST /api/enterprise/withdrawals`
  - 权限：**仅允许 `merchant`**（`hq_admin`、`ops`、`customer` 均返回 `403 FORBIDDEN`）。
  - 输入：`{"amount": 200.00}`（须 `> 0` 且 `<= myLedger.availableBalance`，否则返回 `400`）。扣减该商家 `availableBalance`，生成一条 `status: "pending"` 的提现单，流转至 `hq_admin` 待审。

- `POST /api/enterprise/withdrawals/{wdId}/review`
  - 权限：**仅允许 `hq_admin`**（`merchant`、`ops`、`customer` 均返回 `403 FORBIDDEN`）。
  - 输入：`{"decision": "approve" | "reject"}`（仅能审批 `"pending"` 提现单）。`"approve"` 将提现单置为 `"approved"` 并累加商家 `totalSettled`；`"reject"` 将提现单置为 `"rejected"` 并将金额退回商家 `availableBalance`。

- `POST /api/demo/reset`
  - 权限：**仅允许 `hq_admin`**（未登录返回 `401`，`customer`、`merchant`、`ops` 返回 `403 FORBIDDEN`）。
  - 重置内存状态回初始种子数据（保留当前已登录 token 映射以便总控演示一键重置业务数据而不踢出登录），返回 `{"reset": true}`。
