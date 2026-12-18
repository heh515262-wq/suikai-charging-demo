"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const report = require("../public/charging-report.js");

const order = (endedAt,stationName) => ({
  endedAt, stationName, status:"completed", kwh:10.12, elecFee:7.11, serviceFee:3.1,
  prepayAmount:50, actualAmount:10.21, refundAmount:39.79
});
const orders = [
  {status:"charging",endedAt:null,prepayAmount:50},
  order("2025-12-31 23:59:59","天河"),order("2026-01-01 00:00:00","天河"),
  order("2026-01-01 18:00:00","天河"),order("2026-03-01 10:00:00","白云")
];
test("按结算月份汇总同一天的订单，排除充电中、预付和退差", () => {
  const jan = report(orders,"2026-01");
  assert.equal(jan.kwh,20.24);
  assert.equal(jan.paid,20.42);
  assert.equal(jan.electricity,14.22);
  assert.equal(jan.service,6.2);
  assert.deepEqual(jan.groups,[{key:"2026-01-01",count:2,units:2024,cents:2042}]);
});
test("年度报告按月汇总，全部历史跨年，空月份不产生消费", () => {
  const year = report(orders,"2026");
  assert.deepEqual(year.groups.map(g => g.key),["2026-03","2026-01"]);
  assert.deepEqual(year.favorite,["天河",2]);
  assert.equal(year.average,10.12);
  assert.equal(report(orders).bills.length,4);
  assert.equal(report(orders,"2026-02").paid,0);
  assert.equal(report([]).average,0);
});
