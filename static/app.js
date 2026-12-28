// Bakery Copilot — the UI layer. It displays what the backend sends; it remembers nothing itself.
(() => {
  const $ = (id) => document.getElementById(id);
  const state = { user: null, conversations: [], current: null, image: null, streaming: false };

  // ---------- helpers ----------
  async function api(path, options = {}) {
    const res = await fetch(path, { headers: { "Content-Type": "application/json" }, credentials: "same-origin", ...options });
    // A 401 from the login form itself carries the reason ("Wrong password."); anywhere else it means the session ended.
    if (res.status === 401 && path !== "/api/login") { showLogin(); throw new Error("Please sign in."); }
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail || detail; } catch (_) {}
      throw new Error(detail);
    }
    return res.status === 204 ? null : res.json();
  }
  function render(md) {
    if (window.marked) { try { return marked.parse(md, { breaks: true }); } catch (_) {} }
    const div = document.createElement("div"); div.textContent = md; return div.innerHTML.replace(/\n/g, "<br>");
  }
  function escapeHtml(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
  // Hebrew and English share the app: each block takes its direction from its own first letters.
  // Lists and tables get dir, not their items, so items inherit it and a Hebrew list indents on the right.
  function autoDir(root) {
    root.setAttribute("dir", "auto");
    root.querySelectorAll("p,ul,ol,table,h1,h2,h3,h4,h5,h6").forEach((el) => el.setAttribute("dir", "auto"));
    return root;
  }
  function setStatus(text) { $("status").textContent = text || ""; }
  function scrollDown() { const m = $("messages"); m.scrollTop = m.scrollHeight; }

  // ---------- auth ----------
  function showLogin() { $("login").classList.remove("hidden"); $("app").classList.add("hidden"); }
  function showApp() { $("login").classList.add("hidden"); $("app").classList.remove("hidden"); $("who").textContent = state.user ? `signed in as ${state.user.name}` : ""; }

  $("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("login-error").textContent = "";
    try {
      state.user = await api("/api/login", { method: "POST", body: JSON.stringify({ name: $("login-name").value.trim(), password: $("login-password").value }) });
      $("login-password").value = "";
      showApp();
      await loadConversations();
    } catch (err) { $("login-error").textContent = err.message; }
  });
  $("logout").addEventListener("click", async () => { await api("/api/logout", { method: "POST" }).catch(() => {}); state.user = null; state.current = null; showLogin(); });

  // ---------- conversations ----------
  async function loadConversations() {
    state.conversations = await api("/api/conversations");
    renderConversations();
    if (state.current) await openConversation(state.current); else renderEmpty();
  }
  function renderConversations() {
    const nav = $("conversations"); nav.innerHTML = "";
    for (const c of state.conversations) {
      const b = document.createElement("button");
      b.textContent = c.title; b.title = c.title; b.dir = "auto";
      if (c.id === state.current) b.classList.add("active");
      b.addEventListener("click", () => openConversation(c.id));
      nav.appendChild(b);
    }
  }
  async function openConversation(id) {
    setNav(false);
    state.current = id;
    const conv = state.conversations.find((c) => c.id === id);
    $("conv-title").textContent = conv ? conv.title : "Chat";
    renderConversations();
    const messages = await api(`/api/conversations/${id}/messages`);
    const box = $("messages"); box.innerHTML = "";
    for (const m of messages) addBubble(m.role, m.content, { hasImage: m.has_image, time: m.created_at });
    if (!messages.length) renderEmpty();
    scrollDown();
  }
  // Starting questions, in the browser's language (Hebrew or English). Each one names a month inside
  // the data, which ends on 2026-08-31, and is something sales_query can answer. spec.md §7 checks 3 and 4
  // are the first of "What sells" and the first of "Branches".
  const STARTERS = {
    en: { lead: "Ask about sales, or attach an invoice photo.", groups: [
      ["What sells", ["What sold best in the last week of August 2026?", "How many Challah did we sell in August 2026?", "Top 5 products by revenue in August 2026"]],
      ["Branches", ["Revenue by branch for August 2026", "Which branch had the highest average order in August 2026?", "What sold best in Herzliya in August 2026?"]],
      ["Trends", ["Did revenue go up or down from July 2026 to August 2026?", "Which day in August 2026 had the highest revenue?", "Orders in August 2026: in-store, pickup and delivery"]],
    ] },
    he: { lead: "שאלו על המכירות, או צרפו תמונה של חשבונית.", groups: [
      ["מה נמכר", ["מה נמכר הכי טוב בשבוע האחרון של אוגוסט 2026?", "כמה חלות מכרנו באוגוסט 2026?", "5 המוצרים עם ההכנסה הגבוהה ביותר באוגוסט 2026"]],
      ["סניפים", ["הכנסות לפי סניף באוגוסט 2026", "באיזה סניף ההזמנה הממוצעת הייתה הגבוהה ביותר באוגוסט 2026?", "מה נמכר הכי טוב בהרצליה באוגוסט 2026?"]],
      ["מגמות", ["ההכנסות עלו או ירדו מיולי 2026 לאוגוסט 2026?", "באיזה יום באוגוסט 2026 הייתה ההכנסה הגבוהה ביותר?", "הזמנות באוגוסט 2026: בחנות, באיסוף ובמשלוח"]],
    ] },
  };
  function renderEmpty() {
    const lang = (navigator.language || "").toLowerCase().startsWith("he") ? "he" : "en";
    const { lead, groups } = STARTERS[lang];
    const box = document.createElement("div"); box.className = "empty"; box.lang = lang; box.dir = lang === "he" ? "rtl" : "ltr";
    const p = document.createElement("p"); p.textContent = lead; box.appendChild(p);
    const grid = document.createElement("div"); grid.className = "hint-groups"; box.appendChild(grid);
    for (const [title, questions] of groups) {
      const group = document.createElement("section"); group.className = "hint-group";
      const h = document.createElement("h3"); h.textContent = title; group.appendChild(h);
      for (const q of questions) {
        const b = document.createElement("button"); b.type = "button"; b.className = "hint"; b.textContent = q;
        b.addEventListener("click", () => { $("input").value = q; $("composer").requestSubmit(); });
        group.appendChild(b);
      }
      grid.appendChild(group);
    }
    $("messages").replaceChildren(box);
  }
  $("new-chat").addEventListener("click", () => { setNav(false); state.current = null; $("conv-title").textContent = "New chat"; renderConversations(); renderEmpty(); $("input").focus(); });

  // ---------- phone drawer: under 900 px the sidebar slides in from the menu button ----------
  function setNav(open) { $("app").classList.toggle("nav-open", open); $("menu").setAttribute("aria-expanded", String(open)); }
  $("menu").addEventListener("click", () => setNav(!$("app").classList.contains("nav-open")));
  $("nav-backdrop").addEventListener("click", () => setNav(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") setNav(false); });

  // ---------- messages ----------
  function addBubble(role, text, { hasImage = false, imageDataUrl = null, time = null } = {}) {
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    const who = role === "user" ? (state.user ? state.user.name : "You") : "Bakery Copilot";
    const initial = role === "user" ? who.trim().charAt(0).toUpperCase() : "🥐";
    const when = time ? new Date(time) : new Date();
    const stamp = when.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    let inner = "";
    if (imageDataUrl) inner += `<img class="img" src="${imageDataUrl}" alt="attached invoice">`;
    else if (hasImage) inner += `<span class="chip">📎 image</span><br>`;
    inner += role === "user" ? `<p>${escapeHtml(text).replace(/\n/g, "<br>")}</p>` : render(text);
    div.innerHTML = `<div class="avatar ${role}">${initial}</div><div class="msg-body"><div class="msg-head"><span class="author">${escapeHtml(who)}</span>${role === "assistant" ? '<span class="tag">BOT</span>' : ""}<span class="time">${stamp}</span></div><div class="body">${inner}</div></div>`;
    autoDir(div.querySelector(".body"));
    $("messages").appendChild(div);
    const img = div.querySelector("img.img");
    if (img) img.addEventListener("load", scrollDown);  // the photo adds height after it loads
    scrollDown();
    return div;
  }

  // ---------- image attach ----------
  const MAX_IMAGE_BYTES = 5 * 1024 * 1024;  // spec.md §6
  function clearAttachment() { state.image = null; $("image").value = ""; $("attachment").replaceChildren(); $("attachment").classList.add("hidden"); }
  function showAttachment(...nodes) { $("attachment").replaceChildren(...nodes); $("attachment").classList.remove("hidden"); }
  $("attach").addEventListener("click", () => $("image").click());
  $("image").addEventListener("change", () => {
    const file = $("image").files[0];
    if (!file) { clearAttachment(); return; }
    if (file.size > MAX_IMAGE_BYTES) {
      clearAttachment();
      const msg = document.createElement("span"); msg.className = "error"; msg.setAttribute("role", "alert");
      msg.textContent = `${file.name} is larger than 5 MB. Attach a smaller photo.`;
      showAttachment(msg);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = reader.result;
      state.image = { media_type: file.type, data: dataUrl.split(",")[1], dataUrl, name: file.name };
      const thumb = document.createElement("img"); thumb.src = dataUrl; thumb.alt = "";
      const name = document.createElement("span"); name.className = "name"; name.textContent = file.name;
      const remove = document.createElement("button"); remove.type = "button"; remove.className = "ghost"; remove.textContent = "✕";
      remove.setAttribute("aria-label", "Remove attachment");
      remove.addEventListener("click", () => { clearAttachment(); $("input").focus(); });
      showAttachment(thumb, name, remove);
    };
    reader.readAsDataURL(file);
  });

  // ---------- send + stream ----------
  $("input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("composer").requestSubmit(); } });
  $("input").addEventListener("input", () => { const t = $("input"); t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight + t.offsetHeight - t.clientHeight, 160) + "px"; });

  $("composer").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (state.streaming) return;
    const text = $("input").value.trim();
    if (!text && !state.image) return;
    const image = state.image;
    $("input").value = ""; $("input").style.height = "auto"; clearAttachment();
    if ($("messages").querySelector(".empty")) $("messages").innerHTML = "";
    addBubble("user", text || "(invoice photo)", { imageDataUrl: image ? image.dataUrl : null });

    const bot = addBubble("assistant", "");
    const body = bot.querySelector(".body"); body.classList.add("cursor");
    const meta = document.createElement("div"); meta.className = "meta"; bot.querySelector(".msg-body").appendChild(meta);
    state.streaming = true; $("send").disabled = true; setStatus("thinking…");
    let full = "";
    try {
      const res = await fetch("/api/chat", {
        method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ conversation_id: state.current, message: text, image: image ? { media_type: image.media_type, data: image.data } : null }),
      });
      if (!res.ok) { let d = res.statusText; try { d = (await res.json()).detail || d; } catch (_) {} throw new Error(d); }
      const reader = res.body.getReader(); const decoder = new TextDecoder(); let buffer = "";
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf("\n\n")) >= 0) {
          const raw = buffer.slice(0, idx); buffer = buffer.slice(idx + 2);
          const line = raw.split("\n").find((l) => l.startsWith("data: ")); if (!line) continue;
          const ev = JSON.parse(line.slice(6));
          if (ev.type === "meta") { state.current = ev.conversation_id; if (ev.title) $("conv-title").textContent = ev.title; }
          else if (ev.type === "text") { full += ev.text; body.innerHTML = render(full); autoDir(body); scrollDown(); }
          else if (ev.type === "tool") {
            // One chip per call: "⚙ name…" while it runs, then "✓ name: summary" in the same place (no raw input).
            if (ev.status === "start") {
              const c = document.createElement("span"); c.className = "chip tool start"; c.dataset.tool = ev.name; c.textContent = `⚙ ${ev.name}…`;
              meta.appendChild(c); setStatus(`using ${ev.name}…`);
            } else {
              const c = meta.querySelector(`.chip.tool.start[data-tool="${CSS.escape(ev.name)}"]`) || meta.appendChild(document.createElement("span"));
              c.className = "chip tool"; delete c.dataset.tool; c.textContent = `✓ ${ev.name}${ev.summary ? ": " + ev.summary : ""}`;
            }
          }
          else if (ev.type === "done") { const u = ev.usage || {}; const c = document.createElement("span"); c.className = "chip"; c.textContent = `${u.input_tokens || 0} in · ${u.output_tokens || 0} out · $${(ev.cost_usd || 0).toFixed(4)}`; meta.appendChild(c); }
          else if (ev.type === "error") { full += `\n\n**Error:** ${ev.message}`; body.innerHTML = render(full); autoDir(body); }
        }
      }
    } catch (err) {
      full += `\n\n**Error:** ${err.message}`; body.innerHTML = render(full); autoDir(body);
    } finally {
      body.classList.remove("cursor"); state.streaming = false; $("send").disabled = false; setStatus("");
      await loadConversationsQuiet();
      if (!$("invoices").classList.contains("hidden")) await loadInvoices().catch(() => {});  // a turn may have logged one
    }
  });
  async function loadConversationsQuiet() { try { state.conversations = await api("/api/conversations"); renderConversations(); } catch (_) {} }

  // ---------- invoices panel ----------
  function formatAmount(amount, currency) {
    if (amount == null) return "—";
    try { return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(amount); }  // €5,460.00
    catch (_) { return `${amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currency || ""}`.trim(); }
  }
  async function loadInvoices() {
    const rows = await api("/api/invoices");
    $("invoice-rows").innerHTML = rows.map((r) => `<tr><td>${r.invoice_date || (r.created_at || "").slice(0, 10)}</td><td>${escapeHtml(r.supplier)}<br><small>${escapeHtml(r.invoice_number || "")}</small></td><td>${escapeHtml(formatAmount(r.amount, r.currency))}</td><td><span class="badge ${r.status}">${r.status.replace(/_/g, " ")}</span>${r.flagged ? '<span class="badge flag">flag</span>' : ""}</td></tr>`).join("") || `<tr><td colspan="4"><small>No invoices yet.</small></td></tr>`;
  }
  $("toggle-invoices").addEventListener("click", async () => { setNav(false); $("invoices").classList.toggle("hidden"); if (!$("invoices").classList.contains("hidden")) await loadInvoices(); });
  $("close-invoices").addEventListener("click", () => $("invoices").classList.add("hidden"));

  // ---------- boot ----------
  (async () => {
    try { state.user = await api("/api/me"); showApp(); await loadConversations(); }
    catch (_) { showLogin(); }
  })();
})();
