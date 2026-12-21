"use strict";

// 与 app.js 共用抽屉、事件分发和会话。只在用户打开功能时访问页面状态。
const aiUI = (() => {
  const districts = ["天河区","海珠区","白云区","番禺区","越秀区","荔湾区","黄埔区"];
  const slots = {morning:"早上 07–11",noon:"中午 11–15",evening:"傍晚 17–21",night:"夜间 22–07"};
  const priorities = {cheapest:"省钱优先",fastest:"快充免排队",free_parking:"免费停车"};
  const kinds = {fast:"快充",slow:"慢充",any:"均可"};
  const promptKey = () => "suikai_habits_" + car.user.id;

  function deferHabits() {
    if (!car.data.habitProfile.completed && !sessionStorage.getItem(promptKey()))
      sessionStorage.setItem(promptKey(),"deferred");
  }
  function promptHabits() {
    if (car.data.habitProfile.completed || sessionStorage.getItem(promptKey())) return;
    sessionStorage.setItem(promptKey(),"shown");
    habits();
  }
  function skipHabits() {
    sessionStorage.setItem(promptKey(),"later");
    close(car);
  }
  function habitCard(h) {
    const text = h.completed ? [h.preferredDistricts.join("、"),slots[h.usualTimeSlot].slice(0,2),
      priorities[h.priority],h.usualKwh + " 度",kinds[h.preferredChargeType]].join(" · ") : "未填写 · 定制专属省钱推荐";
    return `<button class="card between habit-card" data-do="habits">
      <span>${icon("settings")} 充电习惯问卷<small>${escapeHtml(text)}</small></span>${icon("arrow")}</button>`;
  }
  function habits() {
    if (!car.data) return account();
    sessionStorage.setItem(promptKey(),"shown");
    const h = car.data.habitProfile;
    const choices = (name,items,multi=false) => `<div class="facility-list">
      ${Object.entries(items).map(([v,t]) => `<label><input type="${multi?"checkbox":"radio"}" name="${name}"
        value="${v}" ${(multi ? h[name].includes(v) : h[name] === v) ? "checked" : ""}><span>${t}</span></label>`).join("")}</div>`;
    const skip = button("skipHabits","稍后再填","","text-link");
    sheet(car,"habits","充电习惯问卷",`<form class="stack" data-form="habits">
      <fieldset><legend>1 · 常去哪里？选 1 至 3 个区</legend>
        ${choices("preferredDistricts",Object.fromEntries(districts.map(d => [d,d])),true)}</fieldset>
      <fieldset><legend>2 · 通常什么时候充？</legend>${choices("usualTimeSlot",slots)}</fieldset>
      <fieldset><legend>3 · 最看重什么？</legend>${choices("priority",priorities)}</fieldset>
      <fieldset><legend>4 · 每次充多少度？偏爱哪种枪？</legend>
        <div class="row wrap units">${[20,40,60].map(v => button("amount",v+" 度",v)).join("")}
        <input id="habit-units" aria-label="单次电量（度）" name="usualKwh" type="number" min="10" max="120"
          value="${h.usualKwh}" required></div>${choices("preferredChargeType",kinds)}</fieldset>
      <div class="between">${skip}<button class="primary">保存习惯</button></div></form>`,skip);
    const form = $('#customer [data-form="habits"]');
    form.onchange = e => {
      if (e.target.name === "preferredDistricts" && $$("input[type=checkbox]:checked",form).length > 3) {
        e.target.checked = false;
        toast(car,"最多选 3 个区");
      }
    };
  }
  function saveHabits(form) {
    const data = new FormData(form);
    const preferredDistricts = data.getAll("preferredDistricts");
    if (!preferredDistricts.length) return toast(car,"请至少选择一个常去区域");
    submit(car,"/api/customer/habits",{...Object.fromEntries(data),preferredDistricts,
      usualKwh:Number(data.get("usualKwh"))},() => toast(car,"已更新充电推荐"));
  }
  function recommend() {
    const r = car.data?.recommendation;
    const guest = !car.data && stations.filter(s => s.guide.isOpen && !s.queueCount && s.freeTotalGuns)
      .map(s => ({...s,idlePrice:Math.min(...s.guns.filter(g => g.status === "idle").map(g => g.totalPrice))}))
      .sort((a,b) => (a.freeTotalGuns < 3) - (b.freeTotalGuns < 3) ||
        a.idlePrice - b.idlePrice || b.freeTotalGuns - a.freeTotalGuns)[0];
    const id = r?.stationId || guest?.id;
    const title = r?.stationName || guest?.name || "暂无空闲推荐";
    const hint = r ? `${r.recommendedTimeWindow} · ${kinds[r.recommendedChargeType]}现价 ${money(r.unitPrice)}/度` :
      guest ? `现在免排队 · 空闲 ${guest.freeTotalGuns} 枪 · ${money(guest.idlePrice)}/度起` : "稍后再看看";
    const deferred = car.data && !car.data.habitProfile.completed && sessionStorage.getItem(promptKey()) === "deferred";
    paint($("#recommendation"),`<div class="ai-strip"><div class="between">
      <div><b>${icon("spark")} AI 错峰 · ${escapeHtml(title)}</b><small>${escapeHtml(hint)}</small></div>
      <div>${id ? button("station","去这里",id,"primary") : ""}${button("habits","习惯设置","","text-link")}</div></div>
      ${deferred ? '<small>有空时可填写习惯设置，让推荐更贴合日常行程。</small>' : ""}
      ${r ? evidence(r.dataBasis,true) : ""}</div>`);
  }
  function evidence(basis, compact=false) {
    const chips = basis.map(text => `<span>${escapeHtml(text)}</span>`);
    if (!compact) return `<div class="ai-basis">${chips.join("")}</div>`;
    const featured = [], more = [];
    basis.forEach((text,i) => (/本人|问卷|本站负载/.test(text) ? featured : more).push(chips[i]));
    return `<div class="ai-basis">${featured.join("")}</div><details class="ai-detail"><summary>更多计算依据</summary>
      <div class="ai-basis">${more.join("")}</div></details>`;
  }
  function peakTag(s) {
    const p = s.peakForecast;
    if (s.guide?.isOpen === false || s.management?.isOpen === false) return tag("未营业","tier-closed");
    if (s.totalGuns === s.faultGuns) return tag("全部检修中","tier-closed");
    const times = p.peakWindows.join(" / ");
    const state = s.queueCount ? "排 " + s.queueCount + " 车" : s.freeTotalGuns ? "余位紧张" : "满枪";
    const text = {high:[times,state].filter(Boolean).join(" · "),medium:"余位适中 · "+times+" 较忙",low:"空闲充足 · 随到随充"};
    return tag(text[p.level],"peak-tag tier-" + p.level);
  }
  function diversion(s) {
    const p = s.peakForecast;
    if (!s.guide.isOpen || p.level === "low") return peakTag(s);
    return `${peakTag(s)}<div class="peak-note"><div class="between"><span>${escapeHtml(p.diversionTip)}</span>
      ${p.diversionStationId ? button("station","换一站",p.diversionStationId) : ""}</div></div>`;
  }
  function monthly(insight) {
    return `<section class="ai-note"><b>${icon("spark")} AI 省钱诊断 · ${escapeHtml(insight.headline)}</b>
      <div>${escapeHtml(insight.summary)}</div>${evidence(insight.dataBasis)}</section>`;
  }

  let recognition;
  function openAssistant() {
    const prompts = ["天河免停快充","附近便宜的慢充","怎么计价？","预付多扣怎么退？","怎么排队取号？"];
    sheet(car,"assistant","帮助与找桩",`<div class="stack assistant">
      <div>支持语音说话或打字：可一句话找充电站，也可问计价、退费、排队怎么操作。</div>
      <div class="row wrap">${button("listen","语音输入","","primary")}${button("example","示例语音体验")}</div>
      <small id="voice-status" role="status"></small>
      <div class="row wrap prompts">${prompts.map(q => button("ask",q,q)).join("")}</div>
      <form data-form="assistant" class="row"><input name="query" aria-label="输入问题" maxlength="120"
        placeholder="想去哪充？遇到了什么问题？" required><button class="primary">发送</button></form>
      <div id="answer" class="stack" aria-live="polite"></div></div>`);
  }
  function stopListening() {
    const mic = recognition;
    recognition = null;
    if (mic) mic.abort();
    const btn = $('#customer [data-do="listen"]');
    if (btn) btn.innerHTML = icon("mic") + "语音输入";
  }
  function listen() {
    const status = $("#voice-status"), btn = $('#customer [data-do="listen"]');
    const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Speech) {
      status.textContent = "当前浏览器不支持语音输入，请打字或试试示例语音。";
      return;
    }
    try {
      if (recognition) return recognition.stop();
      const mic = recognition = new Speech();
      mic.lang = "zh-CN";
      let transcript = "", failed = false;
      mic.onresult = e => { transcript = e.results[0][0].transcript.trim(); };
      mic.onerror = e => {
        if (mic !== recognition) return;
        failed = true;
        status.textContent = e.error === "not-allowed" || e.error === "service-not-allowed" ?
          "麦克风未获授权，请允许访问，或打字、使用示例语音。" : "没听清，请再说一次，也可以打字或试试示例语音。";
      };
      mic.onend = () => {
        if (mic !== recognition) return;
        recognition = null;
        btn.innerHTML = icon("mic") + "语音输入";
        if (failed) return;
        if (transcript) ask(transcript);
        else status.textContent = "没听清，请再试一次或打字提问。";
      };
      status.textContent = "";
      btn.textContent = "正在听您说…点击完成";
      mic.start();
    } catch {
      stopListening();
      status.textContent = "暂时无法使用麦克风，请检查授权，也可打字或试试示例语音。";
    }
  }
  async function ask(query) {
    stopListening();
    $("#voice-status").textContent = "";
    const area = $("#answer");
    const request = area.request = Symbol();
    $('#customer [name="query"]').value = query;
    area.textContent = "正在查询…";
    const current = () => area.isConnected && area.request === request;
    try {
      const result = await api("/api/customer/assistant",car.token,{query});
      if (!current()) return;
      area.innerHTML = `<div class="ai-note">${escapeHtml(result.answer)}</div>` +
        result.matchedStations.map(s => `<button class="card" data-do="station" data-value="${s.id}">
          <b>${escapeHtml(s.name)} ›</b><small>${s.distanceKm} km · 快充 ${money(s.totalPrice)}/度 · 空闲 ${s.freeFastGuns} 枪</small>
          ${s.slowTotalPrice == null ? "" : `<small>慢充 ${money(s.slowTotalPrice)}/度 · 空闲 ${s.freeSlowGuns} 枪</small>`}
          <small>${escapeHtml(s.highlight)}</small></button>`).join("");
    } catch (error) {
      if (current()) area.textContent = error.status ? error.message : "暂时无法查询，请重试。";
    }
  }

  function diagnosis(d) {
    return `<div class="ai-note"><b>${icon("spark")} AI 诊断 · ${d.category}</b>
      <div>疑似部位 · ${d.suspectedPart}　建议备件 · ${d.spareParts}</div>预防提示 · ${d.preventiveTip}</div>`;
  }
  function proportion(n,total,label,color="mint") {
    if (!total) return "—";
    const pct = Math.round(100*n/total);
    return `<div class="ai-share ${color}"><b>${label} · ${pct}%</b>
      <span aria-hidden="true"><i style="width:${pct}%"></i></span></div>`;
  }
  function occupancy(s,kind) {
    const guns = s.guns.filter(g => !kind || g.type === kind);
    if (!guns.length) return "无慢充";
    const valid = guns.filter(g => g.status !== "fault").length;
    const busy = guns.filter(g => g.status === "charging").length;
    return valid ? proportion(busy,valid,busy+"/"+valid,busy/valid >= .8 ? "coral" :
      busy/valid >= .35 ? "amber" : "mint") : tag("全部检修","red");
  }
  function behavior(stats,h,byId) {
    const areas = {}, times = {"早上":{}, "中午":{}, "傍晚":{}, "夜间":{}, "其他时段":{}};
    function add(group,r) {
      group.count = (group.count || 0) + r.orderCount;
      group.units = (group.units || 0) + Math.round(r.kwh*100);
    }
    for (const r of stats.stations) add(areas[byId.get(r.stationId).district] ??= {},r);
    for (const [hour,r] of Object.entries(stats.byHour)) {
      const t = +hour;
      add(times[t<7 || t>=22 ? "夜间" : t<11 ? "早上" : t<15 ? "中午" :
        t>=17 && t<21 ? "傍晚" : "其他时段"],r);
    }
    const total = stats.totals.orderCount, replies = h.completedCount;
    const survey = n => proportion(n,replies,n+" 人","sky");
    const rows = (name,data,answers) => Object.entries(data).map(([key,{count=0,units=0}]) => [
      name,key,proportion(count,total,count+" 笔"),count ? (units/100/count).toFixed(2)+" 度" : "—",
      key==="其他时段" ? "—" : survey(answers[key] || 0)
    ]);
    const sorted = Object.fromEntries(Object.entries(areas).sort((a,b) => b[1].count-a[1].count));
    const avg = total ? (stats.totals.kwh/total).toFixed(2) : "—";
    const labels = {早上:"早上 07–11",中午:"中午 11–15",傍晚:"傍晚 17–21",夜间:"夜间 22–07"};
    const distribution = [...rows("充电区",sorted,h.districts),...rows("结算时段",times,h.usualTimeSlot)];
    for (const row of distribution) row[1] = labels[row[1]] || row[1];
    const extra = [["充电偏好",h.priority],["常用枪型",h.preferredChargeType],["单次电量",h.usualKwh]]
      .flatMap(([title,obj]) => Object.entries(obj).map(([key,n]) => [title,key+(title==="单次电量"?" 度":""),survey(n)]));
    return `<div class="ai-caption">全网结算 ${total} 笔 · 平均每次 ${avg} 度 · 问卷 ${replies} 份</div>
      <small>订单按结算时间分组。问卷按填写人数计算，常去区域可多选。${replies ? "" : "暂无问卷，提交后显示对比。"}</small>` +
      table(["统计项","区域或时间","订单占比","单次平均电量","问卷占比"],distribution) +
      (replies ? table(["问卷项目","车主选择","人数占比"],extra) : "");
  }
  function report({insights:r,roleView,stations,clearingLedger}) {
    if (!r) return empty("正在汇总场站数据…");
    const ops = roleView === "ops", stats = r.summaryDoc.statsJson;
    const byId = new Map(stations.map(s => [s.id,s]));
    const rows = new Map(stats.stations.map(s => [s.stationId,s]));
    const recent = new Map(stations.map(s => [s.id,{orderCount:0,kwh:0}]));
    if (!ops) {
      const today = Date.parse(r.summaryDoc.updatedAt.slice(0,10));
      for (const order of clearingLedger.records) {
        if (today - Date.parse(order.settledAt.slice(0,10)) >= 30*86400000) continue;
        const row = recent.get(order.stationId);
        row.orderCount++;
        row.kwh += order.kwh;
      }
    }
    const card = (title,body) => `<article class="card ai-report"><h3>${title}</h3>${body}</article>`;
    const tip = text => `<div class="tip">${escapeHtml(text)}</div>`;
    const levels = {high:"拥堵",medium:"适中",low:"空闲"};
    const all = [...r.peakPredictions].sort((a,b) => Object.keys(levels).indexOf(a.level) -
      Object.keys(levels).indexOf(b.level) || b.predictedQueueCars-a.predictedQueueCars);
    const heat = row => `<b>${row.orderCount} 笔</b><small>${row.kwh.toFixed(1)} 度</small>`;
    const metrics = [...Object.entries(levels).map(([key,title]) =>
      [title+"场站",all.filter(s => s.level===key).length+" 站","tier-"+key]),
      ["当前排队",stats.totalQueuingCars+" 车",""],["待办工单",stats.openWorkOrderCount+" 单",""]];
    const sections = [`<article class="card stack ai-report brief">
      <div class="between wrap"><h3>${icon("spark")} ${ops ? "巡检" : "运营"}简报</h3>
        <div class="row wrap doc-tools">${button("document","查看汇总文档")}
          ${button("exportStats","下载 Markdown 文档","md")}${button("exportStats","导出 JSON 数据","json")}</div></div>
      <div class="ai-metrics">${metrics.map(([title,value,color]) =>
        `<div class="${color}">${title}<strong>${value}</strong></div>`).join("")}</div>
      <div>${escapeHtml(r.briefing)}</div><small>${r.summaryDoc.updatedAt} 更新 · 每分钟刷新
        ${r.llmStatus ? " · " + (r.llmStatus.configured ? escapeHtml(r.llmStatus.label) : "内置智能统计分析引擎") : ""}</small></article>`];
    sections.push(card("场站忙闲预测与分流",'<small>占用率按在充枪数与可用枪口总数计算，排除故障枪。'+
      (ops ? "" : "近期热度按近 30 天已结算订单统计。")+'</small>' +
      table(["场站","忙闲档位","枪口占用率",...(ops ? [] : ["近期订单热度"]),"预计繁忙时段","分流与调度建议","操作"],
        all.map(p => {
          const id = p.stationId, s = byId.get(id);
          const advice = s.faultGuns ? "优先检修故障枪，疏导现场车辆" : p.level==="high" ?
            "安排人员引导排队，提示车辆分流" : p.level==="medium" ? "提前巡视车位，保持通道畅通" : "可引导周边车辆到站";
          return [shortName(id),tag(levels[p.level],"tier-"+p.level),occupancy(s),...(ops ? [] : [heat(recent.get(id))]),
            p.level==="low" ? "暂无明显繁忙" : p.peakWindows.join("<br>"),tip(ops ? advice : p.diversionTip),
            `<div class="ai-actions">${button("locateStation","定位场站",id)}
              ${p.diversionStationId ? button("locateStation","查看分流站",p.diversionStationId,"text-link") : ""}</div>`];
        }))));
    if (!ops && r.deploymentAdvice) {
      const colors = {"优先修故障枪":"tier-high","建议增设快充":"tier-medium","慢充改快充":"blue","维持并平谷引流":"tier-low"};
      sections.push(card("加桩位置与快慢充配比建议",table(
        ["场站","快充占用","慢充占用","订单与排队负荷","建议决策","易懂依据"],r.deploymentAdvice.map(a => {
          const s = byId.get(a.stationId), row = rows.get(s.id);
          return [shortName(s.id),occupancy(s,"fast"),occupancy(s,"slow"),
            row.orderCount+" 笔 · 排 "+row.queueCount+" 车",tag(a.action,colors[a.action]),tip(a.reason)];
        }))));
    }
    if (!ops && r.pricingAdvice) {
      sections.push(card("平谷服务费调价建议",`<small>快充服务费适用于所有时段，带入后请核对再保存。</small>` +
        (r.pricingAdvice.length ? table(["场站","当前空闲","历史热度","原服务费 → 建议服务费","预期效果","操作"],
          r.pricingAdvice.map(a => [shortName(a.stationId),byId.get(a.stationId).freeFastGuns+" 把快充枪",heat(rows.get(a.stationId)),
            `${money(a.currentFastServicePrice)} → <b class="mint">${money(a.suggestedFastServicePrice)}/度</b>`,
            tip(a.reason),button("aiPrice","去调价",a.stationId)])) : empty("暂不建议调价"))));
      sections.push(card("车主评价痛点",r.reviewInsights.length ?
        table(["场站","主要痛点","反馈条数占本站评价比例","改进建议","操作"],r.reviewInsights.map(a => {
          const total = Object.values(rows.get(a.stationId).ratings).reduce((n,v) => n+v,0);
          return [shortName(a.stationId),tag(a.topic,"tier-medium"),proportion(a.count,total,a.count+"/"+total+" 条","amber"),
            tip(a.action),button("manageReviews","管理评价",a.stationId)];
        })) : empty("暂无集中反馈")));
    }
    if (r.faultReport) {
      const total = r.faultReport.reduce((sum,g) => sum+g.count,0);
      sections.push(card("故障类型与多发位置统计",total ?
        table(["故障类型","发生次数","故障场站与枪口位置","疑似部位","建议备件","预防措施"],r.faultReport.map(g => [
          tag(g.category,"tier-high"),proportion(g.count,total,g.count+" 次","coral"),
          g.locations.map(l => tip(l.location+" × "+l.count)).join(""),g.suspectedPart,g.spareParts,tip(g.preventiveTip)
        ])) : empty("暂无故障记录")));
    }
    if (roleView==="hq_admin") sections.push(card("车主充电行为与问卷联合统计",behavior(stats,r.habitStats,byId)));
    return sections.join("");
  }
  function suggestPrice(id) {
    const advice = ent.data.insights.pricingAdvice.find(a => a.stationId === id);
    if (!advice || !managedStation(id)) return;
    if (advice.currentFastServicePrice !== managedStation(id).fastPricing.servicePrice) {
      return toast(ent,"价格已更新，请刷新简报后再试");
    }
    editPrice(id);
    const input = $('#enterprise [name="fastServicePrice"]');
    input.value = advice.suggestedFastServicePrice.toFixed(2);
    input.dispatchEvent(new Event("input",{bubbles:true}));
  }
  function previewDoc(doc) {
    const html = doc.markdown.split("\n").map(line => {
      if (!line) return "";
      const heading = line.match(/^(#{1,3}) (.*)$/);
      if (!heading) return `<div>${escapeHtml(line.replace(/^- /,"• "))}</div>`;
      const level = heading[1].length + 1;
      return `<h${level}>${escapeHtml(heading[2])}</h${level}>`;
    }).join("");
    sheet(ent,"summary","汇总文档",`<div class="summary-doc">${html}</div>`);
  }
  function download(doc,ext) {
    const json = ext === "json";
    const contents = json ? JSON.stringify(doc.statsJson,null,2) : doc.markdown;
    const blob = new Blob([contents],{type:(json ? "application/json" : "text/markdown") + ";charset=utf-8"});
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = doc.title + "-" + doc.updatedAt.slice(0,10) + "." + ext;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href),10000);
  }
  return {promptHabits,deferHabits,skipHabits,habitCard,habits,saveHabits,recommend,peakTag,diversion,monthly,
    openAssistant,listen,stopListening,ask,diagnosis,report,suggestPrice,previewDoc,download};
})();
