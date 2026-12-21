"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const escapeHtml = v => String(v ?? "").replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[c]);
const money = n => "¥" + n.toFixed(2);
const kw = n => n.toFixed(1) + " kW";
const icons = {
  mic:"M9 5a3 3 0 1 1 6 0v6a3 3 0 1 1-6 0ZM5 10v1a7 7 0 0 0 14 0v-1M12 18v4m-4 0h8",
  spark:"M10 4l2.5 7L19 13l-6.5 2L10 22l-2.5-7L1 13l6.5-2ZM19 2v6m-3-3h6",
  star:"M12 2l3.1 6.3 7 .99-5.05 4.94 1.2 6.97L12 17.9l-6.25 3.3 1.2-6.97L1.9 9.29l7-.99Z",
  photo:"M3 4h18v16H3ZM3 16l5-5 5 5 3-3 5 5M15 8a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0",
  clock:"M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20M12 6v6l4 2",
  download:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  parking:"M7 21V3h7a6 6 0 1 1 0 12H7",
  plus:"M4 12h16M12 4v16",minus:"M4 12h16",
  expand:"M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6",
  collapse:"M9 3v6H3m12-6v6h6M9 21v-6H3m12 6v-6h6",
  settings:"M3 6h8m4 0h6M3 18h3m4 0h11M3 12h13m4 0h1M11 4h4v4h-4ZM6 16h4v4H6Zm10-6h4v4h-4Z",
  energy:"M4 3v18h17M9 16v-5m5 5V6m5 10V9",
  stopGun:"M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20M9 9h6v6H9Z",
  switchAccount:"M3 7h17l-4-4M21 17H4l4 4",
  lock:"M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3m-4 4v3",
  bell:"M4 17h16l-2-4V9a6 6 0 0 0-12 0v4Zm6 3q2 3 4 0",
  devices:"M14 17H2V4h17v4M6 21h6m-3-4v4m6-10h7v11h-7Z",
  logout:"M10 3H4v18h6M10 12h12l-5-5m5 5-5 5",
  back:"M20 12H4l7-7m-7 7 7 7",check:"m4 12 5 5L20 6",
  alert:"M12 3 2 21h20ZM12 10v4m0 3v.3",
  receipt:"M5 3h14v18l-4-2-3 2-3-2-4 2ZM9 8h6m-6 5h6",
  bolt: "M14 2 4 14h7l-1 8 10-13h-7Z",
  scan: "M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5m0-4h18",
  battery: "M20 9V6H2v12h18V9m3 1v4M12 8l-4 5h5l-3 3",
  user: "M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4 21v-2a8 6 0 0 1 16 0v2",
  map: "M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2Zm6-2v16m6-14v16",
  pin: "M20 10q0 5-8 12Q4 15 4 10a8 8 0 1 1 16 0Zm-5 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  focus: "M12 2v4m0 12v4M2 12h4m12 0h4m-3 0a7 7 0 1 1-14 0 7 7 0 1 1 14 0",
  layer: "m2 7 10-5 10 5-10 5Zm0 5 10 5 10-5M2 17l10 5 10-5",
  grid: "M3 3h7v7H3ZM14 3h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z",
  shop: "M4 11v10h16V11M2 8l2-5h16l2 5q-2 6-7 2-3 4-6 0-5 4-7-2ZM9 21v-6h6v6",
  wrench: "M20 4l-5 5-3-3 4-4q-9-1-8 8L2 17q-2 4 4 5l7-8q10 2 7-10Z",
  arrow: "m9 5 7 7-7 7",
  refresh: "M21 10A9 9 0 1 0 20 16m1-12v6h-6",
  close: "m5 5 14 14M5 19 19 5",
  wallet: "M21 8H4a2 2 0 0 1 0-4h14v4M2 6v13a2 2 0 0 0 2 2h17V8m0 4h-7v5h7",
  qr: "M3 3h6v6H3Zm12 0h6v6h-6ZM3 15h6v6H3Zm9-12v9h6m3 0v5h-4v4m-4-6v6m-10-9h4m14 9h.1",
  plug: "M8 3v5m8-5v5M5 8h14v3a7 7 0 0 1-14 0Zm7 10v4",
};
const icon = name => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
$$("[data-icon]").forEach(el => el.innerHTML = icon(el.dataset.icon));
const tag = (text, color = "") => `<span class="tag ${color}">${text}</span>`;
const actionIcons = {
  navigate:"pin",route:"map",endRoute:"close",copyEntrance:"receipt",
  habits:"settings",skipHabits:"close",ask:"search",example:"mic",draft:"spark",aiPrice:"settings",
  locateStation:"pin",document:"receipt",exportStats:"download",amount:"bolt",listen:"mic",find:"map",
  editGuide:"photo", manageReviews:"star", reply:"back", refreshReviews:"refresh", removePhoto:"close",
  profile:"user", report:"energy", rate:"star", reviews:"star", guide:"photo", exportBill:"download",
  account:"user",loginGun:"user",logout:"logout",close:"close",dismiss:"close",home:"refresh",locate:"focus",
  scan:"scan",identify:"plug",station:"pin",settings:"settings",transactions:"receipt",receipt:"receipt",
  join:"plus",cancel:"close",stop:"battery",fault:"wrench",topup:"plus",clear:"refresh",password:"lock",
  revoke:"logout",diagnose:"wrench",unlock:"check",accept:"check",resolve:"wrench",price:"settings",
  withdraw:"wallet",approve:"check",reject:"close",health:"grid",period:"energy",drill:"arrow"
};
const tabIcons = {map:"map",ai:"spark",stations:"shop",power:"bolt",energy:"energy",jobs:"wrench",ledger:"wallet"};
const button = (action, label, value = "", style = "") =>
  `<button type="button" data-do="${action}" data-value="${escapeHtml(value)}" class="${style}">${label.startsWith("<i>") || label.startsWith("<svg") ? "" :
    icon(action === "tab" ? tabIcons[value] : actionIcons[action] || action)}${label}</button>`;
const line = (label, value) => `<div class="between"><span>${label}</span><strong>${value}</strong></div>`;
const empty = msg => `<div class="empty">${msg}</div>`;
const table = (headers, rows) => `<div class="table-wrap"><table><thead><tr>${headers.map(t => `<th>${t}</th>`).join("")}</tr></thead>
  <tbody>${rows.map(row => `<tr>${row.map(t => `<td>${t}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
function paint(el, html) {
  if (el._html === html) return;
  el._html = html;
  el.innerHTML = html;
}
function portal(name, key, path, tab) {
  return {name, key, path, tab, root: $("#" + name), token: sessionStorage.getItem(key) || "",
    user: null, data: null, seq: 0, busy: false, reading: false};
}
const car = portal("customer", "suichong_demo_cust_token", "/api/customer/state", "find");
const ent = portal("enterprise", "suichong_demo_ent_token", "/api/enterprise/dashboard", "map");
const presets = {
  customer: [["13800138821", "123456", "陈先生", "user"], ["13900139902", "123456", "林女士", "user"]],
  enterprise: [["hq_admin", "admin123", "平台总控", "grid"], ["site_ops", "ops123", "驻站运维", "wrench"],
    ["gz_merchant", "merch123", "分站商家 · 天河", "shop"], ["panyu_merchant", "merch123", "分站商家 · 江南番禺", "shop"]]
};
function shortcuts(p) {
  return presets[p.name].map(([id, , label, glyph], i) => button("preset",
    `<i>${icon(glyph)}</i><span>${label}<small>${id}</small></span>${icon("arrow")}`, i, "preset")).join("");
}
$("#roles").innerHTML = shortcuts(ent);
function toast(p, message) {
  const el = $("output", p.root);
  clearTimeout(p.timer);
  el.textContent = message;
  el.hidden = false;
  p.timer = setTimeout(() => el.hidden = true, 2600);
}
function close(p) {
  if (p === car && p.dialog === "assistant") aiUI.stopListening();
  $(".shade", p.root).hidden = true;
  $(".sheet", p.root).replaceChildren();
  p.dialog = "";
  if (p === car) stopCamera();
}
function sheet(p, id, title, content, back = "") {
  close(p);
  p.dialog = id;
  const el = $(".sheet", p.root);
  el.innerHTML = `<header class="between">${back}<h3>${title}</h3>
    <button data-do="close" aria-label="关闭">${icon("close")}关闭</button></header>${content}`;
  $(".shade", p.root).hidden = false;
  el.scrollTop = 0;
}
async function api(path, token = "", body) {
  const headers = {Accept: "application/json"};
  if (token) headers.Authorization = "Bearer " + token;
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {method: body ? "POST" : "GET", headers, body: JSON.stringify(body)});
  const payload = await response.json();
  if (!payload.ok) throw Object.assign(new Error(payload.error.message), {status: response.status});
  return payload.data;
}
function setSession(p, token, user) {
  close(p);
  $("output", p.root).hidden = true;
  p.token = token;
  p.user = user;
  p.data = null;
  if (token) sessionStorage.setItem(p.key, token);
  else sessionStorage.removeItem(p.key);
  if (p === ent) {
    p.tab = "map";
    p.filter = "all";
    p.focusStation = null;
    p.energyQuery = {period:"history"};
    $("#tabs").scrollLeft = 0;
    p.map.expand(false);
    $("#overview").scrollTop = 0;
    $("#content").scrollTop = 0;
    renderEnterprise();
  } else {
    p.report = null;
    renderCustomer();
  }
}
function showError(p, error) {
  if (error.status === 401 && p.token && !error.login) setSession(p, "", null);
  toast(p, error.status ? error.message : "服务未响应，请刷新");
}

// 写操作独占本端，作废旧轮询。token 与序号同时有效时才能落地响应。
async function exclusive(p, action) {
  if (p.busy) return;
  ++p.seq;
  const operation = Symbol();
  p.busy = operation;
  p.root.inert = true;
  const current = () => p.busy === operation;
  try {
    await action(current);
  } catch (error) {
    if (current()) showError(p, error);
  } finally {
    p.root.inert = false;
    p.busy = false;
  }
}
async function readPortal(p, force = false) {
  if (!p.token || (!force && (p.busy || p.reading))) return;
  const seq = ++p.seq, token = p.token;
  const current = () => p.seq === seq && p.token === token;
  p.reading = seq;
  try {
    const query = p === ent && p.tab === "energy" ? p.energyQuery : null;
    const aiPage = p === ent && p.tab === "ai";
    const refreshAi = aiPage && (force || !p.data?.insights || Date.now() >= p.nextReport);
    const [data, report, insights] = await Promise.all([
      api(p.path, token),
      query ? api("/api/enterprise/energy?" + new URLSearchParams(query), token) : null,
      refreshAi ? api("/api/enterprise/ai-insights", token) : null
    ]);
    if (!current()) return;
    if (aiPage && p.tab === "ai") {
      data.insights = insights || p.data?.insights;
      if (insights) p.nextReport = Date.now() + 60000;
    }
    if (report && p.tab === "energy") data.energy = report;
    if (p === ent && data.roleView !== p.user.role) return setSession(p, "", null);
    const prev = p.data?.activeOrder?.orderId;
    const queue = p.data?.activeQueue;
    p.data = data;
    if (p === ent) return renderEnterprise();
    p.user.plateNumber = data.settings.plateNumber;
    if (data.profile) p.user.displayName = data.profile.displayName;
    renderCustomer();
    if (prev && !data.activeOrder) {
      const done = data.orders.find(o => o.orderId === prev);
      if (done && data.settings.notifyOnChargeDone && !p.dialog) receipt(done);
      else if (done && data.settings.notifyOnChargeDone) toast(car, "已停充，账单已生成");
    }
    if (queue?.estimatedWaitMinutes && data.activeQueue?.estimatedWaitMinutes === 0 && data.settings.notifyOnQueue)
      toast(car, "排队场站已有空闲枪");
  } catch (error) {
    if (current()) showError(p, error);
  } finally {
    if (p.reading === seq) p.reading = false;
  }
}
function login(p, username, password) {
  const resume = p === car && $("form[data-resume]", car.root)?.dataset.resume;
  exclusive(p, async current => {
    const old = p.token;
    let result;
    try {
      result = await api("/api/auth/login", "", {portal: p.name, username, password});
    } catch (error) {
      error.login = true;
      throw error;
    }
    if (!current() || p.token !== old) return;
    setSession(p, result.token, result.user);
    await readPortal(p, true);
    if (resume && p.data) {
      const gun = await api("/api/scan?code=" + encodeURIComponent(resume));
      if (current() && p.token === result.token) {
        aiUI.deferHabits();
        confirmGun(gun);
        aiUI.recommend();
      }
    } else if (p === car && p.data && current()) {
      aiUI.promptHabits();
    }
    if (old) await api("/api/auth/logout", old, {}).catch(() => {});
  });
}
function logout(p) {
  exclusive(p, async current => {
    const token = p.token;
    await api("/api/auth/logout", token, {});
    if (current() && token === p.token) setSession(p, "", null);
  });
}
function restore(p) {
  if (!p.token) return;
  exclusive(p, async current => {
    const token = p.token;
    const {user} = await api("/api/auth/me", token);
    if (!current() || p.token !== token) return;
    if ((user.role === "customer") !== (p === car)) return setSession(p, "", null);
    p.user = user;
    await readPortal(p, true);
  });
}
function submit(p, path, body, onSuccess) {
  if (p === car && !car.user) return account();
  // 本机回包可能快于双击间隔，充值按钮刷新后仍需抑制第二次点击。
  if (path === "/api/customer/wallet/topup") {
    const now = performance.now();
    if (p.lastTopup?.token === p.token && p.lastTopup.amount === body.amount && now - p.lastTopup.time < 500) return;
    p.lastTopup = {time: now, token: p.token, amount: body.amount};
  }
  exclusive(p, async current => {
    const token = p.token;
    const result = await api(path, token, body);
    if (!current() || token !== p.token) return;
    close(p);
    if (result.user) p.user = result.user;
    if (path === "/api/customer/habits") ent.nextReport = 0;
    if (result.order && p === car) p.data.activeOrder = result.order.status === "charging" ? result.order : null;
    await Promise.all([readPortal(p, true), readPortal(p === car ? ent : car), loadStations()]);
    if (token === p.token) onSuccess?.(result);
  });
}
$("#reset").onclick = () => {
  if (ent.user?.role !== "hq_admin" || car.busy || ent.busy) return;
  exclusive(ent, () => exclusive(car, async () => {
    await api("/api/demo/reset", ent.token, {});
    close(ent);
    close(car);
    car.data = null;
    car.map.clearCache();
    await Promise.all([loadStations(), readPortal(ent, true), readPortal(car, true)]);
    toast(ent, "已重置演示数据");
  }));
};
function view(mode) {
  $("#stage").dataset.view = mode;
  $$("[data-view]", $("#views")).forEach(b => b.classList.toggle("on", b.dataset.view === mode));
  if (mode === "enterprise" && ["scan","assistant"].includes(car.dialog)) close(car);
}
$("#views").onclick = e => { const mode = e.target.closest("button")?.dataset.view; if (mode) view(mode); };
if (matchMedia("(max-width: 920px)").matches) view("customer");


// 经纬度分段投影，放大中心城区，保留机场与南站。道路和标记共用 800 × 560 坐标。
const stationNames = ["天河体育","花城汇","广州东站","琶洲会展","江南西","白云万达",
  "番禺万博","北京路","永庆坊","白云机场","科学城","广州南站"];
const shortName = id => stationNames[Number(id.slice(-2)) - 1];
const healthLabels = {fault:"故障", overload:"高负载", queuing:"排队", normal:"正常"};
const latitudeBands = [[23.24,48],[23.17,125],[23.15,172],[23.12,290],[23.115,300],
  [23.10,355],[23.09,377],[23.006,470],[22.989,514]];
function project({lat,lng}) {
  const i = latitudeBands.findIndex(([south], i) => i > 0 && lat >= south);
  const [north,y] = latitudeBands[i - 1], [south,end] = latitudeBands[i];
  return [(lng - 113.21) * 3200, y + (north - lat) / (north - south) * (end - y)];
}
const clamp = (v, low, high) => Math.max(low, Math.min(high, v));
const position = [476,181]; // 天河模拟位置
// 按离线地图道路选取转折点，起点和终点随地图投影统一换算。
const routeBends = {
  st_01:[[476,173],[417,178],[420,232]],
  st_02:[[476,173],[417,178],[421,279],[418,293]],
  st_03:[[476,173],[417,178]],
  st_04:[[495,171],[543,158],[551,215],[548,258],[501,345]],
  st_05:[[417,178],[248,167],[208,164],[226,213],[235,320],[228,347]],
  st_06:[[417,178],[248,167],[203,153],[197,128]],
  st_07:[[417,178],[421,279],[416,316],[398,341],[359,384],[351,404],[371,432],[426,481]],
  st_08:[[417,178],[248,167],[208,164],[226,213],[230,270]],
  st_09:[[417,178],[248,167],[203,153],[154,137],[126,117],[126,199],[124,255],[131,300]],
  st_10:[[417,178],[248,167],[203,153],[196,124],[210,93],[239,72]],
  st_11:[[496,171],[547,156],[602,128],[723,106]],
  st_12:[[417,178],[248,167],[208,164],[226,213],[235,320],[212,407],[209,448],[231,508]]
};
const driveTime = s => Math.ceil(s.distanceKm * 60 / 30);
// 窄屏下相邻站的双行标记会相交，沿重叠较小的方向各让一半。
function separatePins(items, width, height) {
  for (let pass = 0; pass < 4; pass++) {
    let moved = false;
    for (let i = 0; i < items.length; i++) {
      for (let j = i+1; j < items.length; j++) {
        const a = items[i], b = items[j];
        const x = width + 4 - Math.abs(b.x-a.x), y = height + 4 - Math.abs(b.y-a.y);
        if (x <= 0 || y <= 0) continue;
        const axis = x < y ? "x" : "y";
        const shift = (a[axis] < b[axis] ? 1 : -1) * Math.min(x,y)/2;
        a[axis] -= shift;
        b[axis] += shift;
        moved = true;
      }
    }
    if (!moved) break;
  }
}
function priceText(s) {
  return "快 " + money(s.fastPricing.totalPrice) +
    (s.slowPricing ? " · 慢 " + money(s.slowPricing.totalPrice) : "") + "/度";
}
function priceSummary(s) {
  return `<span class="price-summary"><b>${priceText(s)}</b><small class="tariff-span">${s.currentTimeRange} 电价</small></span>`;
}
function gunCounts(s) {
  const fast = `${s.freeFastGuns}/${s.totalFastGuns}`;
  const slow = `${s.freeSlowGuns}/${s.totalSlowGuns}`;
  return {
    marker: `<span>快 ${fast}</span>` + (s.totalSlowGuns ?
      `<span class="slow">慢 ${slow}</span>` : '<span class="absent">无慢充</span>'),
    text: `快充空闲 ${fast} · ` + (s.totalSlowGuns ? `慢充空闲 ${slow}` : "无慢充")
  };
}
function createMap(p, root) {
  const customer = p === car;
  root.append($("#city-map").content.cloneNode(true));
  const frame = $(".map-frame",root), pane = $(".map-window",frame), world = $(".world",pane);
  const pins = $(".pins",pane), card = $(".map-card",frame);
  if (customer) pane.insertAdjacentHTML("beforeend", `<span class="gun-key"><b>绿空闲</b> · <b>橙适中</b> · <b>红拥堵</b>（空闲/总数）</span>
    <div class="route-bar" hidden></div>`);
  const routeBar = $(".route-bar",pane);
  let destination;
  const pattern = $("pattern",world);
  pattern.id = p.name + "-streets";
  $(".blocks",world).setAttribute("fill", "url(#" + pattern.id + ")");
  for (const roads of $$(".streets,.arteries",world)) {
    const border = roads.cloneNode(true);
    border.classList.add("casing");
    roads.before(border);
  }
  let zoom = 1, dx = 0, dy = 0, drag, selected, rows = [], style, preferred;
  let w, h, sx, sy;
  const expanded = () => frame.classList.contains("expanded");
  const projectScreen = ([x,y]) => [w/2 + dx + (x-400)*sx, h/2 + dy + (y-280)*sy];
  function controls() {
    paint($(".map-tools",frame), button("plus","放大") + button("minus","缩小") +
      (expanded() ? "" : button("home","复位") + button("layer","图层") + button("expand","展开")));
    paint($(".map-bottom",frame), expanded() ?
      (customer ? button("locate","定位") : "") + button("home","复位") +
      button("layer","图层") + button("collapse","收起") : "");
    frame.dataset.layer = style;
    $('[data-do="layer"]', frame).title = style === "muted" ? "柔和专注 · 切换至标准日间" : "标准日间 · 切换至柔和专注";
  }
  function detail(s) {
    card.hidden = !s;
    if (!s) return paint(card, "");
    const head = '<div class="between"><h3>' + s.name + '</h3>' + button("dismiss","关闭") + '</div>';
    const faults = s.guns.filter(g => g.status === "fault");
    paint(card, head + aiUI.peakTag(s) + (customer ?
      `<small>${s.address}</small><b>${gunCounts(s).text}</b>
        <div class="between wrap">${priceSummary(s)}${s.guide.isOpen ? "" : s.guide.hours}</div>
        ${button("station","查看场站",s.id,"primary")}` :
      `<div class="row wrap"><b class="health ${s.healthStatus}">${healthLabels[s.healthStatus]}</b>
        ${s.loadPercent == null ? "在充 "+s.chargingGuns+" 枪" :
          `<b>${kw(s.totalLivePowerKw)}</b>负载 ${s.loadPercent}%`} · 待办 ${s.openWorkOrderCount} 单</div>
        <div class="issues">${faults.map(g => '<div>' + g.label + ' · ' + escapeHtml(g.faultReason) + '</div>').join("") ||
          "无故障枪 · 排队 " + s.queueCount + " 车"}</div>
        ${button("diagnose",ent.data.roleView === "merchant" ? "查看站内枪口" : "处理工单",s.id,"primary")}`));
  }
  function routePoints() {
    return [position,...routeBends[destination.id],project(destination)];
  }
  function draw(fit=false) {
    w = pane.clientWidth;
    h = pane.clientHeight;
    if (!w || !h) return;
    const ux = Math.min(w * (customer ? .98 : 1.08), h * 2.1) / 800;
    const uy = Math.min(h, w * 1.16) / 560;
    if (destination && fit === true) {
      const points = routePoints();
      const xs = points.map(pt => pt[0]), ys = points.map(pt => pt[1]);
      const x1 = Math.min(...xs), x2 = Math.max(...xs), y1 = Math.min(...ys), y2 = Math.max(...ys);
      zoom = clamp(Math.min((w-86)/((x2-x1)*ux),(h-130)/((y2-y1)*uy)),.6,4);
      dx = (400-(x1+x2)/2)*ux*zoom;
      dy = (280-(y1+y2)/2)*uy*zoom-10;
    }
    sx = ux * zoom;
    sy = uy * zoom;
    dx = clamp(dx,-365*sx,365*sx);
    // 南侧站点也需要在详情卡上方留出可见区域。
    dy = clamp(dy,-245*sy-card.offsetHeight/2,245*sy);
    const [left,top] = projectScreen([0,0]);
    world.style.transform = `translate(${left}px,${top}px) scale(${sx},${sy})`;
    // 抵消宽高比分别缩放产生的字形变形。
    world.style.setProperty("--label-scale", Math.sqrt(sy/sx));
    world.style.setProperty("--label-height", Math.sqrt(sx/sy));
    const size = Math.min(28, sy / zoom * 49, sx / zoom * 77);
    const pinWidth = customer ? 44 : size, pinHeight = customer ? 34 : size;
    pins.style.setProperty("--pin-width",pinWidth+"px");
    pins.style.setProperty("--dot",pinHeight+"px");
    const items = (destination ? [destination] : rows).map(s => {
      const [x,y] = projectScreen(project(s));
      const active = selected === s.id;
      const closed = customer && s.guide?.isOpen === false;
      const state = customer ? (closed || s.faultGuns === s.totalGuns ? "closed" : s.peakForecast.level) : s.healthStatus;
      const guns = customer && gunCounts(s);
      const count = closed ? (s.guide.mode === "paused" ? "<span>暂停</span><span>营业</span>" :
        "<span>休息中</span><span>" + s.guide.hours.slice(0,5) + " 开</span>") :
        customer ? guns.marker : {fault:s.faultGuns,overload:"高",queuing:"排",normal:"✓"}[state];
      const info = customer ? priceText(s) :
        state === "fault" ? `故障 ${s.faultGuns} 枪` : healthLabels[state] +
          (s.loadPercent == null ? ` · 闲 ${s.freeTotalGuns} 枪` : " " + s.loadPercent + "%");
      const name = shortName(s.id);
      const title = closed ? `${s.name} · 休息中 · ${s.guide.hours}` :
        customer ? `${s.name} · ${guns.text} · 排队 ${s.queueCount} 车 · ${s.currentTimeRange} 电价 · ${info}` : `${s.name} · ${info}`;
      return {s,x,y,active,state,count,info,name,title};
    });
    if (customer && !destination) {
      for (const item of items) {
        if (item.x < 210 && item.y > 0 && item.y < 48) item.y = 48;
      }
      separatePins(items,pinWidth,pinHeight);
    }
    // 气泡优先向留白处展开，避让邻站点和已放置的标签。
    const occupied = items.map(({x,y}) => [x-pinWidth/2,y-pinHeight/2,pinWidth,pinHeight]);
    if (customer) occupied.push([0,0,196,30]);
    const [locX,locY] = projectScreen(position);
    const located = customer && (destination || car.data?.settings.locationGranted);
    if (located) occupied.push([locX-10,locY-10,20,20]);
    const html = items.sort((a,b) => b.active-a.active).map(({s,x,y,active,state,count,info,name,title}) => {
      let label = "";
      if (!destination && (active || (zoom >= 1.35 && x >= 0 && x <= w && y >= 0 && y <= h))) {
        const width = customer ? 160 : 106, height = 39, gap = pinWidth/2+4;
        const sides = [[x+gap,y-20],[x-width-gap,y-20],[x-width/2,y-height-gap],[x-width/2,y+gap]];
        for (const shift of [14,-14,28,-28]) {
          sides.push([x+gap,y-20+shift],[x-width-gap,y-20+shift],
            [x-width/2+shift,y-height-gap],[x-width/2+shift,y+gap]);
        }
        function score([a,b]) {
          let cost = a<2 || a+width>w-2 || b<2 || b+height>h-2 ? 10 : 0;
          for (const [l,t,r,d] of occupied) {
            if (a<l+r+2 && a+width+2>l && b<t+d+2 && b+height+2>t) cost++;
          }
          return cost;
        }
        const [a,b] = sides.find(side => !score(side)) || sides.sort((a,b) => score(a)-score(b))[0];
        if (!customer || !score([a,b])) {
          occupied.push([a,b,width,height]);
          label = `<span class="bubble" style="left:${a-x}px;top:${b-y}px">${name}<small>${info}</small></span>`;
        }
      }
      return `<button class="pin ${state} ${active ? "selected" : ""}" data-do="select" data-value="${s.id}"
        style="left:${x}px;top:${y}px" title="${title}" aria-label="${title}">
        <span class="dot">${count}</span>${label}</button>`;
    }).join("");
    const route = destination ? `<svg class="route-line" aria-label="从我的位置到${destination.name}的示意路线">
      <polyline points="${routePoints().map(projectScreen).join(" ")}"/></svg>` : "";
    paint(pins,route + html + (located ?
      `<i class="location" style="left:${locX}px;top:${locY}px" title="我的位置 · 天河区"></i>` : ""));
  }
  function scale(next,x=w/2,y=h/2) {
    next = clamp(next,destination ? .6 : 1,4);
    dx = x-w/2 - (x-w/2-dx) * next/zoom;
    dy = y-h/2 - (y-h/2-dy) * next/zoom;
    zoom = next;
    draw();
  }
  function center(point) {
    dx = (400-point[0])*sx;
    dy = (280-point[1])*sy - (card.hidden ? 0 : card.offsetHeight/2);
    draw();
  }
  function reset() {
    zoom = 1;
    dx = dy = 0;
    selected = null;
    detail(null);
    draw(true);
  }
  function navigate(s) {
    destination = s;
    routeBar.hidden = !s;
    paint(routeBar,s ? `<div><b>我的位置 → ${shortName(s.id)}</b>
      <small>示意路线 · ${s.distanceKm} km · 约 ${driveTime(s)} 分钟</small></div>
      ${button("endRoute","结束导航")}` : "");
    reset();
  }
  function expand(on) {
    frame.classList.toggle("expanded",on);
    p.root.classList.toggle("map-open",on);
    controls();
    reset();
  }
  function update(list) {
    rows = list;
    if (destination) destination = stations.find(s => s.id === destination.id) || destination;
    if (!list.length && !destination) paint(pins, "");
    const setting = customer ? car.data?.settings.defaultMapStyle : "standard";
    if (preferred !== setting || !style) {
      preferred = setting;
      style = setting || "standard";
      controls();
    }
    if (!list.some(s => s.id === selected)) selected = null;
    detail(list.find(s => s.id === selected));
    draw();
  }
  function action(key,id) {
    switch (key) {
      case "plus": return scale(zoom+.4);
      case "minus": return scale(zoom-.4);
      case "home": return reset();
      case "expand": case "collapse": return expand(key === "expand");
      case "layer":
        style = style === "muted" ? "standard" : "muted";
        controls();
        return toast(p,style === "muted" ? "柔和专注" : "标准日间");
      case "locate":
        if (!car.data?.settings.locationGranted) return toast(car,"请在「我的 → 设置中心」开启位置授权");
        reset();
        scale(1.8);
        return center(position);
      case "dismiss": selected = null; detail(null); return draw();
      case "select": {
        if (destination) return stationSheet(destination.id);
        const s = rows.find(s => s.id === id);
        if (!s) return;
        if (!customer && !expanded()) $("#overview").scrollTop = 0;
        selected = id;
        detail(s);
        center(project(s));
      }
    }
  }
  pane.onwheel = e => {
    e.preventDefault();
    const box = pane.getBoundingClientRect();
    scale(zoom + (e.deltaY < 0 ? .2 : -.2),e.clientX-box.left,e.clientY-box.top);
  };
  pane.onpointerdown = e => {
    if (e.target.closest("button") || !e.isPrimary) return;
    drag = [e.clientX-dx,e.clientY-dy];
    pane.setPointerCapture(e.pointerId);
  };
  pane.onpointermove = e => {
    if (!drag || !e.isPrimary) return;
    dx = e.clientX-drag[0];
    dy = e.clientY-drag[1];
    draw();
  };
  pane.onlostpointercapture = () => drag = null;
  const observer = new ResizeObserver(() => draw(true));
  observer.observe(pane);
  update([]);
  function clearCache() {
    if (customer) navigate(null);
    style = preferred || "standard";
    controls();
    reset();
  }
  return {update,action,expand,reset,clearCache,navigate};
}
car.map = createMap(car,$("#car-map"));
let filter = "all", stations = [], stationSeq = 0, debounce;
async function loadStations() {
  const seq = ++stationSeq;
  const keyword = $("#keyword").value.trim();
  const nearest = filter === "nearest";
  const stationFilter = nearest ? "all" : filter;
  try {
    const [data, all] = await Promise.all([
      api("/api/stations?" + new URLSearchParams({filter: stationFilter, keyword})),
      stationFilter !== "all" || keyword ? api("/api/stations") : null
    ]);
    if (seq !== stationSeq) return;
    $("#sync").textContent = "实时同步";
    stations = (all || data).stations;
    aiUI.recommend();
    car.visible = data.stations;
    car.map.update(car.visible);
    const list = nearest ? [...car.visible].sort((a,b) => a.distanceKm - b.distanceKm) : car.visible;
    paint($("#stations"), list.map(s => `<button class="station card stack" data-do="station" data-value="${s.id}">
      <div><h3>${icon("pin")}${s.name}</h3><small>${s.distanceKm} km · ${s.guide ? openingLabel(s.guide) + " · " : ""}${s.address}</small></div>
      ${priceSummary(s)}
      <div class="row wrap">${aiUI.peakTag(s)}<small>${gunCounts(s).text}</small>
      <small>${s.parkingRule}</small><span class="station-more">详情 ${icon("arrow")}</span></div></button>`).join("") || empty("未找到场站"));
    if (car.dialog === "station" && !car.busy) stationSheet(car.stationId, true);
    if (car.dialog === "guide") {
      const s = stations.find(s => s.id === car.stationId);
      if (s?.guide?.version !== car.guideVersion) stationGuide(car.stationId,car.photoIndex);
    }
    if (car.dialog === "reviews") {
      const list = $("#reviews");
      const s = stations.find(s => s.id === list.dataset.id);
      refreshReviewList(list,s?.guide?.reviewVersion);
    }
    if (car.dialog === "confirm" && !car.busy) refreshGunPrice();
  } catch {
    if (seq === stationSeq) $("#sync").textContent = "连接中断";
  }
}
$("#keyword").oninput = () => {
  ++stationSeq;
  clearTimeout(debounce);
  debounce = setTimeout(loadStations, 220);
};
$("#filters").onclick = e => {
  const choice = e.target.closest("button");
  if (!choice) return;
  filter = choice.dataset.filter;
  for (const b of $$("#filters button")) {
    b.classList.toggle("on", b === choice);
    b.setAttribute("aria-pressed", b === choice);
  }
  loadStations();
};
const statusName = {charging: "在充", fault: "故障", idle: "空闲"};
const stateTag = g => tag(statusName[g.status], {charging:"blue",fault:"red"}[g.status]);
function openingLabel(g) {
  const status = g.mode === "paused" ? "暂停营业" : !g.isOpen ? "休息中" : g.hours.startsWith("24") ? "24 小时营业" : "营业中";
  return `<b class="${g.isOpen ? "mint" : "orange"}">${status}</b>`;
}
const goBack = (action, value) => button(action,icon("back")+"返回",value,"sheet-back");
const photoNames = ["场站入口","充电车位","充电设备"];
const photoSlots = ["entrance","bays","equipment"];
function stationPhoto(g, index) {
  const src = g.photos?.[photoSlots[index]];
  if (src) return `<img class="station-photo" alt="${photoNames[index]}" src="${escapeHtml(src)}">`;
  // 离线相册按行区分地库、光伏棚和交通枢纽，按列区分视角。
  const row = {garage:0, solar:1, hub:2}[g.scene];
  return `<span class="station-photo" role="img" aria-label="${photoNames[index]}示意图"
    style="--photo-x:${index*50}%;--photo-y:${row*50}%"></span>`;
}
function stationLinks(s) {
  const g = s.guide;
  if (!g) return '<small>新版场站资料需重启演示服务后查看</small>';
  return `<div class="between hours"><span>${icon("clock")} ${g.hours} ${g.mode === "daily" ? openingLabel(g) : ""}</span><small>营业时间${g.published ? "" : " · 演示"}</small></div>
    <div class="guide-links">
      <button data-do="guide" data-value="${s.id}">${stationPhoto(g,firstPhoto(g))}
        <span>实景与设施<small>入口、车位等</small></span>${icon("arrow")}</button>
      <button data-do="reviews" data-value="${s.id}"><span>车主评价<small><b class="stars">★ ${g.rating.toFixed(1)}</b> · ${g.reviewCount} 条</small></span>${icon("arrow")}</button>
    </div>`;
}
function firstPhoto(g) {
  return Math.max(0,photoSlots.findIndex(key => g.photos?.[key]));
}
function stationGuide(id, index) {
  const s = stations.find(item => item.id === id);
  if (!s?.guide) return;
  const g = s.guide;
  index ??= firstPhoto(g);
  car.stationId = id;
  car.photoIndex = index;
  car.guideVersion = g.version;
  sheet(car,"guide","场站实景与设施",`<div class="stack guide-page">
    <div><h3>${s.name}</h3><small>${s.address}</small></div>
    <div class="gallery">${stationPhoto(g,index)}<span>${g.photos?.[photoSlots[index]] ? "场站实景" : "AI 示意图"}</span></div>
    <div class="segment gallery-nav">${photoNames.map((label,i) =>
      `<button data-do="photo" data-value="${i}" aria-pressed="${i===index}" class="${i===index?"on":""}">${label}</button>`).join("")}</div>
    <div class="access-note">${icon("pin")} ${escapeHtml(g.entrance)}</div>
    ${line("营业时间",g.hours)}${line("停车规则",s.parkingRule)}
    <h4>配套设施</h4><div class="row wrap">${g.facilities.map(f => tag(escapeHtml(f),"blue")).join("") || "<small>暂无配套设施信息</small>"}</div>
    <small>${g.published ? "场站资料由运营方提供，请以现场为准。" : "图片及场站资料仅供演示，请以现场为准。"}</small>
    ${button("station","返回场站详情",id,"primary")}
  </div>`,goBack("station",id));
}
function reviewCard(r, action = "") {
  return `<article class="item"><div class="between"><b class="stars" aria-label="${r.rating} 星">${"★".repeat(r.rating)}${"☆".repeat(5-r.rating)}</b>
    <small>${r.sample ? "示例评价" : "匿名车主 · " + r.createdAt.slice(0,10)}</small></div>
    ${r.comment ? `<div class="review-text">${escapeHtml(r.comment)}</div>` : "<small>仅评分</small>"}
    ${(r.replies || []).map(reply => `<div class="official-reply">
      <div class="between"><b>${reply.role === "merchant" ? "商家回复" : "平台回复"}</b><small>${reply.updatedAt.slice(0,16)}</small></div>
      <div class="review-text">${escapeHtml(reply.text)}</div></div>`).join("")}${action}</article>`;
}
function stationReviews(id, back = goBack("station",id)) {
  const s = stations.find(item => item.id === id);
  const eligible = car.data?.orders.find(o => o.stationId === id && o.status === "completed" && !o.review);
  sheet(car,"reviews","车主评价",`<div class="stack"><h3>${s.name}</h3>
    ${eligible ? button("rate","评价最近一次充电",eligible.orderId,"primary") :
      "<small>每笔订单结算后，可在充电账单中匿名评价一次。</small>"}
    <div id="reviews" data-id="${id}">正在读取评价…</div></div>`,back);
  refreshReviewList($("#reviews"));
}
async function refreshReviewList(list, version) {
  if (!list || list.loading || (list.result && list.result.version === version)) return;
  const manage = list.id === "managed-reviews";
  list.loading = true;
  try {
    const path = (manage ? enterprise : "/api") + "/stations/"+list.dataset.id+"/reviews";
    const result = await api(path,manage ? ent.token : "");
    if (!list.isConnected) return;
    list.result = result;
    if (manage) return renderManagedReviews(list);
    paint(list,`<div class="score"><b>★ ${result.rating.toFixed(1)}</b> · ${result.reviews.length} 条评价</div>` +
      result.reviews.map(r => reviewCard(r)).join(""));
  } catch (error) {
    if (list.isConnected) {
      list.result = null;
      if (manage && error.status === 401) return showError(ent,error);
      paint(list,button("refreshReviews","读取失败，点击重试"));
    }
  } finally {
    list.loading = false;
  }
}
function rateOrder(o) {
  const back = car.dialog === "reviews" ? goBack("reviews",o.stationId) :
    car.dialog === "receipt" ? goBack("receipt",o.orderId) :
    car.dialog === "report" ? goBack("report","resume") : "";
  sheet(car,"rate","评价场站",`<form data-form="rate" data-id="${o.orderId}" data-origin="${car.dialog || "mine"}" class="stack">
    <div><h3>${o.stationName}</h3><small>${o.endedAt} · ${o.gunLabel}</small></div>
    <fieldset class="rating"><legend>本次充电体验如何？</legend>
      ${["很不满意","不满意","一般","满意","非常满意"].map((t,i) =>
        `<label><input type="radio" name="rating" value="${i+1}" required><span>★</span>${t}</label>`).join("")}
    </fieldset>
    <label>体验分享（选填）<textarea name="comment" maxlength="200" rows="4" placeholder="入口好找吗？车位、设备和服务怎么样？"></textarea></label>
    <small>评价将匿名公开，请勿填写手机号、车牌等个人信息。</small>
    <button class="primary">${icon("star")}提交评价</button>
  </form>`,back);
}
function tariffTable(price) {
  return `<table class="tariff-table" aria-label="${price.chargeType === "slow" ? "慢充" : "快充"}分时计价（元/度）">
    <thead><tr><th>时段</th><th>广州时间</th><th>电费</th><th>服务费</th><th>合计</th></tr></thead>
    <tbody>${price.priceSchedule.map(row => `<tr class="${row.isCurrent ? "current" : ""}">
      <td>${row.period}${row.isCurrent ? "<b>当前</b>" : ""}</td>
      <td>${row.timeRange.split(/\s+\/\s+|\s+/).map(t => `<span>${t}</span>`).join("")}</td>
      <td>${row.elecPrice.toFixed(2)}</td><td>${row.servicePrice.toFixed(2)}</td>
      <td>${row.totalPrice.toFixed(2)}</td></tr>`).join("")}</tbody>
  </table>`;
}
function liveTariff(prices, selected) {
  const current = prices.find(p => p.chargeType === selected) || prices[0];
  const choices = prices.map(p => {
    const fast = p.chargeType === "fast";
    const power = p.powerKw + " kW";
    const title = prices.length === 1 ? power + (fast ? " 直流快充" : " 交流慢充") :
      (fast ? "快充 " : "慢充 ") + power;
    const content = `<span>${icon(fast ? "bolt" : "plug")}${title}</span>
      <strong>${money(p.totalPrice)}<small>/度</small></strong>
      <span class="price-parts"><span>电费 ${money(p.elecPrice)}</span><span>服务费 ${money(p.servicePrice)}</span></span>`;
    return prices.length === 1 ? `<div class="rate">${content}</div>` :
      `<button type="button" class="rate" data-do="tariff" data-value="${p.chargeType}"
        aria-pressed="${p === current}">${content}</button>`;
  }).join("");
  return `<section class="tariff">
    <div class="between wrap"><b>${icon("clock")} 当前${current.periodLabel} · ${current.currentTimeRange}</b><small>广州时间</small></div>
    <div class="rate-options">${choices}</div>
    <div class="between"><b>${current.chargeType === "fast" ? "快充" : "慢充"}分时计价</b><small>元/度</small></div>
    ${tariffTable(current)}
  </section>`;
}
function navigationSheet(s) {
  const url = `https://uri.amap.com/marker?position=${s.lng},${s.lat}&name=${encodeURIComponent(s.name)}`;
  sheet(car,"navigation","导航与入场指引",`<div class="stack navigation">
    <div><h3>${s.name}</h3><small>${s.address}</small></div>
    <div class="between"><b>${icon("clock")} ${s.distanceKm} km · 驾车约 ${driveTime(s)} 分钟</b>${openingLabel(s.guide)}</div>
    <div class="ai-note"><b>${icon("pin")} 入口路线</b><div>${escapeHtml(s.guide.entrance)}</div></div>
    <div>${icon("parking")} ${s.parkingRule}</div>
    ${button("route","在站内地图查看路线",s.id,"primary")}
    <small>从天河模拟位置出发，按时速 30 公里估算。实际驾车请以地图导航为准。</small>
    <a href="${url}" target="_blank" rel="noopener">${icon("map")} 高德地图导航</a>
    ${button("copyEntrance","复制地址与入口",s.id)}</div>`,goBack("station",s.id));
}
async function copyEntrance(s) {
  const text = `${s.name}\n${s.address}\n入口指引 · ${s.guide.entrance}`;
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    if (car.dialog !== "navigation" || car.stationId !== s.id) return;
    const field = document.createElement("textarea");
    field.value = text;
    $(".navigation",car.root).append(field);
    field.select();
    let copied = false;
    try { copied = document.execCommand("copy"); } catch {}
    if (!copied) return toast(car,"浏览器未允许复制，请长按选中文本复制");
    field.remove();
  }
  toast(car,"已复制地址与入口");
}
function stationSheet(id, refresh = false) {
  const s = stations.find(item => item.id === id);
  if (!s) return;
  car.stationId = id;
  if (!refresh) {
    car.tariffType = "fast";
    sheet(car, "station", s.name, '<div id="station-detail" class="stack"></div>');
  }
  const details = $("#station-detail");
  const own = car.data?.activeQueue?.stationId === id;
  const closed = s.guide?.isOpen === false;
  paint(details, `<div class="between station-address"><small>${s.distanceKm} km · ${s.address}</small>
      ${button("navigate","导航到这里",id,"primary")}</div>
    ${aiUI.diversion(s)}
    ${liveTariff([s.fastPricing,s.slowPricing].filter(Boolean), car.tariffType)}
    ${stationLinks(s)}
    <div class="between"><h4>${icon("plug")} 站内枪口</h4>${tag(s.parkingRule, "blue")}</div>
    ${closed ? '<b class="notice">当前未营业，开放后可选枪或排队</b>' : ""}
    ${(!closed && !s.freeTotalGuns) || own ? `<div class="stack notice">
      ${line("预计等候", s.estimatedWaitMinutes + " 分钟")}
      <div class="row wrap">${s.queueVehicles.map(v => tag(escapeHtml(v),"gold")).join("")}</div>
      ${button(own ? "cancel" : "join", own ? "取消排队" : "取号排队", id, "primary")}</div>` : ""}
    ${s.guns.map(g => `<div class="between wrap item gun-choice"><div><b>${g.label} · ${g.powerKw} kW</b>
      <small>${g.gunCode}</small><b class="mint">${g.type === "fast" ? "快充" : "慢充"} ${money(g.totalPrice)}/度</b></div>
      <div class="row">${closed ? tag("休息中","gold") : g.status === "idle" ? button("fault","报修",g.gunId) + button("identify","选枪",g.gunCode,"primary") :
        g.status === "charging" ? tag(kw(g.livePowerKw) + " · " + g.currentSoc + "%","blue") :
          tag(escapeHtml(g.faultReason) || "故障", "red")}</div></div>`).join("")}
      <small>${s.merchantName}</small>`);
}

let stream, cameraSeq = 0;
function stopCamera() {
  ++cameraSeq;
  stream?.getTracks().forEach(track => track.stop());
  stream = null;
}
async function preview() {
  if (!window.BarcodeDetector || !navigator.mediaDevices) return;
  const seq = cameraSeq;
  try {
    const detector = new BarcodeDetector({formats: ["qr_code"]});
    const video = $("#camera");
    const local = await navigator.mediaDevices.getUserMedia({video: {facingMode: "environment"}});
    if (seq !== cameraSeq) return local.getTracks().forEach(track => track.stop());
    stream = local;
    video.srcObject = stream;
    await video.play();
    while (seq === cameraSeq) {
      const [code] = await detector.detect(video);
      if (seq !== cameraSeq) break;
      if (code) return identify(code.rawValue);
      await new Promise(resolve => setTimeout(resolve, 350));
    }
  } catch {
    if (seq === cameraSeq) stopCamera();
  }
}
function scanner() {
  const guns = stations.flatMap(s => s.guns);
  const demos = [["空闲快充","idle","fast"],["空闲慢充","idle","slow"],["在充","charging"],["故障","fault"]];
  sheet(car, "scan", "扫码充电", `<div class="stack">
    <div class="scanner">${icon("qr")}<video id="camera" muted playsinline></video><i></i></div>
    <form data-form="code" class="row"><input aria-label="枪口编号" name="code" placeholder="输入 10 位枪口编号" inputmode="numeric" pattern="[0-9]{10}" maxlength="10" required><button class="primary">${icon("scan")}识别</button></form>
    <h4>模拟桩二维码</h4><div class="demo-grid">${demos.map(([name,status,type]) => {
      const g = guns.find(g => g.status === status && (!type || type === g.type));
      return g ? button("identify", `${icon("qr")}<span>${name}<small>${g.gunCode}</small></span>`, g.gunCode, "row " + status) : "";
    }).join("")}</div></div>`);
  preview();
}
function identify(code) {
  exclusive(car, async current => {
    stopCamera();
    const result = await api("/api/scan?" + new URLSearchParams({code}));
    if (current()) confirmGun(result);
  });
}
function refreshGunPrice() {
  const panel = $("#gun-price");
  if (!panel) return;
  const station = stations.find(s => s.id === panel.dataset.station);
  const gun = station?.guns.find(g => g.gunId === panel.dataset.gun);
  if (!gun) return;
  const price = station[gun.type + "Pricing"];
  paint(panel,liveTariff([price]));
  const form = $('#customer [data-form="start"]');
  if (!form) return;
  // 保留车主确认过的拆分价。变价后需要主动重新识别，不能静默接受新单价。
  const changed = price.elecPrice !== Number(form.elements.expectedElecPrice.value) ||
    price.servicePrice !== Number(form.elements.expectedServicePrice.value);
  if (!station.guide.isOpen || changed) {
    form.outerHTML = !station.guide.isOpen ? closedStation(station.guide.hours) :
      button("identify","价格已变更，重新确认",gun.gunCode,"primary");
  }
}
function closedStation(hours) {
  return `<b class="notice">当前未营业 · ${hours}</b>${button("find","查找其他场站","","primary")}`;
}
function confirmGun(s) {
  const g = s.gun, wallet = car.data?.wallet, settings = car.data?.settings;
  const mode = settings?.defaultPayMode || "wallet";
  const needPwd = Boolean(wallet && settings && settings.passwordlessPay === false);
  sheet(car, "confirm", "确认枪口", `<div class="stack">
    <div class="between"><h3>${s.stationName}</h3>${stateTag(g)}</div>
    <small>${g.label} · ${g.gunCode} · ${s.parkingRule}</small>
    <div id="gun-price" data-station="${s.stationId}" data-gun="${g.gunId}">
      ${liveTariff([{...s, chargeType:g.type, powerKw:g.powerKw}])}</div>
    ${s.isOpen === false ? closedStation(s.hours) : g.status !== "idle" ? `<b>${g.status === "fault" ? escapeHtml(g.faultReason) : kw(g.livePowerKw) + " · SOC " + g.currentSoc + "%"}</b>
      ${button("scan","重新扫码","","primary")}` : wallet ? `
      <form data-form="start" class="stack">
        <input type="hidden" name="stationId" value="${s.stationId}"><input type="hidden" name="gunId" value="${g.gunId}"><input type="hidden" name="expectedTotalPrice" value="${s.totalPrice}"><input type="hidden" name="expectedElecPrice" value="${s.elecPrice}"><input type="hidden" name="expectedServicePrice" value="${s.servicePrice}">
        <label class="choice"><input type="radio" name="payMode" value="wallet" ${mode === "wallet" ? "checked" : ""}>钱包余额支付 <b>${money(wallet.balance)}</b></label>
        <label class="choice"><input type="radio" name="payMode" value="prepay" ${mode === "prepay" ? "checked" : ""}>单次预付 <b>¥50</b></label>
        ${needPwd ? `<label id="pay-pwd-box" ${mode !== "wallet" ? "hidden" : ""}>支付密码验证（已关闭免密支付）<input type="password" name="payPassword" placeholder="请输入登录密码确认扣款" autocomplete="current-password" ${mode === "wallet" ? "required" : ""}></label>` : ""}
        <button class="primary">${icon("bolt")}启动充电</button>
      </form>` : button("loginGun","登录并继续",g.gunCode,"primary")}
    </div>`);
  if (needPwd) {
    $$('input[name="payMode"]', $(".sheet", car.root)).forEach(r => r.onchange = () => {
      const box = $("#pay-pwd-box"), inp = $('input[name="payPassword"]', box);
      const useWallet = r.value === "wallet" && r.checked;
      box.hidden = !useWallet;
      inp.required = useWallet;
      if (!useWallet) inp.value = "";
    });
  }
}


function customerTab(tab) {
  car.map.expand(false);
  close(car);
  car.tab = tab;
  $("#page-title").textContent = {find:"找桩", active:"充电", mine:"我的"}[tab];
  for (const id of ["find","active","mine"]) $("#" + id).hidden = id !== tab;
  $$(".bottom button").forEach(b => b.classList.toggle("on", b.dataset.do === tab));
  $("#mobile-body").scrollTop = 0;
  renderCustomer();
}
function account(resume = "") {
  sheet(car, "account", "车主登录", `<div class="stack">
    <div class="demo-grid">${shortcuts(car)}</div>
    <form data-form="login" class="stack" data-resume="${resume}">
      <input name="username" aria-label="手机号" autocomplete="username" value="13800138821" required>
      <input name="password" aria-label="密码" autocomplete="current-password" type="password" value="123456" required>
      <button class="primary">${icon("user")}登录</button>
    </form>${car.user ? button("logout","退出登录","","danger") : ""}</div>`);
}
function renderCustomer() {
  const d = car.data, order = d?.activeOrder, q = d?.activeQueue;
  aiUI.recommend();
  car.map.update(car.visible || []);
  $("#account").innerHTML = icon(d?.profile?.avatar || "user") + (d ? escapeHtml(car.user.displayName) + " · " + escapeHtml(d.settings.plateNumber) : "车主登录");
  $("#sticky").hidden = (!order && !q) || car.tab === "active";
  $("#sticky").innerHTML = order ? icon("bolt") + `充电中 · SOC ${order.currentSoc}% · ${kw(order.livePowerKw)}   ›` :
    q ? icon("pin") + `排队 ${q.queueNo} · 前方 ${q.aheadCount} 车   ›` : "";
  if (!d) {
    const prompt = empty(button("account","车主登录","","primary"));
    $("#active").innerHTML = prompt;
    paint($("#mine"), prompt);
    return;
  }
  renderActive(order, q);
  const {settings: s, wallet, orders, profile} = d;
  const month = chargingReport(orders,d.today?.slice(0,7));
  const bills = orders.filter(o => o.status === "completed").slice(0,2);
  const html = `<div class="stack">
    <button class="between profile" data-do="profile"><span class="row"><i>${icon(profile?.avatar || "user")}</i><span>
      <b>${escapeHtml(car.user.displayName)}</b><small>${escapeHtml(s.plateNumber)} · ${escapeHtml(s.vehicleModel)}</small>
    </span></span><span>个人资料 ${icon("arrow")}</span></button>
    <div class="wallet stack">
      <div class="between"><div class="row">${icon("wallet")}钱包余额</div>${button("transactions","收支流水 ›")}</div>
      <strong>${money(wallet.balance)}</strong>
      <div class="row">${[50,100,200].map(n => button("topup","充 ¥" + n,n)).join("")}</div>
    </div>
    <section class="card month-card">
      <button data-do="report" class="month-link">
        <b>${icon("energy")}充电统计与账单 ${icon("arrow")}</b>
        <span class="month-stats"><span>本月电量（度）<b>${month.kwh.toFixed(2)}</b></span>
        <span>本月实付<b>${money(month.paid)}</b></span><span>充电次数<b>${month.bills.length}</b></span></span>
      </button>
      <button class="annual-link" data-do="report" data-value="year">年度报告 ${icon("arrow")}</button>
    </section>
    ${aiUI.habitCard(d.habitProfile)}
    <button data-do="settings" class="card between"><b>${icon("settings")} 设置中心</b><span>车辆、支付与安全 ›</span></button>
    <div class="between"><h3>最近账单</h3>${button("report","全部账单","all","text-link")}</div>
    ${bills.map(billButton).join("") || '<small>订单结算后，可在这里查看明细并评价场站。</small>'}
    ${button("account","切换账号 / 退出","","text-link")}
    </div>`;
  paint($("#mine"), html);
  if (car.dialog === "report") renderReport();
  if (car.dialog === "receipt") {
    const area = $("#bill-review");
    const bill = orders.find(o => o.orderId === area.dataset.id);
    if (bill) paint(area,billReview(bill));
  }
}
function profileSheet() {
  const p = car.data.profile;
  if (!p) return toast(car,"请重启新版演示服务后编辑资料");
  const phone = car.user.username.replace(/^(\d{3})\d{4}(\d{4})$/,"$1****$2");
  sheet(car,"profile","个人资料",`<form data-form="profile" class="stack preferences">
    <fieldset class="avatars"><legend>选择头像</legend>
      ${Object.entries({user:"车主",bolt:"闪电",battery:"电池",plug:"充电枪"}).map(([key,name]) =>
        `<label><input type="radio" name="avatar" aria-label="${name}" value="${key}" ${key === p.avatar ? "checked" : ""}><i>${icon(key)}</i></label>`).join("")}
    </fieldset>
    <label>昵称<input name="displayName" required maxlength="16" value="${escapeHtml(p.displayName)}"></label>
    ${line("登录手机号",escapeHtml(phone))}
    <label>联系邮箱（选填）<input name="email" type="email" maxlength="120" value="${escapeHtml(p.email)}" placeholder="用于联系，不影响开票邮箱"></label>
    <small>车牌、车型和电池容量可在「设置中心」修改。</small>
    <button class="primary">${icon("check")}保存资料</button></form>`);
}
function billButton(o) {
  return `<div class="card bill-row">
    <button data-do="receipt" data-value="${o.orderId}" class="between bill-link">
      <span><b>${o.stationName}</b><small>${o.endedAt.slice(0,16)} · ${o.kwh.toFixed(2)} 度</small></span>
      <span><b>${money(o.actualAmount)} ›</b><small>${o.review ? "已评价" : ""}</small></span></button>
    ${o.review ? "" : `<button class="rate-link" data-do="rate" data-value="${o.orderId}">去评价</button>`}
    </div>`;
}
function openReport(period) {
  const today = car.data.today || new Date().toLocaleDateString("sv-SE");
  car.report = period === "all" ? "" : period === "year" ? today.slice(0,4) :
    period === "resume" ? car.report : period || today.slice(0,7);
  sheet(car,"report","充电统计与账单",'<div id="charge-report" class="stack"></div>');
  renderReport();
}
function renderReport() {
  const {orders,today} = car.data;
  const period = car.report;
  const month = period.length === 7, year = period.length === 4;
  const r = chargingReport(orders,period);
  const root = $("#charge-report");
  const dates = new Set([period, (today || period).slice(0,period.length)]);
  if (period) for (const o of orders) {
    if (o.status === "completed") dates.add(o.endedAt.slice(0,period.length));
  }
  const tabs = [["月度账单",month,year && r.groups.length ? r.groups[0].key : ""],
    ["年度报告",year,month ? period.slice(0,4) : "year"],["全部历史",!period,"all"]];
  const peak = Math.max(1,...r.groups.map(g => g.units));
  const rows = r.groups.map(g => {
    const label = month ? g.key.slice(5) : g.key;
    const content = `<span>${label}</span><i><i style="width:${g.units/peak*100}%"></i></i>
      <b>${(g.units/100).toFixed(2)} 度</b><span>${money(g.cents/100)}</span>`;
    return month ? `<div class="usage-row">${content}</div>` :
      `<button class="usage-row" data-do="report" data-value="${g.key}">${content}</button>`;
  }).join("");
  paint(root,`${month && period === today.slice(0,7) ? aiUI.monthly(car.data.monthlyAiInsight) : ""}
    <div class="segment report-nav">${tabs.map(([name,active,value]) =>
    `<button data-do="report" data-value="${active ? "resume" : value}" class="${active ? "on" : ""}" aria-pressed="${active}">${name}</button>`).join("")}</div>
    ${period ? `<select aria-label="选择${month ? "月份" : "年份"}" id="period-picker">
      ${[...dates].sort().reverse().map(k => `<option value="${k}" ${k===period ? "selected" : ""}>${k.replace("-"," 年 ")} ${month ? "月" : "年"}</option>`).join("")}</select>` : ""}
    <section class="usage-summary"><div class="between">实付金额<b>${money(r.paid)}</b></div>
      ${line("充电电量",r.kwh.toFixed(2)+" 度")}${line("充电次数",r.bills.length+" 次")}
      <div class="between expense"><span>电费 ${money(r.electricity)}</span><span>服务费 ${money(r.service)}</span></div></section>
    <small>按结算时间统计，不含充值、未结算订单和已退金额。</small>
    ${r.bills.length ? `<div class="stack usage-details">
      ${line("平均每次充电",r.average.toFixed(2)+" 度")}
      ${line("常去场站",r.favorite[0]+" · "+r.favorite[1]+" 次")}</div>
      <div class="between"><h4>${month?"每日":"每月"}用电与实付</h4>${month ? "" : "<small>点击月份查看账单</small>"}</div>
      <div>${rows}</div><div class="between"><h4>订单明细</h4>${button("exportBill","导出账单","","text-link")}</div>
      ${r.bills.map(billButton).join("")}` : empty("本期暂无已结算的充电订单") + button("find","去找桩")}
    `);
  if (period) $("#period-picker").onchange = e => openReport(e.target.value);
}
function exportBill() {
  const {bills} = chargingReport(car.data.orders,car.report);
  const rows = [["结算时间","场站","枪口","电量（度）","电费（元）","服务费（元）","实付（元）","退差（元）","订单号"],
    ...bills.map(o => [o.endedAt,o.stationName,o.gunLabel,o.kwh,o.elecFee,o.serviceFee,o.actualAmount,o.refundAmount,o.orderId])];
  const csv = rows.map(row => row.map(v => '"' + String(v).replaceAll('"','""') + '"').join(",")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\uFEFF",csv],{type:"text/csv;charset=utf-8"}));
  link.download = "穗开充电账单-" + (car.report || "全部历史") + ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),10000);
}
function renderActive(o, q) {
  const area = $("#active");
  if (!o) {
    area.innerHTML = q ? `<div class="card ticket stack">
      <h3>${q.stationName}</h3><strong>${q.queueNo}</strong><b>${escapeHtml(q.plateNumber)}</b>
      ${line("前方 " + q.aheadCount + " 车", "预计 " + q.estimatedWaitMinutes + " 分钟")}
      ${button("station","查看场站",q.stationId,"primary")}${button("cancel","取消排队",q.stationId)}</div>` :
      empty(`${icon("battery")}<h3>暂无充电或排队</h3>${button("scan","扫码充电","","primary")}`);
    return;
  }
  if ($(".charge", area)?.dataset.id !== o.orderId) {
    area.innerHTML = `<div class="card charge stack" data-id="${o.orderId}">
      <div class="between"><div><h3>${o.stationName}</h3><small>${o.gunLabel} · ${escapeHtml(o.plateNumber)}</small></div>${tag("充电中")}</div>
      <div class="battery"><div class="level"></div><i></i><strong id="soc"></strong></div>
      <div id="target"></div>
      <div id="telemetry"></div>
      ${button("stop", "结束充电并结算", o.orderId, "danger")}</div>`;
  }
  $(".level").style.width = o.currentSoc + "%";
  $(".battery i").style.left = o.targetSoc + "%";
  $(".battery i").hidden = !o.autoStopOnTargetSoc;
  $("#soc").textContent = `SOC ${o.currentSoc.toFixed(1)}%`;
  $("#target").textContent = (o.autoStopOnTargetSoc ? "目标 " + o.targetSoc + "% · " : "") + "预计剩余 " + o.estimatedRemainingMinutes + " 分钟";
  $("#telemetry").innerHTML = `<div class="watts">${icon("bolt")} ${kw(o.livePowerKw)}</div>
    <div class="electrical">${o.voltageV.toFixed(1)} V　${o.currentA.toFixed(1)} A</div>
    <div class="demo-grid"><div>已充电量<b>${o.kwh.toFixed(2)} 度</b></div><div>实时金额<b>${money(o.currentAmount)}</b></div></div>
    ${line("电费 ＋ 服务费", money(o.elecFee) + " ＋ " + money(o.serviceFee))}
    ${line(o.payMode === "wallet" ? "钱包冻结" : "单次预付", money(o.prepayAmount))}
    ${line("预计退差", money(o.prepayAmount - o.currentAmount))}`;
}
function billReview(o) {
  return o.review ? '<h4>我的评价</h4>'+reviewCard(o.review) : button("rate","评价场站",o.orderId);
}
function receipt(o) {
  const fromReport = car.dialog === "report" || (["rate","reviews"].includes(car.dialog) && car.receiptFromReport);
  car.receiptFromReport = fromReport;
  sheet(car, "receipt", "结算与退差凭证", `<div class="stack bill">
    <strong>${money(o.actualAmount)}</strong>
    ${line(o.stationName, o.gunLabel)}
    ${line(o.endedAt, o.kwh.toFixed(2) + " 度")}
    ${line("电费 · " + money(o.elecPrice) + "/度", money(o.elecFee))}
    ${line("服务费 · " + money(o.servicePrice) + "/度", money(o.serviceFee))}
    ${line(o.payMode === "wallet" ? "钱包冻结" : "单次预付", money(o.prepayAmount))}
    <div class="notice">${line(o.payMode === "wallet" ? "退回钱包" : "原路退回", money(o.refundAmount))}</div>
    <small>订单 ${o.orderId}</small>
    <div class="stack" id="bill-review" data-id="${o.orderId}">${billReview(o)}</div>
    ${button("close","完成","","primary")}</div>`,fromReport ? goBack("report","resume") : "");
}
function transactions() {
  sheet(car, "transactions", "钱包收支", car.data.wallet.transactions.map(t =>
    `<div class="between item"><div><b>${t.title}</b><small>${t.createdAt}</small></div><div>
    <b class="${t.direction === "in" ? "mint" : ""}">${t.direction === "in" ? "+" : "−"}${money(t.amount)}</b>
    <small>余额 ${money(t.balanceAfter)}</small></div></div>`).join("") || empty("暂无流水"));
}
function settings() {
  const s = car.data.settings;
  const toggle = (key,text) => `<label class="between">${text}<input name="${key}" type="checkbox" ${s[key] ? "checked" : ""}></label>`;
  const field = (key,text,attrs="") => `<label>${text}<input name="${key}" value="${escapeHtml(s[key])}" ${attrs}></label>`;
  sheet(car, "settings", "设置中心", `<form data-form="settings" class="stack preferences">
    <section class="stack"><h4>${icon("battery")}车辆与充电偏好</h4>
    ${field("plateNumber","车牌",car.data.activeQueue ? "readonly" : "required")}
    ${field("vehicleModel","车型","required")}
    ${field("batteryCapacityKwh","电池容量 (kWh)",'type="number" step="any" min="20" max="200" required')}
    ${toggle("autoStopOnTargetSoc","达到目标自动停充")}
    <label>目标电量 <b class="mint" id="goal">${s.targetSoc}%</b>
      <input name="targetSoc" type="range" min="50" max="100" value="${s.targetSoc}"></label></section>
    <section class="stack"><h4>${icon("bell")}通知提醒</h4>
    ${toggle("notifyOnQueue","排队提醒")}${toggle("notifyOnChargeDone","充满提醒")}${toggle("notifyOnPromo","优惠提醒")}</section>
    <section class="stack"><h4>${icon("wallet")}支付与发票</h4>
    <label>默认支付方式<select name="defaultPayMode">
      <option value="wallet">钱包余额支付</option><option value="prepay" ${s.defaultPayMode === "prepay" ? "selected" : ""}>单次预付 ¥50</option>
    </select></label>
    ${toggle("passwordlessPay","免密支付（模拟）")}
    ${field("invoiceTitle","发票抬头",'maxlength="64" required')}
    ${field("invoiceTaxNo","税号",'maxlength="32"')}${field("invoiceEmail","发票邮箱",'inputmode="email"')}</section>
    <section class="stack"><h4>${icon("lock")}账号与安全</h4>
      ${button("password","修改密码")}${button("devices","登录设备管理")}${button("logout","退出登录","","danger")}
    </section>
    <section class="stack"><h4>${icon("layer")}隐私与通用</h4>
      ${toggle("locationGranted","位置授权")}
      <label>地图默认图层<select name="defaultMapStyle">
        <option value="standard">标准日间</option><option value="muted" ${s.defaultMapStyle === "muted" ? "selected" : ""}>柔和专注</option>
      </select></label>
      ${button("clear","清除本地缓存")}${line("关于穗开充电","V4")}
    </section>
    <button class="primary">${icon("check")}保存设置</button></form>
    <div id="security" hidden></div>`);
  $('[name="targetSoc"]').oninput = e => $("#goal").textContent = e.target.value + "%";
}
function security(html) {
  const area = $("#security");
  const back = !html;
  if (!back && area.hidden) car.settingsScroll = $(".sheet",car.root).scrollTop;
  $(".preferences").hidden = !back;
  area.hidden = back;
  area.innerHTML = back ? "" : `<div class="stack">${button("back","返回设置")}${html}</div>`;
  $(".sheet",car.root).scrollTop = back ? car.settingsScroll : 0;
}
function passwordForm() {
  return `<form class="stack" data-form="password">
    <label>旧密码<input type="password" name="oldPassword" autocomplete="current-password" required></label>
    <label>新密码<input type="password" name="newPassword" autocomplete="new-password" placeholder="6 至 32 位" required></label>
    <button class="primary">${icon("check")}确认修改</button></form>`;
}
function devices(p, id) {
  exclusive(p,async current => {
    const token = p.token;
    if (id) await api("/api/auth/sessions/"+id+"/revoke",token,{});
    const {sessions} = await api("/api/auth/sessions",token);
    if (!current() || token !== p.token) return;
    const list = sessions.map(s =>
      `<div class="item between"><div><b>${escapeHtml(s.device)}</b><small>${s.location} · ${s.loginAt}</small></div>
        ${s.current ? tag("当前设备") : button("revoke","下线",s.sessionId,"danger")}</div>`).join("");
    if (p === car) security("<h3>登录设备管理</h3>" + list);
    else enterpriseSubpage("登录设备管理", list);
    if (id) toast(p,"已下线设备");
  });
}

function overview(d) {
  const {metrics:m,stations} = d;
  const ops = d.roleView === "ops";
  const filters = {all:"全部", ...healthLabels};
  if (ops) delete filters.overload;
  const counts = {all:m.stationCount,fault:m.faultStationCount,overload:m.overloadStationCount};
  paint($("#health-filters"),Object.entries(filters).map(([key,name]) =>
    button("health",name+" "+(counts[key] ?? stations.filter(s => s.healthStatus === key).length),
      key,key + (ent.filter === key ? " on" : ""))).join(""));
  const visible = stations.filter(s => ent.filter === "all" || ent.filter === s.healthStatus);
  const order = Object.keys(healthLabels);
  const alerts = visible.filter(s => s.healthStatus !== "normal").sort((a,b) =>
    order.indexOf(a.healthStatus) - order.indexOf(b.healthStatus) ||
    b.faultGuns - a.faultGuns || (ops ? b.queueCount - a.queueCount : b.loadPercent - a.loadPercent));
  paint($("#alarms"), '<h3>异常站点清单 <span>' + alerts.length + '</span></h3>' +
    (alerts.map(s => `<button class="alarm ${s.healthStatus}" data-do="select" data-value="${s.id}">
      ${icon(s.faultGuns ? "alert" : "bolt")}<span>${shortName(s.id)}<small>${s.district} · ${ops ? "待办 "+s.openWorkOrderCount+" 单" : kw(s.totalLivePowerKw)}</small></span>
      <b>${s.faultGuns ? "故障 "+s.faultGuns+" 枪" : s.healthStatus === "queuing" ? "排队 "+s.queueCount+" 车" : "高负载 "+s.loadPercent+"%"}</b>
    </button>`).join("") || empty("暂无异常站点")));
  ent.map.update(visible);
}
ent.filter = "all";
ent.map = createMap(ent,$("#network-map"));

const badges = {hq_admin:"平台总控",merchant:"分站商家",ops:"驻站运维"};
const metric = (label, value, sub = "", style = "") =>
  `<div class="metric ${style}"><span>${label}</span><strong>${value}</strong><small>${sub}</small></div>`;
function renderEnterprise() {
  const d = ent.data;
  $("#gate").hidden = !!d;
  $("#desk").hidden = !d;
  $("#reset").hidden = d?.roleView !== "hq_admin";
  $("#overview").hidden = !d || ent.tab !== "map";
  $("#content").hidden = !d || ent.tab === "map";
  if (!d) {
    ent.map.update([]);
    paint($("#alarms"), "");
    paint($("#health-filters"), "");
    for (const id of ["desk-head","kpis","tabs","content","page-hint"]) paint($("#" + id), "");
    return;
  }
  const {roleView: role, metrics: m} = d;
  const ops = role === "ops", hq = role === "hq_admin";
  const reviews = $("#managed-reviews");
  if (reviews && !ops) {
    const s = d.stations.find(s => s.id === reviews.dataset.id);
    refreshReviewList(reviews,s?.management?.reviewVersion);
  }
  paint($("#desk-head"), `<div class="row wrap">${tag(badges[role], ops ? "gold" : hq ? "blue" : "")}
    <h2>${ent.user.orgName}</h2></div><div class="row"><small>${ent.user.displayName}</small>
    <button data-do="refresh" aria-label="刷新" title="刷新">${icon("refresh")}刷新</button>${button("settings","设置")}</div>`);
  paint($("#kpis"), ops ?
    metric("巡检范围",m.stationCount+" 站",m.totalGuns+" 把充电枪","live") +
    metric("在充枪口",m.chargingGuns,"空闲 "+m.idleGuns+" 枪") +
    metric("故障枪口",m.faultGuns,"涉及 "+m.faultStationCount+" 座场站") +
    metric("待办工单",m.openWorkOrderCount,"待接单与检修中") :
    metric("实时总功率", kw(m.totalLivePowerKw), "额定 " + m.ratedCapacityKw + " kW", "live") +
    metric("负载率", m.loadPercent.toFixed(1) + "%", `<i class="ring" style="--load:${m.loadPercent}%"></i>在充 ${m.chargingGuns} 枪`) +
    metric(`${m.stationCount} 站 · ${m.totalGuns} 枪`, "空闲 " + m.idleGuns, `排队 ${m.totalQueuingCars} 车 · 故障 ${m.faultGuns} 枪`) +
    metric(hq ? "累计实收" : "可提现余额", money(hq ? m.escrowTotalAmount : m.merchantAvailableBalance), `已清分 ${m.orderCount} 笔`));
  const tabs = [
    ["map",role === "merchant" ? "场站地图" : "全网地图","点地图上的场站，查看空闲枪口、故障和预计高峰。"],
    ["ai",hq ? "AI 决策" : ops ? "AI 巡检" : "AI 经营",
      hq ? "查看全网高峰、加桩和巡检建议，下载运营汇总文档。" :
      ops ? "查看繁忙时段和常见故障，按位置安排巡检和备件。" : "查看名下场站的高峰、加桩、调价和评价建议。"],
    ["stations","场站管理",ops ? "查看枪口状态，锁定故障枪或恢复使用。" : "管理枪口、营业时间、价格和车主评价。"]
  ];
  if (!ops) tabs.push(["power","实时功率","查看各站负载和每把枪的实时读数。"],
    ["energy","电量电费","按场站和日期查询已结算订单的用电量与电费。"]);
  tabs.push(["jobs","维修工单",role === "merchant" ? "查看故障原因、排查建议和维修进度。" : "查看故障诊断，接单并记录维修结果。",m.openWorkOrderCount]);
  if (!ops) tabs.push(["ledger","清分提现",hq ? "核对各方分账，审批商家提现申请。" : "核对分账明细，申请提现并查看进度。",m.pendingWithdrawalCount]);
  paint($("#tabs"), tabs.map(([id,name,,n]) => button("tab",name + (n ? `<span>${n}</span>` : ""),id,ent.tab === id ? "on" : "")).join(""));
  paint($("#page-hint"),tabs.find(([id]) => id === ent.tab)[2]);
  if (ent.tab === "map") return overview(d);
  const area = $("#content");
  const scrolls = $$(".table-wrap",area).map(el => el.scrollLeft);
  const pages = {stations: stationCards, jobs: jobsPage, ai: aiUI.report};
  if (!ops) Object.assign(pages, {power: powerPage, energy: energyPage, ledger: ledgerPage});
  const sid = ent.focusStation;
  const scoped = sid ? {...d, stations:d.stations.filter(s => s.id === sid),
    workOrders:d.workOrders.filter(j => j.stationId === sid && j.status !== "resolved")} : d;
  const heading = sid ? `<div class="between scope"><b>${shortName(sid)} · ${ent.tab === "jobs" ? "未办结" : "枪口"}</b>
    ${button("tab","查看全部",ent.tab)}</div>` : "";
  paint(area, heading + pages[ent.tab](scoped));
  $$(".table-wrap",area).forEach((el,i) => el.scrollLeft = scrolls[i] || 0);
}
function stationCards({stations, roleView}) {
  return stations.map(s => `<article class="card stack">
    <div class="between wrap"><h3>${s.name}</h3>
      ${roleView === "ops" ? tag(s.district, "blue") :
        `<div class="row wrap">${priceSummary(s)}
        <small>实收 ${money(s.revenue)}</small>${button("price","调价",s.id)}</div>`}
    </div>
    ${roleView !== "ops" && s.management ? managementRow(s) : ""}
    <div class="row wrap stats">
      ${aiUI.peakTag(s)}
      ${roleView === "ops" ? "" : tag(kw(s.totalLivePowerKw), "blue")}<span>闲 ${s.freeTotalGuns} / ${s.totalGuns}</span>
      <span>在充 ${s.chargingGuns}</span><span>排队 ${s.queueCount}</span><span>故障 ${s.faultGuns}</span>
      <small>${roleView === "ops" ? s.address : s.merchantName}</small>
    </div>
    <div class="guns">${s.guns.map(g => `<div class="gun ${g.status}" title="${g.label} · ${g.gunCode}${roleView === "ops" ? "" : " · 额定 "+g.powerKw+" kW"}">
      <span>${g.label.slice(0,2)} ${g.type === "fast" ? "快" : "慢"} · ${statusName[g.status]}
        ${g.status === "charging" ? `<small>SOC ${Math.round(g.currentSoc)}%</small>` : ""}</span>
      ${g.status === "charging" ? (roleView === "ops" ? "" : button("stopGun","停枪",g.gunId,"danger")) :
        g.status === "fault" ? button("unlock","恢复",g.gunId) : button("lock","锁枪",g.gunId)}
    </div>`).join("")}</div></article>`).join("");
}
function powerPage({stations}) {
  return `<article class="card stack"><h3>场站负载率</h3>${stations.map(s =>
    `<div class="load"><b>${shortName(s.id)}</b>
      <div><i style="width:${s.loadPercent}%"></i></div>
      <strong>${kw(s.totalLivePowerKw)}</strong><b>${s.loadPercent.toFixed(1)}%</b></div>`).join("")}</article>` +
    stations.map(s => `<article class="card stack readings"><div class="between wrap"><h3>${s.name}</h3>${tag(kw(s.totalLivePowerKw))}</div>
    ${table(["枪口","状态与操作","实时功率","电压","电流","车辆 SOC"],s.guns.map(g =>
      [g.label,g.status === "charging" ? button("stopGun","停枪",g.gunId,"danger") : stateTag(g),`<b class="mint">${kw(g.livePowerKw)}</b>`,g.voltageV.toFixed(1)+" V",
        g.currentA.toFixed(1)+" A",g.currentSoc === null ? "—" : g.currentSoc + "%"]))}</article>`).join("");
}
function energyPage({energy: report, stations}) {
  if (!report) return empty("正在读取电量与电费…");
  const {period, date, stationId, totals, breakdown} = report;
  const periods = {history:"全部历史", month:"按月", day:"按日"};
  const unit = {history:"月份", month:"日期", day:"时段"}[period];
  const picker = period === "history" ? "" :
    `<input aria-label="选择${period === "month" ? "月份" : "日期"}" type="${period === "month" ? "month" : "date"}" data-energy="date" value="${date}" required>`;
  const values = r => [r.orderCount, r.kwh.toFixed(2), money(r.elecFee)];
  const headers = ["结算笔数","用电量（度）","电费成本（元）"];
  const peak = Math.max(1, ...breakdown.map(r => r.kwh));
  return `<article class="card stack energy-report">
    <div class="between wrap">
      <h3>电量与电费</h3>
      <nav aria-label="统计周期" class="periods">${Object.entries(periods).map(([key,label]) =>
        button("period",label,key,period === key ? "on" : "")).join("")}</nav>
    </div>
    <div class="energy-filter row wrap">
      <select data-energy="stationId" aria-label="统计场站">
        <option value="">全部授权场站（${stations.length} 站）</option>
        ${stations.map(s => `<option value="${s.id}" ${s.id === stationId ? "selected" : ""}>${s.name}</option>`).join("")}
      </select>${picker}
    </div>
    <div class="totals">${metric("用电量（度）",totals.kwh.toFixed(2),"1 度 = 1 kWh","live")}
      ${metric("电费成本（元）",money(totals.elecFee),"不含服务费")}
      ${metric("已结算订单",totals.orderCount+" 笔",date || "全部历史")}</div>
    <small>按结算时间汇总订单电量与电费归集，未结算订单不计入。</small>
  </article>
  <article class="card stack energy-report">
    <div class="between wrap"><h3>${unit}明细</h3>
      ${period === "day" ? tag(date,"blue") : "<small>选择"+unit+"查看"+(period === "history" ? "每日" : "分时")+"明细</small>"}</div>
    ${breakdown.length ? table([unit, ...headers], breakdown.map(r => [
      period === "day" ? r.key.slice(-2)+":00" : button("drill",r.key,r.key),
      r.orderCount, `<span class="energy-bar" style="--usage:${r.kwh/peak*100}%">${r.kwh.toFixed(2)}</span>`,money(r.elecFee)
    ])) : empty("所选范围暂无已结算订单")}
  </article>
  ${stationId ? "" : `<article class="card stack energy-report"><h3>分站明细</h3>
    ${table(["场站", ...headers],report.stations.map(r => [r.stationName,...values(r)]))}</article>`}`;
}
function showEnergy(query) {
  if (!ent.data || ent.data.roleView === "ops") return;
  ent.energyQuery = query;
  ent.tab = "energy";
  ent.focusStation = null;
  delete ent.data.energy;
  renderEnterprise();
  $("#content").scrollTop = 0;
  readPortal(ent, true);
}
$("#content").addEventListener("change", e => {
  const key = e.target.dataset.energy;
  if (!key || !ent.data?.energy) return;
  const {period,stationId,date} = ent.data.energy;
  showEnergy({period, stationId, date, [key]: e.target.value});
});
function jobsPage({workOrders,roleView}) {
  return workOrders.map(j => `<article class="card stack">
    <div class="between wrap"><h3>${j.stationName} · ${j.gunLabel}</h3>
    ${j.status === "pending" ? tag("待接单","gold") : j.status === "in_progress" ? tag("检修中","blue") : tag("已办结")}</div>
    <b>${escapeHtml(j.faultReason)}</b>
    ${aiUI.diagnosis(j.aiDiagnosis)}
    <details><summary>排查建议</summary>${escapeHtml(j.suggestAction)}</details>
    <div class="between wrap"><small>${j.createdAt} · ${j.assignee || "待分配"}</small>
    ${j.status === "resolved" ? escapeHtml(j.resolvedNote) : roleView === "merchant" ? "" :
      `<div class="row">${j.status === "pending" ? button("accept","接单",j.woId,"primary") : ""}${button("resolve","办结并解锁",j.woId)}</div>`}</div>
    </article>`).join("") || empty("暂无工单");
}
function ledgerPage({roleView,clearingLedger: l, metrics: m}) {
  const hq = roleView === "hq_admin";
  return (hq ? `<div class="totals">
    ${metric("电费归集", money(m.gridPoolAmount))}${metric("商家可提现", money(m.merchantAvailableTotal))}
    ${metric("平台技术费", money(m.platformFeeTotal))}</div>` : "") +
    (hq ? l.merchantSubLedgers : [l.myLedger]).map(s => `<article class="card stack">
    <div class="between wrap"><h3>${s.merchantName}</h3>${hq ? "" : button("withdraw","申请提现","","primary")}</div>
    <div class="row wrap"><b class="mint">可提现 ${money(s.availableBalance)}</b><span>已提现 ${money(s.totalSettled)}</span>
    <span>电费归集 ${money(s.gridElecTotal)}</span></div></article>`).join("") +
    `<article class="card stack"><h3>提现申请</h3>
    ${l.withdrawals.length ? table(["时间","商家","金额","状态","操作"], l.withdrawals.map(w => [
      w.createdAt, w.merchantName, money(w.amount), w.status === "pending" ? tag("待审","gold") :
        w.status === "approved" ? tag("已批准") : tag("已驳回","red"),
      hq && w.status === "pending" ? button("approve","批准",w.wdId,"primary") + button("reject","驳回",w.wdId) : "—"
    ])) : empty("暂无提现申请")}</article>
    <article class="card stack"><h3>三方清分流水</h3>
    ${table(["场站","电量","实扣","电费","商家 90%","平台 10%","结算时间","订单编号"],
    l.records.map(r => [shortName(r.stationId), r.kwh + " 度", money(r.actualAmount),
      money(r.gridElecAmount), money(r.merchantShareAmount), money(r.platformFeeAmount), r.settledAt, r.orderId]))}</article>`;
}


const enterprise = "/api/enterprise";
function customerAction(action, value) {
  switch (action) {
    case "habits": return aiUI.habits();
    case "skipHabits": return aiUI.skipHabits();
    case "amount": return $("#habit-units").value = value;
    case "assistant": return aiUI.openAssistant();
    case "listen": return aiUI.listen();
    case "example": return aiUI.ask("帮我找天河附近免费停车不排队的快充站");
    case "ask": return aiUI.ask(value);
    case "mine": case "active": case "find": return customerTab(action);
    case "password": return security("<h3>修改密码</h3>" + passwordForm());
    case "back": return security();
    case "devices": return devices(car);
    case "revoke": return devices(car, value);
    case "clear":
      clearTimeout(debounce);
      stations = car.visible = [];
      paint($("#stations"), "");
      car.map.update([]);
      $("#keyword").value = "";
      $('[data-filter="all"]').click();
      car.map.clearCache();
      return toast(car,"已清除本地搜索和地图缓存");
    case "account": return account();
    case "loginGun": return account(value);
    case "station": return stationSheet(value);
    case "navigate": return navigationSheet(stations.find(s => s.id === value));
    case "copyEntrance": return copyEntrance(stations.find(s => s.id === value));
    case "route":
      customerTab("find");
      return car.map.navigate(stations.find(s => s.id === value));
    case "endRoute": return car.map.navigate(null);
    case "tariff":
      car.tariffType = value;
      return stationSheet(car.stationId, true);
    case "guide": return stationGuide(value);
    case "photo": return stationGuide(car.stationId, Number(value));
    case "reviews": return stationReviews(value);
    case "refreshReviews": return refreshReviewList($("#reviews"));
    case "rate": return rateOrder(car.data.orders.find(o => o.orderId === value));
    case "profile": return profileSheet();
    case "report": return openReport(value);
    case "exportBill": return exportBill();
    case "scan": return scanner();
    case "identify": return identify(value);
    case "fault":
      if (!car.user) return account();
      return sheet(car,"fault","枪口报修", `<form class="stack" data-form="fault" data-id="${value}">
        <input name="reason" aria-label="故障原因" placeholder="故障原因" required><button class="primary">${icon("wrench")}提交报修</button></form>`);
    case "join": case "cancel":
      return submit(car,"/api/queue",{stationId:value, action}, () => customerTab("active"));
    case "stop":
      return submit(car,`/api/orders/${value}/stop`,{},r => receipt(r.order));
    case "receipt": return receipt(car.data.orders.find(o => o.orderId === value));
    case "settings": return settings();
    case "transactions": return transactions();
    case "topup":
      return submit(car,"/api/customer/wallet/topup",{amount:Number(value)}, () => toast(car,"已充值 ¥" + value));
  }
}
function enterpriseSettings() {
  const {user, data} = ent;
  const scope = user.role === "merchant" ? "名下场站" : "全网场站";
  sheet(ent, "settings", "企业设置", `<div class="stack account-settings">
    <section class="stack">
      <div class="between"><h3>${escapeHtml(user.displayName)}</h3>${tag(badges[user.role])}</div>
      ${line("账号",escapeHtml(user.username))}
      ${line("所属单位",escapeHtml(user.orgName))}
      ${line("管理范围",scope+" · "+data.metrics.stationCount+" 站")}
    </section>
    <h4>账号与安全</h4>
    ${button("switchAccount","切换账号","","primary")}
    ${button("password","修改密码") + button("devices","登录设备管理")}
    <h4>通用</h4>
    ${button("clear","重置地图与筛选")}
    ${line("关于穗开充电","企业端 V4")}
    ${button("logout","退出登录","","danger")}
  </div>`);
}
function enterpriseSubpage(title, html) {
  sheet(ent, "security", title, `<div class="stack">${button("settings","返回设置")}${html}</div>`);
}
function enterpriseAction(action, value) {
  const d = ent.data;
  if (!d) return;
  switch (action) {
    case "document": return aiUI.previewDoc(d.insights.summaryDoc);
    case "exportStats": return aiUI.download(d.insights.summaryDoc,value);
    case "aiPrice": return aiUI.suggestPrice(value);
    case "draft": return draftReply();
    case "locateStation":
      ent.filter = "all";
      ent.tab = "map";
      ent.focusStation = null;
      renderEnterprise();
      ent.map.reset();
      return ent.map.action("select",value);
    case "editGuide": return editGuide(value);
    case "removePhoto": return removeGuidePhoto(value);
    case "manageReviews": return manageReviews(value);
    case "refreshReviews": return refreshReviewList($("#managed-reviews"));
    case "reviewFilter": return renderManagedReviews($("#managed-reviews"),value);
    case "reply": return replyToReview(value);
    case "settings": return enterpriseSettings();
    case "switchAccount":
      return enterpriseSubpage("切换账号", `<small>当前账号 · ${escapeHtml(ent.user.username)}</small>
        <div class="stack account-list">${shortcuts(ent)}</div>
        <div class="divider">使用已修改的密码登录</div>
        <form data-form="login" class="stack">
          <input name="username" aria-label="企业账号" placeholder="企业账号" autocomplete="username" required>
          <input name="password" type="password" aria-label="企业密码" placeholder="密码" autocomplete="current-password" required>
          <button class="primary">${icon("switchAccount")}登录并切换</button>
        </form>`);
    case "password": return enterpriseSubpage("修改密码", passwordForm());
    case "devices": return devices(ent);
    case "revoke": return devices(ent, value);
    case "clear":
      ent.filter = "all";
      ent.focusStation = null;
      ent.energyQuery = {period:"history"};
      ent.tab = "map";
      ent.map.clearCache();
      close(ent);
      renderEnterprise();
      return toast(ent,"已恢复默认地图与筛选");
    case "period":
      return showEnergy({period:value, stationId:ent.energyQuery.stationId || ""});
    case "drill":
      return showEnergy({period:value.length === 7 ? "month" : "day", date:value, stationId:ent.energyQuery.stationId || ""});
    case "stopGun": {
      if (d.roleView === "ops") return;
      const station = d.stations.find(s => s.guns.some(g => g.gunId === value));
      const gun = station?.guns.find(g => g.gunId === value);
      if (!gun?.chargeSessionId) return toast(ent,"枪口已不在充电，请刷新确认");
      sheet(ent,"stopGun","确认停枪", `<form class="stack" data-form="stopGun" data-id="${value}">
        <h3>${station.name}</h3>${line(gun.label,gun.gunCode)}
        <input type="hidden" name="expectedSessionId" value="${gun.chargeSessionId}">
        <div class="notice">${gun.hasOrder ? "将结束当前充电订单，按实际电量结算并退回预付差额。" :
          "这是预置模拟车辆。停枪将释放枪口，不产生订单或费用。"}</div>
        <div class="between">${button("close","取消")}<button class="danger">${icon("stopGun")}确认停枪</button></div>
      </form>`);
      return;
    }
    case "refresh": return exclusive(ent, () => Promise.all([loadStations(), readPortal(ent,true)]));
    case "health":
      ent.filter = value;
      ent.map.reset();
      return overview(d);
    case "diagnose":
      ent.map.expand(false);
      ent.focusStation = value;
      ent.tab = d.roleView === "merchant" ? "stations" : "jobs";
      renderEnterprise();
      $("#content").scrollTop = 0;
      break;
    case "tab":
      ent.focusStation = null;
      if (d.roleView === "ops" && !["map","ai","stations","jobs"].includes(value)) return;
      if (value === "energy") return showEnergy(ent.energyQuery || {period:"history"});
      ent.tab = value;
      renderEnterprise();
      $("#content").scrollTop = 0;
      if (value === "ai") readPortal(ent,true);
      break;
    case "price": return editPrice(value);
    case "lock": case "resolve": {
      const lock = action === "lock";
      const item = lock ? d.stations.flatMap(s => s.guns).find(g => g.gunId === value) :
        d.workOrders.find(j => j.woId === value);
      sheet(ent,action,lock ? "故障锁枪" : "办结工单", `<form class="stack" data-form="${action}" data-id="${value}">
        <b>${lock ? item.label + " · " + item.gunCode : item.stationName + " · " + item.gunLabel}</b>
        <label>${lock ? "锁枪原因" : "处置记录"}<input name="note" required value="${lock ? "设备异常，待检修" : "检修完成，复测正常"}"></label>
        <button class="primary">${icon("wrench")}${lock ? "锁枪并派单" : "办结并解锁"}</button></form>`);
      break;
    }
    case "unlock": return submit(ent,`${enterprise}/guns/${value}/status`,{status:"idle"});
    case "accept": return submit(ent,`${enterprise}/work-orders/${value}/action`,{action});
    case "approve": case "reject": return submit(ent,`${enterprise}/withdrawals/${value}/review`,{decision:action});
    case "withdraw": {
      const balance = d.clearingLedger.myLedger.availableBalance;
      sheet(ent,"withdraw","申请提现", `<form class="stack" data-form="withdraw">
        <label>提现金额 · 可用 ${money(balance)}<input name="amount" type="number" step=".01" min=".01" max="${balance}" value="${Math.min(100,balance)}" required></label>
        <button class="primary" ${balance > 0 ? "" : "disabled"}>${icon("check")}提交申请</button></form>`);
      break;
    }
  }
}
function handleForm(p, form) {
  const fields = Object.fromEntries(new FormData(form));
  const {id} = form.dataset;
  switch (form.dataset.form) {
    case "habits": return aiUI.saveHabits(form);
    case "assistant": return aiUI.ask(fields.query);
    case "login": return login(p, fields.username.trim(), fields.password);
    case "code": return identify(fields.code);
    case "profile":
      return submit(car,"/api/customer/profile",fields,() => toast(car,"个人资料已保存"));
    case "editGuide": return saveGuide(form);
    case "reply": return submitReply(form);
    case "rate": {
      const order = car.data.orders.find(o => o.orderId === id);
      return submit(car,`/api/orders/${id}/review`,{rating:Number(fields.rating),comment:fields.comment},() => {
        toast(car,"已匿名发布评价");
        const back = {receipt:goBack("receipt",id),report:goBack("report","resume"),mine:""};
        stationReviews(order.stationId,back[form.dataset.origin]);
      });
    }
    case "start":
      fields.expectedTotalPrice = Number(fields.expectedTotalPrice);
      fields.expectedElecPrice = Number(fields.expectedElecPrice);
      fields.expectedServicePrice = Number(fields.expectedServicePrice);
      if (fields.payMode === "prepay") {
        fields.prepayAmount = 50;
        delete fields.payPassword;
      }
      return submit(car,"/api/orders/start", fields, () => customerTab("active"));
    case "password":
      return exclusive(p,async current => {
        await api("/api/auth/password",p.token,fields);
        if (current()) {
          if (p === ent) enterpriseSettings();
          else security();
          toast(p,"密码已修改");
        }
      });
    case "stopGun":
      return submit(ent,`${enterprise}/guns/${id}/stop`,fields, result => toast(ent,
        result.orderId ? `已停枪 · ${result.kwh.toFixed(2)} 度 · 已退差 ${money(result.refundAmount)}` : "已停枪，模拟枪口已释放"));
    case "settings":
      for (const key of ["targetSoc","batteryCapacityKwh"]) fields[key] = Number(fields[key]);
      for (const box of $$("input[type=checkbox]",form)) fields[box.name] = box.checked;
      return submit(car,"/api/customer/settings", fields, () => toast(car,"已保存设置"));
    case "fault": return submit(car,"/api/customer/report-fault",
      {reason:fields.reason, stationId:car.stationId, gunId:id}, () => toast(car,"报修已提交"));
    case "price": return savePrice(form,fields);
    case "lock": return submit(ent,`${enterprise}/guns/${id}/status`,{status:"fault",reason:fields.note});
    case "resolve": return submit(ent,`${enterprise}/work-orders/${id}/action`,{action:"resolve",note:fields.note});
    case "withdraw": return submit(ent,enterprise + "/withdrawals",{amount:Number(fields.amount)}, () => toast(ent,"已提交申请"));
  }
}
for (const p of [car,ent]) {
  p.root.addEventListener("click", e => {
    if (p.busy) return;
    const el = e.target.closest("[data-do]");
    if (e.target.matches(".shade")) return close(p);
    if (!el || (p.dialog && !el.closest(".sheet"))) return;
    const {do:action, value} = el.dataset;
    if (["plus","minus","home","locate","layer","expand","collapse","select","dismiss"].includes(action))
      return p.map.action(action,value);
    if (action === "close") return close(p);
    if (action === "logout") return logout(p);
    if (action === "preset") {
      const [username,password] = presets[p.name][value];
      return login(p, username, password);
    }
    if (p === car) customerAction(action, value);
    else enterpriseAction(action, value);
  });
  p.root.onsubmit = e => {
    e.preventDefault();
    if (!p.busy) handleForm(p, e.target);
  };
  restore(p);
}
renderCustomer();
loadStations();
let ticks = 0;
setInterval(() => {
  if (document.hidden) return;
  if (++ticks % 4 && !car.data?.activeOrder && ent.tab !== "power") return;
  readPortal(car);
  readPortal(ent);
  loadStations();
}, 1000);
