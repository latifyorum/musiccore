// Shared chrome. Each module owns its inputs, results and playback engine.
const Studio = (() => {
  const icons = {
    logo:"M2 10v4 M6 5v14 M10 8v8 M14 3v18 M18 7v10 M22 10v4",
    chordgen:"M4 4h16v3H4z M4 11h12v3H4z M4 18h16v3H4z",
    riffgen:"M2 16h4v-6h5V5h5v7h6", bassgen:"M3 8h18M3 13h12M3 18h16",
    settings:"M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M7 4h4v4H7zM13 10h4v4h-4zM7 16h4v4H7z",
    make:"M10 3l2.6 6.4L19 12l-6.4 2.6L10 21l-2.6-6.4L1 12l6.4-2.6Z M19 2v6M16 5h6",
    prev:"M15 5l-7 7 7 7", next:"M9 5l7 7-7 7", play:"M6 4l13 8-13 8z", stop:"M5 5h14v14H5z",
    down:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    globe:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M2 12h20 M12 2Q4 12 12 22Q20 12 12 2",
  };
  function icon(name) {
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 24 24");
    svg.setAttribute("aria-hidden","true");
    svg.setAttribute("fill",["play","stop"].includes(name)?"currentColor":"none");
    svg.setAttribute("stroke","currentColor");
    svg.setAttribute("stroke-width","1.8");
    svg.setAttribute("stroke-linecap","round");
    svg.setAttribute("stroke-linejoin","round");
    const path=document.createElementNS(svg.namespaceURI,"path");
    path.setAttribute("d",icons[name]);
    svg.append(path);
    return svg;
  }
  const find = selector => document.querySelector(selector);
  let lang="tr", onLanguage, active=false, timer, started, duration;
  const tr=(turkish,english)=>lang==="en"?english:turkish;
  function translate() {
    document.documentElement.lang=lang;
    document.querySelectorAll("[data-en]").forEach(node=>{
      node.dataset.tr ??= node.textContent;
      node.textContent=tr(node.dataset.tr,node.dataset.en);
    });
    const toggle=find("#lang");
    toggle.replaceChildren(icon("globe"),tr("EN","TR"));
    toggle.title=tr("Switch to English","Türkçeye geç");
    if (find(".listen")) {
      labelPlayer();
      find("#prev").setAttribute("aria-label",tr("Önceki varyasyon","Previous variation"));
      find("#next").setAttribute("aria-label",tr("Sonraki varyasyon","Next variation"));
    }
    onLanguage?.(lang);
    updateStars();
  }
  let favorites, current, exporting=false;
  const starred = new Set();
  function updateStars() {
    if (!favorites) return;
    const items = favorites.items();
    const visible = new Set(items);
    for (const item of starred) if (!visible.has(item)) starred.delete(item);
    const marked = starred.has(current);
    const star = find("#star-midi");
    star.disabled = !visible.has(current);
    star.setAttribute("aria-pressed", marked);
    star.textContent = marked ? "★" : "☆";
    star.title = tr("MIDI indirme seçimi", "Select for MIDI download");
    star.setAttribute("aria-label", star.title);
    const bundle = find("#starred-midi");
    bundle.disabled = exporting || !starred.size;
    bundle.textContent = tr("Yıldızlı MIDI’ler", "Starred MIDI") + " (" + starred.size + ")";
    find(".download-help button").setAttribute("aria-label",
      tr("Yıldızlı indirme hakkında", "About starred downloads"));
    document.querySelectorAll(favorites.rows).forEach((row, i) => {
      row.classList.toggle("starred-variation", starred.has(items[i]));
    });
  }
  function save(blob, name) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  async function downloadStars() {
    const selected = favorites.items().map((item, index) => ({item, index}))
      .filter(({item}) => starred.has(item));
    exporting = true;
    updateStars();
    try {
      const entries = await Promise.all(selected.map(async ({item, index}) => {
        const [name, blob] = await favorites.midi(item, index);
        const encoded = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result.split(",")[1]);
          reader.onerror = () => reject(reader.error);
          reader.readAsDataURL(blob);
        });
        return [name, encoded];
      }));
      const response = await fetch("/api/starred-midi", {
        method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(entries)
      });
      if (!response.ok) throw new Error(response.statusText);
      save(await response.blob(), favorites.name + "-starred-midi.zip");
    } catch (_) {
      favorites.error(tr("Yıldızlı MIDI’ler indirilemedi.", "Could not download starred MIDI."));
    } finally {
      exporting = false;
      updateStars();
    }
  }
  function settingHelp(id, [turkish, english]) {
    const label = find("#" + id)?.closest("label");
    if (!label) return;
    const caption = document.createElement("span");
    caption.className = "setting-caption";
    const text = [...label.childNodes].find(node => node.nodeType === 3 && node.textContent.trim());
    const title = text || label.querySelector(":scope > span");
    title.before(caption);
    caption.append(title);
    const tip = document.createElement("span");
    tip.id = "setting-help-" + id;
    tip.className = "setting-tooltip";
    tip.setAttribute("role", "tooltip");
    tip.textContent = turkish;
    tip.dataset.en = english;
    tip.hidden = true;
    document.body.append(tip);
    const info = document.createElement("span");
    info.className = "setting-info";
    info.tabIndex = 0;
    info.textContent = "ⓘ";
    info.setAttribute("aria-describedby", tip.id);
    caption.append(info);
    const show = () => {
      tip.hidden = false;
      const anchor = info.getBoundingClientRect();
      const left = Math.max(8, Math.min(anchor.left, innerWidth - tip.offsetWidth - 8));
      const top = anchor.bottom + 6 + tip.offsetHeight <= innerHeight
        ? anchor.bottom + 6 : Math.max(8, anchor.top - tip.offsetHeight - 6);
      tip.style.left = left + "px";
      tip.style.top = top + "px";
    };
    info.addEventListener("pointerenter", show);
    info.addEventListener("pointerleave", () => { if (document.activeElement !== info) tip.hidden = true; });
    info.addEventListener("focus", show);
    info.addEventListener("blur", () => { tip.hidden = true; });
    info.addEventListener("click", event => event.preventDefault());
    info.addEventListener("keydown", event => { if (event.key === "Escape") tip.hidden = true; });
    addEventListener("scroll", () => { tip.hidden = true; }, true);
    addEventListener("resize", () => { tip.hidden = true; });
  }
  function space(event, action) {
    if (event.code !== "Space" || event.defaultPrevented || event.altKey || event.ctrlKey ||
        event.metaKey || event.target.isContentEditable ||
        event.target.closest("input,select,textarea,button:not([data-preview-row]),a[href],[role=button]")) return;
    event.preventDefault();
    if (!event.repeat) action();
  }

  function ensemble(origin, {play, stop, together}) {
    let current;
    addEventListener("message", event => {
      if (event.source !== parent || event.origin !== origin) return;
      const data = event.data;
      if (data?.type === "musiccore:mix-option") find("#mix-option").checked = data.checked;
      if (data?.type === "musiccore:mix-status") {
        find(".mix-status").textContent = data.message;
      }
      if (data?.type === "musiccore:preview") play();
      if (data?.type === "musiccore:mix-stop" && current?.id === data.id) {
        current.release?.(null);
        current = null;
        stop();
      }
      if (data?.type === "musiccore:mix-start" && current?.id === data.id) {
        current.release?.(data.at);
      }
      if (data?.type !== "musiccore:mix-prepare") return;
      current?.release?.(null);
      const session = {id:data.id};
      current = session;
      const report = (type, duration) => parent.postMessage({type,id:session.id,duration},origin);
      const sync = async (context, duration) => {
        if (current !== session) return null;
        const at = await new Promise(resolve => {
          session.release = resolve;
          report("musiccore:mix-ready", duration);
        });
        return at === null ? null :
          context.currentTime + Math.max(0, (at - performance.timeOrigin - performance.now()) / 1000);
      };
      Promise.resolve().then(() => together(sync)).then(started => {
        if (!started && current === session) report("musiccore:mix-unavailable");
      }).catch(() => {
        if (current === session) report("musiccore:mix-unavailable");
      });
    });
  }

  function init({language,change,step,play,stop,together,download,stars,help={},pad=false,loop=true}) {
    let mixOrigin;
    onLanguage=change;
    lang=language==="en"?"en":"tr";
    try { lang=localStorage.getItem("musiccore.lang")||lang; } catch {}
    const bar=find(".context")||find(".shell header");
    bar.insertAdjacentHTML("beforeend",'<button id="lang" type="button"></button>');
    find("#lang").onclick=()=>{
      lang=tr("en","tr");
      try { localStorage.setItem("musiccore.lang",lang); } catch {}
      translate();
    };
    if (window.parent!==window && document.referrer) {
      const origin=new URL(document.referrer).origin;
      if (new URL(origin).hostname===location.hostname) {
        document.body.classList.add("embedded");
        if (together) {
          mixOrigin=origin;
          ensemble(origin, {play, stop, together});
        }
        addEventListener("message",e=>{
          if(e.source!==parent||e.origin!==origin||e.data?.type!=="musiccore:language")return;
          if(["en","tr"].includes(e.data.lang)&&e.data.lang!==lang){lang=e.data.lang;translate()}
        });
      }
    }
    if (play) {
      const aside=find("aside");
      aside.insertAdjacentHTML("afterbegin",'<button type="button" class="fold" data-icon="settings" aria-expanded="true" aria-controls="settings"><span data-en="Generation settings">Üretim ayarları</span></button>');
      find(".settings").id="settings";
      find(".fold").onclick=()=>fold(!aside.classList.contains("folded"));
      addEventListener("hashchange",()=>fold(false));
      find(".intro").insertAdjacentHTML("beforeend",'<div class="selection" hidden><button id="prev" data-icon="prev"></button><output id="current"></output><button id="next" data-icon="next"></button></div>');
      find("#prev").onclick=()=>step(-1);
      find("#next").onclick=()=>step(1);
      const footer=find(".transport");
      footer.insertAdjacentHTML("afterbegin",`
        <button class="listen" disabled></button>
        ${mixOrigin?'<label class="check"><input id="mix-option" type="checkbox"><span data-en="Play together">Birlikte dinle</span></label><span class="mix-status" role="status"></span>':""}
        <label class="check"><input id="loop" type="checkbox" ${loop?"checked":""}><span data-en="Loop">Döngü</span></label>
        ${pad?'<label class="check"><input id="pad" type="checkbox" checked><span data-en="Play chords">Akorları da çal</span></label>':""}
        <output id="clock">0:00</output>`);
      find(".listen").onclick=()=>{
        if(find("#mix-option")?.checked) parent.postMessage({type:"musiccore:mix-toggle"},mixOrigin);
        else play();
      };
      if (mixOrigin) find("#mix-option").onchange=event=>
        parent.postMessage({type:"musiccore:mix-option",checked:event.target.checked},mixOrigin);
      addEventListener("keydown", event => space(event, () => find(".listen").click()));
      if(download) find("#dl").onclick=download;
    }
    if (stars) {
      favorites = stars;
      find(".downloads").insertAdjacentHTML("beforeend",
        `<button type="button" id="star-midi" disabled></button>
        <button type="button" id="starred-midi" disabled></button>
        <span class="download-help">
          <button type="button" class="info-button" aria-describedby="starred-help">i</button>
          <span id="starred-help" role="tooltip"
            data-en="Open a variation and click ☆ to mark it. Download the starred variations as separate MIDI files in one ZIP.">Varyasyonu açıp ☆ ile işaretle. Yıldızlı varyasyonları ayrı MIDI dosyaları olarak tek ZIP içinde indir.</span>
        </span>`);
      find("#star-midi").onclick = () => {
        if (starred.has(current)) starred.delete(current);
        else starred.add(current);
        updateStars();
      };
      find("#starred-midi").onclick = downloadStars;
    }
    const transportHelp = {
      "mix-option":["Dinle düğmesi üç modüldeki seçili varyasyonları birlikte çalar.", "Makes Play start the selected variations in all three modules."],
      loop:["Önizlemeyi bitince baştan çalar.", "Restarts the preview when it ends."],
      pad:["Önizlemeye piyano ile akor eşliği ekler.", "Adds piano chord accompaniment to the preview."],
    };
    Object.entries({...help,...transportHelp}).forEach(([id, text]) => settingHelp(id, text));
    document.querySelectorAll("[data-icon]").forEach(e=>e.prepend(icon(e.dataset.icon)));
    translate();
  }
  function fold(collapsed){
    find("aside").classList.toggle("folded",collapsed);
    find(".fold").setAttribute("aria-expanded",String(!collapsed));
  }
  function showResults(){
    find(".work").scrollTop=0;
    if(find(".fold").offsetWidth){
      fold(true);
      window.scrollTo(0,0);
    }
    if (document.activeElement?.matches(".actions button")) find(".listen").focus({preventScroll:true});
  }
  function selection(index,count,text) {
    current = count ? favorites?.items()[index] : undefined;
    updateStars();
    find(".selection").hidden=!count;
    find("#current").textContent=String(index+1).padStart(2,"0")+" / "+String(count).padStart(2,"0");
    find("#prev").disabled=index<=0;
    find("#next").disabled=index>=count-1;
    find(".listen").disabled=!count;
    if (find("button#dl")) find("#dl").disabled=!count;
    const sequence=find(".sequence");
    if(text!==undefined)sequence.textContent=sequence.title=text;
  }
  function labelPlayer() {
    find(".listen").classList.toggle("playing",active);
    find(".listen").replaceChildren(icon(active?"stop":"play"),active?tr("Durdur","Stop"):tr("Dinle","Play"));
  }
  function playing(seconds=0) {
    clearInterval(timer);
    active=seconds>0;
    labelPlayer();
    started=performance.now(); duration=seconds;
    find("#clock").textContent="0:00";
    if(active) timer=setInterval(()=>{
      const t=Math.floor(((performance.now()-started)/1000)%duration);
      find("#clock").textContent=Math.floor(t/60)+":"+String(t%60).padStart(2,"0");
    },250);
  }
  return {init,tr,selection,playing,showResults,save,space};
})();
