# 穗开充电 · 广州公共充电与统一清分平台 Demo (V4)

基于《广州市千桩级公共充电网络自建运营与清分平台可行性调研报告》搭建的双端同屏联动交互原型，使用 Python 3 标准库和原生 HTML、CSS、JavaScript。

## V4 新增功能

- **企业工作台**　左侧导航在企业端宽度不超过 620 像素时切换为顶部横向滚动。总控在「AI 决策」查看全网高峰、加桩、问卷和故障报告。商家在「AI 经营」查看名下场站的调价与评价建议。调价和回复草稿需核对后手动提交。运维在「AI 巡检」查看车流、故障类型与位置，在工单内查看疑似部位和建议备件。
- **统计汇总文档**　打开 AI 页时按当前账号权限实时汇总，页面可见时每分钟更新，可在线预览、下载 Markdown 或导出 JSON。默认使用内置规则分析。预测、分流和节省金额均为演示估算。
- **可选企业大模型**　启动服务前同时设置 `SUIKAI_LLM_API_URL`（完整 Chat Completions 接口地址）、`SUIKAI_LLM_API_KEY`、`SUIKAI_LLM_MODEL`。仅总控简报会向该地址发送脱敏汇总文档，超时设为 3 秒，异常时回退内置分析。商家与运维报告始终在本地生成。
- **车主错峰推荐**　首次主动登录可填写或跳过四题问卷，之后可在「找桩 → 习惯设置」或「我的 → 充电习惯问卷」修改。地图和站点详情标注预计高峰，忙碌时可切换分流站。当前月账单顶部提供省钱建议。重置演示会清空问卷。
- **帮助/语音**　车主端顶部可用普通话、文字或快捷问题找桩、查计价和退费步骤。浏览器不支持语音识别或未授权麦克风时，可用「示例语音体验」或打字。

## V3 核心亮点
- **企业端场站管理**　总控可管理全部场站，商家仅限名下场站。点「编辑资料」可上传、更换或移除入口、车位和设备照片，修改入口指引、勾选或补充设施，并设置全天、每日定时（含跨夜）或暂停营业。点「保存并发布」后，车主端同步更新。图片支持 JPG、PNG 和 WebP，单张原图最大 10 MB。
- **评价回复**　在各站的「车主评价」中查看全部或待回复记录。平台和所属商家各有一条独立的公开回复，可以修改本方回复。车主在场站评价和个人账单详情都能看到。驻站运维没有上述管理权限。
- **场站详情**　点找桩列表里的场站，查看营业时间、停车规则和车主评价。「实景与设施」中可切换入口、车位和设备三个视角。12 个站点使用三类 AI 示意场景，入口指引、配套、营业时间和示例评价均为演示资料。限时站休息期间不可新开单或取号，仍可停充结算或取消排队。
- **车主资料**　登录后在「我的」顶部点「个人资料」修改头像、昵称和联系邮箱。登录手机号只读，开票邮箱及车辆信息在「设置中心」中管理。
- **充电统计与账单**　「我的」展示本月电量、实付、次数和最近两笔账单。打开月度账单、年度报告或全部历史可查看分项费用、常去站点和订单，点击月份进入月账单，可导出 CSV。仅统计当前账号已结算的充电订单。首次使用时可从「扫码」选择空闲快充，启动并结束充电后体验账单和匿名评价。
- **演示数据**　个人资料、充电账单、场站资料、上传的照片、评价与回复保存在本次服务的内存中。切换账号或刷新页面不会丢失，服务重启或总控重置后恢复初始数据。请使用模拟资料和可以公开展示的照片。
- **电量与电费**　总控及商家在授权范围内按全部历史、月份、日期查询，可选单站，点击明细可从月份查看每日和每小时用量。按已结算流水的电费归集统计成本，不含服务费。Demo 使用内存模拟数据，未接入实际供电账单，重启或重置会重建历史数据。
- **停枪**　在场站管理或实时功率页选择在充枪，核对场站与枪号后确认。车主发起的订单按实际电量结算、退差并清分，预置的模拟车辆只释放占用。商家仅能操作自有站点，运维无此权限。
- **企业设置**　登录后在右上角设置中查看管理范围、切换账号、修改密码、管理登录设备、恢复默认地图筛选或退出登录。修改密码后可在切换账号页面手动登录。
- **车主找桩**　点击「距离最近」按模拟距离从近到远排列，点击「低价优先」按站内当前最低单价排序。地图标记显示快慢充「空闲 / 总数」，没有慢充枪时标注「无慢充」。场站卡片和地图气泡展示当前时段和每度价格。
- **分时计价**　按广州时间（UTC+8）匹配低谷 00:00–08:00，平段 08:00–10:00、12:00–14:00、19:00–24:00，高峰 10:00–12:00、14:00–19:00。7 至 9 月的 11:00–12:00、15:00–17:00 优先按尖峰计价。站内共享分时电费，180 kW 直流快充与 7 kW 交流慢充分别收取服务费。场站详情中点快充或慢充价格卡切换价表，选枪或扫码后核对该枪的额定功率、时段和费用拆分。
- **企业调价**　总控或所属商家在「场站管理」点「调价」，可修改当前时段电费和各枪型全时段服务费，并查看合计单价。纯快充站只显示快充，驻站运维不显示价格。启动时按枪型复核并锁价，跨时段和后续调价均不影响已启动订单。
- **离线矢量地图**　地图覆盖广州 7 个区的 12 座场站，共 86 把充电枪。支持标准日间和柔和专注两种图层、全屏展开、拖拽缩放与模拟定位。放大可查看站名气泡。
- **企业端故障地图**　登录后首先显示授权范围内的场站。总控及商家按故障、高负载、排队、正常着色。驻站运维只显示故障、排队和正常三类。点击异常站点即可打开诊断卡。总控与运维可进入工单，商家可查看本站枪口。
- **完整设置中心**：补齐通知提醒（排队/充满/优惠）、支付与发票（免密支付开关、发票抬头/税号/邮箱）、账号与安全（修改登录密码、活跃登录设备管理与踢出、退出登录）、隐私与通用（位置授权、默认地图图层、清除缓存、关于版本 v3.0），外加原有车辆与目标电量自动停充设置。
- **科技严谨、直观易懂 UI**：冷灰白底 + 品牌翡翠绿 + 语义状态色 + 等宽数字，全部按钮统一采用「图标 + 中文标签」，一眼看懂功能。

## 一键启动方式

> 若此前已打开过旧版黑色命令行启动窗口，请先关闭旧窗口，再双击启动以加载最新 V4 服务。

双击运行本目录下的 `启动充电平台Demo.bat`，或在终端执行：

```powershell
python -X utf8 server.py --host 127.0.0.1 --port 8765
```

启动后浏览器访问：`http://127.0.0.1:8765`

## 四角色权限隔离测试账号

### 1. 左侧：新能源车主移动端（仅限客户门户登录）
| 角色 | 登录账号（手机号） | 密码 | 姓名 / 默认车牌 | 初始钱包余额 |
| :--- | :--- | :--- | :--- | :--- |
| 个人车主 A | `13800138821` | `123456` | 陈先生（粤A·D88621） | ¥128.50 |
| 个人车主 B | `13900139902` | `123456` | 林女士（粤A·F30928） | ¥86.00 |

### 2. 右侧：企业运营与资金清分后台（仅限企业门户登录）
| 角色 | 登录账号 | 密码 | 所属主体 | 管辖与权限边界 |
| :--- | :--- | :--- | :--- | :--- |
| 平台总控 | `hq_admin` | `admin123` | 穗开充电平台总控中心 | 全网 12 座场站、全网故障地图、实时功率、统一三方清分总账、提现审批与演示重置 |
| 分站商家 A | `gz_merchant` | `merch123` | 广州天河智充运营有限公司 | 多租户隔离：仅可见名下 5 座场站（天河/越秀/黄埔）、名下功率与专属分账子账本 |
| 分站商家 B | `panyu_merchant` | `merch123` | 广州江南番禺新能源合作商 | 多租户隔离：仅可见名下 7 座场站（海珠/白云/番禺/荔湾）、名下功率与分账余额 |
| 驻站运维 | `site_ops` | `ops123` | 张工（广州城区巡检运维班组） | 可查看 12 站的故障、排队、枪状态和 SOC，可锁枪及处理工单。企业端隐藏实时功率、负载、高负载标签、电压电流及财务数据 |

## 自动化接口与权限测试

```powershell
python -X utf8 -m unittest discover -s tests -v
node --check public/app.js
node --check public/ai-assistant.js
node --check public/station-management.js
node --check public/charging-report.js
node --test tests/charging-report.test.js
```

<details>
<summary>场站相册素材与生成提示词</summary>

内置图像生成工具生成了 `public/assets/station-scenes.png`。图片按地下车库、光伏雨棚、交通枢纽分行，按入口、车位、设备分列。`backend/guide.py` 中的 `scene` 关联示意场景，`public/app.js` 中的 `stationPhoto` 优先展示企业端发布的照片，未上传或移除时使用标有「AI 示意图」的默认场景。

Create a single photographic contact sheet for a Guangzhou EV charging demo app. Landscape 3:2 overall, EXACTLY THREE ROWS and THREE COLUMNS of 9 equal 3:2 realistic landscape photos, meeting edge to edge at exact thirds, no gutters, no borders. Each row is a different station. Each column is a different view. Column 1 a driver's approach to the entrance (no text signs); column 2 a wider view of neat charging bays looking diagonally down the row of chargers; column 3 a close-up of a white fast charging pedestal with black cables and a modern car plugged in at the side. TOP ROW: modern well-lit underground mall parking garage with emerald green banded concrete pillars, the first image is a view down a ramp into the garage. MIDDLE ROW: modern open-air station with sleek blue solar panel canopy and tropical lush subtropical trees under soft blue sky, office towers in distance. BOTTOM ROW: above ground transport hub station with curvy white airport terminal canopy, glass facade and white pillars with orange safety accents. Consistent realistic clean photographic documentation in South China, daytime, inviting clear centered compositions, attractive teal-green charging bays with white painted lines. No people, no legible signage, no text, no branding, no captions or overlays. Exact 3 by 3 grid.

</details>
