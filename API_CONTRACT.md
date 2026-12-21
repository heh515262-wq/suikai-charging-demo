# 穗开充电 V3 充电与清分平台 Demo 接口契约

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
   - `hq_admin` / `admin123` -> `role: "hq_admin"`, `id: "u_hq_1"`, `displayName: "林总控"`, `orgName: "穗开充电平台总控中心"`, `stationIds: ["*"]`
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

### 3.2 实时功率遥测与场站健康度字段（车主、总控及商家）
- 枪级：`livePowerKw`、`voltageV`、`currentA`、`currentSoc`（规则同 V2；`100%` 目标停充到达瞬间可达 `100`）。
- 站级：`totalLivePowerKw`、`ratedCapacityKw`、`loadPercent`，新增 **`healthStatus`**（供企业端地图总览按严重程度着色与排序）：
  - `"fault"`：`faultGuns > 0`（严重度最高，红色告警）
  - `"overload"`：`faultGuns == 0` 且 `loadPercent >= 80.0`（紫色高负载）
  - `"queuing"`：`faultGuns == 0` 且 `loadPercent < 80.0` 且（`queueCount > 0` 或 `freeTotalGuns == 0`）（橙色排队）
  - `"normal"`：其余情况（绿色正常）
- `GET /api/stations` 与 `GET /api/scan?code=...` 保留双端演示的游客及车主访问，携带已登录的企业账号令牌访问返回 403。三类企业角色使用各自的看板。公开找桩接口仍支持匿名访问，不能用作生产环境的机密数据边界。

- `GET /api/stations` 各站新增 `guide`，含 `scene`（garage、solar、hub）、`entrance`、`facilities`、`hours`、`isOpen`、`rating` 和 `reviewCount`。广州时间按开始时刻可营业、结束时刻休息计算。`no_queue` 只列营业且有空闲枪的站点。休息期间扫码结果附 `isOpen: false` 和 `hours`，取号或启动返回 409，取消排队与原有订单结算不受影响。
- `GET /api/stations/{stationId}/reviews` 面向游客与车主，企业令牌返回 403。`reviews` 数组按最新发布在前排列，公开星级、内容、示例标志及新评价的发布时间，不附账号、车牌或订单编号。平均分 `rating` 包含标为 `sample: true` 的初始评价。

## 4. 客户专属接口：排队、充多少算多少、钱包与完整设置中心 (`/api/customer/*`, `/api/orders/*`, `/api/queue`)

- `POST /api/customer/profile` 保存本人资料。`displayName` 为去除首尾空格后的 1 至 16 个可显示字符，`avatar` 可取 user、bolt、battery、plug，`email` 可留空，最多 120 个字符。响应含 `profile` 和 `user`。昵称同步至该用户的其他会话。手机号、角色和开票信息不受影响。
- `POST /api/orders/{orderId}/review` 提交整数 `rating`（1 至 5）和可选 `comment`（最多 200 字）。只允许本人已结算的订单，每单一次，站点取自订单。其他用户返回 403，未结算或已评价返回 409。成功后 `review` 同时出现在响应及本人订单中。
- 车主报告只取本人 `status=completed` 的订单，按 `endedAt` 分月、分年，以分及百分之一度汇总 `actualAmount`、`elecFee`、`serviceFee` 和 `kwh`。不把充值、冻结、退差或企业预置流水计入实付。
- `GET /api/customer/state` 返回 `{ activeQueue, activeOrder, orders, wallet, settings, profile, today }`。`today` 为服务端账单日期，`profile` 包含昵称、头像及联系邮箱。`settings` 完整结构为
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
  - 每站提供未办结工单数 `openWorkOrderCount`，汇总提供故障站数 `faultStationCount`。总控和商家另有高负载站数 `overloadStationCount`、功率指标及清分账本。
  - 驻站运维的看板与操作响应不提供 `loadPercent`、`totalLivePowerKw`、`ratedCapacityKw`、`overloadStationCount`、`livePowerKw`、`voltageV`、`currentA` 或停枪会话标识。保留枪的额定规格、状态、SOC、故障与工单。地图按故障、排队、正常排序，排队包含无空闲枪的站。运维 `clearingLedger` 保持 null。
- 其余调价、锁枪/解锁、工单接单/办结、提现申请、总控审批、`POST /api/demo/reset`（仅限 `hq_admin`，同时重置密码、设备会话外的业务数据、钱包与设置回初始种子）保持不变。

#### 场站资料与评价管理

以下接口只允许总控和所属商家。服务端按会话角色、场站所属商家和评价归属校验。未登录返回 401，越权返回 403，站点或本站评价不存在返回 404。企业看板中的 `management` 仅包含营业时间、开放状态、评价数、待回复数和评价版本，不含评价正文。驻站运维无此字段。

- `GET /api/enterprise/stations/{stationId}/guide` 返回 `guide`。`POST` 同路径携带最新 `version` 和需要修改的字段，校验通过后整批发布。过期版本返回 409，校验失败返回 400，均保留此前资料。
- `mode` 支持 `allDay`、`daily` 和 `paused`。定时营业的 `opensAt` 和 `closesAt` 采用广州时间 `HH:mm`，结束时间早于开始表示次日结束，两者不能相同。暂停或休息期间仍允许取消排队和停止既有订单。
- `entrance` 为 1 至 160 字，`facilities` 为最多 16 个字符串的数组，每项 1 至 16 字。`photos` 的键为 `entrance`、`bays`、`equipment`。写入时缺省保留，`null` 恢复示意图。浏览器将每张照片压缩为长边最多 1280 像素、最大 224 KiB 的 JPEG 数据 URL，整体请求上限为 1 MiB。
- 读取 `photos` 时只返回已上传槽位的公开图片路径。`GET /api/station-photos/{id}.jpg` 直接返回 JPEG 二进制，支持 HEAD。替换、移除或重置后原路径失效。车主查询 `guide` 可通过 `version` 和 `reviewVersion` 识别变更。
- `GET /api/enterprise/stations/{stationId}/reviews` 返回 `reviews`、`rating` 和 `version`，评价含站内匹配用的 `reviewId`，不含订单和车主标识。`POST /api/enterprise/stations/{stationId}/reviews/{reviewId}/reply` 写入 `text`（1 至 300 字），修改需同时提交本方原文 `previous`，不匹配返回 409。
- 已回复的评价附 `replies`，每条含 `role`、`text` 和 `updatedAt`。总控与商家各自维护一条，身份以会话为准。双方均未回复时计入待回复。公开评价和车主订单同步显示回复。演示服务重启或总控重置会清空发布内容。

### 5.1 电量与电费

- `GET /api/enterprise/energy` 仅允许总控和商家。可传 `stationId` 限定单站。省略时汇总账号授权范围。越权返回 403，场站不存在返回 404。
- `period=history` 默认显示全部历史，按月份分组。`period=month&date=2026-12` 按日分组。`period=day&date=2026-12-16` 按小时分组。月、日未传日期时采用服务器当月、当日。非法周期或日期返回 400。
- 返回 `period`、`date`、`stationId`、`totals`、`breakdown`、`stations`。汇总项包含 `orderCount`、`kwh`（度）、`elecFee`（元）。时间分组的 `key` 精确到月、日或小时。站点分组含 `stationId`、`stationName`。没有订单时，总数为零，时间明细为空。
- 以 `settledAt` 为准，只累计已结算的 `kwh` 与 `gridElecAmount`。电费按原单归集，不计服务费，未接入独立购电账单。每站五笔模拟流水分布于当天及此前 1、6、31、62 天，重启或重置后重新生成。

### 5.2 企业停枪

- 总控和商家的看板在充枪包含 `chargeSessionId` 和 `hasOrder`。提交 `POST /api/enterprise/guns/{gunId}/stop`，正文为 `{"expectedSessionId":"确认时的 chargeSessionId"}`。服务端校验角色、场站归属、在充状态与会话，车主、运维或其他商家返回 403，会话已更新或已停枪返回 409，缺少会话标识返回 400。
- 车主订单复用计量、封顶、退差、三方清分及释放枪口流程，订单附加 `stoppedByRole`。操作结果返回 `gunId`、`status`、`orderId`、`kwh`、`actualAmount` 和 `refundAmount`。无订单的预置模拟车辆只释放枪口，返回 `gunId`、`status`、`orderId: null`。停枪后为空闲，故障锁枪仍需单独操作。

### 5.3 企业设置

企业账号在设置中查看账号与管理范围、切换账号、修改密码、管理登录设备、重置地图和筛选、退出登录。复用第 2 节账号接口，切换成功清空旧账号看板与报表筛选并注销旧会话。切换失败保留当前会话，车主端不受影响。

## 6. 快充与慢充分开计价及广州实时分时电价约定

### 6.1 广州实时分时时段判定（东八区 `UTC+8`）
- 按广州当地时间自动匹配当前生效时段（封装可注入时间的判定函数便于单元测试）：
  - `00:00–08:00`：`periodLabel = "低谷"`，`currentTimeRange = "00:00-08:00"`
  - `7–9 月` 的 `11:00–12:00` 或 `15:00–17:00`：`periodLabel = "尖峰"`，对应子窗口 `"11:00-12:00"` / `"15:00-17:00"`
  - `10:00–12:00` / `14:00–19:00`：`periodLabel = "高峰"`，对应子窗口 `"10:00-12:00"` / `"14:00-19:00"`
  - `08:00–10:00` / `12:00–14:00` / `19:00–24:00`：`periodLabel = "平段"`，对应子窗口 `"08:00-10:00"` / `"12:00-14:00"` / `"19:00-24:00"`
- 基础电费共用站内分时电费表（`低谷 / 平段 / 高峰 / 尖峰`），**快充服务费（`fastServicePrice`，如 `0.28–0.45`）与慢充服务费（`slowServicePrice`，有慢充枪站点为 `0.15–0.22`，无慢充枪站点为 `null`）分开定价**。

### 6.2 场站、扫码、建单与调价字段扩展（运维端严格不返回）
- `GET /api/stations` 及非运维 `GET /api/enterprise/dashboard` 中每座场站包含：
  - `periodLabel`、`currentTimeRange`、`elecPrice`（当前生效时段电费）、`servicePrice`（兼容字段，等于快充服务费）、`totalPrice`（兼容字段，等于快充当前合计单价）、`minTotalPrice`（有慢充时取快慢充较低者，供 `low_price` 排序）；
  - `fastPricing`：`{"chargeType": "fast", "powerKw": 180, "periodLabel", "currentTimeRange", "elecPrice", "servicePrice", "totalPrice", "priceSchedule": [{"period", "timeRange", "elecPrice", "servicePrice", "totalPrice", "isCurrent"}]}`；
  - `slowPricing`：无慢充枪时为 `null`，有慢充枪时结构同上（`chargeType: "slow"`, `powerKw: 7`）；
  - 每把枪对象新增 `elecPrice`、`servicePrice`、`totalPrice`（按该枪 `type` 为 `fast`/`slow` 对应实时单价，运维端 `hardware_only` 剔除上述价格字段）。
- `GET /api/scan?code=...`：顶层 `periodLabel`、`currentTimeRange`、`elecPrice`、`servicePrice`、`totalPrice`、`priceSchedule` 按所扫充电枪的 `type`（快充或慢充）返回对应实时单价与完整分时价表。
- `POST /api/orders/start`：按所选枪口 `type` 锁定快充或慢充对应的实时 `elecPrice` 与 `servicePrice`，`expectedTotalPrice / expectedElecPrice / expectedServicePrice` 均对照该枪类型实时单价校验，订单对象附带 `chargeType`（`"fast" | "slow"`）与 `periodLabel`。
- `POST /api/enterprise/stations/{stationId}/price`：输入 `{"elecPrice": ..., "fastServicePrice"?: ..., "servicePrice"?: ..., "slowServicePrice"?: ...}`（兼容旧字段 `servicePrice` 作为 `fastServicePrice` 别名），同步更新该站当前时段的共享电费及快/慢充服务费，不影响已在充订单锁定的单价。

## 7. V4 AI 数据汇总分析、高峰预测分流、习惯问卷、语音帮助与企业左侧纵向导航约定

### 7.1 向后兼容硬约束（既有契约与测试零破坏）
- 严禁向 `GET /api/stations` 的 `summary`、`GET /api/scan` 顶层、车主 `settings` 对象、公开单条 `review` 对象、以及 `ops` 角色 `GET /api/enterprise/dashboard` 的 `metrics` 增加额外键，确保 V1–V3.1 全部既有断言 100% 原样通过。
- `ops`（驻站运维）的所有接口响应（含 `GET /api/enterprise/dashboard`、工单操作、锁枪解锁、以及新增的 `GET /api/enterprise/ai-insights`）**严禁出现任何财务、价格、金额、货币符号、“元”字（注意避免“电源单元”“控制单元”等带“元”词汇，改用“电源模块”“控制模块”）、分时字段名（`periodLabel`/`timeRange`/`isCurrent`）以及实时功率/负载相关字段或字样（`livePowerKw`/`ratedCapacityKw`/`loadPercent`/`overload`/`voltageV`/`currentA`/`实时功率`/`负载率`/`功率`/`千瓦`/`kW`）**。

### 7.2 场站三档忙闲预测、颜色区分与分流标注 (`peakForecast`)
- 结合场站实时枪口占用率、排队车数、故障枪数及场站历史结算热度，将场站客观划分为三个区分明显的忙闲档位（`level`）：
  - `"high"`（拥堵档，红橙色）：存在排队或有效枪口占用率 >= 80%；
  - `"medium"`（适中档，琥珀黄/暖蓝色）：无排队且有效枪口占用率在 35%～79%（或核心商圈中等繁忙站）；
  - `"low"`（空闲档，翡翠绿色）：无排队且空闲充足（有效枪口占用率 < 35%）。
- 前端展示规则：车主端与地图用**红橙 / 琥珀 / 翠绿**三种颜色直观区分三档忙闲；有预计繁忙时段时直接将时段放入对应颜色胶囊中（如红橙色 `12:00-14:00 / 17:30-20:00 · 排 3 车`、琥珀色 `余位适中 · 18:00-20:00 较忙`、翠绿色 `空闲充足 · 随到随充`），**不重复叠加额外的“高峰”文字标签**；场站卡片价格旁标注电价时间窗（如 `14:00-19:00 电价`），避免与场站忙闲“高峰”混淆。
- `GET /api/stations` 及 `GET /api/enterprise/dashboard` 的每个场站对象包含 `peakForecast`：
  - 非运维视图（车主、总控、商家）：
    ```json
    {
      "level": "high" | "medium" | "low",
      "peakWindows": ["18:00-20:00"],
      "isPeakNow": true,
      "predictedQueueCars": 4,
      "headline": "当前充电高峰 · 预计排队 4 车",
      "diversionStationId": "st_01",
      "diversionStationName": "天河体育中心超充站",
      "diversionTip": "建议分流至天河体育中心超充站（空闲充足）或 20:00 后错峰充电"
    }
    ```
  - 运维视图（`hardware_only=True`，纯车流与硬件巡检维度，不含任何价格/功率/“元”/`timeRange`/`overload` 字样）：
    ```json
    {
      "level": "high" | "medium" | "low",
      "peakWindows": ["18:00-20:00"],
      "isPeakNow": true,
      "predictedQueueCars": 4,
      "headline": "18:00-20:00 车流繁忙"
    }
    ```
- 商家视图中的 `diversionStationId` / `diversionStationName` 仅在同商家可见场站范围内推荐（跨商家时不暴露其他商家私有经营数据，可推荐错峰时段）。

### 7.3 车主充电习惯问卷、个性化错峰推荐与月度 AI 省钱诊断
- `GET /api/customer/state` 新增三个顶层字段（与 `settings` 并列，不改动 `settings` 结构）：
  1. `habitProfile`：
     ```json
     {
       "completed": false,
       "preferredDistricts": ["天河区"],
       "usualTimeSlot": "evening",
       "priority": "cheapest",
       "usualKwh": 40,
       "preferredChargeType": "fast",
       "updatedAt": null
     }
     ```
     - `preferredDistricts`：1~3 个广州七区名称数组（`天河区`/`海珠区`/`白云区`/`番禺区`/`越秀区`/`荔湾区`/`黄埔区`）；
     - `usualTimeSlot`：`"morning"`（07:00-11:00）| `"noon"`（11:00-15:00）| `"evening"`（17:00-21:00）| `"night"`（22:00-07:00）；
     - `priority`：`"cheapest"`（省钱优先）| `"fastest"`（免排队快充）| `"free_parking"`（免费停车）；
     - `usualKwh`：`10` 至 `120` 的整数（默认 `40`）；
     - `preferredChargeType`：`"fast"` | `"slow"` | `"any"`。
  2. `recommendation`：必须**联合分析“场站实时与历史运营数据（实时空闲/排队、负载率、故障数、评分、历史订单热度、分时电价） + 用户本人历史已结算订单行为（常去站点/区域、历史均充电量、高价时段占比、历史平均单价、快慢枪偏好） + 用户习惯问卷（选填修正）”**，禁止仅凭问卷单维推导。预置账号 `13800138821`（陈先生）初始自带 4 笔已结算历史充电订单（不计入企业预置清分种子流水 `records`，保持 `13900139902` 林女士初始 `orders` 为空数组以兼容既有新用户测试），使陈先生未填问卷时即可基于真实历史充电行为与站点数据输出个性化推荐与月报诊断。结构包含 `dataBasis`（列出实际参与计算的站点数据与用户订单/问卷依据）：
     ```json
     {
       "basedOnHabit": true,
       "stationId": "st_01",
       "stationName": "天河体育中心超充站",
       "district": "天河区",
       "recommendedTimeWindow": "现在前往（免排队）",
       "recommendedChargeType": "fast",
       "unitPrice": 1.10,
       "estimatedSavingYuan": 12.00,
       "waitMinutes": 0,
       "reason": "结合您历史 4 笔订单与站点实时空闲推荐：当前空闲 6 枪（负载 25%），比周边拥堵站充 42 度预计省 ¥12.00",
       "dataBasis": ["用户历史订单 4 笔", "12 站实时负荷与空闲", "广州实时分时电价"]
     }
     ```
  3. `monthlyAiInsight`：同样结合**用户历史充电订单数据 + 目标站点分时电价与忙闲数据 + 问卷偏好**交叉诊断，附带 `dataBasis` 数组说明数据来源：
     ```json
     {
       "headline": "错峰充电预计每月可省 ¥18.50",
       "summary": "结合您已结算订单（常去站点、高价时段占比、均充电量）与周边场站低谷/慢充价差生成的具体分析建议",
       "potentialMonthlySavingYuan": 18.50,
       "suggestedWindow": "00:00-08:00 低谷或 19:00 后平段",
       "dataBasis": ["本人已结算订单分析", "场站历史客流与分时价差"]
     }
     ```
- **场站详情路线导航**：车主端打开任意场站详情页（`#station-detail`）必须提供醒目的 **「导航到这里」** 操作，支持：① 在站内广州矢量地图上绘制从“我的位置”到该场站的可视化导航路线（含距离与预计车程提示）；② 查看具体停车场入口指引与外部高德地图坐标导航跳转 / 一键复制导航地址。
- **企业端 AI 报告表格化与可视化**：`AI 决策`、`AI 经营`、`AI 巡检` 页面统一采用结构化数据表格 + 可视化横向比例条 + 颜色状态标签呈现，表头与说明直白易懂；总控端同时汇总全网真实结算订单行为分布与车主问卷统计。
- `POST /api/customer/habits`（仅限已登录 `customer`，未登录 `401`，企业角色 `403`，重置演示时恢复初始未填状态）：
  - 校验上述 5 项问卷参数（非法参数返回 `400`），写入 `completed = True` 与 `updatedAt`，返回 `{"habitProfile": ..., "recommendation": ..., "monthlyAiInsight": ...}`。

### 7.4 车主帮助与自然语言 / 语音找桩助手
- `POST /api/customer/assistant`（支持游客与已登录 `customer` 访问；携带已登录企业角色令牌访问返回 `403`）：
  - 输入：`{"query": "用户输入或语音转写的中文句子"}`（去除首尾空白后 1~120 字，为空或超长返回 `400`）。
  - 能力：
    1. **自然语言找桩意图 (`intent: "find_station"`)**：自动识别行政区（如天河/海珠/番禺等）、免费停车、不排队/空闲、低价/便宜/省钱、快充/慢充、配套设施（卫生间/餐饮/休息区/便利店/雨棚等）及营业中状态，结合车主习惯返回最多 3 座最匹配场站简要卡片 `matchedStations` 及简洁中文推荐说明 `answer`。
    2. **平台使用帮助问答 (`intent: "help_faq"`)**：覆盖快慢充分时计价怎么看、预付冻结与多扣退差怎么退、排队取号规则、故障报修流程、发票与免密设置等高频问题，给出直白易懂的步骤回答 `answer`。
  - 输出：`{"intent": "find_station" | "help_faq", "answer": "...", "matchedStations": [{"id", "name", "district", "distanceKm", "totalPrice", "slowTotalPrice", "freeFastGuns", "freeSlowGuns", "queueCount", "parkingRule", "highlight"}], "suggestedPrompts": [...]}`。

### 7.5 企业端后台统计汇总文档、三角色 AI 洞察与评价回复草稿
- **可选企业大模型接入钩子（默认离线可用）**：后端提供独立模块（如 `backend/ai_engine.py`），先把平台运行数据归集为结构化统计摘要与 Markdown 汇总文档，默认由内置确定性智能分析引擎秒级生成预测与建议；同时预留标准环境变量 `SUIKAI_LLM_API_URL`、`SUIKAI_LLM_API_KEY`、`SUIKAI_LLM_MODEL`（配置后可携带脱敏汇总文档请求兼容 OpenAI Chat Completions 的接口，超时或未配置自动无缝回退内置引擎）。
- `GET /api/enterprise/ai-insights`（需企业登录：未登录 `401`，车主 `403`；按角色严格隔离）：
  - **`hq_admin`（总控 `AI 决策`）**：返回全网 12 站经营与异常早报 `briefing`、全网高峰预测与跨站分流策略 `peakPredictions`、扩建与快慢桩配比建议 `deploymentAdvice`、故障类型与位置定时巡检报告 `faultReport`、车主问卷习惯统计 `habitStats`、大模型接入状态 `llmStatus`、以及完整结构化汇总数据文档 `summaryDoc`（含 `title`, `updatedAt`, `markdown`, `statsJson`）。
  - **`merchant`（商家 `AI 经营`）**：**严格仅汇总本商家名下场站（5 站或 7 站）数据**，返回名下场站简报 `briefing`、高峰预测 `peakPredictions`、桩位扩建与快慢配比建议 `deploymentAdvice`、平谷服务费动态调价建议 `pricingAdvice`（含 `stationId`, `stationName`, `currentFastServicePrice`, `suggestedFastServicePrice`, `reason`）、名下车主评价痛点归因 `reviewInsights`、以及本商家范围汇总文档 `summaryDoc`；严禁包含其他商家站点或平台技术费总池数据。
  - **`ops`（运维 `AI 巡检`）**：返回全网 12 站硬件健康简报 `briefing`、车流繁忙预警 `peakPredictions`、故障充电枪类型与位置定时检测报告 `faultReport`（按故障类型、多发位置、备件建议、预防巡检动作汇总）、以及纯硬件巡检汇总文档 `summaryDoc`；**全程严禁包含任何财务、电价、“元”、实时功率/负载字段或字样**。
- **工单内嵌 AI 故障诊断**：`workOrders` 每条记录新增 `aiDiagnosis: {"category": "...", "suspectedPart": "...", "spareParts": "...", "preventiveTip": "..."}`（纯硬件词汇，严禁含数字金额、“元”、功率/`kW`/负载字样，确保 `ops` 角色直接复用也零敏感词泄露）。
- **评价一键 AI 回复草稿**：`POST /api/enterprise/stations/{stationId}/reviews/{reviewId}/ai-draft`（仅限 `hq_admin` 与该站所属 `merchant`；`ops`、其他商家、车主返回 `403`，不存在返回 `404`）：按评价星级、内容关键词（如排队、价格、入口难找、故障、好评等）与当前角色身份生成礼貌得体、120 字以内的中文回复草稿 `{"draft": "..."}`，供前端一键填入回复框编辑发布。

### 7.6 企业端左侧纵向导航栏与全局简洁易懂原则
- **企业端左侧纵向导航（`#desk` 布局升级）**：
  - `#desk-head` 保持在顶部；下方采用左右分栏 `.desk-body`：**左侧为纵向排列的功能选择栏 `<nav id="tabs" class="side-nav">`**（按钮从上到下竖着排，图标 + 4 字简明中文名称 + 待办角标，当前选中项高亮清晰），右侧 `.desk-main` 放置顶部指标卡 `#kpis` 及对应功能主视图（`#overview` 或 `#content`）。窄屏容器（`@container (max-width: 620px)`）下自动切换为顶部紧凑横向导航，保证双端同屏或小屏不挤占内容。
  - 左侧纵向导航菜单名称统一采用一眼看懂的 4 字中文，且每个页面顶部配一句直白中文说明（不堆砌黑话）：
    - 总控：`全网地图`、`AI 决策`、`场站管理`、`实时功率`、`电量电费`、`维修工单`、`清分提现`
    - 商家：`场站地图`、`AI 经营`、`场站管理`、`实时功率`、`电量电费`、`维修工单`、`清分提现`
    - 运维：`全网地图`、`AI 巡检`、`场站管理`、`维修工单`
- **车主端简洁易用原则**：
  - 不做悬浮遮挡气泡；`找桩` 页仅在搜索框下方或地图上方放 **1 条紧凑清晰的 AI 错峰推荐卡**（含一键去场站 + 习惯设置入口）；
  - 车主端顶部栏右侧提供带图标与文字的 **`帮助/语音`** 按钮，点开抽屉支持浏览器麦克风语音输入（Web Speech API `zh-CN`）+ 模拟语音体验按钮 + 快捷问题标签 + 文字输入兜底。


