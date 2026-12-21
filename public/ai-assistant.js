"use strict";

// 与 app.js 共用抽屉、事件分发和会话。只在用户打开功能时访问页面状态。
const aiUI = (() => {
  const districts = ["天河区","海珠区","白云区","番禺区","越秀区","荔湾区","黄埔区"];
  const slots = {morning:"早上 07–11",noon:"中午 11–15",evening:"傍晚 17–21",night:"夜间 22–07"};
  const priorities = {cheapest:"省钱优先",fastest:"快充免排队",free_parking:"免费停车"};
  const kinds = {fast:"快充",slow:"慢充",any:"均可"};
  const promptKey = () => "suikai_habits_" + car.user.id;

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
    paint($("#recommendation"),`<div class="between ai-strip">
      <div><b>${icon("spark")} AI 错峰 · ${escapeHtml(title)}</b><small>${escapeHtml(hint)}</small></div>
      <div>${id ? button("station","去这里",id,"primary") : ""}${button("habits","习惯设置","","text-link")}</div></div>`);
  }
  function peakTag(s) {
    const p = s.peakForecast;
    if (!p || p.level === "low") return "";
    return tag((p.isPeakNow ? "当前高峰 " : "预计高峰 ") + p.peakWindows.join(" / "),"gold peak-tag");
  }
  function diversion(s) {
    const p = s.peakForecast;
    if (!s.queueCount && p.level === "low") return "";
    return `<div class="peak-note">${peakTag(s)}<div class="between"><span>${escapeHtml(p.diversionTip)}</span>
      ${p.diversionStationId ? button("station","换一站",p.diversionStationId) : ""}</div></div>`;
  }
  function monthly(insight) {
    return `<section class="ai-note"><b>${icon("spark")} AI 省钱诊断 · ${escapeHtml(insight.headline)}</b>
      <div>${escapeHtml(insight.summary)}</div></section>`;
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
  function report({insights:r,roleView}) {
    if (!r) return empty("正在汇总场站数据…");
    const ops = roleView === "ops";
    const card = (title,body) => `<article class="card ai-report"><h3>${title}</h3>${body}</article>`;
    const busy = r.peakPredictions.filter(p => p.level !== "low")
      .sort((a,b) => b.predictedQueueCars - a.predictedQueueCars);
    const sections = [`<article class="card stack ai-report brief">
      <div class="between wrap"><h3>${icon("spark")} ${ops ? "巡检" : "运营"}简报</h3>
        <div class="row wrap doc-tools">${button("document","查看汇总文档")}
          ${button("exportStats","下载 Markdown 文档","md")}${button("exportStats","导出 JSON 数据","json")}</div></div>
      <div>${escapeHtml(r.briefing)}</div><small>${r.summaryDoc.updatedAt} 更新 · 每分钟刷新
        ${r.llmStatus ? " · " + (r.llmStatus.configured ? escapeHtml(r.llmStatus.label) : "内置智能统计分析引擎") : ""}</small></article>`];
    sections.push(card(ops ? "车流繁忙预警" : "高峰预测与分流",busy.length ?
      table(["场站","预计高峰","预计排队",...(ops ? [] : ["分流建议"]),"操作"],busy.map(p => [
        shortName(p.stationId) + " " + tag(p.level === "high" ? "高" : "中","gold"),
        p.peakWindows.join("<br>"),"<b>" + p.predictedQueueCars + " 车</b>",
        ...(ops ? [] : [`<div class="tip">${escapeHtml(p.diversionTip)}
          ${p.diversionStationId ? button("locateStation","查看分流站",p.diversionStationId,"text-link") : ""}</div>`]),
        button("locateStation","定位场站",p.stationId)])) : empty("当前车流平稳")));
    if (r.pricingAdvice) {
      sections.push(card("平谷调价建议",`<small>快充服务费适用于所有时段，带入后请核对再保存。</small>` +
        (r.pricingAdvice.map(a => `<div class="item between wrap">
          <div><b>${a.stationName}</b> · 快充服务费 ${money(a.currentFastServicePrice)} → <b class="mint">${money(a.suggestedFastServicePrice)}/度</b>
          <small>${a.reason}</small></div>${button("aiPrice","去调价",a.stationId)}</div>`).join("") || empty("暂不建议调价"))));
      sections.push(card("评价痛点",r.reviewInsights.map(a => `<div class="item between wrap">
        <div><b>${a.stationName}</b> · ${a.topic}反馈 ${a.count} 条<small>${a.action}</small></div>
        ${button("manageReviews","管理评价",a.stationId)}</div>`).join("") || empty("暂无集中反馈")));
    }
    if (r.faultReport) {
      sections.push(card("故障类型与位置 · 定时巡检报告",`<div class="fault-grid">${r.faultReport.map(g =>
        `<div class="ai-note"><div class="between"><b>${g.category}</b><strong>${g.count} 次</strong></div>
          ${g.locations.map(l => `<div>${l.location} · ${l.count} 次</div>`).join("")}
          <small>建议备件 · ${g.spareParts}</small><small>${g.preventiveTip}</small></div>`).join("")}</div>`));
    }
    if (r.habitStats) {
      const h = r.habitStats;
      const counts = obj => Object.entries(obj).map(([k,n]) => k+" "+n+" 人").join(" · ");
      sections.push(card("车主充电习惯 · " + h.completedCount + " 份问卷",h.completedCount ?
        [h.districts,h.usualTimeSlot,h.priority,h.preferredChargeType].map(obj => `<div>${counts(obj)}</div>`).join("") :
        "<small>车主提交问卷后会在此汇总。</small>"));
    }
    if (r.deploymentAdvice) {
      sections.push(card("加桩位置与快慢充配比",r.deploymentAdvice.map(a =>
        `<div class="item between wrap"><b>${a.stationName}</b><div>${a.action}<small>${a.reason}</small></div></div>`).join("")));
    }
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
  return {promptHabits,skipHabits,habitCard,habits,saveHabits,recommend,peakTag,diversion,monthly,
    openAssistant,listen,stopListening,ask,diagnosis,report,suggestPrice,previewDoc,download};
})();
