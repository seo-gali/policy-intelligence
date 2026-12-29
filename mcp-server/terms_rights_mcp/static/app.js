"use strict";
const $ = selector => document.querySelector(selector);
const main = $("#main"), modal = $("#modal");
const paths = {
  guide:"M12 6C9 4 5 4 2 5v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1Zm0 0v14",
  docs:"M4 5h6l2 2h8a1 1 0 0 1 1 1v11H3V5Z M3 10h18",
  policy:"M5 3h10l4 4v7M5 3v18h8M14 3v5h5M8 11h5M8 15h2 M20 17a3 3 0 1 1-6 0 3 3 0 0 1 6 0m-1 2 3 3",
  conflict:"M12 3 2 20h20L12 3ZM12 9v5m0 3h.01",
  compare:"M8 4 4 8l4 4M4 8h15m-3 4 4 4-4 4m4-4H5",
  impact:"M9 3h6v5H9zM3 16h6v5H3zm12 0h6v5h-6zM12 8v4m-6 4v-4h12v4",
  review:"M8 5H4v16h16V5h-4m-8-2h8v5H8ZM8 14l3 3 5-6",
  down:"M5 9l7 7 7-7", right:"m9 5 7 7-7 7", plus:"M12 5v14M5 12h14",
  file:"M5 3h9l5 5v13H5ZM14 3v6h5M9 13h6M9 17h5",
  download:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  upload:"M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6",
  close:"M5 5l14 14M19 5 5 19", search:"M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6",
  clock:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2", check:"M4 12l5 5L20 6",
  info:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 11v5m0-9v.5"
};
const pages = {
  docs:["문서 관리","등록한 원본과 버전별 정책 분석 결과를 관리합니다."],
  policy:["정책 분석","원문에 명시된 표현과 구조 규칙으로 추출한 검토 후보를 확인합니다."],
  conflict:["충돌 분석","문서 내부와 문서 사이의 규정을 대조하고, 충돌 가능성을 검토합니다."],
  compare:["버전 비교","두 등록본에서 달라진 원문과 권리·의무를 나란히 확인합니다."],
  impact:["변경 영향","같은 업무를 규정하거나 개정 조항을 직접 참조하는 문서를 찾습니다."],
  review:["검토 관리","근거를 대조한 뒤 담당자의 판단과 검토 의견을 기록합니다."],
  guide:["사용 안내서"]
};
const icon = k => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
const esc = v => String(v ?? "").replace(/[&<>"']/g, x => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
const chip = (v, tone="") => `<span class="chip ${tone}">${esc(v)}</span>`;
// 같은 뜻의 배지는 어느 화면에서나 같은 색을 쓴다
const tones = {"의무":"purple","권리":"green","금지":"red","제한":"","예외":"blue","위험":"amber","충돌":"red","영향":"blue"};
const clauseTitle = c => c.no.startsWith("문단") ? c.no : c.heading.startsWith(c.no) ? c.heading : `${c.no} ${c.heading}`;
const practiceButton = label => `<button class="button" data-act="practice">${label}</button>`;
const statusChip = v => chip(v, {"확정":"green","기각":"grey","검토 중":"blue","미검토":"amber"}[v]);
const option = (v, label, selected) => `<option value="${esc(v)}" ${selected?"selected":""}>${esc(label)}</option>`;
const date = s => new Date(s).toLocaleString("ko-KR");
const noResult = `<p class="empty" id="noresult" hidden>조건에 맞는 항목이 없습니다.</p>`;
const empty = (txt, symbol="info") => `<div class="empty">${icon(symbol)}<p>${esc(txt)}</p></div>`;
let data, doc, page, timer, dirty = false, allScope = false, selected = 0, base = 0, revision = 0, lastPage = "docs";
const params = () => `?doc=${selected}&base=${base}`;
const byId = id => data.versions.find(v => v.id === +id);
const findings = group => data.findings.filter(i => i.group === group);
// 전화번호와 이메일만 링크로 바꾼다. 이스케이프한 뒤에 적용한다.
// 길이를 제한해야 긴 문자열에서 화면이 멈추지 않는다
const contacts = /([\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){0,8}\.[A-Za-z]{2,24})|((?<![\w-])(?:\+82[- ]?\d{1,2}|0\d{1,2})[- ]\d{3,4}[- ]\d{4}(?![\w-])|(?<![\w-])1[5-9]\d{2}-\d{4}(?![\w-]))/g;
const linked = v => esc(v).replace(contacts, (m, mail) => `<a href="${mail ? "mailto:"+m : "tel:"+m.replace(/[^+\d]/g,"")}">${m}</a>`)
  .replace(/(?<![\w\/.@:-])\d{4}-\d{2}-\d{2}(?![\w\/.@-])/g, '<span class="nowrap">$&</span>');
function notify(text, bad=false) {
  clearTimeout(timer);
  const box = $("#notice");
  box.textContent = text;
  box.className = bad ? "bad" : "";
  box.hidden = false;
  timer = setTimeout(() => box.hidden = true, bad ? 7000 : 4800);
}
async function request(url, options) {
  let response;
  try { response = await fetch(url, options); }
  catch { throw Error("서버에 연결하지 못했습니다. 실행 중인지 확인한 뒤 다시 시도해 주세요."); }
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw Error(result.error || "요청을 처리하지 못했습니다. 다시 시도해 주세요.");
  }
  return response;
}
async function api(path, body) {
  return (await request("/api/"+path, body ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : {})).json();
}
async function download(url) {
  const response = await request(url);
  const name = response.headers.get("Content-Disposition")?.split("''")[1];
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await response.blob());
  link.download = name ? decodeURIComponent(name) : "policy-review";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  notify(`${link.download} 파일을 내려받았습니다.`);
}
function go(name) {
  if (location.hash === "#"+name) render();
  else location.hash = name;
}
async function load(id=0, prev=0, destination="") {
  const seq = ++revision, started = location.hash;
  const result = await api(`view?doc=${id}&base=${prev}`);
  if (seq !== revision) return;
  data = result;
  doc = data.document;
  selected = doc?.id || 0;
  base = data.base;
  sessionStorage.setItem("selection", JSON.stringify([selected, base]));
  // 불러오는 동안 다른 메뉴로 옮겼으면 그 화면을 유지한다
  if (destination && location.hash === started) go(destination);
  else render();
}
function render() {
  if (!data) return;
  const anchor = location.hash.slice(1);
  page = anchor.startsWith("guide-") ? "guide" : Object.hasOwn(pages,anchor) ? anchor : "docs";
  if (page !== "guide") lastPage = page;
  document.title = pages[page][0]+" · Policy Intelligence";
  const changed = main.dataset.page !== page;
  main.dataset.page = page;
  if (changed) {
    main.classList.remove("enter");
    void main.offsetWidth;
    main.classList.add("enter");
    if ($("#mobileMenu").open) $("#mobileMenu").close();
  }
  const pending = data.findings.filter(i => i.status === "미검토").length;
  $("#nav").innerHTML = Object.entries(pages).map(([k,[title]]) =>
    (k==="docs"?'<small>워크스페이스</small>':k==="policy"?'<small>정책 인텔리전스</small>':k==="review"?'<small>검토</small>':k==="guide"?'<small>도움말</small>':"") +
    `<a href="#${k}" ${k===page?'aria-current="page"':""}>${icon(k)}${title}${k==="review"&&pending?`<b>${pending}</b>`:""}</a>`).join("");
  $("#crumb").innerHTML = `<span>${data.practice?"실습 워크스페이스":"정책 워크스페이스"}</span>`+icon("right")+`<strong>${pages[page][0]}</strong>`;
  if (data.practice) $("#storage").textContent = "실습용 임시 저장소";
  const guide = page === "guide";
  $("#export").hidden = !doc || guide;
  $("#page-help").href = guide ? "#"+lastPage : "#guide-"+page;
  $("#page-help").innerHTML = guide ? "← "+pages[lastPage][0]+"로 돌아가기" : icon("guide")+"<span>화면 </span>도움말";
  if (guide) {
    if (!main.querySelector("#guide")) {
      main.replaceChildren($("#handbook").content.cloneNode(true));
      for (const section of main.querySelectorAll(".manual-menu")) {
        const name = section.id.slice("guide-".length);
        const link = document.createElement("a");
        link.className = "resume";
        link.href = "#"+name;
        link.textContent = pages[name][0]+" 화면 열기 →";
        section.append(link);
      }
      if (!data.practice) $("#practice-slot").innerHTML = practiceButton("예제로 둘러보기");
    }
    const target = document.getElementById(anchor) || $("#guide");
    if (target.id === "guide") window.scrollTo(0,0);
    else target.scrollIntoView({block:"start"});
    return;
  }
  if (changed) window.scrollTo(0,0);
  // 같은 화면을 다시 그릴 때는 검색어와 필터를 그대로 둔다
  const kept = changed ? [] : ["query","scope","group","status"].map(id => [id, $("#"+id)?.value]);
  $("#export summary").innerHTML = icon("download")+"보고서 내보내기"+icon("down");
  $("#downloads").innerHTML = `<a href="/api/report${params()}">Markdown 보고서</a><a href="/api/json${params()}">JSON 분석 데이터</a>`;
  const medium = !doc ? (page==="docs" ? welcome() : preview(page)) : ({
    docs:library, policy:policy, conflict:()=>list(findings("충돌"), "충돌 후보", true), compare:comparison,
    impact:()=>base?list(findings("영향"), "영향 후보"):needVersion(), review:review
  })[page]();
  main.innerHTML = `<div class="title"><div><h1>${pages[page][0]}</h1><p>${pages[page][1]}</p></div>
      <button class="primary" data-act="new">${icon("plus")}문서 등록</button></div>
      ${data.practice?'<p class="practice">예제 문서로 연습하는 화면입니다. 여기에 등록한 문서와 기록은 서버를 끄면 지워집니다.</p>':""}
      ${doc&&page!=="docs"?contextBar():""}
      ${data.warnings.map(w => `<p class="warn">${esc(w)}</p>`).join("")}${medium}
      <p class="disclaimer">${icon("info")}<span>분석 결과는 검토 후보이며 법률 자문이 아닙니다. 탐지되지 않은 조항도 원문에서 확인하세요.</span></p>`;
  for (const [id, value] of kept) {
    const control = $("#"+id);
    if (control && value !== undefined && (!control.options || [...control.options].some(o => o.value === value))) control.value = value;
  }
  if (allScope && page==="conflict") { $("#scope") && ($("#scope").value=""); allScope = false; }
  filterRows();
}
function contextBar() {
  const compare = ["compare","impact"].includes(page);
  return `<section class="context">
    <label>선택 문서<select id="selected">${data.versions.map(v=>option(v.id,v.title+" · "+v.version,v.id===selected)).join("")}</select></label>
    ${compare && base?`<label>비교 기준<select id="base">${data.versions.slice(data.versions.findIndex(v=>v.id===selected)+1).filter(v=>v.title===doc.title).map(v=>option(v.id,v.version+" · "+v.effective,v.id===base)).join("")}</select></label>`:""}
    <small>${["conflict","impact","review"].includes(page)?"선택본 + 다른 문서별 최신 버전":"시행 "+doc.effective}</small>
    <button data-act="history">${icon("clock")}등록 이력</button></section>`;
}
function welcome() {
  return `<section class="welcome">
    <div class="hero"><div><h2>첫 정책 문서를 등록하세요</h2>
      <p>보관 기간이 30일에서 90일로 바뀌면 어떤 업무를 다시 검토해야 할지 예제로 확인할 수 있습니다.</p>
      <div class="hero-actions">${data.practice?"":practiceButton("예제로 둘러보기")}<a class="button" href="#guide-start">가상 문서로 시작하기 ${icon("right")}</a></div></div>
      <img src="/papers.svg" width="380" height="280" alt=""></div>
    <button class="drop" data-act="new" id="drop">${icon("upload")}
    <strong>파일 선택</strong><span>파일을 끌어 놓아도 됩니다. 최대 5 MB</span>
    <span class="tags">${["PDF","DOCX","TXT","MD","HTML"].map(t=>chip(t)).join("")}</span></button>
    <div class="steps">${[["policy","조항별 분석","주체와 기한, 승인 조건을 원문에서 확인합니다."],
      ["conflict","규정 간 대조","상반된 의무와 예외의 적용 범위를 비교합니다."],
      ["compare","개정 영향 추적","버전별 변경과 연결된 업무를 검토합니다."]].map(([s,t,p])=>`<article>${icon(s)}<h3>${t}</h3><p>${p}</p></article>`).join("")}</div></section>`;
}
// 문서가 없을 때 화면마다 어떤 결과가 나오는지 보여 준다. 내용은 실습 예제의 실제 분석 결과와 같다
const sample = (title, text) => `<div class="sample"><strong>${title}</strong><blockquote>${text}</blockquote></div>`;
const keep90 = () => sample("자료 관리 규정 · v2 · 제1조","담당자는 접속기록을 90일간 보관해야 한다.");
const erase45 = () => sample("자료 매뉴얼 · v1 · 제7조","담당자는 접속기록을 45일 이내 삭제해야 한다.");
const previews = {
  policy:["조항마다 누가 무엇을 언제까지 하는지 정리합니다","문서 1개를 등록하면 표시됩니다.", () => `
    <h3>제3조 예외</h3><blockquote>직원은 팀장의 사전 승인을 받은 경우 고객자료를 반출할 수 있다.</blockquote>
    <div class="fact tags">${chip("권리",tones["권리"])}${[["주체","직원"],["대상","고객자료"],["행위","반출"],["승인","팀장의 사전 승인"]].map(([k,v])=>`<span>${k} <b>${v}</b></span>`).join("")}</div>`],
  conflict:["서로 어긋나는 규정을 짝지어 보여 줍니다","문서 1개는 내부 조항끼리, 2개 이상이면 문서 사이도 대조합니다.", () => `
    <div class="tags">${chip("상하위 규정",tones["충돌"])}<strong>보관·삭제 의무 충돌</strong></div>
    <div class="cols">${keep90()}${erase45()}</div>
    <p>90일간 보관할 기록을 45일 안에 삭제하게 됩니다. 두 기한을 같은 날부터 세는지 확인하세요.</p>`],
  compare:["개정 전후의 조항을 나란히 놓습니다","같은 문서명으로 버전 2개를 등록하면 표시됩니다.", () => `
    <div class="tags">${chip("변경","blue")}<strong>제5조 열람</strong></div>
    <div class="cols"><div>${sample("이전 · v1","회원은 거래내역을 열람할 수 <mark>있다</mark>.")}${chip("권리",tones["권리"])}</div>
    <div>${sample("이후 · v2","회원은 거래내역을 열람할 수 <mark>없다</mark>.")}${chip("금지",tones["금지"])}</div></div>`],
  impact:["개정으로 다시 확인할 문서를 찾습니다","버전 2개와 관련 문서 1개를 등록하면 표시됩니다.", () => `
    <div class="flow"><div>${chip("변경","blue")}${sample("자료 관리 규정 · 제5조","거래내역 열람이 허용에서 금지로 바뀜")}</div>${icon("right")}
    <div>${chip("직접 참조",tones["영향"])}${sample("자료 매뉴얼 · 제6조","자료 관리 규정 제5조에 따라 열람 신청을 처리한다.")}</div></div>`],
  review:["후보마다 담당자의 판단과 이유를 남깁니다","문서를 등록하면 분석에서 나온 후보가 이곳에 모입니다.", () => `
    ${[["충돌","보관·삭제 의무 충돌","검토 중","운영팀 · 두 기한의 기산일을 확인하고 있습니다."],
       ["위험","모호한 표현","확정","법무팀 · ‘신속히’를 24시간 이내로 바꾸기로 했습니다."],
       ["영향","변경 영향 · 자료 매뉴얼","미검토","담당자의 판단을 기다립니다."]].map(([g,t,s,n])=>
      `<div class="row sampleRow"><div><div class="tags">${chip(g,tones[g])}<strong>${t}</strong></div><p>${n}</p></div>${statusChip(s)}</div>`).join("")}`]
};
function preview(name) {
  const [title, need, body] = previews[name];
  return `<section class="box preview"><div class="row pad"><div><h2>${title}</h2><p>${need}</p></div>${practiceButton("예제로 이 화면 보기")}</div>
    <figure><figcaption>${chip("예시","purple")} 가상 문서로 만든 결과입니다.</figcaption><div class="box pad">${body()}</div></figure></section>`;
}
function metrics(entries) {
  return `<div class="metrics">${entries.map(([key,title,count,tone])=>`<a href="#${key}"><span class="tile ${tone}">${icon(key)}</span><div>${title}<strong>${count}</strong></div></a>`).join("")}</div>`;
}
const search = placeholder => `<label class="search">${icon("search")}<input type="search" aria-label="검색" id="query" placeholder="${placeholder}"></label>`;
function library() {
  const latest = data.versions.filter((v,i,vs)=>vs.findIndex(t=>t.title===v.title)===i);
  return metrics([["docs","등록 문서",latest.length,"green"],["compare","전체 버전",data.versions.length,"blue"],
    ["conflict","충돌 후보",findings("충돌").length,"red"],["review","검토 대기",data.findings.filter(i=>i.status==="미검토").length,"purple"]])+
    `<section class="box"><div class="row pad"><h2>문서 목록</h2>${search("문서명, 출처 검색")}</div>
    <table><thead><tr><th>문서명 / 출처</th><th>유형</th><th>최신 버전</th><th>시행일</th><th>조항</th><th>이력</th></tr></thead><tbody>
    ${latest.map(v=>`<tr data-row><td><button data-open="${v.id}" class="link">${icon("file")}<span>${esc(v.title)}<small>${esc(v.source)}</small></span></button></td>
    <td data-label="유형">${chip(v.kind)}</td><td data-label="최신 버전">${esc(v.version)}</td><td data-label="시행일">${v.effective}</td><td data-label="조항">${v.count}개</td><td data-label="이력">
    <button data-history="${v.id}">${icon("clock")}${data.versions.filter(t=>t.title===v.title).length}개</button></td></tr>`).join("")}
    </tbody></table>${noResult}<div class="pad hint">문서명을 선택하면 조항별 근거를 확인할 수 있습니다. 버전은 시행일 순으로 정렬합니다.</div></section>`;
}
function policy() {
  const risks = findings("위험").filter(i=>i.evidence[0].doc===selected);
  const contains = (f,k) => f.modes.includes(k);
  const facts = doc.clauses.flatMap(c=>c.facts);
  return `<section class="box pad"><div class="row"><h2>${esc(doc.title)} ${chip(doc.kind)}</h2>
    <a class="button" href="/api/original?doc=${selected}">${icon("download")}원본 저장</a></div>
    <p>출처 · ${linked(doc.source)}　 상위 규정 · ${esc(doc.parent || "미지정")}</p>
    <div class="tags">${["의무","권리","금지","제한"].map(k=>chip(k+" "+facts.filter(f=>contains(f,k)).length,tones[k])).join("")}
    ${chip("예외 "+facts.filter(f=>f.exception).length,tones["예외"])}${chip("위험 후보 "+risks.length,tones["위험"])}</div></section>
    <div class="row space"><h2>원문 조항 <small id="count">${doc.count}</small></h2>${search("원문, 주체, 기한 검색")}</div>
    <div class="hint">구조 규칙 · ${esc(data.methods["구조 규칙"])}</div>
    <div class="clauses">${doc.clauses.map(c=>`<article class="box pad" data-row>
    <div class="row"><h3>${esc(clauseTitle(c))}</h3><small>${esc(c.location)} · 문자 ${c.start}–${c.end}</small></div>
    <blockquote>${linked(c.text)}</blockquote>
    ${c.facts.map(f=>`<div class="fact"><div class="tags">${f.modes.map(k=>chip(k,tones[k])).join("")}${f.exception?chip("예외",tones["예외"]):""}
    ${Object.entries({actor:"주체",object:"대상",action:"행위",scope:"범위",condition:"조건",deadline:"기한",approval:"승인"}).map(([k,t])=>f[k]?`<span>${t} <b>${esc(f[k])}</b></span>`:"").join("")}</div>
    <small>원문 근거　${esc(f.quote)}</small>
    ${f.markers.length?`<small>판별 표현　${f.markers.map(esc).join(" · ")}</small>`:""}</div>`).join("")}
    ${risks.filter(i=>i.evidence[0].clause===c.index).map(i=>`<button class="risk" data-item="${i.id}">${icon("conflict")}${esc(i.title)} · ${esc(i.method)} · ${i.status}${icon("right")}</button>`).join("")}</article>`).join("")}</div>${noResult}
    <section class="box pad space"><h3>AI 보조 분석 (로컬 LLM)</h3><p>${esc(data.methods["로컬 LLM"])}</p>
    ${doc.runs.map(r=>`<p>${date(r.created)} · ${esc(r.model)} · 인용 일치 ${r.count}건</p>`).join("")}
    ${data.model?`<button data-act="llm">${esc(data.model)} 모델로 선택 문서 분석</button>`:'<p>지금은 꺼져 있습니다. 이 PC에 설치한 AI 모델을 연결하면 조항 분류를 제안받을 수 있습니다. <a href="#guide-llm">연결 방법 보기</a></p>'}</section>`;
}

const evidence = r => `<button class="evidence" data-evidence="${r.doc}" data-clause="${r.clause}">
  <strong>${esc(r.title)} · ${esc(r.version)} · ${esc(r.no)} ${icon("right")}</strong>
  <small>${esc(r.location)} · ${esc(r.source)}</small><blockquote>${esc(r.quote)}</blockquote></button>`;
function needVersion() {
  return `<section class="box pad center">${empty("선택본보다 시행일이 앞선 버전이 없습니다. 비교할 버전을 등록해 주세요.","compare")}
    <button data-act="version">${icon("plus")}새 버전 등록</button></section>`;
}
function comparison() {
  if (!base) return needVersion();
  return `<div class="row space"><h2>변경 내역 · ${data.changes.length}건</h2><a class="button" href="#impact">영향 후보 ${findings("영향").length}건 ${icon("right")}</a></div>
    <p class="hint">${esc(data.methods["버전 비교"])}</p>
    <div class="cols compareHead"><h3>이전 · ${esc(byId(base).version)}</h3><h3>이후 · ${esc(doc.version)}</h3></div>
    ${data.changes.map(c=>`<section class="box pad change">${chip(c.kind,{"추가":"green","삭제":"red","변경":"blue"}[c.kind])}
      <div class="cols">${["before","after"].map((key,i)=>{
        const r=c.evidence.find(r=>r.doc===(i?selected:base));
        return `<div><small class="side">${i?"이후 · "+esc(doc.version):"이전 · "+esc(byId(base).version)}</small>${r?evidence(r):"<p>해당 조항 없음</p>"}${c[key].map(t=>`<p class="summary">${esc(t)}</p>`).join("")}</div>`;
      }).join("")}</div></section>`).join("") || empty("원문 차이를 찾지 못했습니다.")}`;
}
const related = i => i.evidence.some(r => r.doc === selected);
function list(items, title, scoped=false) {
  if (!items.length) return empty("현재 분석 범위에서 검토 후보를 찾지 못했습니다.","check");
  return `<section class="box"><div class="row pad filters"><h2>${title} <small id="count">${items.length}</small></h2>
    ${scoped?`<select id="scope" aria-label="범위"><option value="selected">선택 문서 관련</option><option value="">전체 문서</option></select>`:""}
    <select id="group" aria-label="분류"><option value="">전체 분류</option>${[...new Set(items.map(i=>i.level||i.method))].map(v=>option(v,v)).join("")}</select>
    <select id="status" aria-label="검토 상태"><option value="">전체 상태</option>${["미검토","검토 중","확정","기각"].map(v=>option(v,v)).join("")}</select>${search("문서명, 검토 항목 검색")}</div>
    <div id="items">${items.map(i=>`<button class="item" data-row data-related="${related(i)}" data-item="${i.id}" data-status="${i.status}" data-group="${esc(i.level||i.method)}">
      <div><div class="tags">${chip(i.level||i.group,tones[i.group])}<strong>${esc(i.title)}</strong><small>${i.method}</small></div>
      <p>${esc(i.reason)}</p><small>${i.evidence.map(r=>esc(r.title+" "+r.version+" · "+r.no)).join("　↔　")}</small></div>
      ${statusChip(i.status)}${icon("right")}</button>`).join("")}</div>${noResult}</section>`;
}
function historyRow(h) {
  return `<article class="record">${statusChip(h.status)} <b>${esc(h.reviewer)}</b> <small>${date(h.created)}</small><p>${esc(h.note)}</p></article>`;
}
function review() {
  return list(data.findings, "검토 후보")+`<h2 class="space">전체 판단 이력 · ${data.history.length}건</h2>
    ${[...data.history].reverse().map(h=>`<details class="box pad"><summary>${statusChip(h.status)} ${esc(h.snapshot.title)} · ${esc(h.reviewer)} · ${date(h.created)}</summary>
      <p>${esc(h.note)}</p>${h.snapshot.evidence.map(evidence).join("")}</details>`).join("")}`;
}
function popup(title, content, wide=false) {
  modal.className = wide?"wide":"";
  modal.innerHTML = `<div class="row dialogTitle"><h2 id="dialogTitle">${esc(title)}</h2><button aria-label="닫기" data-act="close">${icon("close")}</button></div>
    <div class="dialogBody">${content}<p class="error" role="alert"></p></div>`;
  dirty = false;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function detail(i) {
  popup(i.title, `<div class="tags">${statusChip(i.status)}${chip(i.method)}${chip(i.group+" 후보",tones[i.group])}</div>
    <h3>${i.method==="로컬 LLM"?"AI 추론":"검토 이유"}</h3><p>${esc(i.reason)}</p><small>${esc(i.limit)}</small>
    <h3>원문 근거</h3>${i.evidence.map(evidence).join("")}
    ${i.law_ids.length?`<h3>법 기준 대조</h3><small>기존 기준표의 기록으로 현행성 및 적용 관할을 별도로 확인하세요.</small>`:""}
    ${i.law_ids.map(id=>{const l=data.laws[id];return `<details class="law"><summary>${esc(l.law+" "+l.article+" · "+l.title)}</summary><p>${esc(l.summary)}</p>
      <small>${esc(l.jurisdiction)} · 기준표 확인일 ${l.checked_on}<br>${esc(l.version)}<br>출처 · ${esc(l.checked_source)}</small></details>`}).join("")}
    ${i.history.map(historyRow).join("")}
    <form id="decision"><h3>담당자 판단</h3><small>확정은 담당자의 검토 결과이며 법률적 효력에 대한 판단을 의미하지 않습니다.</small>
    <input type="hidden" name="id" value="${i.id}">
    <div class="cols"><label>검토 상태<select name="status">${["검토 중","확정","기각"].map(s=>option(s,s,i.status===s)).join("")}</select></label>
    <label>담당자<input required name="reviewer" maxlength="80" placeholder="이름 또는 부서" value="${esc(sessionStorage.getItem("reviewer"))}"></label></div>
    <label>검토 의견<textarea required name="note" rows="3" maxlength="2000" placeholder="판단 이유와 후속 조치를 기록하세요."></textarea></label>
    <button class="primary">검토 결과 저장</button></form>`,true);
}
function history(v) {
  popup("등록 이력", `<h3>${esc(v.title)}</h3>${data.versions.filter(t=>t.title===v.title).map(t=>
    `<article class="record"><div class="row"><b>${esc(t.version)} · 시행 ${t.effective}</b>
     <button data-open="${t.id}">분석 보기 ${icon("right")}</button></div>
     <p>${linked(t.source)} · 등록 ${date(t.created)}</p><small>SHA-256 · ${esc(t.digest)}</small>
     <p><a href="/api/original?doc=${t.id}">${esc(t.filename)} 다운로드</a></p></article>`).join("")}
     <button data-version="${v.id}" class="primary">새 버전 등록</button>`);
}
function register(v=null, file=null) {
  popup(v?"새 버전 등록":"문서 등록",`<form id="register">
    <label>원본 파일<input type="file" name="file" required accept=".pdf,.docx,.txt,.md,.markdown,.html,.htm"></label>
    <small>최대 5 MB · 텍스트 PDF, DOCX 본문, TXT, Markdown, HTML</small>
    <label>문서명<input name="title" maxlength="120" required value="${esc(v?.title)}" ${v?"readonly":""} placeholder="예) 자료 관리 규정"></label>
    <small>같은 문서명은 버전 이력으로 묶입니다.</small>
    <div class="cols"><label>문서 유형<select name="kind" required>${v?option(v.kind,v.kind):option("","선택")+data.kinds.map(k=>option(k,k)).join("")}</select></label>
    <label>상위 규정<select name="parent">${option("","없음")}${Object.keys(data.active).filter(t=>t!==v?.title).map(t=>option(t,t,t===v?.parent)).join("")}</select></label></div>
    <div class="cols"><label>버전<input name="version" required maxlength="64" placeholder="예) 1.0"></label>
    <label>시행일<input name="effective" required type="date"></label></div>
    <label>출처<input name="source" maxlength="1500" placeholder="생략하면 원본 파일명 사용"></label>
    <button class="primary">등록 및 분석</button></form>`);
  if (file) {
    const dt = new DataTransfer();
    dt.items.add(file);
    $("#register [name=file]").files=dt.files;
    $("#register [name=file]").dispatchEvent(new Event("change",{bubbles:true}));
  }
}
function filterRows() {
  const query = $("#query")?.value.toLowerCase()||"";
  let count=0;
  main.querySelectorAll("[data-row]").forEach(row=>{
    const visible = row.textContent.toLowerCase().includes(query) &&
      (!$("#status")?.value || row.dataset.status===$("#status").value) &&
      (!$("#group")?.value || row.dataset.group===$("#group").value) &&
      (!$("#scope")?.value || row.dataset.related==="true");
    row.hidden=!visible;
    if (visible) count++;
  });
  if ($("#count")) $("#count").textContent=count;
  if ($("#noresult")) $("#noresult").hidden=count>0;
}
function error(e) {
  if (modal.open) {
    const box=$("#modal .error");
    box.textContent=e.message;
    box.scrollIntoView({block:"nearest"});
  }
  else notify(e.message, true);
}
function failed(e) {
  main.innerHTML = `<section class="box failed" role="alert">${icon("conflict")}<h1>저장소를 불러오지 못했습니다</h1>
    <p>${esc(e.message)}</p><button class="primary" data-act="retry">다시 불러오기</button></section>`;
}
// 좁은 화면에서는 사이드바를 메뉴 팝업 안으로 옮겨 같은 메뉴를 함께 쓴다.
const narrow = matchMedia("(max-width:870px)"), mobileMenu = $("#mobileMenu"), sidebar = $("#sidebar");
function placeSidebar() {
  if (narrow.matches) mobileMenu.append(sidebar);
  else { mobileMenu.close(); document.body.prepend(sidebar); }
}
narrow.addEventListener("change", placeSidebar);
mobileMenu.addEventListener("close", () => $("#menu").setAttribute("aria-expanded","false"));
mobileMenu.addEventListener("click", e => {
  if (e.target === mobileMenu || e.target.closest("a")) mobileMenu.close();
});
document.addEventListener("click", async e=>{
  if (!e.target.closest("#export summary")) $("#export").open=false;
  const file = e.target.closest('a[href^="/api/"]');
  if (file) {
    e.preventDefault();
    download(file.getAttribute("href")).catch(error);
    return;
  }
  if (e.target.closest('.metrics a[href="#conflict"]')) allScope = true;
  const el = e.target.closest("button");
  if (!el) return;
  const a = el.dataset;
  try {
    if (el.id==="menu") { mobileMenu.showModal(); el.setAttribute("aria-expanded","true"); }
    if (el.id==="closeMenu") mobileMenu.close();
    if (a.act==="retry") { main.textContent="저장소를 불러오는 중…"; load().catch(failed); }
    if (a.act==="close") modal.close();
    if (a.act==="new") register();
    if (a.act==="practice") {
      const tab = window.open("about:blank");  // 응답을 기다린 뒤 열면 팝업 차단에 걸린다
      try {
        const {url} = await api("practice", {});
        const target = url + (page==="guide" ? "" : "#"+page);
        if (tab) tab.location = target; else location.href = target;
      } catch (err) { tab?.close(); throw err; }
    }
    if (a.act==="version"||a.version) register(a.version?byId(a.version):doc);
    if (a.act==="history"||a.history) history(a.history?byId(a.history):doc);
    if (a.item) detail(data.findings.find(i=>i.id===a.item));
    if (a.open) { modal.close(); await load(a.open,0,"policy"); }
    if (a.evidence) {
      const original=await api("document?doc="+a.evidence);
      const c=original.clauses[+a.clause];
      if (modal.contains(el)) {
        el.querySelector("blockquote").textContent=c.text;
        el.querySelector("small").textContent=c.location+" · "+original.source+" · 조항 전체";
        el.insertAdjacentHTML("afterend",`<a class="button" href="/api/original?doc=${original.id}">원본 저장</a>`);
        el.removeAttribute("data-evidence");
        return;
      }
      popup("조항 원문", `<h3>${esc(original.title)} · ${esc(original.version)} · ${esc(c.no)}</h3><p>${linked(original.source)} · ${esc(c.location)}</p>
        <blockquote>${linked(c.text)}</blockquote><a class="button" href="/api/original?doc=${original.id}">원본 저장</a>`,true);
    }
    if (a.act==="llm") {
      el.disabled=true; el.textContent="로컬 모델 분석 중…";
      try {
        const r=await api("llm"+params(),{model:data.model});
        await load(selected,base);
        notify(`인용이 일치한 제안 ${r.accepted}건을 반영했습니다.`);
      } finally {el.disabled=false; el.textContent=data.model+" 모델로 선택 문서 분석";}
    }
  } catch(err) { error(err); }
});
document.addEventListener("submit",async e=>{
  e.preventDefault();
  const form=e.target, values=Object.fromEntries(new FormData(form));
  const button=form.querySelector("button.primary");
  const label=button.textContent;
  button.disabled=true;
  button.textContent=form.id==="register"?"등록 및 분석 중…":"저장 중…";
  if (modal.open) $(".error").textContent="";
  try {
    if (form.id==="register") {
      if (values.file.size>5000000) throw Error("파일이 5 MB를 초과합니다.");
      const content=await values.file.arrayBuffer().catch(()=>{throw Error("파일을 읽지 못했습니다. 파일을 다시 선택해 주세요.");});
      const bytes=new Uint8Array(content);
      let binary="";
      for (let offset=0;offset<bytes.length;offset+=16384) binary+=String.fromCharCode(...bytes.subarray(offset,offset+16384));
      values.filename=values.file.name;
      values.data=btoa(binary);
      delete values.file;
      const result=await api("register",values);
      modal.close();
      await load(result.id,0,"policy");
      notify("원본을 저장하고 분석을 마쳤습니다.");
    } else {
      await api("review"+params(),values);
      sessionStorage.setItem("reviewer",values.reviewer.trim());
      modal.close();
      await load(selected,base);
      notify("검토 결과를 저장했습니다.");
    }
  } catch(err) {error(err);}
  finally {button.disabled=false; button.textContent=label;}
});
document.addEventListener("change",e=>{
  const t=e.target;
  if (t.id==="selected") load(t.value).catch(e=>{t.value=selected; error(e);});
  if (t.id==="base") load(selected,t.value).catch(e=>{t.value=base; error(e);});
  if (t.name==="file"&&t.files[0]) {
    dirty=true;
    const title=$("#register [name=title]");
    if (!title.value) title.value=t.files[0].name.replace(/\.[^.]+$/,"");
  }
  if (["scope","group","status"].includes(t.id)) filterRows();
});
document.addEventListener("input",e=>{
  if (e.target.id==="query") filterRows();
  if (modal.contains(e.target)) dirty=true;
});
// cancel 이벤트는 Esc를 두 번 누르면 막을 수 없어 키 입력에서 막는다
document.addEventListener("keydown",e=>{
  if (e.key==="Escape" && !modal.open && $("#export").open) {
    $("#export").open=false;
    $("#export summary").focus();
  }
  if (e.key==="Escape" && modal.open && dirty) {
    e.preventDefault();
    error(Error("입력한 내용이 있습니다. 닫으려면 닫기(×) 버튼을 눌러 주세요."));
  }
});
document.addEventListener("dragover",e=>{e.preventDefault(); document.body.classList.add("dragging");});
document.addEventListener("dragleave",e=>{if (!e.relatedTarget) document.body.classList.remove("dragging");});
document.addEventListener("drop",e=>{
  e.preventDefault();
  document.body.classList.remove("dragging");
  if (!modal.open && e.dataTransfer.files[0]) register(null,e.dataTransfer.files[0]);
});
window.addEventListener("hashchange",render);
$("#year").textContent=new Date().getFullYear();
placeSidebar();
// 저장해 둔 문서가 없어졌으면 기본 선택으로 다시 불러온다
load(...JSON.parse(sessionStorage.getItem("selection") || "[]")).catch(()=>load()).catch(failed);
