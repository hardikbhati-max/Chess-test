(() => {
  "use strict";

  const FILES = "abcdefgh";

  // Crisp Staunton-style inline SVGs (no OS emoji glitches, razor sharp on retina)
  const PIECE_SVG = (() => {
    const wFill = "#f4efe4", wStroke = "#1d1814";
    const bFill = "#1c1815", bStroke = "#6d6354", bTrim = "#d8cdb9";
    const wrap = (inner) => `<svg viewBox="0 0 45 45" xmlns="http://www.w3.org/2000/svg">${inner}</svg>`;
    return {
      P: wrap(`<path d="M22.5 9c-2.2 0-4 1.8-4 4 0 .9.3 1.7.8 2.4-1.9 1.1-3.3 3.2-3.3 5.6 0 2 1 3.8 2.4 5-3 1.1-7.4 5.5-7.4 13.5h23c0-8-4.4-12.4-7.4-13.5 1.4-1.2 2.4-3 2.4-5 0-2.4-1.4-4.5-3.3-5.6.5-.7.8-1.5.8-2.4 0-2.2-1.8-4-4-4z" fill="${wFill}" stroke="${wStroke}" stroke-width="1.6" stroke-linecap="round"/>`),
      p: wrap(`<path d="M22.5 9c-2.2 0-4 1.8-4 4 0 .9.3 1.7.8 2.4-1.9 1.1-3.3 3.2-3.3 5.6 0 2 1 3.8 2.4 5-3 1.1-7.4 5.5-7.4 13.5h23c0-8-4.4-12.4-7.4-13.5 1.4-1.2 2.4-3 2.4-5 0-2.4-1.4-4.5-3.3-5.6.5-.7.8-1.5.8-2.4 0-2.2-1.8-4-4-4z" fill="${bFill}" stroke="${bStroke}" stroke-width="1.5"/>`),
      R: wrap(`<g fill="${wFill}" stroke="${wStroke}" stroke-width="1.5" stroke-linejoin="round"><path d="M9 39h27v-3H9v3zM12 36v-4h21v4H12zM11 14V9h4v2h5V9h5v2h5V9h4v5"/><path d="M34 14l-3 3H14l-3-3"/><path d="M31 17v12.5H14V17"/><path d="M31 29.5l1.5 2.5h-20l1.5-2.5"/><path d="M11 14h23" fill="none"/></g>`),
      r: wrap(`<g fill="${bFill}" stroke="${bStroke}" stroke-width="1.5" stroke-linejoin="round"><path d="M9 39h27v-3H9v3zM12.5 32l1.5-2.5h17l1.5 2.5h-20zM12 36v-4h21v4H12z"/><path d="M14 29.5v-13h17v13H14zM14 16.5L11 14h23l-3 2.5H14zM11 14V9h4v2h5V9h5v2h5V9h4v5H11z"/><path d="M12 35.5h21M13 31.5h19M14 29.5h17M14 16.5h17M11 14h23" fill="none" stroke="${bTrim}" stroke-width="1"/></g>`),
      N: wrap(`<g fill="${wFill}" stroke="${wStroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21"/><path d="M24 18c.4 2.9-5.6 7.4-8 9-3 2-2.8 4.3-5 4-1-1 1.4-3 0-3-1 0 .2 1.2-1 2-1 0-4 1-4-4 0-2 6-12 6-12s1.9-1.9 2-3.5c-.7-1-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.8-2 2.5-3c1 0 1 3 1 3"/><circle cx="15" cy="15.5" r="0.8" fill="${wStroke}"/></g>`),
      n: wrap(`<g fill="${bFill}" stroke="${bStroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21"/><path d="M24 18c.4 2.9-5.6 7.4-8 9-3 2-2.8 4.3-5 4-1-1 1.4-3 0-3-1 0 .2 1.2-1 2-1 0-4 1-4-4 0-2 6-12 6-12s1.9-1.9 2-3.5c-.7-1-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.8-2 2.5-3c1 0 1 3 1 3"/><circle cx="15" cy="15.5" r="0.9" fill="${bTrim}" stroke="${bTrim}"/><path d="M24.5 10.5c10 1 13.5 9.5 13 27.5" fill="none" stroke="${bTrim}" stroke-width="0.9"/></g>`),
      B: wrap(`<g fill="${wFill}" stroke="${wStroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 36c3.4-1 10.1.4 13.5-2 3.4 2.4 10.1 1 13.5 2 0 0 1.6.5 3 2-.7 1-1.6 1-3 .5-3.4-1-10.1.5-13.5-1-3.4 1.5-10.1 0-13.5 1-1.4.5-2.3.5-3-.5 1.4-1.5 3-2 3-2z"/><path d="M15 32c2.5 2.5 12.5 2.5 15 0 .5-1.5 0-2 0-2 0-2.5-2.5-4-2.5-4 5.5-1.5 6-11.5-5-15.5-11 4-10.5 14-5 15.5 0 0-2.5 1.5-2.5 4 0 0-.5.5 0 2z"/><circle cx="22.5" cy="8" r="2.5"/><path d="M17.5 26h10M15 30h15M22.5 15.5v5M20 18h5" fill="none"/></g>`),
      b: wrap(`<g fill="${bFill}" stroke="${bStroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 36c3.4-1 10.1.4 13.5-2 3.4 2.4 10.1 1 13.5 2 0 0 1.6.5 3 2-.7 1-1.6 1-3 .5-3.4-1-10.1.5-13.5-1-3.4 1.5-10.1 0-13.5 1-1.4.5-2.3.5-3-.5 1.4-1.5 3-2 3-2z"/><path d="M15 32c2.5 2.5 12.5 2.5 15 0 .5-1.5 0-2 0-2 0-2.5-2.5-4-2.5-4 5.5-1.5 6-11.5-5-15.5-11 4-10.5 14-5 15.5 0 0-2.5 1.5-2.5 4 0 0-.5.5 0 2z"/><circle cx="22.5" cy="8" r="2.5"/><path d="M17.5 26h10M15 30h15M22.5 15.5v5M20 18h5" fill="none" stroke="${bTrim}" stroke-width="1.1"/></g>`),
      Q: wrap(`<g fill="${wFill}" stroke="${wStroke}" stroke-width="1.5" stroke-linejoin="round"><circle cx="6" cy="12" r="2.5"/><circle cx="14" cy="9" r="2.5"/><circle cx="22.5" cy="8" r="2.5"/><circle cx="31" cy="9" r="2.5"/><circle cx="39" cy="12" r="2.5"/><path d="M9 26c8.5-1.5 21-1.5 27 0l2-12-7 11V11l-5.5 13.5-3-15-3 15-5.5-14V25L7 14l2 12z"/><path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5-1.5-18.5-1.5-27 0z"/><path d="M11.5 30c3.5-1 18.5-1 22 0M12 33.5c6-1 15-1 21 0" fill="none"/></g>`),
      q: wrap(`<g fill="${bFill}" stroke="${bStroke}" stroke-width="1.5" stroke-linejoin="round"><circle cx="6" cy="12" r="2.5"/><circle cx="14" cy="9" r="2.5"/><circle cx="22.5" cy="8" r="2.5"/><circle cx="31" cy="9" r="2.5"/><circle cx="39" cy="12" r="2.5"/><path d="M9 26c8.5-1.5 21-1.5 27 0l2.5-12.5L31 25l-.3-14.1-5.2 13.6-3-14.5-3 14.5-5.2-13.6L14 25 6.5 13.5 9 26z"/><path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5-1.5-18.5-1.5-27 0z"/><path d="M11 29.5c6.5-1.5 16.5-1.5 23 0M12.5 33c6-1 14-1 20 0M11 36.5c6.5-1 16.5-1 23 0" fill="none" stroke="${bTrim}" stroke-width="1"/></g>`),
      K: wrap(`<g fill="${wFill}" stroke="${wStroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22.5 11.6V6M20 8h5" fill="none"/><path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5"/><path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V27v-3.5c-3.5-7.5-13-10.5-16-4-3 6 5 10 5 10V37z"/><path d="M11.5 30c5.5-3 15.5-3 21 0M11.5 33.5c5.5-3 15.5-3 21 0M11.5 37c5.5-3 15.5-3 21 0" fill="none"/></g>`),
      k: wrap(`<g fill="${bFill}" stroke="${bStroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22.5 11.6V6M20 8h5" fill="none" stroke="${bTrim}"/><path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5"/><path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V27v-3.5c-3.5-7.5-13-10.5-16-4-3 6 5 10 5 10V37z"/><path d="M11.5 30c5.5-3 15.5-3 21 0M11.5 33.5c5.5-3 15.5-3 21 0M11.5 37c5.5-3 15.5-3 21 0" fill="none" stroke="${bTrim}" stroke-width="1"/></g>`),
    };
  })();

  // --- Synthesized Web Audio SFX (zero external audio files) ---
  const SFX = (() => {
    let ctx = null;
    let muted = false;
    function ensure() {
      if (muted) return null;
      if (!ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        ctx = new AC();
      }
      if (ctx.state === "suspended") ctx.resume().catch(() => {});
      return ctx;
    }
    function tone(freq, dur, type = "sine", gainVal = 0.14, freqEnd = null) {
      const c = ensure();
      if (!c) return;
      const now = c.currentTime;
      const osc = c.createOscillator();
      const g = c.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, now);
      if (freqEnd) osc.frequency.exponentialRampToValueAtTime(freqEnd, now + dur);
      g.gain.setValueAtTime(gainVal, now);
      g.gain.exponentialRampToValueAtTime(0.0008, now + dur);
      osc.connect(g).connect(c.destination);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    }
    function noise(dur, gainVal = 0.25, cutoff = 900) {
      const c = ensure();
      if (!c) return;
      const len = Math.floor(c.sampleRate * dur);
      const buf = c.createBuffer(1, len, c.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (len * 0.28));
      const src = c.createBufferSource();
      src.buffer = buf;
      const filter = c.createBiquadFilter();
      filter.type = "lowpass";
      filter.frequency.setValueAtTime(cutoff, c.currentTime);
      const g = c.createGain();
      g.gain.setValueAtTime(gainVal, c.currentTime);
      g.gain.exponentialRampToValueAtTime(0.001, c.currentTime + dur);
      src.connect(filter).connect(g).connect(c.destination);
      src.start();
    }
    return {
      isMuted: () => muted,
      toggle: () => { muted = !muted; return muted; },
      move: () => { tone(240, 0.06, "triangle", 0.12, 130); },
      tick: (fast) => { tone(fast ? 980 : 720, 0.03, "square", fast ? 0.05 : 0.03); },
      snap: () => { tone(520, 0.12, "triangle", 0.16, 260); tone(1040, 0.18, "sine", 0.1, 780); },
      bell: () => { tone(1320, 0.7, "sine", 0.16); tone(2640, 0.45, "sine", 0.06); },
      slam: () => { tone(110, 0.22, "sine", 0.28, 38); noise(0.18, 0.3, 420); },
      click: () => { tone(1650, 0.04, "square", 0.14, 620); noise(0.04, 0.12, 2200); },
      bang: () => { tone(130, 0.45, "sawtooth", 0.32, 28); noise(0.55, 0.55, 750); },
    };
  })();

  // --- App State ---
  let roomCode = sessionStorage.getItem("br_room") || "";
  let playerId = sessionStorage.getItem("br_pid") || "";
  let state = null;
  let stateAt = performance.now();
  let selectedSq = null;
  let pendingPromo = null; // {src, dst, options}
  let lastEventSeq = 0;
  let cylAngle = 0;
  let pollTimer = null;
  let lastTickWhole = -1;
  let lastActionKey = "";
  let lastSeatsKey = "";
  const sqEls = [];

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function api(path, body = null) {
    const opts = body
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
      : { method: "GET" };
    const res = await fetch(path, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "Request failed.");
    return data;
  }

  function showToast(text, cls = "") {
    if (!text) return;
    const bar = $("toast-bar");
    const el = document.createElement("div");
    el.className = "toast" + (cls ? " " + cls : "");
    el.textContent = text;
    bar.appendChild(el);
    setTimeout(() => el.remove(), 2600);
  }

  function flash(cls) {
    const el = $("flash-overlay");
    el.className = "flash-overlay " + cls;
    setTimeout(() => { el.className = "flash-overlay"; }, cls === "bang" ? 260 : 180);
  }

  function shakeStage() {
    const st = $("stage");
    st.classList.remove("shake");
    void st.offsetWidth;
    st.classList.add("shake");
  }

  function setSession(code, pid) {
    roomCode = code;
    playerId = pid;
    if (code && pid) {
      sessionStorage.setItem("br_room", code);
      sessionStorage.setItem("br_pid", pid);
      const url = new URL(window.location.href);
      url.searchParams.set("room", code);
      window.history.replaceState({}, "", url.toString());
    } else {
      sessionStorage.removeItem("br_room");
      sessionStorage.removeItem("br_pid");
      const url = new URL(window.location.href);
      url.searchParams.delete("room");
      window.history.replaceState({}, "", url.toString());
    }
  }

  function parseFenBoard(fen) {
    const out = new Array(64).fill("");
    const rows = (fen || "").split(" ")[0].split("/");
    let idx = 0;
    for (const row of rows) {
      for (const ch of row) {
        if (ch >= "1" && ch <= "8") idx += Number(ch);
        else out[idx++] = ch;
      }
    }
    return out;
  }

  // Build 64 square nodes ONCE so hovers never rebuild DOM or swallow clicks
  function initBoard() {
    const board = $("board");
    board.innerHTML = "";
    for (let i = 0; i < 64; i++) {
      const r = i >> 3;
      const c = i & 7;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sq " + ((r + c) % 2 === 0 ? "light" : "dark");
      btn.dataset.sq = String(i);
      btn.dataset.piece = "";
      btn.setAttribute("aria-label", FILES[c] + (8 - r));
      if (c === 0) {
        const rk = document.createElement("span");
        rk.className = "coord-rank";
        rk.textContent = String(8 - r);
        btn.appendChild(rk);
      }
      if (r === 7) {
        const fl = document.createElement("span");
        fl.className = "coord-file";
        fl.textContent = FILES[c];
        btn.appendChild(fl);
      }
      const pw = document.createElement("span");
      pw.className = "piece";
      btn.appendChild(pw);
      btn.addEventListener("click", () => onSquareClick(i));
      board.appendChild(btn);
      sqEls.push(btn);
    }
  }

  function myPlayer() {
    if (!state || !state.me_pid) return null;
    return state.players.find((p) => p.pid === state.me_pid) || null;
  }

  function canMoveNow() {
    const me = myPlayer();
    return Boolean(state && state.phase === "thinking" && me && me.alive && !me.locked);
  }

  function onSquareClick(sq) {
    if (!canMoveNow() || pendingPromo) return;
    const pieces = parseFenBoard(state.fen);
    const ch = pieces[sq];
    const isWhite = ch >= "A" && ch <= "Z";

    if (selectedSq !== null) {
      const opts = (state.legal_moves[String(selectedSq)] || []).filter((m) => m.dst === sq);
      if (opts.length === 1) {
        submitMove(opts[0].uci);
        selectedSq = null;
        renderBoard();
        return;
      }
      if (opts.length > 1) {
        // Pawn promotion
        openPromo(opts);
        return;
      }
      if (sq === selectedSq) {
        selectedSq = null;
        renderBoard();
        return;
      }
    }

    if (isWhite && (state.legal_moves[String(sq)] || []).length > 0) {
      selectedSq = sq;
      SFX.move();
    } else {
      selectedSq = null;
    }
    renderBoard();
  }

  function openPromo(opts) {
    pendingPromo = opts;
    const box = $("promo-choices");
    box.innerHTML = "";
    const letters = { 5: "Q", 4: "R", 3: "B", 2: "N" };
    for (const o of opts) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "promo-btn";
      b.innerHTML = PIECE_SVG[letters[o.promo] || "Q"];
      b.addEventListener("click", () => {
        pendingPromo = null;
        selectedSq = null;
        $("promo-overlay").classList.add("hidden");
        submitMove(o.uci);
      });
      box.appendChild(b);
    }
    $("promo-overlay").classList.remove("hidden");
  }

  async function submitMove(uci) {
    $("game-error").textContent = "";
    try {
      const res = await api("/api/move", { room: roomCode, pid: playerId, uci });
      SFX.move();
      applyState(res.state);
    } catch (e) {
      $("game-error").textContent = e.message;
    }
  }

  function renderBoard() {
    if (!state) return;
    const pieces = parseFenBoard(state.fen);
    const legalTargets = new Map();
    if (selectedSq !== null && canMoveNow()) {
      for (const m of state.legal_moves[String(selectedSq)] || []) {
        legalTargets.set(m.dst, true);
      }
    } else if (!canMoveNow()) {
      selectedSq = null;
    }

    const lastSet = new Set(state.last_move || []);
    const myMoveSet = new Set();
    if (state.phase === "thinking" && state.me_my_move) {
      const u = state.me_my_move;
      myMoveSet.add((8 - Number(u[1])) * 8 + FILES.indexOf(u[0]));
      myMoveSet.add((8 - Number(u[3])) * 8 + FILES.indexOf(u[2]));
    }

    for (let i = 0; i < 64; i++) {
      const el = sqEls[i];
      const ch = pieces[i];
      if (el.dataset.piece !== ch) {
        el.dataset.piece = ch;
        el.querySelector(".piece").innerHTML = ch ? PIECE_SVG[ch] : "";
      }
      el.classList.toggle("last-move", lastSet.has(i));
      el.classList.toggle("selected", selectedSq === i);
      el.classList.toggle("in-check", state.in_check_sq === i);
      el.classList.toggle("my-move", myMoveSet.has(i));
      const isLeg = legalTargets.has(i);
      const isCap = isLeg && ch !== "";
      el.classList.toggle("legal", isLeg && !isCap);
      el.classList.toggle("capture", isCap);
    }
  }

  function processEvents(events) {
    if (!events || !events.length) return;
    for (const ev of events) {
      if (ev.seq <= lastEventSeq) continue;
      lastEventSeq = ev.seq;
      if (ev.kind === "snap") {
        SFX.snap();
        flash("snap");
        showToast(ev.text, "slam");
      } else if (ev.kind === "slam") {
        SFX.slam();
        shakeStage();
        showToast(ev.text, "slam");
      } else if (ev.kind === "tighten") {
        SFX.snap();
        showToast(ev.text, "slam");
      } else if (ev.kind === "bell") {
        SFX.bell();
      } else if (ev.kind === "click") {
        SFX.click();
        cylAngle += 60;
        $("cylinder-svg").style.transform = `rotate(${cylAngle}deg)`;
      } else if (ev.kind === "bang") {
        SFX.bang();
        flash("bang");
        shakeStage();
        cylAngle += 180;
        $("cylinder-svg").style.transform = `rotate(${cylAngle}deg)`;
        showToast(ev.text, "danger");
      }
    }
  }

  function renderLobby() {
    $("lobby-code").textContent = state.code;
    $("lobby-count").textContent = String(state.players.length);
    $("lobby-engine-tag").textContent = state.engine === "stockfish" ? "Engine: Stockfish" : "Engine: Local fallback";

    const ul = $("lobby-players");
    ul.innerHTML = state.players.map((p) => `
      <li>
        <span>${esc(p.name)}${p.is_self ? " <span class='label-small'>(you)</span>" : ""}</span>
        ${p.is_host ? "<span class='tag-mini'>Host</span>" : ""}
      </li>
    `).join("");

    const isHost = state.is_host;
    $("sel-mode").value = state.mode;
    $("sel-timer").value = String(state.turn_seconds);
    $("sel-start").value = state.start_type;
    $("sel-mode").disabled = !isHost;
    $("sel-timer").disabled = !isHost;
    $("sel-start").disabled = !isHost;

    $("mode-desc").textContent = state.mode === "liars"
      ? "Blunders stay secret (only total count, piece type & time left show). Confess on a fresh 1-in-6 gun, or lie and argue."
      : "No lying — anyone who blunders pulls the shared revolver right away. Quiet turns tighten the blunder line (3 → 2 → 1 → 0.5 pawns).";

    let note = "";
    if (state.players.length < 2) {
      note = "Share the invite link or 4-letter code above — need at least 2 players to start.";
    } else if (state.mode === "liars" && state.players.length === 2) {
      note = "With 2 players, Liar's Table plays as Instant Shootout (bluffing needs 3+ players so you can't instantly tell who blundered).";
    }
    $("lobby-note").textContent = note;

    $("btn-start").classList.toggle("hidden", !isHost);
    $("btn-start").disabled = state.players.length < 2;
    $("lobby-wait").classList.toggle("hidden", isHost);
  }

  function renderRevolver() {
    const holes = $("cyl-chambers").querySelectorAll(".cyl-hole");
    const rem = state.gun_remaining;
    const spent = Math.max(0, 6 - rem);
    const live = state.gun_live;
    holes.forEach((h, idx) => {
      h.classList.toggle("spent", idx < spent);
      h.classList.toggle("hot", idx >= spent && rem <= live * 2);
    });
    const isFreshPull = state.active_pull && state.active_pull.gun === "fresh";
    if (isFreshPull) {
      $("gun-odds").textContent = "Fresh gun: 1 live in 6";
      $("gun-sub").textContent = `Shared revolver stays at ${live} live in ${rem}.`;
    } else {
      $("gun-odds").textContent = `${live} live in ${rem} ${rem === 1 ? "chamber" : "chambers"}`;
      $("gun-sub").textContent = "Not spun between pulls. Adds 1 bullet after each death (max 3).";
    }
  }

  function renderActionPanel() {
    const me = myPlayer();
    const phaseNames = {
      thinking: "Thinking",
      evaluating: "Checking moves",
      confess: "Confess or Lie",
      accuse: "Ring the Bell",
      pull: "Pull the Trigger",
      resolve: "Turn Result",
      gameover: "Match Over",
    };
    $("phase-label").textContent = phaseNames[state.phase] || state.phase;
    $("action-headline").textContent = state.headline || (state.phase === "thinking" ? "Pick a safe move." : "");

    const secretEl = $("self-secret");
    if (me && me.alive && state.phase in { confess: 1, accuse: 1, pull: 1 } && state.effective_mode === "liars" && !me.timed_out) {
      secretEl.classList.remove("hidden", "safe", "blunder");
      if (me.is_blunder) {
        secretEl.classList.add("blunder");
        secretEl.textContent = `Only you see this: YOU BLUNDERED (${me.move_san} — ${me.blunder_reason})`;
      } else {
        secretEl.classList.add("safe");
        secretEl.textContent = `Only you see this: YOU ARE SAFE (${me.move_san})`;
      }
    } else {
      secretEl.classList.add("hidden");
    }

    // Avoid rebuilding action buttons every poll unless content state changed
    const actionKey = JSON.stringify({
      p: state.phase,
      t: state.turn_num,
      c: me ? me.confess_choice : null,
      bl: me ? me.is_blunder : null,
      to: me ? me.timed_out : null,
      al: me ? me.alive : null,
      ap: state.active_pull,
      ls: state.last_shot,
      pp: state.pull_paused,
      rr: state.resolve_ready,
      pw: state.played_white_san,
      pb: state.played_black_san,
      bm: state.best_move_san,
      br: state.board_reset_msg,
      ih: state.is_host,
      sb: state.secret_blunder_count,
      bc: state.blunder_cp,
      cs: state.clean_streak,
    });
    if (actionKey === lastActionKey) return;
    lastActionKey = actionKey;

    const body = $("action-body");
    body.innerHTML = "";

    if (state.phase === "thinking") {
      if (me && !me.alive) {
        body.innerHTML = `<p class="move-recap">You are a ghost. Click <strong>Haunt</strong> on a living player below to make their clock tick faster.</p>`;
      } else {
        const pawns = ((state.blunder_cp || 300) / 100).toFixed(1).replace(/\.0$/, "");
        const tightNote = state.clean_streak > 0 ? " <strong>(Tightened after clean turns!)</strong>" : "";
        body.innerHTML = `<p class="move-recap">Blunder line: <strong>${pawns}+ pawns</strong> (or walking into mate).${tightNote} Half locked in snaps everyone else to <strong>6s</strong>.</p>`;
      }
      return;
    }

    if (state.phase === "evaluating") {
      body.innerHTML = `<p class="move-recap">Comparing every locked move against the engine…</p>`;
      return;
    }

    if (state.phase === "confess" && me && me.alive && !me.timed_out) {
      if (me.confess_choice) {
        body.innerHTML = `<p class="move-recap">Choice locked. Waiting on the table…</p>`;
      } else if (me.is_blunder) {
        const row = document.createElement("div");
        row.className = "btn-row";
        row.innerHTML = `
          <button id="btn-confess" class="btn btn-primary" type="button">Confess (1-in-6)</button>
          <button id="btn-lie" class="btn btn-danger" type="button">Lie ("I'm clean")</button>
        `;
        body.appendChild(row);
        $("btn-confess").addEventListener("click", () => sendAction("/api/confess", { choice: "confess" }));
        $("btn-lie").addEventListener("click", () => sendAction("/api/confess", { choice: "lie" }));
      } else {
        const row = document.createElement("div");
        row.className = "btn-row";
        row.innerHTML = `<button id="btn-decoy" class="btn btn-secondary" type="button">Keep a straight face</button>`;
        body.appendChild(row);
        $("btn-decoy").addEventListener("click", () => sendAction("/api/confess", { choice: "decoy" }));
      }
      return;
    }

    if (state.phase === "accuse") {
      const bellP = state.players.find((p) => p.has_bell);
      if (bellP && bellP.is_self) {
        body.innerHTML = `<p class="move-recap">You hold the <strong>Desk Bell</strong>. Talk it out, then click <strong>LIAR!</strong> on a suspect below. Right = they pull twice. Wrong or time up = you pull once.</p>`;
      } else {
        body.innerHTML = `<p class="move-recap"><strong>${esc(bellP ? bellP.name : "Judge")}</strong> holds the bell. Check piece types and time left below, and plead your case on voice.</p>`;
      }
      return;
    }

    if (state.phase === "pull") {
      if (state.pull_paused && state.last_shot) {
        const s = state.last_shot;
        const hauntLine = s.haunted_by && s.haunted_by.length ? `Haunted by ${s.haunted_by.join(", ")}` : s.reason;
        body.innerHTML = `
          <div class="shot-banner ${s.bang ? "bang" : "click"}">
            ${s.bang ? `BANG! ${esc(s.name)} is out.` : `CLICK — ${esc(s.name)} survives.`}
            <span class="shot-sub">${esc(hauntLine)}</span>
          </div>
        `;
      } else if (state.active_pull) {
        const ap = state.active_pull;
        const pullsTxt = ap.pulls_left > 1 ? ` (${ap.pulls_left} pulls left)` : "";
        if (ap.is_mine) {
          const btn = document.createElement("button");
          btn.id = "btn-pull";
          btn.type = "button";
          btn.className = "btn btn-pull";
          btn.textContent = `Pull Trigger${pullsTxt}`;
          btn.addEventListener("click", () => sendAction("/api/pull", {}));
          body.appendChild(btn);
          const sub = document.createElement("p");
          sub.className = "move-recap";
          sub.style.marginTop = "8px";
          sub.textContent = `${ap.reason} — ${ap.gun === "fresh" ? "fresh 1-in-6 cylinder" : "shared revolver"}.`;
          body.appendChild(sub);
        } else {
          body.innerHTML = `<p class="move-recap"><strong>${esc(ap.name)}</strong> is holding the gun${pullsTxt} (${esc(ap.reason)}).</p>`;
        }
      }
      return;
    }

    if (state.phase === "resolve") {
      let html = "";
      if (state.board_reset_msg) {
        html += `<p class="reset-note">${esc(state.board_reset_msg)}</p>`;
      }
      const parts = [];
      if (state.played_white_san) parts.push(`Table played <strong>${esc(state.played_white_san)}</strong>`);
      if (state.played_black_san) parts.push(`Black replied <strong>${esc(state.played_black_san)}</strong>`);
      if (state.best_move_san) parts.push(`Best was <strong>${esc(state.best_move_san)}</strong>`);
      html += `<p class="move-recap">${parts.length ? parts.join(" · ") : "Updating board…"}</p>`;
      body.innerHTML = html;
      if (state.is_host && state.resolve_ready) {
        const btn = document.createElement("button");
        btn.id = "btn-next";
        btn.type = "button";
        btn.className = "btn btn-primary btn-full";
        btn.textContent = "Next Turn Now";
        btn.addEventListener("click", () => sendAction("/api/next", {}));
        body.appendChild(btn);
      }
      return;
    }

    if (state.phase === "gameover") {
      const topGhost = [...state.players].sort((a, b) => b.haunt_kills - a.haunt_kills)[0];
      let html = `<p class="move-recap">Finished in <strong>${state.turn_num}</strong> ${state.turn_num === 1 ? "turn" : "turns"}.`;
      if (topGhost && topGhost.haunt_kills > 0) {
        html += ` Most haunted kills: <strong>${esc(topGhost.name)} (${topGhost.haunt_kills})</strong>.`;
      }
      html += `</p>`;
      body.innerHTML = html;
      if (state.is_host) {
        const btn = document.createElement("button");
        btn.id = "btn-rematch";
        btn.type = "button";
        btn.className = "btn btn-primary btn-full";
        btn.textContent = "Rematch (Back to Lobby)";
        btn.addEventListener("click", () => sendAction("/api/rematch", {}));
        body.appendChild(btn);
      } else {
        body.innerHTML += `<p class="wait-text">Waiting for host to start a rematch…</p>`;
      }
    }
  }

  function renderSeats() {
    const me = myPlayer();
    const amGhost = Boolean(me && !me.alive);
    $("seats-hint").textContent = amGhost && state.phase === "thinking"
      ? "Click Haunt to speed up a clock"
      : "";

    const key = JSON.stringify({
      p: state.phase,
      t: state.turn_num,
      ps: state.players.map((x) => [
        x.pid, x.alive, x.locked, x.timed_out, x.piece_type, x.move_san,
        x.is_blunder, x.confessed, x.haunted_by, x.haunt_kills, x.has_bell,
        x.can_accuse, x.slam_shield_ms > 0, x.haunt_target, x.killed_by_ghosts,
      ]),
    });
    if (key === lastSeatsKey) return;
    lastSeatsKey = key;

    const ul = $("seats-list");
    ul.innerHTML = "";
    for (const p of state.players) {
      const li = document.createElement("li");
      li.className = "seat";
      if (p.is_self) li.classList.add("is-self");
      if (!p.alive) li.classList.add("is-dead");
      if (p.has_bell) li.classList.add("has-bell");
      if (p.is_blunder === true) li.classList.add("was-blunder");
      if (p.is_blunder === false && (state.phase === "resolve" || state.phase === "gameover" || p.is_self)) {
        li.classList.add("was-safe");
      }

      const metaBits = [];
      if (state.phase === "thinking") {
        if (!p.alive) {
          const tName = p.haunt_target ? (state.players.find((x) => x.pid === p.haunt_target)?.name || "") : "";
          metaBits.push(tName ? `Hovering over ${tName}` : "Floating freely");
        } else {
          metaBits.push(p.timed_out ? "Timed out" : p.locked ? (p.is_self && p.move_san ? `Locked ${p.move_san}` : "Locked in") : "Thinking…");
        }
      } else {
        if (p.move_san) {
          metaBits.push(`${p.move_san}${p.blunder_reason ? " · " + p.blunder_reason : ""}`);
        } else if (p.piece_type) {
          const sec = (p.locked_clock_ms / 1000).toFixed(1);
          metaBits.push(p.timed_out ? "Timed out" : `${p.piece_type} · ${sec}s left`);
        } else if (!p.alive && p.killed_by_ghosts && p.killed_by_ghosts.length) {
          metaBits.push(`Haunted by ${p.killed_by_ghosts.join(", ")}`);
        }
      }
      if (p.confessed) metaBits.push("Confessed");
      if (p.haunt_kills > 0) metaBits.push(`Ghost assists: ${p.haunt_kills}`);

      const badges = [];
      if (p.is_self) badges.push(`<span class="label-small">you</span>`);
      if (p.has_bell) badges.push(`<span class="pill bell">Bell</span>`);
      if (!p.alive) badges.push(`<span class="pill dead">Ghost</span>`);
      else if (state.phase === "thinking" && p.locked) badges.push(`<span class="pill locked">${p.timed_out ? "Out of time" : "Ready"}</span>`);
      if (p.is_blunder === true && (state.phase === "resolve" || state.phase === "gameover" || p.is_self)) {
        badges.push(`<span class="pill blunder">Blunder</span>`);
      } else if (p.is_blunder === false && (state.phase === "resolve" || state.phase === "gameover")) {
        badges.push(`<span class="pill safe">Safe</span>`);
      }

      const ghostsHtml = p.alive && p.haunted_by.length && state.phase === "thinking"
        ? `<div class="seat-ghosts">Ghost weight (${(1 + 0.25 * p.haunted_by.length).toFixed(2)}×): ${esc(p.haunted_by.join(", "))}</div>`
        : "";

      li.innerHTML = `
        <div class="seat-left">
          <div class="seat-name-row">
            <span class="seat-name">${esc(p.name)}</span>
            ${badges.join("")}
          </div>
          <div class="seat-meta">${esc(metaBits.join(" · "))}</div>
          ${ghostsHtml}
        </div>
        <div class="seat-right"></div>
      `;

      const right = li.querySelector(".seat-right");
      if (p.can_accuse) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-danger btn-sm";
        btn.textContent = "LIAR!";
        btn.addEventListener("click", () => sendAction("/api/accuse", { target_pid: p.pid }));
        right.appendChild(btn);
      } else if (amGhost && state.phase === "thinking" && p.alive && !p.locked) {
        const haunting = me.haunt_target === p.pid;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = haunting ? "btn btn-primary btn-sm" : "btn btn-ghost btn-sm";
        btn.disabled = !haunting && p.slam_shield_ms > 0;
        btn.textContent = haunting ? "Haunting" : p.slam_shield_ms > 0 ? "Shooed" : "Haunt";
        btn.addEventListener("click", () => sendAction("/api/haunt", { target_pid: haunting ? null : p.pid }));
        right.appendChild(btn);
      }

      ul.appendChild(li);
    }
  }

  function renderGame() {
    $("top-room").textContent = state.code;
    $("top-turn").textContent = `Turn ${state.turn_num}`;
    $("top-mode").textContent = state.mode === "liars" ? "Liar's Table" : "Instant Shootout";
    $("top-engine").textContent = state.engine === "stockfish" ? "Stockfish" : "Basic local engine";
    $("btn-to-lobby").classList.toggle("hidden", !state.is_host);

    const me = myPlayer();
    const caption = $("board-caption");
    if (!me) caption.textContent = "";
    else if (!me.alive) caption.textContent = "You are a ghost — hover over a living player's clock to speed it up.";
    else if (state.phase === "thinking" && !me.locked) caption.textContent = "You play White. Click a piece, then a highlighted square to lock in.";
    else if (state.phase === "thinking" && me.locked) caption.textContent = me.timed_out ? "You ran out of time." : `Locked in ${me.move_san || "your move"}. Waiting on the table…`;
    else caption.textContent = "Shared board (White vs. Computer).";

    renderBoard();
    renderRevolver();
    renderActionPanel();
    renderSeats();
    updateClocks(performance.now());
  }

  function updateClocks(now) {
    if (!state || state.phase === "lobby") return;
    const elapsed = Math.max(0, now - stateAt);
    const me = myPlayer();
    const strip = $("clock-strip");

    if (me && me.alive && state.phase === "thinking") {
      const rem = me.locked ? me.locked_clock_ms : Math.max(0, me.clock_ms - elapsed * me.clock_rate);
      $("clock-digits").textContent = (rem / 1000).toFixed(1);
      $("clock-label").textContent = me.locked ? "Locked with" : "Your clock";
      const haunted = !me.locked && me.haunted_by.length > 0;
      strip.classList.toggle("haunted", haunted);
      strip.classList.toggle("locked", me.locked);
      strip.classList.toggle("urgent", !me.locked && rem <= 6000);
      strip.classList.remove("dead");

      $("clock-rate").classList.toggle("hidden", !haunted);
      if (haunted) $("clock-rate").textContent = `${me.clock_rate.toFixed(2)}×`;
      $("ghost-warning").classList.toggle("hidden", !haunted);
      if (haunted) $("ghost-warning").textContent = `${me.haunted_by.join(", ")} on your clock`;
      $("btn-slam").classList.toggle("hidden", !(haunted && !me.slam_used));
      $("lock-status").textContent = me.locked ? (me.timed_out ? "Timed out" : `Locked ${me.move_san || ""}`) : "";

      if (!me.locked && rem <= 6000 && rem > 0) {
        const step = Math.ceil(rem / (haunted ? 500 : 1000));
        if (step !== lastTickWhole) {
          lastTickWhole = step;
          SFX.tick(haunted);
        }
      } else {
        lastTickWhole = -1;
      }
    } else if (me && !me.alive) {
      $("clock-label").textContent = "Status";
      $("clock-digits").textContent = "GHOST";
      strip.classList.remove("haunted", "locked", "urgent");
      strip.classList.add("dead");
      $("clock-rate").classList.add("hidden");
      $("ghost-warning").classList.add("hidden");
      $("btn-slam").classList.add("hidden");
      $("lock-status").textContent = `Assists: ${me.haunt_kills}`;
    } else {
      $("clock-label").textContent = "Your clock";
      $("clock-digits").textContent = "—";
      strip.classList.remove("haunted", "locked", "urgent", "dead");
      $("clock-rate").classList.add("hidden");
      $("ghost-warning").classList.add("hidden");
      $("btn-slam").classList.add("hidden");
      $("lock-status").textContent = "";
    }

    const pt = $("phase-timer");
    if (["confess", "accuse", "pull", "resolve"].includes(state.phase) && !state.pull_paused) {
      const rem = Math.max(0, state.phase_left_ms - elapsed);
      pt.textContent = `${Math.ceil(rem / 1000)}s`;
      pt.classList.remove("hidden");
    } else {
      pt.classList.add("hidden");
    }
  }

  function applyState(next) {
    const isInitial = state === null;
    const prevTurn = state ? state.turn_num : -1;
    const prevPhase = state ? state.phase : "";
    state = next;
    stateAt = performance.now();
    if (state.turn_num !== prevTurn || state.phase !== prevPhase) {
      selectedSq = null;
      pendingPromo = null;
      $("promo-overlay").classList.add("hidden");
      $("game-error").textContent = "";
    }
    if (isInitial && state.events && state.events.length) {
      lastEventSeq = state.events[state.events.length - 1].seq;
    } else {
      processEvents(state.events);
    }

    if (!state.me_pid) {
      leaveLocal("You were disconnected from that room.");
      return;
    }

    $("screen-home").classList.toggle("hidden", true);
    $("screen-lobby").classList.toggle("hidden", state.phase !== "lobby");
    $("screen-game").classList.toggle("hidden", state.phase === "lobby");

    if (state.phase === "lobby") renderLobby();
    else renderGame();
  }

  async function sendAction(path, extra) {
    $("game-error").textContent = "";
    $("lobby-error").textContent = "";
    try {
      const res = await api(path, { room: roomCode, pid: playerId, ...extra });
      if (res.state) applyState(res.state);
    } catch (e) {
      if (state && state.phase === "lobby") $("lobby-error").textContent = e.message;
      else $("game-error").textContent = e.message;
    }
  }

  async function pollOnce() {
    if (!roomCode || !playerId) return;
    try {
      const next = await api(`/api/state?room=${encodeURIComponent(roomCode)}&pid=${encodeURIComponent(playerId)}`);
      applyState(next);
    } catch (e) {
      if (/not found/i.test(e.message)) {
        leaveLocal("That room closed.");
        return;
      }
    }
    const delay = state && state.phase === "lobby" ? 900 : 280;
    pollTimer = setTimeout(pollOnce, delay);
  }

  function startPolling() {
    if (pollTimer) clearTimeout(pollTimer);
    pollOnce();
  }

  function leaveLocal(msg = "") {
    if (pollTimer) clearTimeout(pollTimer);
    setSession("", "");
    state = null;
    lastEventSeq = 0;
    lastActionKey = "";
    lastSeatsKey = "";
    $("screen-home").classList.remove("hidden");
    $("screen-lobby").classList.add("hidden");
    $("screen-game").classList.add("hidden");
    $("home-error").textContent = msg;
  }

  async function leaveRoom() {
    if (roomCode && playerId) {
      api("/api/leave", { room: roomCode, pid: playerId }).catch(() => {});
    }
    leaveLocal("");
  }

  function tickLoop(now) {
    updateClocks(now);
    requestAnimationFrame(tickLoop);
  }

  // --- Wire UI ---
  initBoard();
  const urlCode = new URLSearchParams(window.location.search).get("room");
  if (urlCode) {
    const cleanUrl = urlCode.trim().toUpperCase();
    $("input-code").value = cleanUrl;
    if (roomCode && roomCode !== cleanUrl) {
      roomCode = "";
      playerId = "";
      sessionStorage.removeItem("br_room");
      sessionStorage.removeItem("br_pid");
    }
  }
  const savedName = localStorage.getItem("br_name");
  if (savedName) $("input-name").value = savedName;

  $("btn-create").addEventListener("click", async () => {
    const name = $("input-name").value.trim() || "Player";
    localStorage.setItem("br_name", name);
    $("home-error").textContent = "";
    try {
      const res = await api("/api/create", { name });
      setSession(res.room, res.pid);
      lastEventSeq = 0;
      applyState(res.state);
      startPolling();
    } catch (e) {
      $("home-error").textContent = e.message;
    }
  });

  $("btn-join").addEventListener("click", async () => {
    const name = $("input-name").value.trim() || "Player";
    const code = $("input-code").value.trim().toUpperCase();
    if (!code) { $("home-error").textContent = "Enter a room code."; return; }
    localStorage.setItem("br_name", name);
    $("home-error").textContent = "";
    try {
      const res = await api("/api/join", { name, room: code });
      setSession(res.room, res.pid);
      lastEventSeq = 0;
      applyState(res.state);
      startPolling();
    } catch (e) {
      $("home-error").textContent = e.message;
    }
  });

  $("input-code").addEventListener("keydown", (e) => { if (e.key === "Enter") $("btn-join").click(); });

  $("btn-copy-link").addEventListener("click", async () => {
    const url = `${window.location.origin}/?room=${encodeURIComponent(roomCode)}`;
    try {
      await navigator.clipboard.writeText(url);
      $("btn-copy-link").textContent = "Copied!";
      setTimeout(() => { $("btn-copy-link").textContent = "Copy Invite Link"; }, 1400);
    } catch {
      prompt("Copy this invite link:", url);
    }
  });

  $("sel-mode").addEventListener("change", (e) => sendAction("/api/settings", { mode: e.target.value }));
  $("sel-timer").addEventListener("change", (e) => sendAction("/api/settings", { turn_seconds: Number(e.target.value) }));
  $("sel-start").addEventListener("change", (e) => sendAction("/api/settings", { start_type: e.target.value }));
  $("btn-start").addEventListener("click", () => sendAction("/api/start", {}));
  $("btn-lobby-leave").addEventListener("click", leaveRoom);
  $("btn-game-leave").addEventListener("click", leaveRoom);
  $("btn-to-lobby").addEventListener("click", () => sendAction("/api/rematch", {}));
  $("btn-slam").addEventListener("click", () => sendAction("/api/slam", {}));
  $("btn-mute").addEventListener("click", () => {
    const m = SFX.toggle();
    $("btn-mute").textContent = m ? "Muted" : "Sound On";
    $("btn-mute").setAttribute("aria-pressed", String(m));
  });

  window.addEventListener("keydown", (e) => {
    if (e.code === "Space" && !$("btn-slam").classList.contains("hidden") && document.activeElement.tagName !== "INPUT") {
      e.preventDefault();
      sendAction("/api/slam", {});
    }
  });

  // Auto-rejoin if page refreshed (sessionStorage keeps tabs independent for local testing)
  if (roomCode && playerId) {
    startPolling();
  }
  requestAnimationFrame(tickLoop);
})();
