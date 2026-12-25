// UI helpers use the patient-scoped results already loaded by the SMART client.
const icons = {
  book:"M4 3h14q2 0 2 2v14q0 2-2 2H4z M7 3v18 M11 10h6 M14 7v6 M11 17h6",
  shield:"M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M8 11l3 3 5-5",
  moon:"M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12Z",
  sun:"M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0",
  pulse:"M2 12h5l3-9 4 18 3-9h5",
  cross:"M9 3h6v6h6v6h-6v6H9v-6H3V9h6z",
  chart:"M3 3v18h18 M6 15l5-6 4 3 6-8",
  ruler:"M2 16L16 2l6 6L8 22z M7 12l2 2m1-5 3 3m0-6 2 2",
  drop:"M12 2C9 7 5 10 5 15a7 7 0 1 0 14 0c0-5-4-8-7-13Z M9 15q0 3 3 3",
  folder:"M2 6q0-2 2-2h6l3 3h7q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z M2 10h20",
  share:"M4 10v10h16V10 M12 15V2m-5 5 5-5 5 5",
  arrow:"M4 12h16m-7-7 7 7-7 7",
  pill:"M4 12l8-8a5.66 5.66 0 0 1 8 8l-8 8a5.66 5.66 0 0 1-8-8Z M8 8l8 8",
  allergy:"M12 3 1 21h22z M12 10v4m0 3v.5",
  vaccine:"M3 21l5-5m-3-1 10-10 4 4-10 10z M12 4l8 8m-4-4 4-4m-2-2 4 4 M9 11l2 2",
  lab:"M8 2h8m-6 0v8L4 20q0 2 2 2h12q2 0 2-2l-6-10V2M8 14h8",
  print:"M6 8V3h12v5M6 17H2V8h20v9h-4M6 14h12v7H6z M17 11h1"
};
function icon(key) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 24 24");
  svg.setAttribute("aria-hidden","true");
  svg.setAttribute("class","icon");
  svg.innerHTML = '<path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" d="'+icons[key]+'"/>';
  return svg;
}
const byId = id => document.getElementById(id);
document.querySelectorAll("[data-icon]").forEach(el => el.prepend(icon(el.dataset.icon)));
function setTheme(dark) {
  document.documentElement.classList.toggle("dark",dark);
  byId("theme").setAttribute("aria-pressed",String(dark));
  byId("theme").replaceChildren(icon(dark ? "sun" : "moon"));
}
let dark = matchMedia("(prefers-color-scheme: dark)").matches;
try {
  const saved = localStorage.getItem("passportTheme");
  if (saved) dark = saved === "dark";
} catch {}
setTheme(dark);
byId("theme").onclick = () => {
  dark = !dark;
  setTheme(dark);
  try { localStorage.setItem("passportTheme",dark ? "dark" : "light"); } catch {}
};
function highlight() {
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === (location.hash || "#top")) a.setAttribute("aria-current","location");
    else a.removeAttribute("aria-current");
  }
}
highlight();
window.addEventListener("hashchange",highlight);

function emergencyInfo() {
  for (const [target,source] of [["allergy","allergies"],["condition","problems"],["med","medications"]]) {
    const rows = Array.from(byId(source).children, li => li.innerText.replace(/\n/g, " · "));
    byId("urgent-"+target).textContent = rows.slice(0,3).join(" · ") +
      (rows.length > 3 ? " · +" + (rows.length-3) + " more in records" : "");
  }
}

const readings = {height:[], pressure:[], hdl:[], ldl:[]};
function addReading(key, time, quantities) {
  if (!Number.isFinite(time) || quantities.some(q => !Number.isFinite(q?.value) || q.comparator)) return;
  const units = quantities.map(q => q.code || q.unit);
  if (!units[0] || units.some(unit => unit !== units[0])) return;
  readings[key].push({time,unit:units[0],values:quantities.map(q => q.value)});
}
function recordPressure(time, parts) {
  addReading("pressure",time,[codes.systolic,codes.diastolic].map(code =>
    parts.find(part => matches(part,code))?.valueQuantity));
}
function element(tag, label) {
  const node = document.createElement(tag);
  node.textContent = label;
  return node;
}
byId("metric").onchange = renderTrends;
function renderTrends() {
  const key = byId("metric").value;
  const graph = byId("graph");
  const series = readings[key].slice().sort((a,b) => a.time-b.time);
  const unit = series.at(-1)?.unit;
  const points = series.filter(p => p.unit === unit).slice(-12);
  graph.replaceChildren();
  if (points.length < 2 || points[0].time === points.at(-1).time) {
    const empty = element("p","Trend unavailable. Two dated readings at different times with matching units are needed.");
    empty.className = "empty";
    graph.append(empty);
    return;
  }
  const title = element("p",points.length+" most recent compatible readings · "+unit);
  if (key === "pressure") title.append(element("br",""),element("strong","● Systolic"),"   ",element("b","– – Diastolic"));
  const chart = document.createElementNS("http://www.w3.org/2000/svg","svg");
  chart.setAttribute("viewBox","0 0 520 208");
  chart.setAttribute("aria-hidden","true");
  const vals = points.flatMap(p => p.values);
  const min = Math.min(...vals), max = Math.max(...vals);
  const pad = (max-min)*.12 || Math.max(1, Math.abs(max)*.05);
  const range = max-min+2*pad;
  const x = p => 72+430*(p.time-points[0].time)/(points.at(-1).time-points[0].time);
  const y = n => 162-144*(n-min+pad)/range;
  const date = p => new Date(p.time).toISOString().slice(0,10);
  let lines = "";
  for (let i=0;i<=4;i++) {
    const level = min-pad+i*range/4;
    lines += '<path stroke="var(--line)" d="M72 '+y(level)+'h430"/><text fill="currentColor" x="62" text-anchor="end" y="'+(y(level)+5)+'">'+displayNumber.format(level)+'</text>';
  }
  points[0].values.forEach((_,k) => {
    const color = k ? "var(--blue)" : "var(--teal)";
    const path = points.map(p => x(p)+","+y(p.values[k])).join(" ");
    lines += '<polyline fill="none" stroke="'+color+'" stroke-width="3" stroke-dasharray="'+(k?"7 4":"none")+'" points="'+path+'"/>';
    for (const p of points) lines += '<circle cx="'+x(p)+'" cy="'+y(p.values[k])+'" r="4" fill="'+color+'"/>';
  });
  chart.innerHTML = lines + '<g fill="currentColor"><text x="72" y="194">'+date(points[0])+'</text><text x="502" y="194" text-anchor="end">'+date(points.at(-1))+'</text></g>';
  const details = document.createElement("details");
  details.append(element("summary","View readings by date (UTC)"));
  const list = document.createElement("ul");
  for (const p of points) list.append(element("li",new Date(p.time).toISOString().slice(0,16).replace("T"," ")+" · "+p.values.join("/")+" "+unit));
  details.append(list);
  graph.append(title,chart,details);
}

// Preview, print and encrypt the same document. Never use raw record HTML.
let previewBundle = null;
function renderPreview(bundle) {
  const preview = byId("preview");
  preview.replaceChildren();
  if (!bundle) {
    preview.textContent = "Choose information to preview your summary.";
    return;
  }
  const [composition,patient,...entries] = bundle.entry;
  preview.append(element("h4",formatName(patient.resource)),
    element("p","Date of birth · "+(patient.resource.birthDate || "Unavailable")));
  const resources = new Map(entries.map(e => [e.fullUrl,e.resource]));
  for (const section of composition.resource.section) {
    preview.append(element("h4",section.title));
    const list = document.createElement("ul");
    for (const {reference} of section.entry) {
      const r = resources.get(reference);
      const label = sections.find(([,type]) => type === r.resourceType)[2];
      const date = r.occurrenceDateTime || resultDate(r);
      const status = [r.status,codeText(r.clinicalStatus),codeText(r.verificationStatus),r.doNotPerform && "Do not perform"];
      list.append(element("li",[label(r) || "Unavailable",...status,date?.split("T")[0]].filter(Boolean).join(" · ")));
    }
    preview.append(list);
  }
}
byId("print").onclick = () => { if (previewBundle) window.print(); };
