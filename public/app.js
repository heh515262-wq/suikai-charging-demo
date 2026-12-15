"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const escapeHtml = v => String(v ?? "").replace(/[&<>"']/g, c => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[c]);
const money = n => "¥" + n.toFixed(2);
const kw = n => n.toFixed(1) + " kW";
const icons = {
  parking:"M7 21V3h7a6 6 0 1 1 0 12H7",
  plus:"M4 12h16M12 4v16",minus:"M4 12h16",
  expand:"M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6",
  collapse:"M9 3v6H3m12-6v6h6M9 21v-6H3m12 6v-6h6",
  settings:"M3 6h8m4 0h6M3 18h3m4 0h11M3 12h13m4 0h1M11 4h4v4h-4ZM6 16h4v4H6Zm10-6h4v4h-4Z",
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
  account:"user",loginGun:"user",logout:"logout",close:"close",dismiss:"close",home:"refresh",locate:"focus",
  scan:"scan",identify:"plug",station:"pin",settings:"settings",transactions:"receipt",receipt:"receipt",
  join:"plus",cancel:"close",stop:"battery",fault:"wrench",topup:"plus",clear:"refresh",password:"lock",
  revoke:"logout",diagnose:"wrench",unlock:"check",accept:"check",resolve:"wrench",price:"settings",
  withdraw:"wallet",approve:"check",reject:"close",health:"grid"
};
const tabIcons = {map:"map",stations:"shop",power:"bolt",jobs:"wrench",ledger:"wallet"};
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
  $(".shade", p.root).hidden = true;
  $(".sheet", p.root).replaceChildren();
  p.dialog = "";
  if (p === car) stopCamera();
}
function sheet(p, id, title, content) {
  close(p);
  p.dialog = id;
  const el = $(".sheet", p.root);
  el.innerHTML = `<header class="between"><h3>${title}</h3>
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
    p.map.expand(false);
    $("#overview").scrollTop = 0;
    $("#content").scrollTop = 0;
    renderEnterprise();
  } else renderCustomer();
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
    const data = await api(p.path, token);
    if (!current()) return;
    if (p === ent && data.roleView !== p.user.role) return setSession(p, "", null);
    const prev = p.data?.activeOrder?.orderId;
    const queue = p.data?.activeQueue;
    p.data = data;
    if (p === ent) return renderEnterprise();
    p.user.plateNumber = data.settings.plateNumber;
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
      if (current() && p.token === result.token) confirmGun(gun);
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
  if (mode === "enterprise" && car.dialog === "scan") close(car);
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
function createMap(p, root) {
  const customer = p === car;
  root.append($("#city-map").content.cloneNode(true));
  const frame = $(".map-frame",root), pane = $(".map-window",frame), world = $(".world",pane);
  const pins = $(".pins",pane), card = $(".map-card",frame);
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
    if (!s) return;
    const head = '<div class="between"><h3>' + s.name + '</h3>' + button("dismiss","关闭") + '</div>';
    const faults = s.guns.filter(g => g.status === "fault");
    paint(card, head + (customer ?
      `<small>${s.address}</small><div class="between"><b>空闲 ${s.freeTotalGuns} / ${s.totalGuns} 枪 · 排队 ${s.queueCount} 车</b>
        <strong class="mint">${money(s.totalPrice)}/度</strong></div>
        ${button("station","查看场站",s.id,"primary")}` :
      `<div class="row wrap"><b class="health ${s.healthStatus}">${healthLabels[s.healthStatus]}</b>
        <b>${kw(s.totalLivePowerKw)}</b>负载 ${s.loadPercent}% · 待办 ${s.openWorkOrderCount} 单</div>
        <div class="issues">${faults.map(g => '<div>' + g.label + ' · ' + escapeHtml(g.faultReason) + '</div>').join("") ||
          "无故障枪 · 排队 " + s.queueCount + " 车"}</div>
        ${button("diagnose",ent.data.roleView === "merchant" ? "查看站内枪口" : "处理工单",s.id,"primary")}`));
  }
  function draw() {
    w = pane.clientWidth;
    h = pane.clientHeight;
    if (!w || !h) return;
    sx = Math.min(w * 1.08, h * 2.1) / 800 * zoom;
    sy = Math.min(h, w * 1.16) / 560 * zoom;
    dx = clamp(dx,-365*sx,365*sx);
    // 南侧站点也需要在详情卡上方留出可见区域。
    dy = clamp(dy,-245*sy-card.offsetHeight/2,245*sy);
    const [left,top] = projectScreen([0,0]);
    world.style.transform = `translate(${left}px,${top}px) scale(${sx},${sy})`;
    // 抵消宽高比分别缩放产生的字形变形。
    world.style.setProperty("--label-scale", Math.sqrt(sy/sx));
    world.style.setProperty("--label-height", Math.sqrt(sx/sy));
    const size = Math.min(28, sy / zoom * 49, sx / zoom * 77);
    pins.style.setProperty("--dot",size+"px");
    const items = rows.map(s => {
      const [x,y] = projectScreen(project(s));
      const active = selected === s.id;
      const state = customer ? (s.freeTotalGuns ? "normal" : "queuing") : s.healthStatus;
      const count = customer ? s.freeTotalGuns || "排" : {fault:s.faultGuns,overload:"高",queuing:"排",normal:"✓"}[state];
      const info = customer ? `闲${s.freeTotalGuns} · ${money(s.totalPrice)}` :
        state === "fault" ? `故障 ${s.faultGuns} 枪` : healthLabels[state] + " " + s.loadPercent + "%";
      const name = shortName(s.id);
      return {s,x,y,active,state,count,info,name};
    });
    // 气泡优先向留白处展开，避让邻站点和已放置的标签。
    const occupied = items.map(({x,y}) => [x-size/2,y-size/2,size,size]);
    const [locX,locY] = projectScreen(position);
    const located = customer && car.data?.settings.locationGranted;
    if (located) occupied.push([locX-10,locY-10,20,20]);
    const html = items.sort((a,b) => b.active-a.active).map(({s,x,y,active,state,count,info,name}) => {
      let label = "";
      if (active || (zoom >= 1.35 && x >= 0 && x <= w && y >= 0 && y <= h)) {
        const width = 106, height = 39, gap = size/2+4;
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
        occupied.push([a,b,width,height]);
        label = `<span class="bubble" style="left:${a-x}px;top:${b-y}px">${name}<small>${info}</small></span>`;
      }
      return `<button class="pin ${state} ${active ? "selected" : ""}" data-do="select" data-value="${s.id}"
        style="left:${x}px;top:${y}px" title="${s.name} · ${info}" aria-label="${s.name} · ${info}">
        <span class="dot">${count}</span>${label}</button>`;
    }).join("");
    paint(pins,html + (located ?
      `<i class="location" style="left:${locX}px;top:${locY}px" title="我的位置 · 天河区"></i>` : ""));
  }
  function scale(next,x=w/2,y=h/2) {
    next = clamp(next,1,4);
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
    draw();
  }
  function expand(on) {
    frame.classList.toggle("expanded",on);
    p.root.classList.toggle("map-open",on);
    controls();
    reset();
  }
  function update(list) {
    rows = list;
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
  const observer = new ResizeObserver(draw);
  observer.observe(pane);
  update([]);
  function clearCache() {
    style = preferred || "standard";
    controls();
    reset();
  }
  return {update,action,expand,reset,clearCache};
}
car.map = createMap(car,$("#car-map"));
let filter = "all", stations = [], stationSeq = 0, debounce;
async function loadStations() {
  const seq = ++stationSeq;
  const keyword = $("#keyword").value.trim();
  try {
    const [data, all] = await Promise.all([
      api("/api/stations?" + new URLSearchParams({filter, keyword})),
      filter !== "all" || keyword ? api("/api/stations") : null
    ]);
    if (seq !== stationSeq) return;
    $("#sync").textContent = "实时同步";
    const {summary: m, stations: list} = data;
    stations = (all || data).stations;
    car.visible = list;
    car.map.update(list);
    paint($("#summary"), `<span>场站 <b>${m.stationCount}</b></span><span>空闲 <b class="mint">${m.totalFreeGuns}</b> / ${m.totalGuns} 枪</span><span>排队 <b class="orange">${m.totalQueuingCars}</b> 车</span>`);
    paint($("#stations"), list.map(s => `<button class="station card stack" data-do="station" data-value="${s.id}">
      <div class="between"><div><h3>${icon("pin")}${s.name}</h3><small>${s.distanceKm} km · ${s.address}</small></div>
      <strong class="mint">${money(s.totalPrice)}<small>/度</small></strong></div>
      <div class="row wrap">${tag("快充 " + s.freeFastGuns + "/" + s.totalFastGuns)}
      ${s.totalSlowGuns ? tag("慢充 " + s.freeSlowGuns + "/" + s.totalSlowGuns, "blue") : ""}
      ${s.freeTotalGuns ? "" : tag(`排 ${s.queueCount} 车 · ${s.estimatedWaitMinutes} 分钟`, "gold")}
      <small>${s.parkingRule}</small></div></button>`).join("") || empty("未找到场站"));
    if (car.dialog === "station" && !car.busy) stationSheet(car.stationId, true);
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
  $$("#filters button").forEach(b => b.classList.toggle("on", b === choice));
  loadStations();
};
const statusName = {charging: "在充", fault: "故障", idle: "空闲"};
const stateTag = g => tag(statusName[g.status], {charging:"blue",fault:"red"}[g.status]);
function stationSheet(id, refresh = false) {
  const s = stations.find(item => item.id === id);
  if (!s) return;
  car.stationId = id;
  if (!refresh) sheet(car, "station", s.name, '<div id="station-detail" class="stack"></div>');
  const details = $("#station-detail");
  const open = $("details", details)?.open;
  const own = car.data?.activeQueue?.stationId === id;
  paint(details, `<small>${s.address}</small>
    <div class="between">${tag(s.parkingRule, "blue")}<b>${s.periodLabel} · ${money(s.totalPrice)}/度</b></div>
    <details><summary>分时电价 · ${s.nextLowPeriodTip}</summary>
    ${table(["时段","时间","电费","服务费","合计"], s.priceSchedule.map(p =>
      [p.period, p.timeRange, money(p.elecPrice), money(p.servicePrice), money(p.totalPrice)]))}</details>
    ${!s.freeTotalGuns || own ? `<div class="stack notice">
      ${line("排队 " + s.queueCount + " 车", s.estimatedWaitMinutes + " 分钟")}
      <div class="row wrap">${s.queueVehicles.map(v => tag(escapeHtml(v),"gold")).join("")}</div>
      ${button(own ? "cancel" : "join", own ? "取消排队" : "取号排队", id, "primary")}</div>` : ""}
    ${s.guns.map(g => `<div class="between item"><div><b>${g.label} · ${g.powerKw} kW</b><small>${g.gunCode}</small></div>
      <div class="row">${g.status === "idle" ? button("fault","报修",g.gunId) + button("identify","选枪",g.gunCode,"primary") :
        g.status === "charging" ? tag(kw(g.livePowerKw) + " · " + g.currentSoc + "%","blue") :
          tag(escapeHtml(g.faultReason) || "故障", "red")}</div></div>`).join("")}
      <small>${s.merchantName}</small>`);
  if (open) $("details", details).open = true;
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
function confirmGun(s) {
  const g = s.gun, wallet = car.data?.wallet, settings = car.data?.settings;
  const mode = settings?.defaultPayMode || "wallet";
  const needPwd = Boolean(wallet && settings && settings.passwordlessPay === false);
  sheet(car, "confirm", "确认枪口", `<div class="stack">
    <div class="between"><h3>${s.stationName}</h3>${stateTag(g)}</div>
    ${line(g.label + " · " + g.gunCode, g.powerKw + " kW")}
    ${line(s.periodLabel + " · " + s.parkingRule, money(s.totalPrice) + "/度")}
    <small>电费 ${money(s.elecPrice)} ＋ 服务费 ${money(s.servicePrice)}</small>
    ${g.status !== "idle" ? `<b>${g.status === "fault" ? escapeHtml(g.faultReason) : kw(g.livePowerKw) + " · SOC " + g.currentSoc + "%"}</b>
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
  car.map.update(car.visible || []);
  $("#account").innerHTML = icon("user") + (d ? car.user.displayName + " · " + escapeHtml(d.settings.plateNumber) : "车主登录");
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
  const {settings: s, wallet, orders} = d;
  const bills = orders.filter(o => o.status === "completed");
  const html = `<div class="stack">
    <div class="between profile"><div class="row"><i>${icon("user")}</i><div>
      <h3>${car.user.displayName} · ${escapeHtml(s.plateNumber)}</h3><small>${escapeHtml(s.vehicleModel)}</small>
    </div></div>${button("account","切换 / 退出")}</div>
    <div class="wallet stack">
      <div class="between"><div class="row">${icon("wallet")}钱包余额</div>${button("transactions","收支流水 ›")}</div>
      <strong>${money(wallet.balance)}</strong>
      <div class="row">${[50,100,200].map(n => button("topup","充 ¥" + n,n)).join("")}</div>
    </div>
    ${button("settings", `<b>设置中心</b><span>${s.autoStopOnTargetSoc ? s.targetSoc + "% 停充" : "手动停充"} · ${s.defaultPayMode === "wallet" ? "钱包" : "单次预付"} ›</span>`, "", "card between")}
    <h3>充电账单</h3>
    ${bills.map(o => button("receipt", `<div><b>${o.stationName}</b><small>${o.endedAt} · ${o.kwh} 度</small></div><b>${money(o.actualAmount)} ›</b>`,o.orderId,"card between")).join("") || empty("暂无已结算账单")}
    </div>`;
  paint($("#mine"), html);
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
function receipt(o) {
  sheet(car, "receipt", "结算与退差凭证", `<div class="stack bill">
    <strong>${money(o.actualAmount)}</strong>
    ${line(o.stationName, o.gunLabel)}
    ${line(o.endedAt, o.kwh.toFixed(2) + " 度")}
    ${line("电费 · " + money(o.elecPrice) + "/度", money(o.elecFee))}
    ${line("服务费 · " + money(o.servicePrice) + "/度", money(o.serviceFee))}
    ${line(o.payMode === "wallet" ? "钱包冻结" : "单次预付", money(o.prepayAmount))}
    <div class="notice">${line(o.payMode === "wallet" ? "退回钱包" : "原路退回", money(o.refundAmount))}</div>
    <small>订单 ${o.orderId}</small>${button("close","完成","","primary")}</div>`);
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
      ${button("clear","清除本地缓存")}${line("关于穗充网联","v3.0")}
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
function devices(id) {
  exclusive(car,async current => {
    const token = car.token;
    if (id) await api("/api/auth/sessions/"+id+"/revoke",token,{});
    const {sessions} = await api("/api/auth/sessions",token);
    if (!current() || token !== car.token) return;
    security("<h3>登录设备管理</h3>" + sessions.map(s =>
      `<div class="item between"><div><b>${escapeHtml(s.device)}</b><small>${s.location} · ${s.loginAt}</small></div>
        ${s.current ? tag("当前设备") : button("revoke","下线",s.sessionId,"danger")}</div>`).join(""));
    if (id) toast(car,"已下线设备");
  });
}

function overview(d) {
  const {metrics:m,stations} = d;
  const filters = {all:"全部", ...healthLabels};
  const counts = {all:m.stationCount,fault:m.faultStationCount,overload:m.overloadStationCount};
  paint($("#health-filters"),Object.entries(filters).map(([key,name]) =>
    button("health",name+" "+(counts[key] ?? stations.filter(s => s.healthStatus === key).length),
      key,key + (ent.filter === key ? " on" : ""))).join(""));
  const visible = stations.filter(s => ent.filter === "all" || ent.filter === s.healthStatus);
  const order = Object.keys(healthLabels);
  const alerts = visible.filter(s => s.healthStatus !== "normal").sort((a,b) =>
    order.indexOf(a.healthStatus) - order.indexOf(b.healthStatus) ||
    b.faultGuns - a.faultGuns || b.loadPercent - a.loadPercent);
  paint($("#alarms"), '<h3>异常站点清单 <span>' + alerts.length + '</span></h3>' +
    (alerts.map(s => `<button class="alarm ${s.healthStatus}" data-do="select" data-value="${s.id}">
      ${icon(s.faultGuns ? "alert" : "bolt")}<span>${shortName(s.id)}<small>${s.district} · ${kw(s.totalLivePowerKw)}</small></span>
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
    for (const id of ["desk-head","kpis","tabs","content"]) paint($("#" + id), "");
    return;
  }
  const {roleView: role, metrics: m} = d;
  const ops = role === "ops", hq = role === "hq_admin";
  paint($("#desk-head"), `<div class="row wrap">${tag(badges[role], ops ? "gold" : hq ? "blue" : "")}
    <h2>${ent.user.orgName}</h2></div><div class="row"><small>${ent.user.displayName}</small>
    <button data-do="refresh" aria-label="刷新" title="刷新">${icon("refresh")}刷新</button>${button("logout","退出切换")}</div>`);
  paint($("#kpis"), metric("实时总功率", kw(m.totalLivePowerKw), "额定 " + m.ratedCapacityKw + " kW", "live") +
    metric("负载率", m.loadPercent.toFixed(1) + "%", `<i class="ring" style="--load:${m.loadPercent}%"></i>在充 ${m.chargingGuns} 枪`) +
    metric(`${m.stationCount} 站 · ${m.totalGuns} 枪`, "空闲 " + m.idleGuns, `排队 ${m.totalQueuingCars} 车 · 故障 ${m.faultGuns} 枪`) +
    (ops ? metric("待办工单",m.openWorkOrderCount,"巡检运维") :
      metric(hq ? "累计实收" : "可提现余额", money(hq ? m.escrowTotalAmount : m.merchantAvailableBalance), `已清分 ${m.orderCount} 笔`)));
  const tabs = [["map","全网地图"],["stations","场站管理"],["power","实时功率"],["jobs",`维修工单 · ${m.openWorkOrderCount}`]];
  if (!ops) tabs.push(["ledger","清分与提现"]);
  paint($("#tabs"), tabs.map(([id,name]) => button("tab",name,id,ent.tab === id ? "on" : "")).join(""));
  if (ent.tab === "map") return overview(d);
  const area = $("#content");
  const scrolls = $$(".table-wrap",area).map(el => el.scrollLeft);
  const pages = {stations: stationCards, power: powerPage, jobs: jobsPage};
  if (!ops) pages.ledger = ledgerPage;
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
        `<div class="row"><b>${money(s.totalPrice)}/度</b>
        <small>实收 ${money(s.revenue)}</small>${button("price","调价",s.id)}</div>`}
    </div>
    <div class="row wrap stats">
      ${tag(kw(s.totalLivePowerKw), "blue")}<span>闲 ${s.freeTotalGuns} / ${s.totalGuns}</span>
      <span>在充 ${s.chargingGuns}</span><span>排队 ${s.queueCount}</span><span>故障 ${s.faultGuns}</span>
      <small>${roleView === "ops" ? s.address : s.merchantName}</small>
    </div>
    <div class="guns">${s.guns.map(g => `<div class="gun ${g.status}" title="${g.label} · ${g.gunCode} · ${g.powerKw} kW">
      <span>${g.label.slice(0,2)} ${g.type === "fast" ? "快" : "慢"} · ${statusName[g.status]}</span>
      ${g.status === "charging" ? `<b>${Math.round(g.currentSoc)}%</b>` :
        g.status === "fault" ? button("unlock","恢复",g.gunId) : button("lock","锁枪",g.gunId)}
    </div>`).join("")}</div></article>`).join("");
}
function powerPage({stations}) {
  return `<article class="card stack"><h3>场站负载率</h3>${stations.map(s =>
    `<div class="load"><b>${shortName(s.id)}</b>
      <div><i style="width:${s.loadPercent}%"></i></div>
      <strong>${kw(s.totalLivePowerKw)}</strong><b>${s.loadPercent.toFixed(1)}%</b></div>`).join("")}</article>` +
    stations.map(s => `<article class="card stack readings"><div class="between wrap"><h3>${s.name}</h3>${tag(kw(s.totalLivePowerKw))}</div>
    ${table(["枪口","状态","实时功率","电压","电流","车辆 SOC"],s.guns.map(g =>
      [g.label,stateTag(g),`<b class="mint">${kw(g.livePowerKw)}</b>`,g.voltageV.toFixed(1)+" V",
        g.currentA.toFixed(1)+" A",g.currentSoc === null ? "—" : g.currentSoc + "%"]))}</article>`).join("");
}
function jobsPage({workOrders,roleView}) {
  return workOrders.map(j => `<article class="card stack">
    <div class="between wrap"><h3>${j.stationName} · ${j.gunLabel}</h3>
    ${j.status === "pending" ? tag("待接单","gold") : j.status === "in_progress" ? tag("检修中","blue") : tag("已办结")}</div>
    <b>${escapeHtml(j.faultReason)}</b>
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
    case "mine": case "active": case "find": return customerTab(action);
    case "password": return security(`<h3>修改密码</h3><form class="stack" data-form="password">
      <label>旧密码<input type="password" name="oldPassword" autocomplete="current-password" required></label>
      <label>新密码<input type="password" name="newPassword" autocomplete="new-password" placeholder="6 至 32 位" required></label>
      <button class="primary">${icon("check")}确认修改</button></form>`);
    case "back": return security();
    case "devices": return devices();
    case "revoke": return devices(value);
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
function enterpriseAction(action, value) {
  const d = ent.data;
  if (!d) return;
  switch (action) {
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
      if (value === "ledger" && d.roleView === "ops") return;
      ent.tab = value;
      renderEnterprise();
      $("#content").scrollTop = 0;
      break;
    case "price": {
      const s = d.stations.find(st => st.id === value);
      sheet(ent,"price","场站调价", `<form class="stack" data-form="price" data-id="${s.id}">
        <b>${s.name}</b>
        <label>电费 / 度<input type="number" name="elecPrice" min=".01" max="10" step=".01" value="${s.elecPrice}" required></label>
        <label>服务费 / 度<input type="number" name="servicePrice" min=".01" max="10" step=".01" value="${s.servicePrice}" required></label>
        <button class="primary">${icon("check")}保存调价</button></form>`);
      break;
    }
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
    case "login": return login(p, fields.username.trim(), fields.password);
    case "code": return identify(fields.code);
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
      return exclusive(car,async current => {
        await api("/api/auth/password",car.token,fields);
        if (current()) {
          security();
          toast(car,"密码已修改");
        }
      });
    case "settings":
      for (const key of ["targetSoc","batteryCapacityKwh"]) fields[key] = Number(fields[key]);
      for (const box of $$("input[type=checkbox]",form)) fields[box.name] = box.checked;
      return submit(car,"/api/customer/settings", fields, () => toast(car,"已保存设置"));
    case "fault": return submit(car,"/api/customer/report-fault",
      {reason:fields.reason, stationId:car.stationId, gunId:id}, () => toast(car,"报修已提交"));
    case "price": return submit(ent,`${enterprise}/stations/${id}/price`,
      {elecPrice:Number(fields.elecPrice),servicePrice:Number(fields.servicePrice)});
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
