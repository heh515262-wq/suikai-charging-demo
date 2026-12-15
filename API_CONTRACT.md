# 广州千桩级公共充电与清分平台 Demo (V3) — 前后端固定接口契约

所有接口与字段已锁定，前后端严格按本契约对齐，禁止擅自增删或改名核心字段。

## 1. 运行与静态服务约定
- 入口文件：`server.py`（仅使用 Python 3 标准库，零第三方依赖，Windows 下使用独占端口绑定 `allow_reuse_address = False`）。
- 启动命令：`python -X utf8 server.py`（默认监听 `127.0.0.1:8765`，支持 `--host` 与 `--port`，并暴露 `create_server(host="127.0.0.1", port=0)`）。
- 静态资源路由：非 `/api/` 的 `GET`/`HEAD` 从 `./public` 返回静态文件（UTF-8 文本与图片 MIME，路径穿越返回 `403`）。
- API 响应统一包装：
  - 成功：HTTP `200`，`{"ok": true, "data": ...}`
  - 失败：HTTP `400 | 401 | 403 | 404 | 409`，`{"ok": false, "error": {"code": "...", "message": "中文原因"}}`

## 2. 四角色账号、安全与设备会话 (`/api/auth/*`)

### 2.1 预置账号（重置后恢复初始密码）
1. **客户门户 (`portal: "customer"`)**：
   - `13800138821` / `123456` -> `role: "customer"`, `id: "u_cust_1"`, `displayName: "陈先生"`, `plateNumber: "粤A·D88621"`, 初始钱包余额 `128.50`
   - `13900139902` / `123456` -> `role: "customer"`, `id: "u_cust_2"`, `displayName: "林女士"`, `plateNumber: "粤A·F30928"`, 初始钱包余额 `86.00`
2. **企业管理门户 (`portal: "enterprise"`)**：
   - `hq_admin` / `admin123` -> `role: "hq_admin"`, `id: "u_hq_1"`, `displayName: "林总控"`, `orgName: "穗充网联平台总控中心"`, `stationIds: ["*"]`
   - `gz_merchant` / `merch123` -> `role: "merchant"`, `id: "u_mch_1"`, `displayName: "周站主"`, `orgName: "广州天河智充运营有限公司"`, `merchantId: "m_tianhe"`, `stationIds: ["st_01", "st_02", "st_03", "st_08", "st_11"]`
   - `panyu_merchant` / `merch123` -> `role: "merchant"`, `id: "u_mch_2"`, `displayName: "梁站主"`, `orgName: "广州江南番禺新能源合作商"`, `merchantId: "m_south"`, `stationIds: ["st_04", "st_05", "st_06", "st_07", "st_09", "st_10", "st_12"]`
   - `site_ops` / `ops123` -> `role: "ops"`, `id: "u_ops_1"`, `displayName: "张工（驻站运维）"`, `orgName: "广州城区巡检运维班组"`, `stationIds: ["*"]`

### 2.2 鉴权与账号安全接口
- `POST /api/auth/login`：输入 `{"portal": "customer" | "enterprise", "username": "...", "password": "...", "device"?: "..."}`；校验当前生效密码，跨门户返回 `403`，错密返回 `401`。记录会话的 `sessionId`、`device`（默认 `"Web 浏览器 · 广州"`）、`loginAt`。
- `GET /api/auth/me` -> `{"user": ...}`。
- `POST /api/auth/logout` -> 注销当前 token，返回 `{"loggedOut": true}`。
- `POST /api/auth/password`（需登录）：输入 `{"oldPassword": "...", "newPassword": "..."}`（校验旧密码正确，新密码长度 6~32 且非纯空白），更新内存中该账号密码（`/api/demo/reset` 时恢复初始密码），返回 `{"updated": true}`。
- `GET /api/auth/sessions`（需登录）：返回当前账号的活跃登录设备列表 `{"sessions": [{"sessionId", "device", "location": "中国 · 广州", "loginAt", "current": true|false}]}`。
- `POST /api/auth/sessions/{sessionId}/revoke`（需登录）：踢出当前账号的指定其他设备会话（不存在或非本人会话返回 `404`，踢出当前会话亦注销当前 token），返回 `{"revoked": true}`。

## 3. 12 座广州全域场站、实时功率与企业故障健康度

### 3.1 预置 12 座广州 7 区场站（共 86 枪：42 闲、40 充、4 故障；4 排队站共 11 车；4 条待办工单）
- `m_tianhe`（5 站：`st_01`, `st_02`, `st_03`, `st_08`, `st_11`）：
  - `st_01` 天河体育中心超充站（天河区，`23.1353, 113.3245`）：快6(`IIIICC`) 慢2(`II`)，排0，平段 `0.72+0.38=1.10`，免停
  - `st_02` 珠江新城花城汇快充站（天河区，`23.1197, 113.3212`）：快6(`CCCCCC`)，排3(`粤A·D61920`, `粤A·F28076`, `粤A·D52317`)，高峰 `0.95+0.45=1.40`，免停
  - `st_03` 广州东站枢纽公共快充站（天河区，`23.1506, 113.3249`）：快4(`CCCF`，故障：`枪头锁扣异常`)，排2(`粤A·F33126`, `粤A·D78916`)，平段 `0.72+0.40=1.12`，收费停
  - `st_08` 越秀北京路智慧超充站（越秀区 `440104`，`23.1251, 113.2688`，`5.2km`）：快6(`IIICCF`，故障：`绝缘监测告警`) 慢2(`II`)，排0，高峰 `0.95+0.42=1.37`，免停
  - `st_11` 黄埔科学城光储超充站（黄埔区 `440112`，`23.1662, 113.4385`，`12.8km`）：快6(`IIIICC`) 慢2(`II`)，排0，低谷特惠 `0.45+0.33=0.78`，免停
- `m_south`（7 站：`st_04`, `st_05`, `st_06`, `st_07`, `st_09`, `st_10`, `st_12`）：
  - `st_04` 琶洲会展中心光储超充站（海珠区，`23.1012, 113.3615`）：快8(`IIIIIICC`) 慢4(`IIIC`)，排0，低谷特惠 `0.42+0.36=0.78`，免停
  - `st_05` 海珠江南西商业广场站（海珠区，`23.0965, 113.2728`）：快4(`ICCC`) 慢2(`IC`)，排0，平段 `0.72+0.35=1.07`，免停
  - `st_06` 白云万达网约车集散充电站（白云区，`23.1732, 113.2665`）：快6(`CCCCCC`)，排4(`粤A·D23018`, `粤A·D65128`, `粤A·F72190`, `粤A·D31182`)，平段 `0.70+0.28=0.98`，免停
  - `st_07` 番禺万博中心地下快充站（番禺区，`23.0058, 113.3396`）：快6(`IIIICF`，故障：`急停触发`) 慢2(`II`)，排0，平段 `0.72+0.36=1.08`，免停
  - `st_09` 荔湾永庆坊西关公共快充站（荔湾区 `440103`，`23.1152, 113.2412`，`7.9km`）：快4(`ICCF`，故障：`直流模块通信中断`) 慢2(`II`)，排0，平段 `0.72+0.37=1.09`，免停
  - `st_10` 白云国际机场南航快充枢纽（白云区 `440111`，`23.2385, 113.2980`，`18.6km`）：快6(`CCCCCC`)，排2(`粤A·D90315`, `粤A·F44821`)，平段 `0.72+0.34=1.06`，免停
  - `st_12` 番禺广州南站西广场超充站（番禺区 `440113`，`22.9892, 113.2695`，`17.4km`）：快6(`IIICCC`) 慢2(`II`)，排0，高峰 `0.92+0.38=1.30`，收费停

### 3.2 实时功率遥测与场站健康度字段（四端通用，属硬件非财务字段）
- 枪级：`livePowerKw`、`voltageV`、`currentA`、`currentSoc`（规则同 V2；`100%` 目标停充到达瞬间可达 `100`）。
- 站级：`totalLivePowerKw`、`ratedCapacityKw`、`loadPercent`，新增 **`healthStatus`**（供企业端地图总览按严重程度着色与排序）：
  - `"fault"`：`faultGuns > 0`（严重度最高，红色告警）
  - `"overload"`：`faultGuns == 0` 且 `loadPercent >= 80.0`（紫色高负载）
  - `"queuing"`：`faultGuns == 0` 且 `loadPercent < 80.0` 且（`queueCount > 0` 或 `freeTotalGuns == 0`）（橙色排队）
  - `"normal"`：其余情况（绿色正常）
- `GET /api/stations` 与 `GET /api/scan?code=...`：保持 V2 字段并同步包含 `healthStatus`。

## 4. 客户专属接口：排队、充多少算多少、钱包与完整设置中心 (`/api/customer/*`, `/api/orders/*`, `/api/queue`)

- `GET /api/customer/state` 返回 `{ activeQueue, activeOrder, orders, wallet, settings }`，其中 `settings` 完整结构为：
  ```json
  {
    "plateNumber": "粤A·D88621",
    "vehicleModel": "广汽埃安 AION V Plus",
    "batteryCapacityKwh": 70,
    "targetSoc": 95,
    "autoStopOnTargetSoc": true,
    "defaultPayMode": "wallet",
    "notifyOnQueue": true,
    "notifyOnChargeDone": true,
    "notifyOnPromo": false,
    "passwordlessPay": true,
    "invoiceTitle": "个人",
    "invoiceTaxNo": "",
    "invoiceEmail": "chen@example.com",
    "locationGranted": true,
    "defaultMapStyle": "standard"
  }
  ```
- `POST /api/customer/settings`：支持上述全部字段的部分更新与严格类型校验：
  - `notifyOnQueue` / `notifyOnChargeDone` / `notifyOnPromo` / `passwordlessPay` / `locationGranted` / `autoStopOnTargetSoc` 须为布尔值；
  - `defaultMapStyle` 须为 `"standard"` 或 `"muted"`；
  - `invoiceTitle` 须为非空字符串（最长 64 字符）；`invoiceTaxNo` 为字符串（可空，最长 32 字符）；`invoiceEmail` 为字符串（可空，非空时须含 `@`）；
  - `plateNumber` 不可与当前已在排队中的其他车辆车牌冲突（规范化去除空格/分隔点后比对，冲突返回 `409`）。
- `POST /api/orders/start`、`POST /api/orders/{orderId}/stop`、`POST /api/customer/wallet/topup`、`POST /api/customer/report-fault`、`POST /api/queue`：严格保留 V2 全部计费（无 1.5 度保底、充多少算多少、50%~100% 目标自动停充、`expectedTotalPrice` 调价保护、`Decimal` 四舍五入）、钱包与三方清分恒等式。

## 5. 企业管理门户 RBAC、全网故障地图与多租户隔离 (`/api/enterprise/*`)

- `GET /api/enterprise/dashboard`：
  - 保持 V2 三角色严格权限隔离（`hq_admin` 全网 12 站、`gz_merchant` 5 站、`panyu_merchant` 7 站、`site_ops` 全网 12 站硬件与工单且零财务泄露）。
  - 企业端每座场站额外附带 `openWorkOrderCount`（该站未办结维修工单数，属运维非财务字段），`metrics` 附带 `faultStationCount`（`faultGuns > 0` 的场站数）与 `overloadStationCount`（`healthStatus == "overload"` 的场站数），供企业端地图总览与异常场站榜直接驱动。
- 其余调价、锁枪/解锁、工单接单/办结、提现申请、总控审批、`POST /api/demo/reset`（仅限 `hq_admin`，同时重置密码、设备会话外的业务数据、钱包与设置回初始种子）保持不变。
