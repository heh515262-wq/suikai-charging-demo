/* ==========================================================================
   穗充网联 · 广州公共充电与统一清分平台 Demo 前端交互控制器
   职责：双端同屏状态同步、广州矢量地图投影与缩放拖拽、车主排队/预付充电/退差账单、
         四角色独立门户登录与多租户/运维职责分离工作台
   ========================================================================== */

(function () {
  "use strict";

  const STORAGE_CUST_TOKEN = "suichong_demo_cust_token";
  const STORAGE_ENT_TOKEN = "suichong_demo_ent_token";

  const state = {
    viewMode: "split", // "split" | "customer" | "enterprise"
    customerToken: sessionStorage.getItem(STORAGE_CUST_TOKEN) || "",
    customerUser: null,
    enterpriseToken: sessionStorage.getItem(STORAGE_ENT_TOKEN) || "",
    enterpriseUser: null,

    // Customer state
    stationFilter: "all",
    stationKeyword: "",
    stationSummary: null,
    stations: [],
    allStationsMapCache: [], // keeps all 7 stations for full map context
    selectedStationId: "st_01",
    activeCustomerTab: "find", // "find" | "active" | "orders"
    customerActiveQueue: null,
    customerActiveOrder: null,
    customerOrders: [],
    lastActiveOrderId: null,
    faultReportGunId: null,

    // Map pan & zoom
    mapScale: 1,
    mapTx: 0,
    mapTy: 0,
    mapDragging: false,
    mapMoved: false,
    mapDragStartX: 0,
    mapDragStartY: 0,

    // Enterprise state
    entActiveTab: "stations", // "stations" | "ledger" | "workorders"
    entDashboard: null,
    custLoginSeq: 0,
    entLoginSeq: 0,
    wdSubmitting: false,
  };

  // ---------------- Utility Helpers ----------------
  function esc(val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtMoney(num) {
    const n = Number(num || 0);
    return n.toFixed(2);
  }

  function fmtKwh(num) {
    const n = Number(num || 0);
    return n.toFixed(2);
  }

  function shortStationName(name) {
    return String(name || "")
      .replace(/枢纽公共快充站|公共快充站|光储超充站|网约车集散充电站|地下快充站|商业广场站|快充站|超充站|充电站/g, "")
      .replace(/珠江新城/, "")
      .replace(/^海珠/, "")
      .replace(/中心$/, "")
      .replace(/会展中心/, "会展")
      .replace(/体育中心/, "体中")
      .trim() || String(name || "").slice(0, 5);
  }

  function measureSvgLabelWidth(str) {
    let w = 14;
    for (const ch of String(str || "")) {
      w += ch.charCodeAt(0) > 255 ? 9.4 : 5.3;
    }
    return Math.max(74, Math.ceil(w));
  }

  function showToast(message, isError = false) {
    const box = document.getElementById("toast-container");
    if (!box) return;
    const el = document.createElement("div");
    el.className = "toast-msg" + (isError ? " is-err" : "");
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 3400);
  }

  function setSyncIndicator(ok, text) {
    const el = document.getElementById("sync-indicator");
    if (!el) return;
    el.innerHTML = `<span class="sync-dot" style="background:${ok ? "#10b981" : "#ef4444"}"></span>${esc(
      text || (ok ? "实时同步正常" : "连接异常")
    )}`;
  }

  async function apiRequest(path, options = {}) {
    const { method = "GET", body = null, token = "" } = options;
    const headers = { Accept: "application/json" };
    if (body !== null) {
      headers["Content-Type"] = "application/json";
    }
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    try {
      const resp = await fetch(path, {
        method,
        headers,
        body: body !== null ? JSON.stringify(body) : undefined,
      });
      const payload = await resp.json().catch(() => ({
        ok: false,
        error: { code: "PARSE_ERROR", message: "服务返回格式异常" },
      }));
      setSyncIndicator(true, "双端实时同步中");
      if (!resp.ok || !payload.ok) {
        const msg = (payload.error && payload.error.message) || `请求失败 (${resp.status})`;
        const err = new Error(msg);
        err.status = resp.status;
        err.code = payload.error && payload.error.code;
        throw err;
      }
      return payload.data;
    } catch (err) {
      if (!err.status) {
        setSyncIndicator(false, "网络或服务未响应");
      }
      throw err;
    }
  }

  // ---------------- Clock & Studio Topbar ----------------
  function updateClock() {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, "0");
    const mm = String(now.getMinutes()).padStart(2, "0");
    const clockEl = document.getElementById("phone-clock");
    if (clockEl) clockEl.textContent = `${hh}:${mm}`;
  }

  function bindStudioControls() {
    document.querySelectorAll(".view-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.getAttribute("data-view") || "split";
        state.viewMode = mode;
        document.querySelectorAll(".view-btn").forEach((b) => b.classList.toggle("active", b === btn));
        const stage = document.getElementById("studio-stage");
        stage.className = `studio-stage view-mode-${mode}`;
      });
    });

    const resetBtn = document.getElementById("btn-reset-demo");
    if (resetBtn) {
      resetBtn.addEventListener("click", async () => {
        if (!state.enterpriseToken || !state.enterpriseUser || state.enterpriseUser.role !== "hq_admin") {
          showToast("权限受限：重置全网演示数据仅限右侧登录「平台总控 (hq_admin)」执行", true);
          return;
        }
        try {
          await apiRequest("/api/demo/reset", { method: "POST", token: state.enterpriseToken, body: {} });
          state.customerActiveOrder = null;
          state.customerActiveQueue = null;
          state.lastActiveOrderId = null;
          closeCustomerDrawers();
          closeEntModal();
          await refreshAll();
          showToast("已恢复全部场站、排队队列与清分账本初始演示数据");
        } catch (err) {
          showToast(err.message, true);
        }
      });
    }
  }

  // ---------------- Guangzhou SVG Map Projection & Pan/Zoom ----------------
  // Geographically calibrated onto SVG viewBox 0 0 420 260 matching Pearl River & Central Axis
  function projectGzCoord(lat, lng) {
    const x = Math.max(28, Math.min(392, 45 + ((Number(lng) - 113.245) / 0.145) * 330));
    let y;
    const latNum = Number(lat);
    if (latNum >= 23.09) {
      y = 26 + (23.185 - latNum) * 1410;
    } else {
      y = 160 + (23.09 - latNum) * 715;
    }
    y = Math.max(22, Math.min(242, y));
    return { x: Number(x.toFixed(1)), y: Number(y.toFixed(1)) };
  }

  // Smart callout placement so dense Tianhe Central Axis & Haizhu stations never overlap
  function getPinCalloutSide(stationId) {
    if (stationId === "st_01") return "left";
    if (stationId === "st_04" || stationId === "st_05") return "below";
    return "right";
  }

  function applyMapTransform() {
    const g = document.getElementById("map-pan-group");
    if (!g) return;
    const cx = 210;
    const cy = 130;
    g.setAttribute(
      "transform",
      `translate(${cx + state.mapTx}, ${cy + state.mapTy}) scale(${state.mapScale}) translate(${-cx}, ${-cy})`
    );
  }

  function bindMapInteractions() {
    const viewport = document.getElementById("map-viewport");
    const btnIn = document.getElementById("map-zoom-in");
    const btnOut = document.getElementById("map-zoom-out");
    const btnReset = document.getElementById("map-zoom-reset");

    if (btnIn) {
      btnIn.addEventListener("click", () => {
        state.mapScale = Math.min(2.2, Number((state.mapScale + 0.25).toFixed(2)));
        applyMapTransform();
      });
    }
    if (btnOut) {
      btnOut.addEventListener("click", () => {
        state.mapScale = Math.max(1.0, Number((state.mapScale - 0.25).toFixed(2)));
        if (state.mapScale === 1.0) {
          state.mapTx = 0;
          state.mapTy = 0;
        }
        applyMapTransform();
      });
    }
    if (btnReset) {
      btnReset.addEventListener("click", () => {
        state.mapScale = 1.0;
        state.mapTx = 0;
        state.mapTy = 0;
        applyMapTransform();
      });
    }

    if (viewport) {
      viewport.addEventListener("pointerdown", (e) => {
        if (e.target.closest(".map-pin-group")) return;
        state.mapDragging = true;
        state.mapMoved = false;
        state.mapDragStartX = e.clientX - state.mapTx;
        state.mapDragStartY = e.clientY - state.mapTy;
        viewport.setPointerCapture(e.pointerId);
      });
      viewport.addEventListener("pointermove", (e) => {
        if (!state.mapDragging) return;
        const nx = e.clientX - state.mapDragStartX;
        const ny = e.clientY - state.mapDragStartY;
        if (Math.abs(nx - state.mapTx) > 3 || Math.abs(ny - state.mapTy) > 3) {
          state.mapMoved = true;
        }
        state.mapTx = Math.max(-140, Math.min(140, nx));
        state.mapTy = Math.max(-100, Math.min(100, ny));
        applyMapTransform();
      });
      const stopDrag = () => {
        state.mapDragging = false;
      };
      viewport.addEventListener("pointerup", stopDrag);
      viewport.addEventListener("pointercancel", stopDrag);
    }
  }

  function renderMapPins() {
    const layer = document.getElementById("map-pins-layer");
    const strip = document.getElementById("map-summary-strip");
    if (!layer) return;

    const sum = state.stationSummary;
    if (strip && sum) {
      strip.innerHTML = `
        <span>显示 <strong>${esc(sum.stationCount)}</strong> 站</span>
        <span class="sep">|</span>
        <span>闲置 <strong class="txt-green">${esc(sum.totalFreeGuns)}</strong>/${esc(sum.totalGuns)} 枪</span>
        <span class="sep">|</span>
        <span>排队 <strong class="txt-amber">${esc(sum.totalQueuingCars)}</strong> 车 (${esc(sum.queuingStationCount)}站)</span>
      `;
    }

    const visibleIds = new Set(state.stations.map((s) => s.id));
    const sourceList = state.allStationsMapCache.length > 0 ? state.allStationsMapCache : state.stations;

    // Draw selected station last so it stays on top
    const ordered = [...sourceList].sort((a, b) => {
      if (a.id === state.selectedStationId) return 1;
      if (b.id === state.selectedStationId) return -1;
      return 0;
    });

    const svgParts = [];
    ordered.forEach((st) => {
      const { x, y } = projectGzCoord(st.lat, st.lng);
      const hasFree = st.freeTotalGuns > 0;
      const isMaint = st.statusTag === "maintenance";
      const isSelected = st.id === state.selectedStationId;
      const isVisible = visibleIds.has(st.id);

      const mainColor = isMaint ? "#dc2626" : hasFree ? "#059669" : "#d97706";
      const bgFill = isMaint ? "#fef2f2" : hasFree ? "#ecfdf5" : "#fffbeb";
      const shortName = shortStationName(st.name);
      const statusText = isMaint
        ? "检修中"
        : hasFree
        ? `闲${st.freeTotalGuns} · ¥${fmtMoney(st.totalPrice)}`
        : `排${st.queueCount}车`;

      const labelStr = `${shortName} | ${statusText}`;
      const pillW = measureSvgLabelWidth(labelStr);
      const pillH = 20;
      const side = getPinCalloutSide(st.id);
      let pillX;
      let pillY;
      let lineX2;
      let lineY2;
      if (side === "left") {
        pillX = Math.max(8, x - pillW - 9);
        pillY = y - pillH / 2;
        lineX2 = pillX + pillW;
        lineY2 = y;
      } else if (side === "below") {
        pillX = Math.max(10, Math.min(410 - pillW, Math.round(x - pillW / 2)));
        pillY = y + 8;
        lineX2 = x;
        lineY2 = pillY;
      } else {
        pillX = Math.min(412 - pillW, x + 9);
        pillY = y - pillH / 2;
        lineX2 = pillX;
        lineY2 = y;
      }
      const textY = pillY + pillH / 2 + 3.5;
      const opacity = isVisible ? "1" : "0.28";

      svgParts.push(`
        <g class="map-pin-group" data-stid="${esc(st.id)}" opacity="${opacity}">
          ${
            isSelected
              ? `<circle cx="${x}" cy="${y}" r="11" fill="${mainColor}" opacity="0.22" />
                 <circle cx="${x}" cy="${y}" r="7.5" fill="none" stroke="${mainColor}" stroke-width="1.5" opacity="0.6" />`
              : ""
          }
          <line x1="${x}" y1="${y}" x2="${lineX2}" y2="${lineY2}" stroke="${mainColor}" stroke-width="1.4" />
          <circle cx="${x}" cy="${y}" r="${isSelected ? 5.2 : 4.2}" fill="${mainColor}" stroke="#ffffff" stroke-width="1.5" />
          <rect x="${pillX}" y="${pillY}" width="${pillW}" height="${pillH}" rx="6"
                fill="${isSelected ? mainColor : bgFill}"
                stroke="${mainColor}" stroke-width="${isSelected ? 1.6 : 1.1}" />
          <text x="${pillX + pillW / 2}" y="${textY}" text-anchor="middle"
                font-size="9.2" font-weight="700"
                fill="${isSelected ? "#ffffff" : mainColor}">${esc(labelStr)}</text>
        </g>
      `);
    });

    layer.innerHTML = svgParts.join("");

    layer.querySelectorAll(".map-pin-group").forEach((pin) => {
      pin.addEventListener("click", (e) => {
        e.stopPropagation();
        const stId = pin.getAttribute("data-stid");
        if (!stId) return;
        state.selectedStationId = stId;
        renderMapPins();
        renderStationCards();
        openStationDrawer(stId);
      });
    });
  }

  // ---------------- Customer Station List & Detail Drawer ----------------
  function renderStationCards() {
    const listEl = document.getElementById("c-station-list");
    if (!listEl) return;

    if (!state.stations.length) {
      listEl.innerHTML = `
        <div class="empty-box">
          <strong>未找到符合筛选条件的广州场站</strong>
          请尝试切换上方筛选标签或清空搜索关键词。
        </div>
      `;
      return;
    }

    listEl.innerHTML = state.stations
      .map((st) => {
        const hasFree = st.freeTotalGuns > 0;
        const isSelected = st.id === state.selectedStationId;
        const fastBadge =
          st.totalFastGuns > 0
            ? `<span class="badge-gun ${st.freeFastGuns > 0 ? "has-free" : "no-free"}">⚡ 快充 闲${st.freeFastGuns}/${st.totalFastGuns}</span>`
            : "";
        const slowBadge =
          st.totalSlowGuns > 0
            ? `<span class="badge-gun ${st.freeSlowGuns > 0 ? "has-free" : "no-free"}">🔌 慢充 闲${st.freeSlowGuns}/${st.totalSlowGuns}</span>`
            : "";
        const queueBadge = hasFree
          ? `<span class="badge-queue queue-none">免排队 · 随到随充</span>`
          : `<span class="badge-queue queue-active">⏳ 排队 ${st.queueCount} 车 · 约等 ${st.estimatedWaitMinutes} 分钟</span>`;

        const ctaLabel = hasFree ? "选枪直充" : "取号排队";
        const ctaClass = hasFree ? "cta-charge" : "cta-queue";

        return `
          <article class="st-card ${hasFree ? "" : "is-queuing"} ${isSelected ? "selected" : ""}" data-stid="${esc(st.id)}">
            <div class="st-row-top">
              <div>
                <div class="st-name">${esc(st.name)}</div>
                <div class="st-addr">${esc(st.district)} · 距您 ${esc(st.distanceKm)}km · ${esc(st.address)}</div>
              </div>
              <div class="st-price-box">
                <div class="st-price-val">¥${fmtMoney(st.totalPrice)}<small>/度</small></div>
                <span class="st-period-tag">当前${esc(st.periodLabel)}</span>
              </div>
            </div>
            <div class="st-row-mid">
              ${fastBadge}
              ${slowBadge}
              ${queueBadge}
            </div>
            <div class="st-row-bot">
              <div class="st-split-meta">
                <span>价费分离：电费 ¥${fmtMoney(st.elecPrice)} + 服务费 ¥${fmtMoney(st.servicePrice)}</span>
                <span class="st-park-tag">🅿️ ${esc(st.parkingRule)}</span>
              </div>
              <button type="button" class="btn-st-cta ${ctaClass}" data-open-stid="${esc(st.id)}">${ctaLabel}</button>
            </div>
          </article>
        `;
      })
      .join("");

    listEl.querySelectorAll(".st-card").forEach((card) => {
      card.addEventListener("click", () => {
        const stId = card.getAttribute("data-stid");
        state.selectedStationId = stId;
        renderMapPins();
        renderStationCards();
        openStationDrawer(stId);
      });
    });
  }

  function formatQueueVehicleItem(v, idx) {
    if (typeof v === "string") return v;
    if (v && typeof v === "object") {
      const no = v.queueNo || `Q0${idx + 1}`;
      const plate = v.plateNumber || v.plate || "粤A·车主";
      return `${no}(${plate})`;
    }
    return `排队车#${idx + 1}`;
  }

  function findStationById(stationId) {
    return (
      state.stations.find((s) => s.id === stationId) ||
      state.allStationsMapCache.find((s) => s.id === stationId) ||
      null
    );
  }

  function openStationDrawer(stationId) {
    const st = findStationById(stationId);
    const drawer = document.getElementById("c-station-drawer");
    const body = document.getElementById("c-station-drawer-body");
    if (!st || !drawer || !body) return;

    state.selectedStationId = stationId;
    const hasFree = st.freeTotalGuns > 0;
    const myQueueHere =
      state.customerActiveQueue && state.customerActiveQueue.stationId === st.id
        ? state.customerActiveQueue
        : null;

    const queuePlatesText =
      st.queueVehicles && st.queueVehicles.length
        ? st.queueVehicles.map(formatQueueVehicleItem).join(" 、 ")
        : "当前无排队车辆";

    let queueBlockHtml = "";
    if (!hasFree) {
      queueBlockHtml = `
        <div class="detail-queue-box">
          <div class="dq-top">
            <span class="dq-title">⏳ 满桩排队看板：当前 ${esc(st.queueCount)} 车排队</span>
            <span class="status-tag st-pending">预计等 ${esc(st.estimatedWaitMinutes)} 分钟</span>
          </div>
          <div class="dq-plates">排队队列：${esc(queuePlatesText)}</div>
          ${
            myQueueHere
              ? `<button type="button" class="btn-danger-outline-full" id="btn-drawer-cancel-queue">
                   已取号 ${esc(myQueueHere.queueNo)}（前方 ${esc(myQueueHere.aheadCount)} 车）· 点击取消排队
                 </button>`
              : `<button type="button" class="btn-amber-full" id="btn-drawer-join-queue">
                   立即取号排队（空出充电枪自动顺延提醒）
                 </button>`
          }
        </div>
      `;
    } else {
      queueBlockHtml = `
        <div style="background:var(--green-bg);border:1px solid var(--green-bd);border-radius:9px;padding:8px 11px;margin:10px 0;font-size:12px;color:var(--green-600);font-weight:600;">
          ✅ 当前闲置 ${esc(st.freeTotalGuns)} 把充电枪（快充 ${esc(st.freeFastGuns)} / 慢充 ${esc(st.freeSlowGuns)}），免排队插枪即充
        </div>
      `;
    }

    const scheduleRows = (st.priceSchedule || [])
      .map((p) => {
        const isCurrent = String(st.periodLabel || "").startsWith(p.period);
        return `
        <tr style="${isCurrent ? "background:#ecfdf5;font-weight:700;" : ""}">
          <td>${esc(p.period)}${isCurrent ? " (本站执行)" : ""}</td>
          <td>${esc(p.timeRange)}</td>
          <td>¥${fmtMoney(p.elecPrice)}</td>
          <td>¥${fmtMoney(p.servicePrice)}</td>
          <td><strong>¥${fmtMoney(p.totalPrice)}</strong></td>
        </tr>
      `;
      })
      .join("");

    const gunsHtml = (st.guns || [])
      .map((g) => {
        const isIdle = g.status === "idle";
        const isCharging = g.status === "charging";
        const typeText = g.type === "slow" ? "交流慢充" : "直流快充";
        let rightHtml = "";
        if (isIdle) {
          rightHtml = `
            <div class="gun-actions">
              <button type="button" class="btn-link-fault" data-report-gun="${esc(g.gunId)}" data-report-label="${esc(g.label)}">报修</button>
              <button type="button" class="btn-st-cta cta-charge" data-start-gun="${esc(g.gunId)}">预付¥50充电</button>
            </div>
          `;
        } else if (isCharging) {
          rightHtml = `<span class="status-tag st-progress">充电中${g.currentSoc ? ` · SOC ${Math.round(Number(g.currentSoc))}%` : ""}</span>`;
        } else {
          rightHtml = `<span class="status-tag st-rejected">故障停用</span>`;
        }

        const isReportingThis = state.faultReportGunId === g.gunId;
        const reportFormHtml = isReportingThis
          ? `
            <div style="margin-top:8px;padding-top:8px;border-top:1px dashed #cbd5e1;width:100%;">
              <div style="font-size:11.5px;font-weight:600;margin-bottom:5px;color:#dc2626;">提交枪口异常报修（将直达驻站运维工单池）：</div>
              <div style="display:flex;gap:6px;">
                <input type="text" id="inline-fault-reason" value="枪头卡扣异常无法锁紧启动" style="flex:1;padding:5px 8px;border:1px solid #cbd5e1;border-radius:6px;font-size:12px;" />
                <button type="button" class="btn-xs btn-action" data-confirm-fault="${esc(g.gunId)}" style="background:#dc2626;border-color:#dc2626;">提交报修</button>
                <button type="button" class="btn-xs" id="btn-cancel-inline-fault">取消</button>
              </div>
            </div>
          `
          : "";

        return `
          <div class="gun-item ${isIdle ? "gun-idle" : g.status === "fault" ? "gun-fault" : ""}" style="flex-wrap:wrap;">
            <div>
              <div class="gun-title">${esc(g.label)} <small style="font-weight:500;color:#64748b;">(${esc(g.powerKw)}kW ${typeText})</small></div>
              <div class="gun-sub">终端编号 ${esc(g.gunCode || g.gunId)}${g.faultReason ? ` · <span class="txt-red">${esc(g.faultReason)}</span>` : ""}</div>
            </div>
            ${rightHtml}
            ${reportFormHtml}
          </div>
        `;
      })
      .join("");

    body.innerHTML = `
      <div class="c-drawer-header">
        <div>
          <h3>${esc(st.name)}</h3>
          <div style="font-size:11.5px;color:#64748b;">运营方：${esc(st.merchantName)} · ${esc(st.parkingRule)}</div>
        </div>
        <button type="button" class="btn-close" id="btn-close-st-drawer">✕</button>
      </div>

      ${queueBlockHtml}

      <div style="margin-top:10px;">
        <div style="display:flex;justify-content:space-between;align-items:baseline;">
          <strong style="font-size:12.5px;">广州市分时电价公示（本站演示执行：${esc(st.periodLabel)}）</strong>
          <span style="font-size:11px;color:#059669;">${esc(st.nextLowPeriodTip || "")}</span>
        </div>
        <table class="price-mini-table">
          <thead>
            <tr>
              <th>时段</th>
              <th>广州执行时间</th>
              <th>电费</th>
              <th>服务费</th>
              <th>合计/度</th>
            </tr>
          </thead>
          <tbody>${scheduleRows}</tbody>
        </table>
      </div>

      <div>
        <strong style="font-size:12.5px;">选择终端充电枪（预付 ¥50 自动按实扣费，余款原路秒退）</strong>
        <div class="gun-grid">${gunsHtml}</div>
      </div>
    `;

    drawer.classList.remove("hidden");

    document.getElementById("btn-close-st-drawer").addEventListener("click", () => {
      state.faultReportGunId = null;
      drawer.classList.add("hidden");
    });

    const joinBtn = document.getElementById("btn-drawer-join-queue");
    if (joinBtn) {
      joinBtn.addEventListener("click", () => handleCustomerQueue(st.id, "join"));
    }
    const cancelBtn = document.getElementById("btn-drawer-cancel-queue");
    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => handleCustomerQueue(st.id, "cancel"));
    }

    body.querySelectorAll("[data-start-gun]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const gunId = btn.getAttribute("data-start-gun");
        handleStartCharging(st.id, gunId);
      });
    });

    body.querySelectorAll("[data-report-gun]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!ensureCustomerLoggedIn("请先登录车主账号后再提交设备故障报修")) return;
        state.faultReportGunId = btn.getAttribute("data-report-gun");
        openStationDrawer(st.id);
      });
    });

    const cancelInlineFault = document.getElementById("btn-cancel-inline-fault");
    if (cancelInlineFault) {
      cancelInlineFault.addEventListener("click", () => {
        state.faultReportGunId = null;
        openStationDrawer(st.id);
      });
    }

    body.querySelectorAll("[data-confirm-fault]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const gunId = btn.getAttribute("data-confirm-fault");
        const reasonInput = document.getElementById("inline-fault-reason");
        const reason = (reasonInput && reasonInput.value.trim()) || "枪头卡扣异常";
        await handleReportFault(st.id, gunId, reason);
      });
    });
  }

  function closeCustomerDrawers() {
    ["c-station-drawer", "c-login-drawer", "c-receipt-modal"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.classList.add("hidden");
    });
    state.faultReportGunId = null;
  }

  // ---------------- Customer Auth & Actions ----------------
  function ensureCustomerLoggedIn(tipMessage) {
    if (state.customerToken && state.customerUser) return true;
    if (tipMessage) showToast(tipMessage);
    openCustomerLoginDrawer();
    return false;
  }

  function openCustomerLoginDrawer() {
    const drawer = document.getElementById("c-login-drawer");
    const errEl = document.getElementById("c-login-error");
    const logoutArea = document.getElementById("c-logout-area");
    if (errEl) errEl.classList.add("hidden");
    if (logoutArea) {
      logoutArea.classList.toggle("hidden", !state.customerUser);
    }
    if (drawer) drawer.classList.remove("hidden");
  }

  function renderCustomerAuthHeader() {
    const chip = document.getElementById("btn-c-auth");
    const lbl = document.getElementById("c-user-label");
    if (!chip || !lbl) return;
    if (state.customerUser) {
      chip.classList.add("logged-in");
      lbl.textContent = `${state.customerUser.displayName} · ${state.customerUser.plateNumber || ""}`;
    } else {
      chip.classList.remove("logged-in");
      lbl.textContent = "车主登录";
    }
  }

  async function doCustomerLogin(username, password) {
    const seq = ++state.custLoginSeq;
    const errEl = document.getElementById("c-login-error");
    if (errEl) errEl.classList.add("hidden");
    try {
      const data = await apiRequest("/api/auth/login", {
        method: "POST",
        body: { portal: "customer", username, password },
      });
      if (seq !== state.custLoginSeq) return;
      state.customerToken = data.token;
      state.customerUser = data.user;
      sessionStorage.setItem(STORAGE_CUST_TOKEN, data.token);
      document.getElementById("c-login-drawer").classList.add("hidden");
      renderCustomerAuthHeader();
      await fetchCustomerState();
      renderCustomerPanels();
      showToast(`已登录车主账号：${data.user.displayName} (${data.user.plateNumber})`);
    } catch (err) {
      if (errEl) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      } else {
        showToast(err.message, true);
      }
    }
  }

  async function handleCustomerQueue(stationId, action) {
    if (!ensureCustomerLoggedIn("取号排队前请先登录新能源车主账号")) return;
    try {
      await apiRequest("/api/queue", {
        method: "POST",
        token: state.customerToken,
        body: { stationId, action },
      });
      await refreshAll();
      if (action === "join") {
        showToast("取号排队成功！右侧企业后台排队车数已同步 +1");
        document.getElementById("c-station-drawer").classList.add("hidden");
        switchCustomerTab("active");
      } else {
        showToast("已取消排队票号");
        const drawer = document.getElementById("c-station-drawer");
        if (drawer && !drawer.classList.contains("hidden")) {
          openStationDrawer(stationId);
        }
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleStartCharging(stationId, gunId) {
    if (!ensureCustomerLoggedIn("扫码启动充电前请先登录车主账号")) return;
    try {
      const data = await apiRequest("/api/orders/start", {
        method: "POST",
        token: state.customerToken,
        body: { stationId, gunId, prepayAmount: 50.0 },
      });
      const ord = data.order;
      state.lastActiveOrderId = ord.orderId || ord.id;
      document.getElementById("c-station-drawer").classList.add("hidden");
      await refreshAll();
      switchCustomerTab("active");
      showToast("预付 ¥50.00 校验通过，充电桩已合闸输出功率！");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleStopCharging(orderId) {
    const reqToken = state.customerToken;
    if (!reqToken || !orderId) return;
    try {
      const data = await apiRequest(`/api/orders/${encodeURIComponent(orderId)}/stop`, {
        method: "POST",
        token: reqToken,
        body: {},
      });
      if (state.customerToken !== reqToken) return;
      state.customerActiveOrder = null;
      state.lastActiveOrderId = null;
      await refreshAll();
      if (state.customerToken !== reqToken) return;
      openReceiptModal(data.order);
      showToast("充电结束，未用完预付款已自动原路退回，清分流水已入账！");
    } catch (err) {
      if (state.customerToken === reqToken) showToast(err.message, true);
    }
  }

  async function handleReportFault(stationId, gunId, reason) {
    if (!ensureCustomerLoggedIn("请先登录车主账号")) return;
    try {
      await apiRequest("/api/customer/report-fault", {
        method: "POST",
        token: state.customerToken,
        body: { stationId, gunId, reason },
      });
      state.faultReportGunId = null;
      await refreshAll();
      openStationDrawer(stationId);
      showToast("故障已上报！该枪已停用锁定，维修工单已推送至企业运维端");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function openReceiptModal(order) {
    const modal = document.getElementById("c-receipt-modal");
    const body = document.getElementById("c-receipt-body");
    if (!modal || !body || !order) return;
    const oid = order.orderId || order.id;
    const kwh = order.kwh ?? order.chargedKwh ?? 0;
    const prepay = order.prepayAmount ?? 50;
    const actual = order.actualAmount ?? order.currentAmount ?? 0;
    const refund = order.refundAmount ?? Math.max(0, prepay - actual);
    const elecFee = order.elecFee ?? 0;
    const serviceFee = order.serviceFee ?? 0;

    body.innerHTML = `
      <div class="c-drawer-header">
        <h3>充电结算与自动退差凭证</h3>
        <button type="button" class="btn-close" id="btn-close-receipt">✕</button>
      </div>
      <div class="receipt-hero">
        <span class="rc-badge">✅ 价费分离结算完成</span>
        <div class="rc-amt">¥${fmtMoney(actual)}</div>
        <div style="font-size:11.5px;color:#64748b;">实扣总金额（订单号 ${esc(oid)}）</div>
      </div>
      <div class="receipt-rows">
        <div class="receipt-row"><span>充电场站</span><strong>${esc(order.stationName || order.stationId)}</strong></div>
        <div class="receipt-row"><span>终端枪口</span><span>${esc(order.gunLabel || order.gunId)}</span></div>
        <div class="receipt-row"><span>结算电量</span><strong>${fmtKwh(kwh)} 度 (kWh)</strong></div>
        <div class="receipt-row"><span>充电电费 (¥${fmtMoney(order.elecPrice)}/度)</span><span>¥${fmtMoney(elecFee)}</span></div>
        <div class="receipt-row"><span>充电服务费 (¥${fmtMoney(order.servicePrice)}/度)</span><span>¥${fmtMoney(serviceFee)}</span></div>
        <div class="receipt-row"><span>启动预付冻结</span><span>¥${fmtMoney(prepay)}</span></div>
        <div class="receipt-row is-refund">
          <span>原路自动退回差额</span>
          <span>+ ¥${fmtMoney(refund)}</span>
        </div>
      </div>
      <div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:8px;padding:8px 10px;font-size:11.5px;color:#1d4ed8;margin-bottom:12px;">
        💡 后台统一清分引擎已同步将该笔实扣款拆分为：<strong>电费专户归集 + 分站商家90%服务费分成 + 平台10%技术费</strong>，可在右侧企业后台核对分账账本。
      </div>
      <button type="button" class="btn-primary-full" id="btn-ok-receipt">我知道了</button>
    `;
    modal.classList.remove("hidden");

    const closeFn = () => modal.classList.add("hidden");
    document.getElementById("btn-close-receipt").addEventListener("click", closeFn);
    document.getElementById("btn-ok-receipt").addEventListener("click", closeFn);
  }

  // ---------------- Render Customer Active Tab, Sticky Banner & Orders Tab ----------------
  function switchCustomerTab(tabName) {
    state.activeCustomerTab = tabName;
    document.querySelectorAll(".c-tab-item").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-ctab") === tabName);
    });
    document.getElementById("c-pane-find").classList.toggle("active", tabName === "find");
    document.getElementById("c-pane-active").classList.toggle("active", tabName === "active");
    document.getElementById("c-pane-orders").classList.toggle("active", tabName === "orders");
  }

  function renderCustomerPanels() {
    const sticky = document.getElementById("c-sticky-status");
    const dot = document.getElementById("c-active-dot");
    const activeBox = document.getElementById("c-active-container");
    const ordersBox = document.getElementById("c-orders-container");

    const ord = state.customerActiveOrder;
    const que = state.customerActiveQueue;

    if (dot) {
      dot.classList.toggle("hidden", !ord && !que);
    }

    // Sticky top status bar
    if (sticky) {
      if (ord) {
        const kwh = ord.kwh ?? ord.chargedKwh ?? 0;
        const amt = ord.currentAmount ?? ord.actualAmount ?? 0;
        const soc = Math.round(Number(ord.currentSoc ?? ord.soc ?? 35));
        sticky.className = "c-sticky-status is-charging";
        sticky.innerHTML = `
          <span>⚡ 正在充电 · SOC ${esc(soc)}% · ${fmtKwh(kwh)}度 · ¥${fmtMoney(amt)}</span>
          <span class="c-sticky-btn">查看/停充</span>
        `;
      } else if (que) {
        sticky.className = "c-sticky-status is-queuing";
        sticky.innerHTML = `
          <span>⏳ 排队中 ${esc(que.stationName)} · 票号 ${esc(que.queueNo)} (前方${esc(que.aheadCount)}车)</span>
          <span class="c-sticky-btn">查看进度</span>
        `;
      } else {
        sticky.className = "c-sticky-status hidden";
        sticky.innerHTML = "";
      }
    }

    // Active Tab Content
    if (activeBox) {
      if (!state.customerUser) {
        activeBox.innerHTML = `
          <div class="empty-box">
            <strong>尚未登录车主账号</strong>
            登录后可实时查看您的满桩排队叫号进度与动态充电功率遥测。
            <div style="margin-top:12px;">
              <button type="button" class="btn-primary-full" id="btn-active-go-login">立即登录车主账号</button>
            </div>
          </div>
        `;
        const btn = document.getElementById("btn-active-go-login");
        if (btn) btn.addEventListener("click", openCustomerLoginDrawer);
      } else if (ord) {
        const oid = ord.orderId || ord.id;
        const soc = Math.min(99, Math.round(Number(ord.currentSoc ?? ord.soc ?? 35)));
        const kwh = ord.kwh ?? ord.chargedKwh ?? 0;
        const prepay = ord.prepayAmount ?? 50;
        const curAmt = ord.currentAmount ?? 0;
        const estRefund = Math.max(0, prepay - curAmt);

        activeBox.innerHTML = `
          <div class="telemetry-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <div>
                <div style="font-size:14px;font-weight:700;">${esc(ord.stationName)}</div>
                <div style="font-size:11.5px;color:#64748b;">${esc(ord.gunLabel || ord.gunId)} · 车牌 ${esc(state.customerUser.plateNumber)}</div>
              </div>
              <span class="status-tag st-done">直流输出中</span>
            </div>

            <div class="tele-soc-hero">
              <div style="font-size:11.5px;color:#059669;font-weight:600;">车辆电池实时荷电状态 (SOC)</div>
              <div class="tele-soc-num">${esc(soc)}%</div>
              <div style="padding:0 18px;">
                <div class="soc-progress-track">
                  <div class="soc-progress-fill" style="width:${soc}%"></div>
                </div>
              </div>
            </div>

            <div class="tele-metrics-grid">
              <div class="tele-metric">
                <span>实时已充电量</span>
                <strong>${fmtKwh(kwh)} 度</strong>
              </div>
              <div class="tele-metric">
                <span>当前累计金额</span>
                <strong class="txt-green">¥${fmtMoney(curAmt)}</strong>
              </div>
              <div class="tele-metric">
                <span>电费 / 服务费明细</span>
                <strong style="font-size:12.5px;">¥${fmtMoney(ord.elecFee)} + ¥${fmtMoney(ord.serviceFee)}</strong>
              </div>
              <div class="tele-metric">
                <span>预付 ¥${fmtMoney(prepay)} 预计退差</span>
                <strong class="txt-blue">¥${fmtMoney(estRefund)}</strong>
              </div>
            </div>

            <button type="button" class="btn-danger-full" id="btn-stop-active-order">
              结束充电并结算（余款 ¥${fmtMoney(estRefund)} 原路秒退）
            </button>
          </div>
        `;
        const stopBtn = document.getElementById("btn-stop-active-order");
        if (stopBtn) {
          stopBtn.addEventListener("click", () => handleStopCharging(oid));
        }
      } else if (que) {
        activeBox.innerHTML = `
          <div class="telemetry-card" style="border-color:var(--amber-bd);">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <strong style="font-size:14.5px;">⏳ 满桩排队电子票号</strong>
              <span class="status-tag st-pending">等待空枪</span>
            </div>
            <div style="text-align:center;padding:14px 0;background:var(--amber-bg);border-radius:10px;margin-bottom:12px;">
              <div style="font-size:11.5px;color:#92400e;">您的排队号码</div>
              <div style="font-size:32px;font-weight:800;color:#d97706;">${esc(que.queueNo)}</div>
              <div style="font-size:12px;color:#b45309;">${esc(que.stationName)} · 车牌 ${esc(que.plateNumber)}</div>
            </div>
            <div class="tele-metrics-grid">
              <div class="tele-metric">
                <span>前方等待车辆</span>
                <strong>${esc(que.aheadCount)} 辆</strong>
              </div>
              <div class="tele-metric">
                <span>预计等待时长</span>
                <strong class="txt-amber">约 ${esc(que.estimatedWaitMinutes)} 分钟</strong>
              </div>
            </div>
            <div style="display:flex;gap:8px;">
              <button type="button" class="btn-outline-sm" style="flex:1;padding:9px;" id="btn-queue-view-st">查看场站桩况</button>
              <button type="button" class="btn-danger-outline-full" style="flex:1;" id="btn-queue-cancel-now">取消排队</button>
            </div>
          </div>
        `;
        document.getElementById("btn-queue-view-st").addEventListener("click", () => {
          openStationDrawer(que.stationId);
        });
        document.getElementById("btn-queue-cancel-now").addEventListener("click", () => {
          handleCustomerQueue(que.stationId, "cancel");
        });
      } else {
        activeBox.innerHTML = `
          <div class="empty-box">
            <strong>当前暂无进行中的充电或排队</strong>
            您可以在「找桩地图」选择空闲场站扫码直充，或在满桩热门站点一键取号排队。
            <div style="margin-top:12px;">
              <button type="button" class="btn-primary-full" id="btn-go-find-map">前往广州地图找桩</button>
            </div>
          </div>
        `;
        document.getElementById("btn-go-find-map").addEventListener("click", () => switchCustomerTab("find"));
      }
    }

    // Orders & Account Tab Content
    if (ordersBox) {
      if (!state.customerUser) {
        ordersBox.innerHTML = `
          <div class="empty-box">
            <strong>登录查看历史充电账单与退差明细</strong>
            客户门户与企业后台严格分离，仅本人可见历史充电与原路退款记录。
            <div style="margin-top:12px;">
              <button type="button" class="btn-primary-full" id="btn-orders-go-login">车主登录 / 切换测试车主</button>
            </div>
          </div>
        `;
        document.getElementById("btn-orders-go-login").addEventListener("click", openCustomerLoginDrawer);
      } else {
        const listHtml =
          state.customerOrders && state.customerOrders.length
            ? state.customerOrders
                .map((o) => {
                  const oid = o.orderId || o.id;
                  const isChg = o.status === "charging";
                  const kwh = o.kwh ?? o.chargedKwh ?? 0;
                  const amt = isChg ? o.currentAmount : o.actualAmount;
                  const refund = o.refundAmount ?? 0;
                  return `
                    <div class="order-hist-card">
                      <div class="order-hist-top">
                        <span>${esc(o.stationName || o.stationId)}</span>
                        <span class="status-tag ${isChg ? "st-progress" : "st-done"}">${isChg ? "充电中" : "已结算退差"}</span>
                      </div>
                      <div style="color:#64748b;display:flex;justify-content:space-between;margin-bottom:4px;">
                        <span>单号 ${esc(oid)} · ${esc(o.gunLabel || o.gunId)}</span>
                        <strong>¥${fmtMoney(amt)}</strong>
                      </div>
                      <div style="color:#475569;display:flex;justify-content:space-between;font-size:11.5px;">
                        <span>电量 ${fmtKwh(kwh)} 度 (电费¥${fmtMoney(o.elecFee)} + 服务费¥${fmtMoney(o.serviceFee)})</span>
                        ${!isChg ? `<span class="txt-green">已退差 ¥${fmtMoney(refund)}</span>` : ""}
                      </div>
                    </div>
                  `;
                })
                .join("")
            : `<div class="empty-box">暂无个人充电历史账单，快去选一把空闲枪体验预付充电吧！</div>`;

        ordersBox.innerHTML = `
          <div class="order-hist-card" style="background:#f8fafc;display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
            <div>
              <div style="font-weight:700;font-size:13.5px;">${esc(state.customerUser.displayName)} (${esc(state.customerUser.plateNumber)})</div>
              <div style="font-size:11.5px;color:#64748b;">账号 ${esc(state.customerUser.username)} · 认证新能源个人车主</div>
            </div>
            <button type="button" class="btn-xs" id="btn-switch-cust-acct">切换/退出</button>
          </div>
          <div style="font-size:12.5px;font-weight:700;margin-bottom:8px;">我的充电与退差账单</div>
          ${listHtml}
        `;
        document.getElementById("btn-switch-cust-acct").addEventListener("click", openCustomerLoginDrawer);
      }
    }
  }

  function bindCustomerControls() {
    document.getElementById("btn-c-auth").addEventListener("click", openCustomerLoginDrawer);
    document.getElementById("btn-close-c-login").addEventListener("click", () => {
      document.getElementById("c-login-drawer").classList.add("hidden");
    });

    document.getElementById("c-login-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const u = document.getElementById("c-login-user").value.trim();
      const p = document.getElementById("c-login-pass").value.trim();
      doCustomerLogin(u, p);
    });

    document.querySelectorAll("[data-cuser]").forEach((chip) => {
      chip.addEventListener("click", () => {
        const u = chip.getAttribute("data-cuser");
        const p = chip.getAttribute("data-cpass");
        document.getElementById("c-login-user").value = u;
        document.getElementById("c-login-pass").value = p;
        doCustomerLogin(u, p);
      });
    });

    document.getElementById("btn-c-logout").addEventListener("click", async () => {
      if (state.customerToken) {
        await apiRequest("/api/auth/logout", { method: "POST", token: state.customerToken, body: {} }).catch(() => {});
      }
      state.customerToken = "";
      state.customerUser = null;
      state.customerActiveOrder = null;
      state.customerActiveQueue = null;
      state.customerOrders = [];
      sessionStorage.removeItem(STORAGE_CUST_TOKEN);
      document.getElementById("c-login-drawer").classList.add("hidden");
      renderCustomerAuthHeader();
      renderCustomerPanels();
      showToast("已退出车主账号");
    });

    // Bottom navigation tabs
    document.querySelectorAll(".c-tab-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        switchCustomerTab(btn.getAttribute("data-ctab") || "find");
      });
    });

    // Sticky status bar jump
    document.getElementById("c-sticky-status").addEventListener("click", () => {
      switchCustomerTab("active");
    });

    // Filter pills
    document.querySelectorAll("#c-filter-pills .pill-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        state.stationFilter = btn.getAttribute("data-filter") || "all";
        document.querySelectorAll("#c-filter-pills .pill-btn").forEach((b) => b.classList.toggle("active", b === btn));
        await fetchStations().catch((err) => showToast(err.message, true));
      });
    });

    // Search input
    let searchTimer = null;
    const searchInput = document.getElementById("c-search-input");
    searchInput.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(async () => {
        state.stationKeyword = searchInput.value.trim();
        await fetchStations().catch(() => {});
      }, 200);
    });

    // Backdrop click to close mobile drawers
    ["c-station-drawer", "c-login-drawer", "c-receipt-modal"].forEach((id) => {
      const backdrop = document.getElementById(id);
      if (backdrop) {
        backdrop.addEventListener("click", (e) => {
          if (e.target === backdrop) backdrop.classList.add("hidden");
        });
      }
    });
  }

  // ---------------- Enterprise Portal Auth & RBAC Workspace ----------------
  async function doEnterpriseLogin(username, password) {
    const seq = ++state.entLoginSeq;
    const errEl = document.getElementById("ent-login-error");
    if (errEl) errEl.classList.add("hidden");
    try {
      const data = await apiRequest("/api/auth/login", {
        method: "POST",
        body: { portal: "enterprise", username, password },
      });
      if (seq !== state.entLoginSeq) return;
      state.enterpriseToken = data.token;
      state.enterpriseUser = data.user;
      state.entDashboard = null;
      sessionStorage.setItem(STORAGE_ENT_TOKEN, data.token);
      state.entActiveTab = "stations";
      await fetchEnterpriseDashboard();
      renderEnterpriseView();
      showToast(`欢迎进入企业工作台：${data.user.orgName} (${data.user.displayName})`);
    } catch (err) {
      if (errEl) {
        errEl.textContent = `鉴权拒绝：${err.message}`;
        errEl.classList.remove("hidden");
      } else {
        showToast(err.message, true);
      }
    }
  }

  function renderEnterpriseView() {
    const loginScreen = document.getElementById("ent-login-screen");
    const workspace = document.getElementById("ent-workspace");
    if (!state.enterpriseUser || !state.entDashboard) {
      loginScreen.classList.remove("hidden");
      workspace.classList.add("hidden");
      return;
    }

    loginScreen.classList.add("hidden");
    workspace.classList.remove("hidden");

    const user = state.enterpriseUser;
    const dash = state.entDashboard;
    const role = dash.roleView || user.role;

    // Header Role Badge & Scope Notice
    const badge = document.getElementById("ent-role-badge");
    const orgTitle = document.getElementById("ent-org-title");
    const scopeNote = document.getElementById("ent-scope-note");
    const userName = document.getElementById("ent-user-name");

    orgTitle.textContent = user.orgName || "企业运营管理后台";
    userName.textContent = `${user.displayName} (${user.username})`;

    if (role === "hq_admin") {
      badge.className = "rp-tag tag-hq";
      badge.textContent = "平台总控";
      scopeNote.textContent = "全网 7 座广州场站全局监控 · 统一资金清分母户托管 · 分站商家提现审批与工单督办";
    } else if (role === "merchant") {
      badge.className = "rp-tag tag-mch";
      badge.textContent = "分站商家";
      scopeNote.textContent = `多租户行级隔离 (${user.merchantId})：仅展示贵司名下场站、专属分账子账本及提现申请`;
    } else {
      badge.className = "rp-tag tag-ops";
      badge.textContent = "驻站运维";
      scopeNote.textContent = "职责分离（管桩不见钱）：开放全城充电枪状态管控与维修工单闭环，已物理屏蔽全部财务账本";
    }

    renderEnterpriseKpis(role, dash.metrics || {});
    renderEnterpriseTabs(role, dash);
    renderEnterpriseContent(role, dash);
  }

  function renderEnterpriseKpis(role, m) {
    const grid = document.getElementById("ent-kpi-grid");
    if (!grid) return;

    if (role === "hq_admin") {
      grid.innerHTML = `
        <div class="kpi-card">
          <div class="kpi-label">全网接入场站 / 总枪数</div>
          <div class="kpi-value">${esc(m.stationCount)} 站 / ${esc(m.totalGuns)} 枪</div>
          <div class="kpi-sub"><span class="txt-green">闲${esc(m.idleGuns)}</span> · <span class="txt-blue">充${esc(m.chargingGuns)}</span> · <span class="txt-red">故${esc(m.faultGuns)}</span></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">全网排队等待车辆</div>
          <div class="kpi-value txt-amber">${esc(m.totalQueuingCars)} 辆</div>
          <div class="kpi-sub">满桩场站实时排队汇总</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">统一清分收款总流水</div>
          <div class="kpi-value">¥${fmtMoney(m.escrowTotalAmount)}</div>
          <div class="kpi-sub">已清分 ${esc(m.orderCount)} 笔完结订单</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">电费专户归集池</div>
          <div class="kpi-value txt-blue">¥${fmtMoney(m.gridPoolAmount)}</div>
          <div class="kpi-sub">定向结算供电局基础电费</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">商家可提现子账本合计</div>
          <div class="kpi-value txt-green">¥${fmtMoney(m.merchantAvailableTotal)}</div>
          <div class="kpi-sub">待审批提现 <strong class="txt-amber">${esc(m.pendingWithdrawalCount)}</strong> 笔</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">平台技术清分费收益</div>
          <div class="kpi-value">¥${fmtMoney(m.platformFeeTotal)}</div>
          <div class="kpi-sub">按服务费 10% 自动分账留存</div>
        </div>
      `;
    } else if (role === "merchant") {
      grid.innerHTML = `
        <div class="kpi-card">
          <div class="kpi-label">名下管辖场站 / 枪数</div>
          <div class="kpi-value">${esc(m.stationCount)} 站 / ${esc(m.totalGuns)} 枪</div>
          <div class="kpi-sub"><span class="txt-green">闲${esc(m.idleGuns)}</span> · <span class="txt-blue">充${esc(m.chargingGuns)}</span> · <span class="txt-red">故${esc(m.faultGuns)}</span></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">名下站点排队车数</div>
          <div class="kpi-value txt-amber">${esc(m.totalQueuingCars)} 辆</div>
          <div class="kpi-sub">车主排队实时同步</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">本商户可提现分账余额</div>
          <div class="kpi-value txt-green">¥${fmtMoney(m.merchantAvailableBalance)}</div>
          <div class="kpi-sub">服务费 90% 实时清分入账</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">累计已获批提现金额</div>
          <div class="kpi-value">¥${fmtMoney(m.merchantTotalSettled)}</div>
          <div class="kpi-sub">总控审批划付至商户对公户</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">名下场站代归集电费</div>
          <div class="kpi-value txt-blue">¥${fmtMoney(m.merchantGridElecTotal)}</div>
          <div class="kpi-sub">累计已清分 ${esc(m.orderCount)} 笔订单</div>
        </div>
      `;
    } else {
      // ops: ZERO financial numbers
      grid.innerHTML = `
        <div class="kpi-card">
          <div class="kpi-label">巡检覆盖广州场站</div>
          <div class="kpi-value">${esc(m.stationCount)} 座</div>
          <div class="kpi-sub">全城公共站点终端在线</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">空闲正常充电枪</div>
          <div class="kpi-value txt-green">${esc(m.idleGuns)} / ${esc(m.totalGuns)}</div>
          <div class="kpi-sub">可随时对外供电</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">当前在充输出枪口</div>
          <div class="kpi-value txt-blue">${esc(m.chargingGuns)} 把</div>
          <div class="kpi-sub">场站排队等待 ${esc(m.totalQueuingCars)} 车</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">故障锁定充电枪</div>
          <div class="kpi-value txt-red">${esc(m.faultGuns)} 把</div>
          <div class="kpi-sub">已隔离停用等待检修</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">待办现场维修工单</div>
          <div class="kpi-value txt-amber">${esc(m.openWorkOrderCount)} 单</div>
          <div class="kpi-sub">修复办结后自动解锁枪口</div>
        </div>
      `;
    }
  }

  function renderEnterpriseTabs(role, dash) {
    const nav = document.getElementById("ent-nav-tabs");
    if (!nav) return;

    const openWo = (dash.metrics && dash.metrics.openWorkOrderCount) || 0;
    const pendingWd = (dash.metrics && dash.metrics.pendingWithdrawalCount) || 0;

    const tabs = [];
    if (role === "hq_admin") {
      tabs.push({ id: "stations", label: `场站与枪口管控 (${(dash.stations || []).length})` });
      tabs.push({
        id: "ledger",
        label: `统一资金清分与提现审批${pendingWd > 0 ? ` (${pendingWd}待审)` : ""}`,
      });
      tabs.push({ id: "workorders", label: `维修工单督办 (${openWo}待办)` });
    } else if (role === "merchant") {
      tabs.push({ id: "stations", label: `本商户场站与自主调价 (${(dash.stations || []).length})` });
      tabs.push({ id: "ledger", label: "本商户分账子账本与申请提现" });
      tabs.push({ id: "workorders", label: `名下场站报修记录 (${openWo}待办)` });
    } else {
      // ops has NO ledger tab
      if (state.entActiveTab === "ledger") state.entActiveTab = "stations";
      tabs.push({ id: "stations", label: `全网设备巡检与故障锁枪 (${(dash.stations || []).length})` });
      tabs.push({ id: "workorders", label: `我的维修派单与办结闭环 (${openWo}待办)` });
    }

    nav.innerHTML = tabs
      .map(
        (t) => `
        <button type="button" class="ent-tab-btn ${state.entActiveTab === t.id ? "active" : ""}" data-etab="${t.id}">
          ${esc(t.label)}
        </button>
      `
      )
      .join("");

    nav.querySelectorAll(".ent-tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.entActiveTab = btn.getAttribute("data-etab");
        renderEnterpriseTabs(role, dash);
        renderEnterpriseContent(role, dash);
      });
    });
  }

  function renderEnterpriseContent(role, dash) {
    const area = document.getElementById("ent-content-area");
    if (!area) return;

    if (state.entActiveTab === "stations") {
      renderEntStationsTab(area, role, dash.stations || []);
    } else if (state.entActiveTab === "ledger" && role !== "ops") {
      renderEntLedgerTab(area, role, dash.clearingLedger || {});
    } else {
      renderEntWorkOrdersTab(area, role, dash.workOrders || []);
    }
  }

  function renderEntStationsTab(area, role, stations) {
    const noticeHtml =
      role === "ops"
        ? `<div class="security-notice is-ops">🔒 <strong>驻站运维权限边界生效中</strong>：当前仅展示充电桩硬件在线状态、排队负载与锁枪检修操作，所有场站营收流水、电价设置及资金清分模块已在后端接口层彻底剥离。</div>`
        : role === "merchant"
        ? `<div class="security-notice is-mch">🏢 <strong>多租户数据隔离生效中</strong>：当前仅返回归属「${esc(state.enterpriseUser.orgName)}」名下的 ${stations.length} 座场站，其他合作商的站点与营收数据严格不可见。</div>`
        : `<div class="security-notice">🌐 <strong>平台总控全局视角</strong>：可实时监控全网 7 座广州场站枪口状态、调整任意场站电费/服务费，并与左侧车主端实时双向联动。</div>`;

    const cardsHtml = stations
      .map((st) => {
        const canEditPrice = role === "hq_admin" || role === "merchant";
        const revNum = st.totalRevenue ?? st.revenue;
        const revBadge =
          role !== "ops" && revNum !== undefined && revNum !== null
            ? `<span class="status-tag st-done">累计实收 ¥${fmtMoney(revNum)}</span>`
            : "";

        const priceLine =
          role !== "ops"
            ? `<span>当前单价：<strong>¥${fmtMoney(st.totalPrice)}/度</strong>（电费 ¥${fmtMoney(st.elecPrice)} + 服务费 ¥${fmtMoney(st.servicePrice)}）</span>`
            : `<span>地址：${esc(st.address)}</span>`;

        const gunsHtml = (st.guns || [])
          .map((g) => {
            const cls = g.status === "idle" ? "is-idle" : g.status === "charging" ? "is-charge" : "is-fault";
            const stTxt =
              g.status === "idle"
                ? "空闲"
                : g.status === "charging"
                ? `在充${g.currentSoc ? ` ${Math.round(Number(g.currentSoc))}%` : ""}`
                : "故障锁定";
            let actionBtn = "";
            if (g.status === "idle") {
              actionBtn = `<button type="button" class="btn-xs btn-reject" data-lock-gun="${esc(g.gunId)}" data-gun-name="${esc(st.name + " " + g.label)}">故障锁枪</button>`;
            } else if (g.status === "fault") {
              actionBtn = `<button type="button" class="btn-xs btn-approve" data-unlock-gun="${esc(g.gunId)}">恢复空闲</button>`;
            }
            return `
              <div class="ent-gun-pill ${cls}">
                <span><strong>${esc(g.label)}</strong> (${esc(g.powerKw)}kW) · ${esc(stTxt)}</span>
                ${actionBtn}
              </div>
            `;
          })
          .join("");

        return `
          <div class="ent-section-card">
            <div class="ent-sec-head">
              <div>
                <h3>${esc(st.name)} <small style="font-weight:500;color:#64748b;">(${esc(st.district)} · ${esc(st.merchantName || "")})</small></h3>
                <div style="font-size:12px;color:#475569;margin-top:2px;display:flex;flex-wrap:wrap;gap:12px;">
                  <span>枪口：<strong class="txt-green">闲${esc(st.freeTotalGuns)}</strong> / 共${esc(st.totalGuns)}（在充${esc(st.chargingGuns)} · 故障${esc(st.faultGuns)}）</span>
                  <span>排队：<strong class="${st.queueCount > 0 ? "txt-amber" : ""}">${esc(st.queueCount)} 车</strong></span>
                  ${priceLine}
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:8px;">
                ${revBadge}
                ${
                  canEditPrice
                    ? `<button type="button" class="btn-outline-sm" data-edit-price="${esc(st.id)}" data-elec="${esc(st.elecPrice)}" data-svc="${esc(st.servicePrice)}" data-stname="${esc(st.name)}">调整电价/服务费</button>`
                    : ""
                }
              </div>
            </div>
            <div class="ent-gun-pills">${gunsHtml}</div>
          </div>
        `;
      })
      .join("");

    area.innerHTML = noticeHtml + cardsHtml;

    area.querySelectorAll("[data-edit-price]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openPriceEditModal(
          btn.getAttribute("data-edit-price"),
          btn.getAttribute("data-stname"),
          btn.getAttribute("data-elec"),
          btn.getAttribute("data-svc")
        );
      });
    });

    area.querySelectorAll("[data-lock-gun]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openLockGunModal(btn.getAttribute("data-lock-gun"), btn.getAttribute("data-gun-name"));
      });
    });

    area.querySelectorAll("[data-unlock-gun]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const gunId = btn.getAttribute("data-unlock-gun");
        try {
          await apiRequest(`/api/enterprise/guns/${encodeURIComponent(gunId)}/status`, {
            method: "POST",
            token: state.enterpriseToken,
            body: { status: "idle", reason: "后台人工检修恢复投运" },
          });
          await refreshAll();
          showToast("充电枪已恢复空闲投运，关联工单已同步完结，车主端空枪数已 +1");
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  }

  function renderEntLedgerTab(area, role, ledger) {
    const records = ledger.records || [];
    const withdrawals = ledger.withdrawals || [];

    let topBlockHtml = "";
    if (role === "hq_admin") {
      const subs = ledger.merchantSubLedgers || [];
      topBlockHtml = `
        <div class="ent-section-card">
          <div class="ent-sec-head">
            <h3>分站合作商家清分子账本（按服务费 90% 归属商户、10% 平台技术费、电费独立归集）</h3>
          </div>
          <div class="subledger-grid">
            ${subs
              .map(
                (s) => `
              <div class="subledger-card">
                <h4>${esc(s.merchantName)} <code style="font-size:11px;color:#64748b;">(${esc(s.merchantId)})</code></h4>
                <div class="subledger-nums"><span>当前可提现余额：</span><strong class="txt-green">¥${fmtMoney(s.availableBalance)}</strong></div>
                <div class="subledger-nums"><span>累计已提现结算：</span><strong>¥${fmtMoney(s.totalSettled)}</strong></div>
                <div class="subledger-nums"><span>代归集基础电费：</span><span class="txt-blue">¥${fmtMoney(s.gridElecTotal)}</span></div>
              </div>
            `
              )
              .join("")}
          </div>
        </div>
      `;
    } else if (role === "merchant") {
      const my = ledger.myLedger || {};
      const avail = Number(my.availableBalance || 0);
      const defaultWd = avail >= 100 ? "100.00" : avail > 0 ? fmtMoney(avail) : "50.00";
      topBlockHtml = `
        <div class="wd-bar">
          <div>
            <div style="font-size:12px;color:#065f46;font-weight:600;">${esc(my.merchantName || state.enterpriseUser.orgName)} · 专属分账子账本</div>
            <div style="font-size:22px;font-weight:800;color:#059669;">可提现余额 ¥${fmtMoney(avail)}</div>
            <div style="font-size:11.5px;color:#047857;">累计已结算划付 ¥${fmtMoney(my.totalSettled)} · 场站代归集电费 ¥${fmtMoney(my.gridElecTotal)}</div>
          </div>
          <form class="wd-form-inline" id="form-merchant-wd">
            <input type="number" step="0.01" min="1" max="${avail > 0 ? avail : 99999}" id="input-wd-amount" value="${defaultWd}" placeholder="提现金额" required />
            <button type="submit" class="btn-st-cta cta-charge">发起提现申请</button>
          </form>
        </div>
      `;
    }

    const wdRowsHtml = withdrawals.length
      ? withdrawals
          .map((w) => {
            const wid = w.wdId || w.id;
            const stCls =
              w.status === "approved" ? "st-done" : w.status === "rejected" ? "st-rejected" : "st-pending";
            const stLabel =
              w.status === "approved" ? "已批准划付" : w.status === "rejected" ? "已驳回退回余额" : "待总控审批";
            const actionTd =
              role === "hq_admin"
                ? w.status === "pending"
                  ? `<div style="display:flex;gap:6px;">
                       <button type="button" class="btn-xs btn-approve" data-wd-review="${esc(wid)}" data-decision="approve">批准划付</button>
                       <button type="button" class="btn-xs btn-reject" data-wd-review="${esc(wid)}" data-decision="reject">驳回</button>
                     </div>`
                  : `<span class="txt-muted">已办结</span>`
                : `<span class="txt-muted">${w.status === "pending" ? "等待总控审核" : "审核完成"}</span>`;

            return `
              <tr>
                <td><code>${esc(wid)}</code></td>
                <td>${esc(w.merchantName || w.merchantId)}</td>
                <td><strong>¥${fmtMoney(w.amount)}</strong></td>
                <td><span class="status-tag ${stCls}">${stLabel}</span></td>
                <td>${esc(w.createdAt || w.requestedAt || "--")}</td>
                <td>${actionTd}</td>
              </tr>
            `;
          })
          .join("")
      : `<tr><td colspan="6" style="text-align:center;color:#64748b;">暂无提现申请记录</td></tr>`;

    const splitRowsHtml = records.length
      ? records
          .map((r) => {
            const oid = r.orderId || r.id;
            const actual = r.actualAmount ?? r.totalAmount ?? 0;
            const gridAmt = r.gridElecAmount ?? (r.splitDetail && r.splitDetail.gridElecAmount) ?? 0;
            const mchAmt = r.merchantShareAmount ?? (r.splitDetail && r.splitDetail.merchantShareAmount) ?? 0;
            const platAmt = r.platformFeeAmount ?? (r.splitDetail && r.splitDetail.platformFeeAmount) ?? 0;
            return `
              <tr>
                <td><code>${esc(oid)}</code></td>
                <td>${esc(r.stationName || r.stationId)}</td>
                <td>${fmtKwh(r.kwh)} 度</td>
                <td><strong>¥${fmtMoney(actual)}</strong></td>
                <td class="txt-blue">¥${fmtMoney(gridAmt)}</td>
                <td class="txt-green"><strong>¥${fmtMoney(mchAmt)}</strong></td>
                <td>¥${fmtMoney(platAmt)}</td>
                <td>${esc(r.settledAt || r.endedAt || r.createdAt || "--")}</td>
              </tr>
            `;
          })
          .join("")
      : `<tr><td colspan="8" style="text-align:center;color:#64748b;">暂无清分订单流水</td></tr>`;

    area.innerHTML = `
      ${topBlockHtml}

      <div class="ent-section-card">
        <div class="ent-sec-head">
          <h3>商家提现申请与划付审批单</h3>
        </div>
        <div class="table-scroll">
          <table class="three-line-table">
            <thead>
              <tr>
                <th>提现单号</th>
                <th>申请合作商家</th>
                <th>提现金额</th>
                <th>审批状态</th>
                <th>提交时间</th>
                <th>操作 / 进度</th>
              </tr>
            </thead>
            <tbody>${wdRowsHtml}</tbody>
          </table>
        </div>
      </div>

      <div class="ent-section-card">
        <div class="ent-sec-head">
          <h3>订单级统一资金三方清分台账（电费归集 + 商家分成 + 平台技术费 = 实扣金额）</h3>
        </div>
        <div class="table-scroll">
          <table class="three-line-table">
            <thead>
              <tr>
                <th>订单编号</th>
                <th>发生场站</th>
                <th>结算电量</th>
                <th>车主实扣总额</th>
                <th>① 电费专户归集</th>
                <th>② 商家服务费分成(90%)</th>
                <th>③ 平台技术费(10%)</th>
                <th>清分时间</th>
              </tr>
            </thead>
            <tbody>${splitRowsHtml}</tbody>
          </table>
        </div>
      </div>
    `;

    const wdForm = document.getElementById("form-merchant-wd");
    if (wdForm) {
      wdForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (state.wdSubmitting) return;
        state.wdSubmitting = true;
        const submitBtn = wdForm.querySelector('button[type="submit"]');
        if (submitBtn) submitBtn.disabled = true;
        const amt = Number(document.getElementById("input-wd-amount").value);
        try {
          await apiRequest("/api/enterprise/withdrawals", {
            method: "POST",
            token: state.enterpriseToken,
            body: { amount: amt },
          });
          await fetchEnterpriseDashboard();
          renderEnterpriseView();
          showToast(`已提交 ¥${fmtMoney(amt)} 提现申请，可切换至「平台总控」账号进行审批`);
        } catch (err) {
          showToast(err.message, true);
        } finally {
          state.wdSubmitting = false;
          if (submitBtn) submitBtn.disabled = false;
        }
      });
    }

    area.querySelectorAll("[data-wd-review]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const wdId = btn.getAttribute("data-wd-review");
        const decision = btn.getAttribute("data-decision");
        try {
          await apiRequest(`/api/enterprise/withdrawals/${encodeURIComponent(wdId)}/review`, {
            method: "POST",
            token: state.enterpriseToken,
            body: { decision },
          });
          await fetchEnterpriseDashboard();
          renderEnterpriseView();
          showToast(decision === "approve" ? "已批准商家提现划付！" : "已驳回提现，资金已退回商家可提现子账本");
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  }

  function renderEntWorkOrdersTab(area, role, workOrders) {
    const canOperate = role === "ops" || role === "hq_admin";
    const rowsHtml = workOrders.length
      ? workOrders
          .map((wo) => {
            const wid = wo.woId || wo.id;
            const stCls =
              wo.status === "resolved" ? "st-done" : wo.status === "in_progress" ? "st-progress" : "st-pending";
            const stTxt =
              wo.status === "resolved" ? "已修复投运" : wo.status === "in_progress" ? "现场检修中" : "待接单响应";

            let actionHtml = `<span class="txt-muted">${wo.status === "resolved" ? esc(wo.resolvedNote || "已闭环") : "运维班组处理中"}</span>`;
            if (canOperate && wo.status !== "resolved") {
              actionHtml = `
                <div style="display:flex;gap:6px;">
                  ${
                    wo.status === "pending"
                      ? `<button type="button" class="btn-xs btn-action" data-wo-accept="${esc(wid)}">接单响应</button>`
                      : ""
                  }
                  <button type="button" class="btn-xs btn-approve" data-wo-resolve="${esc(wid)}" data-wo-title="${esc(wo.stationName + " " + wo.gunLabel)}">修复完结并解锁枪口</button>
                </div>
              `;
            }

            return `
              <tr>
                <td><code>${esc(wid)}</code></td>
                <td><strong>${esc(wo.stationName)}</strong><br/><small class="txt-muted">${esc(wo.gunLabel || wo.gunId)}</small></td>
                <td class="txt-red">${esc(wo.faultReason || wo.reason)}</td>
                <td>${esc(wo.suggestAction || "检查急停回路、枪头微动开关及绝缘模块")}</td>
                <td><span class="status-tag ${stCls}">${stTxt}</span></td>
                <td>${esc(wo.assignee || "广州巡检运维班组")}</td>
                <td>${actionHtml}</td>
              </tr>
            `;
          })
          .join("")
      : `<tr><td colspan="7" style="text-align:center;color:#64748b;">当前无故障报修工单</td></tr>`;

    area.innerHTML = `
      <div class="ent-section-card">
        <div class="ent-sec-head">
          <h3>设备异常故障派单与现场检修闭环（工单办结自动恢复左侧车主端闲置枪口）</h3>
        </div>
        <div class="table-scroll">
          <table class="three-line-table">
            <thead>
              <tr>
                <th>工单号</th>
                <th>场站及故障枪</th>
                <th>故障原因描述</th>
                <th>标准排查建议</th>
                <th>当前状态</th>
                <th>责任班组</th>
                <th>运维处置</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
      </div>
    `;

    area.querySelectorAll("[data-wo-accept]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const wid = btn.getAttribute("data-wo-accept");
        try {
          await apiRequest(`/api/enterprise/work-orders/${encodeURIComponent(wid)}/action`, {
            method: "POST",
            token: state.enterpriseToken,
            body: { action: "accept", note: "驻站运维已接单前往现场" },
          });
          await fetchEnterpriseDashboard();
          renderEnterpriseView();
          showToast("已接单响应，工单状态变更为「现场检修中」");
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });

    area.querySelectorAll("[data-wo-resolve]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openResolveWoModal(btn.getAttribute("data-wo-resolve"), btn.getAttribute("data-wo-title"));
      });
    });
  }

  // ---------------- Enterprise Modals (Price Edit / Gun Fault Lock / Work Order Resolve) ----------------
  function closeEntModal() {
    const modal = document.getElementById("ent-modal");
    if (modal) modal.classList.add("hidden");
  }

  function openPriceEditModal(stationId, stationName, elecPrice, servicePrice) {
    const modal = document.getElementById("ent-modal");
    const body = document.getElementById("ent-modal-body");
    body.innerHTML = `
      <div class="c-drawer-header">
        <h3>调整场站电价与服务费</h3>
        <button type="button" class="btn-close" id="btn-close-ent-modal">✕</button>
      </div>
      <p class="sheet-desc">场站：<strong>${esc(stationName)}</strong>（调价即时同步至左侧车主地图，不影响已在充锁定订单）</p>
      <form class="modal-form" id="form-edit-price">
        <label>
          <span>当前时段充电电费 (元/度)</span>
          <input type="number" step="0.01" min="0.01" max="5" id="inp-elec-price" value="${esc(elecPrice)}" required />
        </label>
        <label>
          <span>充电服务费 (元/度)</span>
          <input type="number" step="0.01" min="0.01" max="5" id="inp-svc-price" value="${esc(servicePrice)}" required />
        </label>
        <div class="modal-actions">
          <button type="button" class="btn-outline-sm" id="btn-cancel-ent-modal">取消</button>
          <button type="submit" class="btn-st-cta cta-charge">保存并发布新价格</button>
        </div>
      </form>
    `;
    modal.classList.remove("hidden");
    document.getElementById("btn-close-ent-modal").addEventListener("click", closeEntModal);
    document.getElementById("btn-cancel-ent-modal").addEventListener("click", closeEntModal);
    document.getElementById("form-edit-price").addEventListener("submit", async (e) => {
      e.preventDefault();
      const ep = Number(document.getElementById("inp-elec-price").value);
      const sp = Number(document.getElementById("inp-svc-price").value);
      try {
        await apiRequest(`/api/enterprise/stations/${encodeURIComponent(stationId)}/price`, {
          method: "POST",
          token: state.enterpriseToken,
          body: { elecPrice: ep, servicePrice: sp },
        });
        closeEntModal();
        await refreshAll();
        showToast(`已更新「${stationName}」挂牌单价为 ¥${fmtMoney(ep + sp)}/度`);
      } catch (err) {
        showToast(err.message, true);
      }
    });
  }

  function openLockGunModal(gunId, gunTitle) {
    const modal = document.getElementById("ent-modal");
    const body = document.getElementById("ent-modal-body");
    body.innerHTML = `
      <div class="c-drawer-header">
        <h3>故障锁枪并生成维修工单</h3>
        <button type="button" class="btn-close" id="btn-close-ent-modal">✕</button>
      </div>
      <p class="sheet-desc">目标终端：<strong>${esc(gunTitle)}</strong>（锁定后车主端将禁止扫码该枪，并自动派发巡检工单）</p>
      <form class="modal-form" id="form-lock-gun">
        <label>
          <span>故障或停机检修原因</span>
          <input type="text" id="inp-lock-reason" value="直流接触器温升告警，远程停用待检" required />
        </label>
        <div class="modal-actions">
          <button type="button" class="btn-outline-sm" id="btn-cancel-ent-modal">取消</button>
          <button type="submit" class="btn-st-cta" style="background:#dc2626;color:#fff;">确认锁枪并派单</button>
        </div>
      </form>
    `;
    modal.classList.remove("hidden");
    document.getElementById("btn-close-ent-modal").addEventListener("click", closeEntModal);
    document.getElementById("btn-cancel-ent-modal").addEventListener("click", closeEntModal);
    document.getElementById("form-lock-gun").addEventListener("submit", async (e) => {
      e.preventDefault();
      const reason = document.getElementById("inp-lock-reason").value.trim() || "设备检修锁定";
      try {
        await apiRequest(`/api/enterprise/guns/${encodeURIComponent(gunId)}/status`, {
          method: "POST",
          token: state.enterpriseToken,
          body: { status: "fault", reason },
        });
        closeEntModal();
        await refreshAll();
        showToast("已远程锁定故障枪并生成维修工单，左侧车主端闲置枪数已同步扣减");
      } catch (err) {
        showToast(err.message, true);
      }
    });
  }

  function openResolveWoModal(woId, woTitle) {
    const modal = document.getElementById("ent-modal");
    const body = document.getElementById("ent-modal-body");
    body.innerHTML = `
      <div class="c-drawer-header">
        <h3>办结维修工单并恢复枪口投运</h3>
        <button type="button" class="btn-close" id="btn-close-ent-modal">✕</button>
      </div>
      <p class="sheet-desc">检修终端：<strong>${esc(woTitle)}</strong>（工单号 <code>${esc(woId)}</code>）</p>
      <form class="modal-form" id="form-resolve-wo">
        <label>
          <span>现场处置与复测记录</span>
          <textarea rows="3" id="inp-wo-note" required>已更换枪头锁扣微动开关，完成绝缘耐压测试与空载试充正常，准予恢复上线。</textarea>
        </label>
        <div class="modal-actions">
          <button type="button" class="btn-outline-sm" id="btn-cancel-ent-modal">取消</button>
          <button type="submit" class="btn-st-cta cta-charge">确认修复并解锁充电枪</button>
        </div>
      </form>
    `;
    modal.classList.remove("hidden");
    document.getElementById("btn-close-ent-modal").addEventListener("click", closeEntModal);
    document.getElementById("btn-cancel-ent-modal").addEventListener("click", closeEntModal);
    document.getElementById("form-resolve-wo").addEventListener("submit", async (e) => {
      e.preventDefault();
      const note = document.getElementById("inp-wo-note").value.trim();
      try {
        await apiRequest(`/api/enterprise/work-orders/${encodeURIComponent(woId)}/action`, {
          method: "POST",
          token: state.enterpriseToken,
          body: { action: "resolve", note },
        });
        closeEntModal();
        await refreshAll();
        showToast("维修工单已闭环！关联充电枪已恢复空闲，左侧地图闲置桩数同步 +1");
      } catch (err) {
        showToast(err.message, true);
      }
    });
  }

  function bindEnterpriseControls() {
    document.getElementById("ent-login-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const u = document.getElementById("ent-username").value.trim();
      const p = document.getElementById("ent-password").value.trim();
      doEnterpriseLogin(u, p);
    });

    document.querySelectorAll(".role-preset-card").forEach((card) => {
      card.addEventListener("click", () => {
        const u = card.getAttribute("data-euser");
        const p = card.getAttribute("data-epass");
        document.getElementById("ent-username").value = u;
        document.getElementById("ent-password").value = p;
        doEnterpriseLogin(u, p);
      });
    });

    document.getElementById("btn-ent-refresh").addEventListener("click", async () => {
      await refreshAll();
      showToast("已同步最新场站与清分账本数据");
    });

    document.getElementById("btn-ent-logout").addEventListener("click", async () => {
      if (state.enterpriseToken) {
        await apiRequest("/api/auth/logout", { method: "POST", token: state.enterpriseToken, body: {} }).catch(() => {});
      }
      state.enterpriseToken = "";
      state.enterpriseUser = null;
      state.entDashboard = null;
      sessionStorage.removeItem(STORAGE_ENT_TOKEN);
      renderEnterpriseView();
      showToast("已退出当前企业后台角色，可选择其他角色体验权限隔离");
    });

    const entModal = document.getElementById("ent-modal");
    if (entModal) {
      entModal.addEventListener("click", (e) => {
        if (e.target === entModal) closeEntModal();
      });
    }
  }

  // ---------------- Data Fetching & Live Polling ----------------
  async function fetchStations() {
    const params = new URLSearchParams();
    params.set("filter", state.stationFilter || "all");
    if (state.stationKeyword) params.set("keyword", state.stationKeyword);

    const isFiltered = state.stationFilter !== "all" || Boolean(state.stationKeyword);
    const [data, full] = await Promise.all([
      apiRequest(`/api/stations?${params.toString()}`),
      isFiltered ? apiRequest("/api/stations?filter=all") : Promise.resolve(null),
    ]);
    state.stationSummary = data.summary;
    state.stations = data.stations || [];
    state.allStationsMapCache = isFiltered ? (full && full.stations) || state.stations : state.stations;

    renderMapPins();
    renderStationCards();
  }

  async function fetchCustomerState() {
    const reqToken = state.customerToken;
    if (!reqToken) return;
    try {
      const prevOrderId =
        state.customerActiveOrder && (state.customerActiveOrder.orderId || state.customerActiveOrder.id);
      const data = await apiRequest("/api/customer/state", { token: reqToken });
      if (state.customerToken !== reqToken) return;
      state.customerActiveQueue = data.activeQueue || null;
      state.customerActiveOrder = data.activeOrder || null;
      state.customerOrders = data.orders || [];

      // If an active order auto-settled upon reaching prepay cap, show receipt automatically
      if (prevOrderId && !state.customerActiveOrder) {
        const finished = state.customerOrders.find((o) => (o.orderId || o.id) === prevOrderId);
        if (finished && Number(finished.actualAmount) >= Number(finished.prepayAmount)) {
          openReceiptModal(finished);
          showToast("已达到预付封顶额度，系统已自动停充并完成清分结算！");
        }
      }
      renderCustomerPanels();
    } catch (err) {
      if (state.customerToken === reqToken && (err.status === 401 || err.status === 403)) {
        state.customerToken = "";
        state.customerUser = null;
        sessionStorage.removeItem(STORAGE_CUST_TOKEN);
        renderCustomerAuthHeader();
        renderCustomerPanels();
      }
    }
  }

  async function fetchEnterpriseDashboard() {
    const reqToken = state.enterpriseToken;
    if (!reqToken) return;
    try {
      const data = await apiRequest("/api/enterprise/dashboard", { token: reqToken });
      if (state.enterpriseToken !== reqToken || !state.enterpriseUser) return;
      if (data.roleView && data.roleView !== state.enterpriseUser.role) return;
      state.entDashboard = data;
    } catch (err) {
      if (state.enterpriseToken === reqToken && (err.status === 401 || err.status === 403)) {
        state.enterpriseToken = "";
        state.enterpriseUser = null;
        state.entDashboard = null;
        sessionStorage.removeItem(STORAGE_ENT_TOKEN);
      }
    }
  }

  async function restoreSessions() {
    if (state.customerToken) {
      try {
        const me = await apiRequest("/api/auth/me", { token: state.customerToken });
        if (me.user && me.user.role === "customer") {
          state.customerUser = me.user;
        } else {
          state.customerToken = "";
          sessionStorage.removeItem(STORAGE_CUST_TOKEN);
        }
      } catch (_) {
        state.customerToken = "";
        sessionStorage.removeItem(STORAGE_CUST_TOKEN);
      }
    }

    if (state.enterpriseToken) {
      try {
        const me = await apiRequest("/api/auth/me", { token: state.enterpriseToken });
        if (me.user && me.user.role !== "customer") {
          state.enterpriseUser = me.user;
        } else {
          state.enterpriseToken = "";
          sessionStorage.removeItem(STORAGE_ENT_TOKEN);
        }
      } catch (_) {
        state.enterpriseToken = "";
        sessionStorage.removeItem(STORAGE_ENT_TOKEN);
      }
    }
  }

  async function refreshAll() {
    await Promise.all([
      fetchStations().catch(() => {}),
      fetchCustomerState().catch(() => {}),
      fetchEnterpriseDashboard().catch(() => {}),
    ]);
    renderCustomerAuthHeader();
    renderCustomerPanels();
    renderEnterpriseView();
  }

  // ---------------- Bootstrap ----------------
  async function init() {
    updateClock();
    setInterval(updateClock, 15000);

    bindStudioControls();
    bindMapInteractions();
    bindCustomerControls();
    bindEnterpriseControls();

    await restoreSessions();
    await refreshAll();

    // Live polling: fast (1.6s) when charging, gentle (4.8s) otherwise for queue & work-order sync
    let tickCount = 0;
    setInterval(async () => {
      if (document.hidden) return;
      tickCount += 1;
      const shouldSyncAll = Boolean(state.customerActiveOrder) || tickCount % 3 === 0;
      if (!shouldSyncAll) return;

      await fetchCustomerState().catch(() => {});
      await fetchStations().catch(() => {});
      const entModalOpen = !document.getElementById("ent-modal").classList.contains("hidden");
      const activeEl = document.activeElement;
      const editingInput = activeEl && activeEl.id === "input-wd-amount";
      if (state.enterpriseUser && !entModalOpen && !editingInput) {
        await fetchEnterpriseDashboard().catch(() => {});
        renderEnterpriseView();
      }
    }, 1600);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
