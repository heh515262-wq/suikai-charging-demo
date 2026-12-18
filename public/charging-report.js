"use strict";

// 数据来自当前车主的订单。日期取结算时间前缀，避免浏览器二次转换时区。
// 空前缀表示全部历史，YYYY / YYYY-MM 分别表示年、月。
function chargingReport(orders, period = "") {
  const bills = orders.filter(o => o.status === "completed" && o.endedAt.startsWith(period))
    .sort((a,b) => b.endedAt.localeCompare(a.endedAt));
  const groups = new Map(), visits = new Map();
  let energy = 0, paid = 0, electricity = 0, service = 0;
  for (const o of bills) {
    const key = o.endedAt.slice(0,period.length === 7 ? 10 : 7);
    const row = groups.get(key) || {key, units:0, cents:0, count:0};
    // 逐单按百分之一度及分累加，不用预付金额或钱包流水推算消费。
    const units = Math.round(o.kwh * 100), cents = Math.round(o.actualAmount * 100);
    row.units += units;
    row.cents += cents;
    row.count++;
    groups.set(key,row);
    energy += units;
    paid += cents;
    electricity += Math.round(o.elecFee * 100);
    service += Math.round(o.serviceFee * 100);
    visits.set(o.stationName,(visits.get(o.stationName) || 0)+1);
  }
  return {
    bills, groups:[...groups.values()], kwh:energy/100, paid:paid/100,
    electricity:electricity/100, service:service/100,
    favorite:[...visits].sort((a,b) => b[1]-a[1])[0],
    average:bills.length ? Math.round(energy/bills.length)/100 : 0
  };
}

if (typeof module !== "undefined") module.exports = chargingReport;
