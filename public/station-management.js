"use strict";

// 企业端场站管理。表单持有未发布的修改，轮询只刷新列表和只读评价。
const facilityOptions = ["卫生间","便利店","休息区","饮水机","餐饮","自动售货机","雨棚","光伏雨棚","地下停车","电梯","无障碍车位","无线网络"];

function managedStation(id) {
  return ent.data?.stations.find(s => s.id === id && s.management);
}
function editPrice(id) {
  const s = managedStation(id);
  if (!s) return;
  const field = (label,name,value) => `<label>${label}（元/度）
    <input type="number" name="${name}" min=".01" max="10" step=".01" value="${value.toFixed(2)}" required></label>`;
  sheet(ent,"price","场站调价", `<form class="stack" data-form="price" data-id="${id}" data-period="${s.periodLabel}" data-version="${s.priceVersion || ""}">
    <div class="edit-heading"><h3>${s.name}</h3>${icon("clock")} 当前${s.periodLabel} · ${s.currentTimeRange}</div>
    ${field("当前时段电费","elecPrice",s.elecPrice)}
    ${field("快充服务费","fastServicePrice",s.fastPricing.servicePrice)}
    ${s.slowPricing ? field("慢充服务费","slowServicePrice",s.slowPricing.servicePrice) : ""}
    <div class="price-preview" aria-live="polite"></div>
    <small>服务费适用于全部时段，在充订单保持原价。</small>
    <button class="primary">${icon("check")}保存调价</button></form>`);
  const form = $('#enterprise [data-form="price"]');
  const {elecPrice,fastServicePrice,slowServicePrice} = form.elements;
  const cents = input => Math.round(input.valueAsNumber * 100);
  const preview = (label,input) => line(label, input.validity.valid && elecPrice.validity.valid ?
    money((cents(elecPrice) + cents(input))/100) + "/度" : "—");
  form.oninput = () => paint($(".price-preview",form),preview("快充合计",fastServicePrice) +
    (slowServicePrice ? preview("慢充合计",slowServicePrice) : ""));
  form.oninput();
}
function savePrice(form, fields) {
  const {id,period,version} = form.dataset;
  const s = managedStation(id);
  if (!s) return;
  if (period !== s.periodLabel) {
    editPrice(id);
    return toast(ent,"计价时段已切换，请核对新时段价格");
  }
  const body = {elecPrice:Number(fields.elecPrice),fastServicePrice:Number(fields.fastServicePrice),
    expectedPeriod:period};
  if (version) body.priceVersion = version;
  if (s.slowPricing) body.slowServicePrice = Number(fields.slowServicePrice);
  return submit(ent,`${enterprise}/stations/${id}/price`,body);
}
function managementRow(s) {
  const m = s.management;
  const pending = m.pendingCount ? `<span class="pending-count">${m.pendingCount} 待回复</span>` : "";
  return `<div class="station-tools between wrap">
    <span class="row">${icon("clock")}<b class="${m.isOpen ? "mint" : "orange"}">${m.hours}</b>
      ${m.hours.includes("–") ? (m.isOpen ? "营业中" : "休息中") : ""}</span>
    <div class="row wrap">${button("editGuide","编辑资料",s.id)}
      ${button("manageReviews","车主评价 "+m.reviewCount+pending,s.id)}</div>
  </div>`;
}
function editGuide(id) {
  const s = managedStation(id);
  if (!s) return;
  exclusive(ent, async current => {
    const {guide:g} = await api(enterprise+"/stations/"+id+"/guide",ent.token);
    if (!current() || !managedStation(id)) return;
    const extra = g.facilities.filter(f => !facilityOptions.includes(f)).join("、");
    sheet(ent,"editGuide","编辑场站资料",`<form id="guide-editor" data-form="editGuide" data-id="${id}" class="stack">
      <div class="edit-heading"><h3>${s.name}</h3><small>${s.address}</small></div>
      <section><h4>${icon("photo")} 场站实景</h4>
        <div class="photo-slots">${photoSlots.map((key,i) => `<div class="photo-slot" data-slot="${key}">
          <label><span class="photo-preview">${stationPhoto(g,i)}</span>
            <input type="file" accept="image/jpeg,image/png,image/webp" aria-label="上传${photoNames[i]}照片">
            <span class="photo-action">${photoNames[i]} <b>${g.photos[key] ? "更换" : "上传"}</b></span>
          </label>
          <button type="button" class="photo-remove" data-do="removePhoto" data-value="${key}" aria-label="移除${photoNames[i]}照片" title="移除照片，恢复示意图" ${g.photos[key] ? "" : "hidden"}>${icon("close")}</button>
        </div>`).join("")}</div>
        <small>支持 JPG、PNG、WebP，每张不超过 10 MB。未上传时显示 AI 示意图。</small>
      </section>
      <section><h4>${icon("clock")} 营业时间</h4>
        <div class="row wrap hours-inputs">
          <select name="mode" aria-label="营业方式">${Object.entries({allDay:"24 小时营业",daily:"每日定时",paused:"暂停营业"}).map(([k,t]) =>
            `<option value="${k}" ${g.mode===k ? "selected" : ""}>${t}</option>`).join("")}</select>
          <div class="row" id="daily-hours">
            <input name="opensAt" type="time" aria-label="开始营业" value="${g.opensAt}" required>
            至<input name="closesAt" type="time" aria-label="结束营业" value="${g.closesAt}" required>
          </div>
        </div><small id="schedule-hint"></small>
      </section>
      <section><h4>${icon("grid")} 配套设施</h4>
        <div class="facility-list">${facilityOptions.map(f => `<label>
          <input type="checkbox" name="facility" value="${f}" ${g.facilities.includes(f) ? "checked" : ""}><span>${f}</span></label>`).join("")}</div>
        <input name="other" aria-label="其他设施" maxlength="270" placeholder="其他设施，用顿号分隔" value="${escapeHtml(extra)}">
      </section>
      <label>${icon("pin")} 入口指引<textarea rows="2" name="entrance" maxlength="160" required>${escapeHtml(g.entrance)}</textarea></label>
      <div class="publish-bar between"><small>发布后车主可见，重启后重置</small>
        <button class="primary" type="submit">${icon("check")}保存并发布</button></div>
    </form>`);
    const form = $("#guide-editor");
    form.guide = g;
    form.changes = {};
    const {mode,opensAt,closesAt} = form.elements;
    function schedule() {
      const daily = mode.value === "daily";
      $("#daily-hours").hidden = !daily;
      opensAt.disabled = closesAt.disabled = !daily;
      const hint = $("#schedule-hint");
      hint.textContent = mode.value === "paused" ? "暂停新开单和取号，已在充电的车辆可正常结算。" :
        daily ? (opensAt.value > closesAt.value ? "跨夜营业，次日结束。" : "按广州当地时间执行。") : "";
      hint.hidden = !hint.textContent;
    }
    mode.onchange = opensAt.onchange = closesAt.onchange = schedule;
    schedule();
    for (const input of $$('input[type="file"]',form)) {
      input.onchange = () => previewUpload(form,input);
    }
  });
}

async function preparePhoto(file) {
  if (!["image/jpeg","image/png","image/webp"].includes(file.type)) throw new Error("请选择 JPG、PNG 或 WebP 图片");
  if (file.size > 10*1024*1024) throw new Error("请使用 10 MB 以内的照片");
  const image = await createImageBitmap(file).catch(() => null);
  if (!image) throw new Error("无法读取图片，请重新选择");
  try {
    // 重新编码去掉文件名和 EXIF。三张图一起提交也须在服务的 1 MiB 请求上限内。
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    for (const edge of [1280,1024,800,640,480]) {
      const scale = Math.min(1,edge/Math.max(image.width,image.height));
      canvas.width = Math.max(1,Math.round(image.width*scale));
      canvas.height = Math.max(1,Math.round(image.height*scale));
      ctx.fillStyle = "white";
      ctx.fillRect(0,0,canvas.width,canvas.height);
      ctx.drawImage(image,0,0,canvas.width,canvas.height);
      const url = canvas.toDataURL("image/jpeg",edge >= 1024 ? .84 : .76);
      if (url.startsWith("data:image/jpeg;base64,") && url.length < 224*1024*4/3) return url;
    }
    throw new Error("图片压缩失败，请换一张较小的照片");
  } finally {
    image.close();
  }
}
function updatePhotoSlot(form, key, value) {
  form.changes[key] = value;
  const slot = $('[data-slot="'+key+'"]',form);
  const g = form.guide;
  const preview = {...g,photos:{...g.photos,[key]:value}};
  paint($(".photo-preview",slot),stationPhoto(preview,photoSlots.indexOf(key)));
  $(".photo-action b",slot).textContent = value ? "更换" : "上传";
  $(".photo-remove",slot).hidden = !value;
}
async function previewUpload(form,input) {
  const file = input.files[0];
  if (!file) return;
  const slot = input.closest(".photo-slot");
  const publish = $('[type="submit"]',form);
  input.disabled = publish.disabled = true;
  $(".photo-remove",slot).disabled = true;
  try {
    const image = await preparePhoto(file);
    if (form.isConnected) updatePhotoSlot(form,slot.dataset.slot,image);
  } catch (error) {
    if (form.isConnected) toast(ent,error.message);
  } finally {
    input.value = "";
    input.disabled = $(".photo-remove",slot).disabled = false;
    publish.disabled = !!$('input[type="file"]:disabled',form);
  }
}
function removeGuidePhoto(key) {
  updatePhotoSlot($("#guide-editor"),key,null);
}
function saveGuide(form) {
  if ($('input[type="file"]:disabled',form)) return toast(ent,"请等待图片处理完成");
  const data = new FormData(form);
  const extra = data.get("other").split(/[、，,]/).map(f => f.trim()).filter(Boolean);
  const facilities = [...new Set([...data.getAll("facility"),...extra])];
  const body = {facilities,mode:data.get("mode"),entrance:data.get("entrance"),
    photos:form.changes,version:form.guide.version};
  if (body.mode === "daily") Object.assign(body,{opensAt:data.get("opensAt"),closesAt:data.get("closesAt")});
  return submit(ent,enterprise+"/stations/"+form.dataset.id+"/guide",body,() => toast(ent,"场站资料已发布"));
}

function manageReviews(id) {
  const s = managedStation(id);
  if (!s) return;
  sheet(ent,"manageReviews","车主评价",`<div class="stack manage-page">
    <h3>${s.name}</h3><div id="managed-reviews" data-id="${id}">正在读取评价…</div></div>`);
  refreshReviewList($("#managed-reviews"));
}
function ownReply(review) {
  return review.replies?.find(r => r.role === ent.data.roleView);
}
function renderManagedReviews(list,filter = list.filter || "all") {
  const {reviews,rating} = list.result;
  list.filter = filter;
  const pending = reviews.filter(r => !r.replies?.length);
  const rows = filter === "pending" ? pending : reviews;
  paint(list,`<div class="between wrap">
    <b class="stars">★ ${rating.toFixed(1)} 分</b>
    <div class="periods">${[["all","全部 "+reviews.length],["pending","待回复 "+pending.length]].map(([key,label]) =>
      `<button data-do="reviewFilter" data-value="${key}" aria-pressed="${filter===key}" class="${filter===key?"on":""}">${label}</button>`).join("")}</div>
    </div>` + (rows.map(r => reviewCard(r,button("reply",ownReply(r)?"修改回复":"回复",r.reviewId,"reply-link"))).join("") || empty("暂无待回复的评价")));
}
function replyToReview(rid) {
  const list = $("#managed-reviews"), id = list.dataset.id;
  const row = list.result.reviews.find(r => r.reviewId === rid);
  const old = ownReply(row);
  sheet(ent,"reply",old ? "修改回复" : "回复车主",`<form data-form="reply" data-id="${id}" data-review="${rid}" class="stack manage-page">
    <h3>${managedStation(id).name}</h3>${reviewCard(row)}
    ${button("draft","AI 生成回复草稿")}
    <label>${ent.data.roleView === "merchant" ? "商家" : "平台"}回复
      <textarea name="text" rows="4" maxlength="300" required placeholder="请输入公开回复，最多 300 字">${escapeHtml(old?.text || "")}</textarea></label>
    <small>回复将公开显示在场站评价及车主的订单详情中。</small>
    <button class="primary">${icon("check")}发布回复</button></form>`,goBack("manageReviews",id));
  $('#enterprise [data-form="reply"]').previousText = old?.text || "";
}
function draftReply() {
  const form = $('#enterprise [data-form="reply"]');
  const {id,review} = form.dataset;
  return exclusive(ent,async current => {
    const {draft} = await api(`${enterprise}/stations/${id}/reviews/${review}/ai-draft`,ent.token,{});
    if (!current() || !form.isConnected) return;
    form.elements.text.value = draft;
    toast(ent,"已生成草稿，可修改后发布");
  });
}
function submitReply(form) {
  const {id,review} = form.dataset;
  return submit(ent,enterprise+"/stations/"+id+"/reviews/"+review+"/reply",
    {text:form.elements.text.value,previous:form.previousText},() => {
      manageReviews(id);
      toast(ent,"回复已发布");
    });
}
