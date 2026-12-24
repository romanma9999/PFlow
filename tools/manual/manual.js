(() => {
  "use strict";
  const id = key => document.getElementById(key);
  const all = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  function element(tag, text, parent) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }
  const sidebar = id("sidebar"), links = all("a", sidebar);
  const lookup = id("lookup"), query = id("query"), hits = id("hits");
  const system = matchMedia("(prefers-color-scheme: dark)");
  let theme = "system";
  try { theme = localStorage.getItem("rflow-docs-theme") || theme; } catch {}
  function applyTheme() {
    const icon = {system:"monitor", dark:"moon", light:"sun"};
    if (!Object.hasOwn(icon, theme)) theme = "system";
    document.documentElement.classList.toggle("dark", theme === "dark" || theme === "system" && system.matches);
    id("appearance").querySelector("use").setAttribute("href", "#" + icon[theme]);
    for (const button of all("[data-theme]")) {
      const active = theme === button.dataset.theme;
      button.setAttribute("aria-pressed", active);
      if (active) id("appearance").querySelector("span").textContent = button.textContent;
    }
  }
  applyTheme();
  system.addEventListener("change", applyTheme);
  function menu(open) {
    id("themes").hidden = !open;
    id("appearance").setAttribute("aria-expanded", open);
  }
  function drawer(open) {
    document.body.classList.toggle("open", open);
    id("drawer").setAttribute("aria-expanded", open);
  }
  id("shade").onclick = () => drawer(false);
  id("drawer").onclick = () => drawer(!document.body.classList.contains("open"));
  document.addEventListener("click", event => {
    const button = event.target.closest("[data-theme]");
    if (button) {
      theme = button.dataset.theme;
      applyTheme();
      try { localStorage.setItem("rflow-docs-theme", theme); } catch {}
    }
    menu(!!event.target.closest("#appearance") && id("themes").hidden);
    if (event.target.closest("[data-close]")) event.target.closest("dialog").close();
    const a = event.target.closest("a");
    if (!a || !a.hash || a.target || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (lookup.open) lookup.close();
    drawer(false);
    if (a.hash === "#main") {
      event.preventDefault();
      id("main").focus();
    } else if (a.classList.contains("source")) {
      event.preventDefault();
      id("source").querySelector("code").textContent = a.hash.slice("#source/".length);
      id("source").showModal();
    } else if (a.hash === location.hash) {
      event.preventDefault();
      route();
    }
  });

  // Index the rendered text once, before adding table controls.
  const index = [];
  for (const article of all("article")) {
    const title = article.querySelector("h1").textContent;
    let entry;
    for (const part of article.children) {
      if (!entry || part.matches("h2,h3,h4")) {
        const heading = entry ? part.textContent : title;
        entry = {title, heading, key: entry && part.id || article.id, text:""};
        index.push(entry);
      }
      if (!part.matches("h1,h2,h3,h4")) entry.text += " " + part.textContent.replace(/\s+/g, " ");
    }
  }
  let selected;
  function selectHit(position) {
    const rows = hits.children;
    if (!rows.length || rows[0].tagName !== "A") return;
    if (rows[selected]) rows[selected].classList.remove("active");
    selected = (position + rows.length) % rows.length;
    rows[selected].classList.add("active");
    rows[selected].scrollIntoView({block:"nearest"});
  }
  function search() {
    const phrase = query.value.trim().toLowerCase();
    const words = phrase.split(/\s+/);
    hits.replaceChildren();
    const results = [];
    for (const entry of index) {
      const heading = entry.heading.toLowerCase();
      const title = entry.title.toLowerCase();
      const text = entry.text.toLowerCase();
      if (!phrase && (title !== heading || !links.some(a => a.hash === "#" + entry.key))) continue;
      if (!words.every(word => (title + " " + heading + text).includes(word))) continue;
      let score = heading === phrase ? 100 : heading.includes(phrase) ? 60 :
        title === phrase ? 45 : text.includes(phrase) ? 20 : 0;
      if (phrase.startsWith("--") && entry.key === "reference/flags") score += 50;
      if (entry.key.startsWith("appendix/")) score -= 30;
      results.push({entry, score, start: Math.max(0, text.indexOf(words[0]) - 40)});
    }
    results.sort((a,b) => b.score - a.score);
    for (const {entry, start} of results.slice(0, 50)) {
      const a = element("a", "", hits);
      a.href = "#" + entry.key;
      const label = entry.title === entry.heading ? entry.title : entry.title + " › " + entry.heading;
      element("b", label, a);
      element("small", (start ? "…" : "") + entry.text.slice(start, start + 170), a);
    }
    if (!results.length) element("p", "No matches. Try a skill name or a shorter phrase.", hits);
    hits.scrollTop = 0;
    selectHit(0);
  }
  id("find").onclick = () => {
    drawer(false);
    lookup.showModal();
    query.focus();
    query.select();
    search();
  };
  query.oninput = search;
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") { drawer(false); menu(false); }
    if (event.isComposing) return;
    if (event.target === query && ["ArrowDown","ArrowUp","Enter"].includes(event.key)) {
      event.preventDefault();
      if (event.key === "Enter") hits.querySelector("a.active")?.click();
      else selectHit(selected + (event.key === "ArrowDown" ? 1 : -1));
    } else if (!document.querySelector("dialog[open]") && (
      ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") ||
      (event.key === "/" && !event.target.matches("input")))) {
      event.preventDefault();
      id("find").click();
    }
  });

  // Keep the native anchor history. Only the active article participates in layout.
  let current = id("home"), headings = [], activeHeading;
  function highlight() {
    const next = headings.filter(h => h.getBoundingClientRect().top <= 110).pop() || headings[0];
    if (!next || next === activeHeading) return;
    activeHeading = next;
    for (const a of id("toc").children) {
      const active = a.hash === "#" + next.id;
      a.classList.toggle("current", active);
      if (active) {
        const rail = a.closest("aside");
        const offset = a.getBoundingClientRect().top - rail.getBoundingClientRect().top;
        if (offset < 0 || offset > rail.clientHeight - 45) rail.scrollTop += offset - 100;
      }
    }
  }
  window.addEventListener("scroll", highlight, {passive:true});
  function route() {
    if (location.hash === "#main") { id("main").focus(); return; }
    const target = id(location.hash.slice(1) || "home");
    const page = target?.closest("article") || id("home");
    current.hidden = true;
    page.hidden = false;
    current = page;
    for (const input of all(".tablebar input", page)) {
      if (input.value) { input.value = ""; input.oninput(); }
    }
    const i = links.findIndex(a => a.hash === "#" + page.id);
    sidebar.querySelector("[aria-current]")?.removeAttribute("aria-current");
    const link = links[i];
    if (link) {
      link.parentElement.open = true;
      link.setAttribute("aria-current", "page");
      const y = link.getBoundingClientRect().top - sidebar.getBoundingClientRect().top;
      if (y < 0 || y > sidebar.clientHeight - 40) sidebar.scrollTop += y - 100;
    }
    id("crumb").replaceChildren();
    if (page.id !== "home") {
      element("a", "RFlow", id("crumb")).href = "#home";
      id("crumb").append("  /  " + (link ? link.parentElement.firstChild.textContent : "Appendix"));
    }
    document.title = page.querySelector("h1").textContent + (page.id === "home" ? "" : " · RFlow");
    id("toplink").href = "#" + page.id;
    id("toc").replaceChildren();
    activeHeading = null;
    headings = all("h2[id],h3[id]", page);
    document.querySelector("aside strong").hidden = !headings.length;
    document.querySelector("aside").scrollTop = 0;
    for (const heading of headings) {
      const a = element("a", heading.textContent, id("toc"));
      a.href = "#" + heading.id;
      if (heading.tagName === "H3") a.className = "sub";
    }
    id("pager").replaceChildren();
    if (i > 0) element("a", "← " + links[i-1].textContent, id("pager")).href = links[i-1].hash;
    if (i >= 0 && links[i+1]) {
      const next = element("a", links[i+1].textContent + " →", id("pager"));
      next.href = links[i+1].hash;
      next.className = "next";
    }
    if (location.hash) id("main").focus({preventScroll:true});
    if (target && target !== page && page.contains(target)) target.scrollIntoView();
    else window.scrollTo(0, 0);
    highlight();
  }
  history.scrollRestoration = "manual";
  window.addEventListener("hashchange", route);

  const collator = new Intl.Collator("en", {numeric:true, sensitivity:"base"});
  for (const table of all("article table")) {
    const box = document.createElement("div");
    box.className = "tablebox";
    table.replaceWith(box);
    const bar = element("div", "", box);
    bar.className = "tablebar";
    const scroll = element("div", "", box);
    scroll.className = "scroll";
    scroll.append(table);
    const body = table.tBodies[0];
    if (!body) { bar.remove(); continue; }
    const rows = Array.from(body.rows), heads = all("th", table);
    // On narrow screens each row becomes a list of labelled values.
    for (const row of rows) Array.from(row.cells).forEach((cell, column) => {
      cell.dataset.label = heads[column].textContent;
      const value = document.createElement("div");
      value.append(...cell.childNodes);
      cell.append(value);
    });
    if (rows.length < 3) { bar.remove(); continue; }
    const filter = element("input", "", bar);
    filter.type = "search";
    filter.placeholder = "Filter rows…";
    filter.setAttribute("aria-label", "Filter rows");
    const count = element("small", "", bar);
    count.setAttribute("aria-live", "polite");
    filter.oninput = () => {
      const value = filter.value.trim().toLowerCase();
      for (const row of rows) row.hidden = !row.textContent.toLowerCase().includes(value);
      count.textContent = rows.filter(row => !row.hidden).length + " / " + rows.length;
    };
    filter.oninput();
    function resetSort() { heads.forEach(head => head.removeAttribute("aria-sort")); }
    element("button", "Reset", bar).onclick = () => {
      filter.value = "";
      filter.oninput();
      resetSort();
      body.append(...rows);
    };
    heads.forEach((head, column) => {
      const button = document.createElement("button");
      button.append(...head.childNodes);
      head.append(button);
      button.onclick = () => {
        const asc = head.getAttribute("aria-sort") !== "ascending";
        resetSort();
        head.setAttribute("aria-sort", asc ? "ascending" : "descending");
        const cell = row => row.cells[column].textContent.trim();
        body.append(...rows.slice().sort((a,b) => collator.compare(cell(a), cell(b)) * (asc ? 1 : -1)));
      };
    });
  }
  for (const button of all("[data-copy]")) {
    button.onclick = async () => {
      const code = button.closest(".sample,dialog").querySelector("pre code");
      let copied = false;
      try { await navigator.clipboard.writeText(code.textContent); copied = true; }
      catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        try { copied = document.execCommand("copy"); } catch {}
      }
      button.textContent = copied ? "Copied" : "Selected · press Ctrl/Cmd+C";
      setTimeout(() => button.textContent = "Copy", 2500);
    };
  }
  const zoom = id("zoom"), canvas = id("canvas");
  for (const drawing of all(".drawing")) {
    const svg = drawing.querySelector("svg");
    drawing.onclick = drawing.closest("figure").querySelector("[data-zoom]").onclick = () => {
      canvas.append(svg);
      zoom.showModal();
      const base = Math.max(canvas.clientWidth, svg.viewBox.baseVal.width);
      let scale = 1;
      function resize(value) {
        scale = Math.min(4, Math.max(.25, value));
        svg.style.width = (base * scale) + "px";
        id("scale").textContent = (scale * 100) + "%";
      }
      resize(1);
      canvas.scrollTo(0,0);
      id("plus").onclick = () => resize(scale + .25);
      id("minus").onclick = () => resize(scale - .25);
      id("scale").onclick = () => resize(1);
      zoom.onclose = () => {
        svg.style.removeProperty("width");
        drawing.append(svg);
      };
    };
  }
  id("printer").onclick = () => id("output").showModal();
  for (const mode of ["one","all"]) id(mode).onclick = () => {
    id("output").close();
    document.body.classList.toggle("whole", mode === "all");
    window.print();
  };
  window.addEventListener("afterprint", () => document.body.classList.remove("whole"));
  route();
})();
