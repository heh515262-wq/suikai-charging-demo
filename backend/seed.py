"""固定账号和场站配置。可变的枪口、队列和价格由每次重置单独创建。"""

from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from .guide import GUANGZHOU

MERCHANTS = {
    "m_tianhe": "广州天河智充运营有限公司",
    "m_south": "广州江南番禺新能源合作商",
}


def account(uid, role, name, org, plate=None, merchant=None, stations=()):
    return dict(id=uid, role=role, displayName=name, orgName=org, plateNumber=plate,
                merchantId=merchant, stationIds=list(stations))


ACCOUNTS = {
    "13800138821": ("123456", account("u_cust_1", "customer", "陈先生", "个人车主", "粤A·D88621")),
    "13900139902": ("123456", account("u_cust_2", "customer", "林女士", "个人车主", "粤A·F30928")),
    "hq_admin": ("admin123", account("u_hq_1", "hq_admin", "林总控", "穗开充电平台总控中心",
                                    stations=["*"])),
    "gz_merchant": ("merch123", account("u_mch_1", "merchant", "周站主", MERCHANTS["m_tianhe"],
                                       merchant="m_tianhe", stations=["st_01", "st_02", "st_03", "st_08", "st_11"])),
    "panyu_merchant": ("merch123", account("u_mch_2", "merchant", "梁站主", MERCHANTS["m_south"],
                                          merchant="m_south", stations=["st_04", "st_05", "st_06", "st_07",
                                                                        "st_09", "st_10", "st_12"])),
    "site_ops": ("ops123", account("u_ops_1", "ops", "张工（驻站运维）", "广州城区巡检运维班组",
                                  stations=["*"])),
}

BALANCES = {"u_cust_1": 128.50, "u_cust_2": 86.00}


def customer_settings(plate, uid):
    return dict(plateNumber=plate, vehicleModel="广汽埃安 AION V Plus", batteryCapacityKwh=70,
                targetSoc=95, autoStopOnTargetSoc=True, defaultPayMode="wallet",
                notifyOnQueue=True, notifyOnChargeDone=True, notifyOnPromo=False,
                passwordlessPay=True, invoiceTitle="个人", invoiceTaxNo="",
                invoiceEmail="chen@example.com" if uid == "u_cust_1" else "lin@example.com",
                locationGranted=True, defaultMapStyle="standard")


# 枪口按编号排列，I 空闲、C 在充、F 故障。队列按到站顺序排列。
STATIONS = [
    ("st_01", "m_tianhe", "天河体育中心超充站", "天河区", "天河路299号地下P2区",
     1.4, 23.1353, 113.3245, "IIIICC", "II", (),
     "平段", 0.72, 0.38, True, "充电免停2小时"),
    ("st_02", "m_tianhe", "珠江新城花城汇快充站", "天河区", "花城大道花城汇地下停车场",
     2.6, 23.1197, 113.3212, "CCCCCC", "", ("粤A·D61920", "粤A·F28076", "粤A·D52317"),
     "高峰", 0.95, 0.45, True, "凭充电单免停2小时"),
    ("st_03", "m_tianhe", "广州东站枢纽公共快充站", "天河区", "林和中路东站广场停车场",
     3.1, 23.1506, 113.3249, "CCCF", "", ("粤A·F33126", "粤A·D78916"),
     "平段", 0.72, 0.40, False, "停车场按标准收费"),
    ("st_04", "m_south", "琶洲会展中心光储超充站", "海珠区", "阅江中路会展中心停车场",
     6.8, 23.1012, 113.3615, "IIIIIICC", "IIIC", (),
     "低谷特惠", 0.42, 0.36, True, "充电免停3小时"),
    ("st_05", "m_south", "海珠江南西商业广场站", "海珠区", "江南西路商业广场地下停车场",
     8.5, 23.0965, 113.2728, "ICCC", "IC", (),
     "平段", 0.72, 0.35, True, "充电免停1.5小时"),
    ("st_06", "m_south", "白云万达网约车集散充电站", "白云区", "云城东路万达广场停车场",
     9.3, 23.1732, 113.2665, "CCCCCC", "", ("粤A·D23018", "粤A·D65128", "粤A·F72190", "粤A·D31182"),
     "平段", 0.70, 0.28, True, "网约车免停2小时"),
    ("st_07", "m_south", "番禺万博中心地下快充站", "番禺区", "汉溪大道东万博中心地下停车场",
     15.2, 23.0058, 113.3396, "IIIICF", "II", (),
     "平段", 0.72, 0.36, True, "充电免停2小时"),
    ("st_08", "m_tianhe", "越秀北京路智慧超充站", "越秀区", "北京路步行街停车场",
     5.2, 23.1251, 113.2688, "IIICCF", "II", (),
     "高峰", 0.95, 0.42, True, "充电免停2小时"),
    ("st_09", "m_south", "荔湾永庆坊西关公共快充站", "荔湾区", "恩宁路永庆坊停车场",
     7.9, 23.1152, 113.2412, "ICCF", "II", (),
     "平段", 0.72, 0.37, True, "充电免停2小时"),
    ("st_10", "m_south", "白云国际机场南航快充枢纽", "白云区", "机场大道南停车场",
     18.6, 23.2385, 113.2980, "CCCCCC", "", ("粤A·D90315", "粤A·F44821"),
     "平段", 0.72, 0.34, True, "充电免停2小时"),
    ("st_11", "m_tianhe", "黄埔科学城光储超充站", "黄埔区", "科学大道科学城停车场",
     12.8, 23.1662, 113.4385, "IIIICC", "II", (),
     "低谷特惠", 0.45, 0.33, True, "充电免停2小时"),
    ("st_12", "m_south", "番禺广州南站西广场超充站", "番禺区", "广州南站西广场停车场",
     17.4, 22.9892, 113.2695, "IIICCC", "II", (),
     "高峰", 0.92, 0.38, False, "停车场按标准收费"),
]

FAULTS = {"st_03": "枪头锁扣异常", "st_07": "急停触发", "st_08": "绝缘监测告警",
          "st_09": "直流模块通信中断"}
DISTRICT_CODES = {"天河区": "440106", "海珠区": "440105", "白云区": "440111", "番禺区": "440113",
                  "越秀区": "440104", "荔湾区": "440103", "黄埔区": "440112"}
SLOW_FEES = {"st_01": 0.18, "st_04": 0.16, "st_05": 0.17, "st_07": 0.18,
             "st_08": 0.22, "st_09": 0.19, "st_11": 0.15, "st_12": 0.20}
POWER_KW = {"fast": 180, "slow": 7}
PERIODS = {
    "低谷": ((0, 8),),
    "平段": ((8, 10), (12, 14), (19, 24)),
    "高峰": ((10, 12), (14, 19)),
    "尖峰": ((11, 12), (15, 17)),
}
BASE_RATES = {"低谷": 0.38, "平段": 0.72, "高峰": 1.05, "尖峰": 1.31}


def guangzhou_now():
    return datetime.now(GUANGZHOU)


def time_range(start, end):
    return f"{start:02}:00-{end:02}:00"


def current_period():
    now = guangzhou_now()
    # 尖峰在夏季优先覆盖高峰的两个子窗口。
    for label in reversed(PERIODS):
        if label == "尖峰" and not 7 <= now.month <= 9:
            continue
        for start, end in PERIODS[label]:
            if start <= now.hour < end:
                return label, time_range(start, end)


def tariff(station, charge_type, current):
    rates = station["rates"]
    service = rates[charge_type]
    if service is None:
        return None
    label, span = current
    schedule = []
    for period, windows in PERIODS.items():
        times = " / ".join(time_range(*window) for window in windows)
        if period == "尖峰":
            times = "7-9月 " + times
        elec = rates["electricity"][period]
        total = float(Decimal(str(elec)) + Decimal(str(service)))
        schedule.append(dict(period=period, timeRange=times, isCurrent=period == label,
                             elecPrice=elec, servicePrice=service, totalPrice=total))
    active = next(row for row in schedule if row["isCurrent"])
    return dict(chargeType=charge_type, powerKw=POWER_KW[charge_type], periodLabel=label,
                currentTimeRange=span, elecPrice=active["elecPrice"], servicePrice=service,
                totalPrice=active["totalPrice"], priceSchedule=schedule)


def make_stations():
    stations = {}
    for (sid, mid, name, district, address, distance, lat, lng, fast, slow,
         plates, period, elec, service, parking, rule) in STATIONS:
        guns = []
        for i, code in enumerate(fast + slow, 1):
            dc = i <= len(fast)
            charge_type = "fast" if dc else "slow"
            status = {"I": "idle", "C": "charging", "F": "fault"}[code]
            reason = FAULTS[sid] if status == "fault" else None
            guns.append(dict(
                gunId=f"{sid}_g{i:02}", gunCode=f"{DISTRICT_CODES[district]}{sid[-2:]}{i:02}",
                label=f"{i:02}号{'直流' if dc else '交流'}A枪", type=charge_type,
                powerKw=POWER_KW[charge_type], status=status, faultReason=reason,
                currentSoc=30 + i * 5 if status == "charging" else None,
            ))
        stations[sid] = dict(
            id=sid, name=name, merchantId=mid, merchantName=MERCHANTS[mid], district=district,
            address=f"广州市{district}{address}", distanceKm=distance, lat=lat, lng=lng,
            freeParking=parking, parkingRule=rule, guns=guns, queueVehicles=list(plates),
            rates=dict(electricity={**BASE_RATES, period.removesuffix("特惠"): elec},
                       fast=service, slow=SLOW_FEES[sid] if slow else None, seedElecPrice=elec,
                       version=uuid4().hex),
        )
    return stations
