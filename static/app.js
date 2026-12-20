(() => {
  "use strict";

  const FILES = "abcdefgh";
  const CARD_COLORS = ["#e0b45c", "#6fa8c7", "#d4845a", "#85b87a"];

  // Crisp Staunton-style inline SVGs (no OS emoji glitches, sharp on retina)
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

  const MODE_LABELS = {
    path_a: "Path A · Group Vote",
    liars: "Path B · Classic Bell",
    cards: "Path C · Move Cards",
    shootout: "Instant Shootout",
  };
  const MODE_DESCS = {
    path_a: "Everyone picks any move at once (no Confess). Weakest move becomes the liar on clean turns (skip if tied). Vote together — switches to Double-or-Fold when 2 players remain.",
    liars: "Original bluff mode: Confess on a fresh 1-in-6 gun, or lie and face the rotating Desk Bell. Quiet turns tighten the blunder line (3 → 2 → 1 → 0.5 pawns).",
    cards: "Bluff with 4 dealt unlabeled chess moves from a hidden 20-move deck (8 safe, 12 blunders). Drop 1–3 face down as \"safe\" or yell LIAR! Works with 2+ players.",
    shootout: "No lying — anyone who blunders pulls the shared revolver right away. Quiet turns tighten the blunder line.",
  };

  // --- Synthesized Web Audio SFX ---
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
      move: () => tone(240, 0.06, "triangle", 0.12, 130),
      drop: () => { tone(190, 0.07, "triangle", 0.15, 105); noise(0.03, 0.08, 1200); },
      tick: (fast) => tone(fast ? 980 : 720, 0.03, "square", fast ? 0.05 : 0.03),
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
  let pendingPromo = null;
  let selectedCardIds = new Set();
  let hoveredCardId = null;
  let cardsBaitToggle = false;
  let lastEventSeq = 0;
  let cylAngle = 0;
  let pollTimer = null;
  let lastTickWhole = -1;
  let lastActionKey = "";
  let lastSeatsKey = "";
  let lastHandKey = "";
  let lastArrowKey = "";
  const sqEls = [];

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function sqCenter(sq) {
    return [(sq & 7) * 100 + 50, (sq >> 3) * 100 + 50];
  }

  function sqName(sq) {
    return FILES[sq & 7] + (8 - (sq >> 3));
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
    const url = new URL(window.location.href);
    if (code && pid) {
      sessionStorage.setItem("br_room", code);
      sessionStorage.setItem("br_pid", pid);
      url.searchParams.set("room", code);
    } else {
      sessionStorage.removeItem("br_room");
      sessionStorage.removeItem("br_pid");
      url.searchParams.delete("room");
    }
    window.history.replaceState({}, "", url.toString());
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
    return Boolean(state && state.mode !== "cards" && state.phase === "thinking" && me && me.alive && !me.locked);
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
      for (const m of state.legal_moves[String(selectedSq)] || []) legalTargets.set(m.dst, true);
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

  function renderArrows() {
    const svg = $("arrow-layer");
    let items = [];
    if (state && state.mode === "cards") {
      if ((state.phase === "cards_flip" || state.phase === "pull") && state.cards_flip_result) {
        items = state.cards_flip_result.cards.map((c, idx) => ({
          id: `f${idx}`,
          src: c.src,
          dst: c.dst,
          color: c.is_blunder ? "#d94336" : "#5ea872",
          opacity: 0.92,
          width: 18,
        }));
      } else if ((state.phase === "cards_peek" || state.phase === "cards_turn") && state.my_hand.length) {
        items = state.my_hand.map((c, idx) => {
          const isSel = selectedCardIds.has(c.id);
          const isHov = hoveredCardId === c.id;
          let opacity = 0.68;
          if (hoveredCardId) opacity = isHov ? 0.98 : 0.22;
          else if (selectedCardIds.size > 0) opacity = isSel ? 0.96 : 0.28;
          return {
            id: c.id,
            src: c.src,
            dst: c.dst,
            color: CARD_COLORS[idx % CARD_COLORS.length],
            opacity,
            width: isSel || isHov ? 20 : 14,
            order: isHov ? 2 : (isSel ? 1 : 0),
          };
        }).sort((a, b) => a.order - b.order);
      }
    }
    const key = JSON.stringify(items);
    if (key === lastArrowKey) return;
    lastArrowKey = key;

    if (!items.length) {
      svg.innerHTML = "";
      return;
    }

    let defs = "<defs>";
    let body = "";
    items.forEach((it, idx) => {
      const [x1, y1] = sqCenter(it.src);
      const [x2, y2] = sqCenter(it.dst);
      const dx = x2 - x1, dy = y2 - y1;
      const len = Math.hypot(dx, dy) || 1;
      const ux = dx / len, uy = dy / len;
      const sx = x1 + ux * 16;
      const sy = y1 + uy * 16;
      const ex = x2 - ux * 28;
      const ey = y2 - uy * 28;
      const mid = `ah_${idx}`;
      defs += `<marker id="${mid}" markerWidth="4" markerHeight="4" refX="2.2" refY="2" orient="auto"><polygon points="0 0, 4 2, 0 4" fill="${it.color}"/></marker>`;
      body += `<line x1="${sx}" y1="${sy}" x2="${ex}" y2="${ey}" stroke="${it.color}" stroke-width="${it.width}" stroke-linecap="round" opacity="${it.opacity}" marker-end="url(#${mid})"/>`;
    });
    defs += "</defs>";
    svg.innerHTML = defs + body;
  }

  function renderHandTray() {
    const tray = $("hand-tray");
    const me = myPlayer();
    const show = Boolean(state && state.mode === "cards" && me && me.alive && ["cards_peek", "cards_turn", "cards_flip", "pull"].includes(state.phase) && state.my_hand.length > 0);
    tray.classList.toggle("hidden", !show);
    if (!show) {
      lastHandKey = "";
      return;
    }

    const validIds = new Set(state.my_hand.map((c) => c.id));
    for (const cid of [...selectedCardIds]) if (!validIds.has(cid)) selectedCardIds.delete(cid);

    const canSelect = state.phase === "cards_turn" && me.is_cards_active && !state.cards_must_call;
    const key = JSON.stringify({
      h: state.my_hand.map((c) => c.id),
      s: [...selectedCardIds],
      cs: canSelect,
    });
    if (key === lastHandKey) return;
    lastHandKey = key;

    tray.innerHTML = "";
    state.my_hand.forEach((c, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "move-card" + (selectedCardIds.has(c.id) ? " selected" : "") + (!canSelect ? " readonly" : "");
      btn.setAttribute("aria-disabled", String(!canSelect));
      const col = CARD_COLORS[idx % CARD_COLORS.length];
      btn.innerHTML = `
        <span class="card-top"><span class="card-dot" style="background:${col}"></span>${esc(c.san)}</span>
        <span class="card-sub">${sqName(c.src)} → ${sqName(c.dst)}</span>
      `;
      btn.addEventListener("mouseenter", () => { hoveredCardId = c.id; renderArrows(); });
      btn.addEventListener("mouseleave", () => { if (hoveredCardId === c.id) hoveredCardId = null; renderArrows(); });
      btn.addEventListener("click", () => {
        if (!canSelect) return;
        if (selectedCardIds.has(c.id)) {
          selectedCardIds.delete(c.id);
        } else if (selectedCardIds.size < state.cards_max_drop) {
          selectedCardIds.add(c.id);
        } else {
          showToast(`You can drop at most ${state.cards_max_drop} cards.`);
          return;
        }
        if (state.my_hand.length - selectedCardIds.size < 1) cardsBaitToggle = false;
        SFX.move();
        lastHandKey = "";
        lastActionKey = "";
        renderHandTray();
        renderArrows();
        renderActionPanel();
      });
      tray.appendChild(btn);
    });
  }

  function processEvents(events) {
    if (!events || !events.length) return;
    for (const ev of events) {
      if (ev.seq <= lastEventSeq) continue;
      lastEventSeq = ev.seq;
      if (ev.kind === "snap") { SFX.snap(); flash("snap"); showToast(ev.text, "slam"); }
      else if (ev.kind === "tighten") { SFX.snap(); showToast(ev.text, "slam"); }
      else if (ev.kind === "drop") { SFX.drop(); showToast(ev.text); }
      else if (ev.kind === "slam") { SFX.slam(); shakeStage(); showToast(ev.text, "slam"); }
      else if (ev.kind === "bell") { SFX.bell(); }
      else if (ev.kind === "click") {
        SFX.click(); cylAngle += 60; $("cylinder-svg").style.transform = `rotate(${cylAngle}deg)`;
      } else if (ev.kind === "bang") {
        SFX.bang(); flash("bang"); shakeStage(); cylAngle += 180; $("cylinder-svg").style.transform = `rotate(${cylAngle}deg)`;
        showToast(ev.text, "danger");
      }
    }
  }

  function renderLobby() {
    $("lobby-code").textContent = state.code;
    $("lobby-count").textContent = String(state.players.length);
    $("lobby-engine-tag").textContent = state.engine === "stockfish" ? "Engine: Stockfish" : "Engine: Local fallback";

    $("lobby-players").innerHTML = state.players.map((p) => `
      <li>
        <span>${esc(p.name)}${p.is_self ? " <span class='label-small'>(you)</span>" : ""}</span>
        ${p.is_host ? "<span class='tag-mini'>Host</span>" : ""}
      </li>
    `).join("");

    const isHost = state.is_host;
    const isCards = state.mode === "cards";
    $("sel-mode").value = state.mode;
    $("sel-timer").value = String(state.turn_seconds);
    $("sel-start").value = isCards ? "middlegame" : state.start_type;
    $("sel-mode").disabled = !isHost;
    $("sel-timer").disabled = !isHost;
    $("sel-start").disabled = !isHost || isCards;
    $("mode-desc").textContent = MODE_DESCS[state.mode] || "";
    const th = $("timer-hint");
    if (th) {
      th.textContent = state.turn_seconds === 0
        ? "No timer — each turn waits until everyone locks in."
        : "Half locked in drops remaining clocks to 6s. Dead ghosts speed up clocks (+0.25× each).";
    }

    let note = "";
    if (state.players.length < 2) {
      note = "Share the invite link or 4-letter code above — need at least 2 players to start.";
    } else if (state.mode === "path_a" && state.players.length === 2) {
      note = "With 2 players, this mode goes straight into 1v1 Double-or-Fold!";
    } else if (state.mode === "liars" && state.players.length === 2) {
      note = "With 2 players, this mode plays as Instant Shootout (group lying needs 3+).";
    } else if (isCards && state.players.length >= 5) {
      note = "With 5+ players, Path C uses 3 cards per hand and a personal 5-chamber gun to keep matches snappy (2–4 players is the sweet spot).";
    }
    $("lobby-note").textContent = note;

    $("btn-start").classList.toggle("hidden", !isHost);
    $("btn-start").disabled = state.players.length < 2;
    $("lobby-wait").classList.toggle("hidden", isHost);
  }

  function renderRevolver() {
    const holes = $("cyl-chambers").querySelectorAll(".cyl-hole");
    const me = myPlayer();
    const isCards = state.mode === "cards";
    const ap = state.active_pull;

    if (ap && ap.gun === "fresh") {
      holes.forEach((h) => { h.classList.remove("spent", "hot"); });
      $("gun-label").textContent = "Confess Revolver";
      $("gun-odds").textContent = "Fresh gun: 1 live in 6";
      $("gun-sub").textContent = `Shared revolver stays at ${state.gun_live} live in ${state.gun_remaining}.`;
      return;
    }


    if (isCards) {
      const target = (ap && state.players.find((p) => p.pid === ap.pid)) || me;
      const rem = target ? target.personal_rem : 6;
      const live = target ? target.personal_live : 1;
      const total = state.players.length >= 5 ? 5 : 6;
      const spent = Math.max(0, total - rem);
      holes.forEach((h, idx) => {
        h.style.opacity = idx >= total ? "0.1" : "";
        h.classList.toggle("spent", idx < spent);
        h.classList.toggle("hot", idx >= spent && idx < total && rem <= live * 2);
      });
      $("gun-label").textContent = target && !target.is_self ? `${target.name}'s Revolver` : "Your Revolver";
      $("gun-odds").textContent = `${live} live in ${rem} ${rem === 1 ? "chamber" : "chambers"}`;
      $("gun-sub").textContent = "Personal gun (never spun). Each player carries their own.";
      return;
    }


    const rem = state.gun_remaining;
    const spent = Math.max(0, 6 - rem);
    const live = state.gun_live;
    holes.forEach((h, idx) => {
      h.style.opacity = "";
      h.classList.toggle("spent", idx < spent);
      h.classList.toggle("hot", idx >= spent && rem <= live * 2);
    });
    $("gun-label").textContent = "Shared Revolver";
    $("gun-odds").textContent = `${live} live in ${rem} ${rem === 1 ? "chamber" : "chambers"}`;
    $("gun-sub").textContent = "Not spun between pulls. Adds 1 bullet after each death (max 3).";
  }

  function renderActionPanel() {
    const me = myPlayer();
    const phaseNames = {
      thinking: "Thinking",
      evaluating: "Checking moves",
      confess: "Confess or Lie",
      accuse: "Ring the Bell",
      vote: "Group Vote",
      dof_first: "Double or Fold",
      dof_second: "Double or Fold",
      cards_peek: "Inspect Hand",
      cards_turn: "Play or Call LIAR!",
      cards_flip: "Flipping Cards",
      pull: "Pull the Trigger",
      resolve: state.mode === "cards" ? "Hand Over" : "Turn Result",
      gameover: "Match Over",
    };
    $("phase-label").textContent = phaseNames[state.phase] || state.phase;
    $("action-headline").textContent = state.headline || (state.phase === "thinking" ? "Pick a safe move." : "");

    const secretEl = $("self-secret");
    const showSecretBanner = me && me.alive && state.mode !== "cards" &&
      ["confess", "accuse", "vote", "pull"].includes(state.phase) &&
      state.effective_mode !== "shootout" && state.effective_mode !== "dof" && !me.timed_out;
    if (showSecretBanner) {
      secretEl.classList.remove("hidden", "safe", "blunder");
      if (me.is_blunder) {
        secretEl.classList.add("blunder");
        secretEl.textContent = `Only you see this: YOU ARE THE LIAR (${me.move_san} — ${me.blunder_reason})`;
      } else {
        secretEl.classList.add("safe");
        secretEl.textContent = `Only you see this: YOU ARE SAFE (${me.move_san})`;
      }
    } else {
      secretEl.classList.add("hidden");
    }

    const actionKey = JSON.stringify({
      p: state.phase, t: state.turn_num, m: state.mode, ts: state.turn_seconds, dof: state.dof,
      c: me ? me.confess_choice : null, bl: me ? me.is_blunder : null,
      to: me ? me.timed_out : null, al: me ? me.alive : null,
      vt: me ? me.vote_target : null, ba: me ? me.bait_armed : null, bleft: me ? me.bait_left : 0,
      ap: state.active_pull, ls: state.last_shot, pp: state.pull_paused,
      rr: state.resolve_ready, pw: state.played_white_san, pb: state.played_black_san,
      bm: state.best_move_san, br: state.board_reset_msg, ih: state.is_host,
      bc: state.blunder_cp, cs: state.clean_streak,
      ca: me ? me.is_cards_active : false, cld: state.cards_last_drop,
      cmc: state.cards_must_call, cfr: state.cards_flip_result,
      sel: [...selectedCardIds], cbt: cardsBaitToggle, hlen: state.my_hand.length,
      snk: state.cards_sneaked,
    });
    if (actionKey === lastActionKey) return;
    lastActionKey = actionKey;

    const body = $("action-body");
    body.innerHTML = "";

    if (state.phase === "thinking") {
      if (me && !me.alive) {
        body.innerHTML = `<p class="move-recap">You are a ghost. Click <strong>Haunt</strong> on a living player below to speed up their clock.</p>`;
      } else {
        const pawns = ((state.blunder_cp || 300) / 100).toFixed(1).replace(/\.0$/, "");
        const tightNote = state.clean_streak > 0 ? " <strong>(Tightened after clean turns!)</strong>" : "";
        const extra = state.mode === "path_a"
          ? (state.players.filter((x) => x.alive).length === 2
            ? " Final 2: only the gap between your moves is shown — faster player gets Double or Fold."
            : " If nobody blunders, the weakest move is picked as the liar.")
          : "";
        const snapTxt = state.turn_seconds === 0 ? " No timer — take your time." : " Half locked in drops clocks to <strong>6s</strong>.";
        body.innerHTML = `<p class="move-recap">Blunder line: <strong>${pawns}+ pawns</strong> (or mate).${tightNote}${extra}${snapTxt}</p>`;
      }
      return;
    }


    if (state.phase === "evaluating") {
      body.innerHTML = `<p class="move-recap">${state.mode === "cards" ? "Picking 8 safe & 12 blunder moves from this board…" : "Comparing every locked move against the engine…"}</p>`;
      return;
    }


    // --- Path A: Group Vote ---
    if (state.phase === "vote") {
      if (me && me.alive && !me.timed_out) {
        if (!me.is_blunder && (me.bait_left > 0 || me.bait_armed)) {
          const bBtn = document.createElement("button");
          bBtn.type = "button";
          bBtn.className = me.bait_armed ? "btn btn-primary btn-full btn-sm" : "btn btn-secondary btn-full btn-sm";
          bBtn.style.marginBottom = "10px";
          bBtn.disabled = me.bait_armed;
          bBtn.textContent = me.bait_armed
            ? "Bait Trap ARMED — act suspicious! (If voted, everyone else pulls)"
            : "Arm Bait Trap (1 left) — if voted out, everyone else pulls 1";
          bBtn.addEventListener("click", () => sendAction("/api/bait", {}));
          body.appendChild(bBtn);
        }
        const p = document.createElement("p");
        p.className = "move-recap";
        if (me.vote_target) {
          const tName = state.players.find((x) => x.pid === me.vote_target)?.name || "suspect";
          p.innerHTML = `You pointed at <strong>${esc(tName)}</strong>. Waiting for everyone else…`;
        } else {
          p.innerHTML = `No confessing! Talk it out and click <strong>POINT</strong> on a suspect below. Liar caught = pulls once. Innocent = wrong voters pull once.`;
        }
        body.appendChild(p);
      } else {
        body.innerHTML = `<p class="move-recap">The living players are arguing and voting…</p>`;
      }
      return;
    }


    // --- Double or Fold (Final 2) ---
    if ((state.phase === "dof_first" || state.phase === "dof_second") && state.dof) {
      const d = state.dof;
      if (state.phase === "dof_first") {
        if (me && me.pid === d.faster_pid) {
          body.innerHTML = `<p class="move-recap">You locked in faster. Both moves are still hidden — reveal for 1 pull, or double to 2 pulls.</p>`;
          const row = document.createElement("div");
          row.className = "btn-row";
          row.innerHTML = `
            <button id="btn-dof-show" class="btn btn-secondary" type="button">SHOW (1 PULL)</button>
            <button id="btn-dof-double" class="btn btn-danger" type="button">DOUBLE (2 PULLS)</button>
          `;
          body.appendChild(row);
          $("btn-dof-show").addEventListener("click", () => sendAction("/api/dof", { choice: "show" }));
          $("btn-dof-double").addEventListener("click", () => sendAction("/api/dof", { choice: "double" }));
        } else {
          body.innerHTML = `<p class="move-recap"><strong>${esc(d.faster_name)}</strong> locked in faster. Waiting for them to choose SHOW (1) or DOUBLE (2)…</p>`;
        }
      } else {
        if (me && me.pid === d.slower_pid) {
          body.innerHTML = `<p class="move-recap">${esc(d.gap_text)} Call to reveal both moves for 2 pulls, or fold and take 1 pull now.</p>`;
          const row = document.createElement("div");
          row.className = "btn-row";
          row.innerHTML = `
            <button id="btn-dof-call" class="btn btn-danger" type="button">CALL (2 PULLS)</button>
            <button id="btn-dof-fold" class="btn btn-primary" type="button">FOLD (TAKE 1)</button>
          `;
          body.appendChild(row);
          $("btn-dof-call").addEventListener("click", () => sendAction("/api/dof", { choice: "call" }));
          $("btn-dof-fold").addEventListener("click", () => sendAction("/api/dof", { choice: "fold" }));
        } else {
          body.innerHTML = `<p class="move-recap">Waiting for <strong>${esc(d.slower_name)}</strong> to CALL (2 pulls) or FOLD (take 1)…</p>`;
        }
      }
      return;
    }

    // --- Path C: Move-Card Bluff ---
    if (state.phase === "cards_peek") {
      body.innerHTML = `<p class="move-recap">Hidden deck: <strong>${state.cards_deck_safe_n} safe</strong> &amp; <strong>${state.cards_deck_blunder_n} blunders</strong> (no labels). Hover or study your arrows before the first turn starts.</p>`;
      return;
    }


    if (state.phase === "cards_turn") {
      if (state.cards_last_drop) {
        const d = state.cards_last_drop;
        body.innerHTML += `<div class="pile-banner">On the table: <strong>${esc(d.name)}</strong> dropped <strong>${d.count} ${d.count === 1 ? "card" : "cards"}</strong> claiming <em>"ALL SAFE"</em>.</div>`;
      } else {
        body.innerHTML += `<div class="pile-banner">Deck: <strong>${state.cards_deck_safe_n} safe</strong> / <strong>${state.cards_deck_blunder_n} blunders</strong>. Table is empty — first drop!</div>`;
      }
      if (me && me.alive && me.is_cards_active) {
        const count = selectedCardIds.size;
        const canBait = !state.cards_must_call && me.bait_left > 0 && count >= 1 && (state.my_hand.length - count >= 1);
        if (!state.cards_must_call && me.bait_left > 0) {
          const bt = document.createElement("div");
          bt.className = "bait-toggle" + (cardsBaitToggle && canBait ? " armed" : "");
          bt.innerHTML = `<span><strong>Bait Token (${me.bait_left})</strong> — if called: safe = caller pulls 2, blunder = you pull 2</span><span>${cardsBaitToggle && canBait ? "ARMED" : (count === state.my_hand.length && count > 0 ? "Not on last card" : "Off")}</span>`;
          bt.addEventListener("click", () => {
            if (!canBait) return;
            cardsBaitToggle = !cardsBaitToggle;
            lastActionKey = "";
            renderActionPanel();
          });
          body.appendChild(bt);
        }
        const row = document.createElement("div");
        row.className = "btn-row";
        if (!state.cards_must_call) {
          const dropBtn = document.createElement("button");
          dropBtn.id = "btn-cards-drop";
          dropBtn.type = "button";
          dropBtn.className = "btn btn-primary";
          dropBtn.disabled = count < 1;
          dropBtn.textContent = count > 0 ? `Drop ${count} as "SAFE"` : `Select 1–${state.cards_max_drop} cards below`;
          dropBtn.addEventListener("click", () => {
            const ids = [...selectedCardIds];
            const arm = Boolean(cardsBaitToggle && canBait);
            selectedCardIds.clear();
            cardsBaitToggle = false;
            sendAction("/api/cards_play", { card_ids: ids, arm_bait: arm });
          });
          row.appendChild(dropBtn);
        }
        if (state.cards_last_drop && state.cards_last_drop.pid !== me.pid) {
          const callBtn = document.createElement("button");
          callBtn.id = "btn-cards-call";
          callBtn.type = "button";
          callBtn.className = "btn btn-danger";
          callBtn.textContent = `LIAR! (${state.cards_last_drop.name})`;
          callBtn.addEventListener("click", () => sendAction("/api/cards_call", {}));
          row.appendChild(callBtn);
        }
        body.appendChild(row);
      } else {
        const act = state.players.find((p) => p.is_cards_active);
        const note = document.createElement("p");
        note.className = "move-recap";
        note.innerHTML = me && !me.alive
          ? `Click <strong>Haunt</strong> on the active player below to speed up their clock (card answers stay hidden from ghosts).`
          : `Waiting for <strong>${esc(act ? act.name : "active player")}</strong>…`;
        body.appendChild(note);
      }
      return;
    }


    if (state.phase === "cards_flip" && state.cards_flip_result) {
      const fr = state.cards_flip_result;
      const list = fr.cards.map((c) => `
        <span class="flip-chip ${c.is_blunder ? "blunder" : "safe"}">
          ${esc(c.san)} · ${c.is_blunder ? "BLUNDER " + esc(c.drop_label) : "SAFE"}
        </span>
      `).join("");
      body.innerHTML = `
        <p class="move-recap"><strong>${esc(fr.caller_name)}</strong> flipped <strong>${esc(fr.dropper_name)}</strong>'s cards${fr.baited ? " <strong>(BAIT WAS ARMED!)</strong>" : ""}:</p>
        <div class="flip-list">${list}</div>
      `;
      return;
    }


    // --- Path B: Classic Confess & Accuse ---
    if (state.phase === "confess" && me && me.alive && !me.timed_out) {
      if (me.confess_choice) {
        body.innerHTML = `<p class="move-recap">Choice locked. Waiting on everyone else (prevents timing leaks)…</p>`;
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
      body.innerHTML = bellP && bellP.is_self
        ? `<p class="move-recap">You hold the <strong>Desk Bell</strong>. Click <strong>LIAR!</strong> on a suspect below. Right = they pull twice. Wrong or time up = you pull once.</p>`
        : `<p class="move-recap"><strong>${esc(bellP ? bellP.name : "Judge")}</strong> holds the bell. Check piece types and plead your case on voice.</p>`;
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
          const gLabel = ap.gun === "fresh" ? "fresh 1-in-6 cylinder" : (ap.gun === "personal" ? "your personal revolver" : "shared revolver");
          sub.textContent = `${ap.reason} — ${gLabel}.`;
          body.appendChild(sub);
        } else {
          body.innerHTML = `<p class="move-recap"><strong>${esc(ap.name)}</strong> is pulling the trigger${pullsTxt} (${esc(ap.reason)}).</p>`;
        }
      }
      return;
    }


    if (state.phase === "resolve") {
      let html = "";
      if (state.board_reset_msg) html += `<p class="reset-note">${esc(state.board_reset_msg)}</p>`;
      if (state.mode === "cards" && state.cards_sneaked && state.cards_sneaked.length) {
        html += `<p class="reset-note">Blunders that sneaked past earlier: ${esc(state.cards_sneaked.join(", "))}</p>`;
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
        btn.textContent = state.mode === "cards" ? "Deal Next Hand Now" : "Next Turn Now";
        btn.addEventListener("click", () => sendAction("/api/next", {}));
        body.appendChild(btn);
      }
      return;
    }


    if (state.phase === "gameover") {
      const topGhost = [...state.players].sort((a, b) => b.haunt_kills - a.haunt_kills)[0];
      let html = `<p class="move-recap">Finished in <strong>${state.turn_num}</strong> ${state.turn_num === 1 ? "round" : "rounds"}.`;
      if (topGhost && topGhost.haunt_kills > 0) {
        html += ` Most ghost assists: <strong>${esc(topGhost.name)} (${topGhost.haunt_kills})</strong>.`;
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
    const isCards = state.mode === "cards";
    $("seats-hint").textContent = amGhost && (state.phase === "thinking" || state.phase === "cards_turn")
      ? "Click Haunt to speed up a clock"
      : "";

    const key = JSON.stringify({
      p: state.phase, t: state.turn_num, m: state.mode,
      ps: state.players.map((x) => [
        x.pid, x.alive, x.locked, x.timed_out, x.piece_type, x.move_san,
        x.is_blunder, x.confessed, x.voted, x.can_vote, x.votes_received,
        x.bait_left, x.bait_armed, x.haunted_by, x.haunt_kills, x.has_bell,
        x.can_accuse, x.slam_shield_ms > 0, x.haunt_target, x.killed_by_ghosts,
        x.hand_count, x.hand_safe, x.is_cards_active, x.personal_rem,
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
      if (p.has_bell || p.is_cards_active) li.classList.add("has-bell");
      if (p.is_blunder === true) li.classList.add("was-blunder");
      if (p.is_blunder === false && (state.phase === "resolve" || state.phase === "gameover" || p.is_self)) {
        li.classList.add("was-safe");
      }

      const metaBits = [];
      if (isCards) {
        if (p.alive) {
          metaBits.push(p.hand_safe ? "Empty hand (safe)" : `${p.hand_count} ${p.hand_count === 1 ? "card" : "cards"}`);
          metaBits.push(`Gun ${p.personal_live}/${p.personal_rem}`);
        } else if (p.killed_by_ghosts && p.killed_by_ghosts.length) {
          metaBits.push(`Haunted by ${p.killed_by_ghosts.join(", ")}`);
        } else {
          metaBits.push("Ghost");
        }
      } else if (state.phase === "thinking") {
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
          if (p.timed_out) metaBits.push("Timed out");
          else if (p.locked_clock_ms !== null && p.locked_clock_ms !== undefined) {
            metaBits.push(`${p.piece_type} · ${(p.locked_clock_ms / 1000).toFixed(1)}s left`);
          } else {
            metaBits.push(p.piece_type);
          }
        } else if (state.phase === "dof_first" || state.phase === "dof_second") {
          if (p.alive) metaBits.push(state.dof && state.dof.faster_pid === p.pid ? "Hidden move (faster)" : "Hidden move");
        } else if (!p.alive && p.killed_by_ghosts && p.killed_by_ghosts.length) {
          metaBits.push(`Haunted by ${p.killed_by_ghosts.join(", ")}`);
        }
      }
      if (p.confessed) metaBits.push("Confessed");
      if (p.votes_received && p.votes_received.length) metaBits.push(`Pointed at by: ${p.votes_received.join(", ")}`);
      if (p.haunt_kills > 0) metaBits.push(`Ghost assists: ${p.haunt_kills}`);

      const badges = [];
      if (p.is_self) badges.push(`<span class="label-small">you</span>`);
      if (p.has_bell) badges.push(`<span class="pill bell">Bell</span>`);
      if (p.is_cards_active && state.phase === "cards_turn") badges.push(`<span class="pill bell">Turn</span>`);
      if (p.alive && (state.mode === "path_a" || state.mode === "cards") && p.bait_left > 0) {
        badges.push(`<span class="pill">Bait</span>`);
      }
      if (p.bait_armed) badges.push(`<span class="pill bell">Bait Armed</span>`);
      if (!p.alive) badges.push(`<span class="pill dead">Ghost</span>`);
      else if (state.phase === "thinking" && p.locked) badges.push(`<span class="pill locked">${p.timed_out ? "Out of time" : "Ready"}</span>`);
      else if (state.phase === "vote" && p.voted) badges.push(`<span class="pill locked">Voted</span>`);
      if (p.is_blunder === true && (state.phase === "resolve" || state.phase === "gameover" || p.is_self)) {
        badges.push(`<span class="pill blunder">${state.effective_mode === "dof" ? "Worse" : "Liar"}</span>`);
      } else if (p.is_blunder === false && (state.phase === "resolve" || state.phase === "gameover")) {
        badges.push(`<span class="pill safe">${state.effective_mode === "dof" ? "Better" : "Safe"}</span>`);
      }

      const showGhostWeight = p.alive && p.haunted_by.length && (state.phase === "thinking" || (state.phase === "cards_turn" && p.is_cards_active));
      const ghostsHtml = showGhostWeight
        ? `<div class="seat-ghosts">Ghost weight (${p.clock_rate.toFixed(2)}×): ${esc(p.haunted_by.join(", "))}</div>`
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
      } else if (p.can_vote) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-danger btn-sm";
        btn.textContent = "POINT";
        btn.addEventListener("click", () => sendAction("/api/vote", { target_pid: p.pid }));
        right.appendChild(btn);
      } else if (amGhost && ((state.phase === "thinking" && p.alive && !p.locked) || (state.phase === "cards_turn" && p.is_cards_active))) {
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
    $("top-turn").textContent = `${state.mode === "cards" ? "Hand" : "Turn"} ${state.turn_num}`;
    $("top-mode").textContent = state.effective_mode === "dof" ? "Double or Fold" : (MODE_LABELS[state.mode] || state.mode);
    $("top-engine").textContent = state.engine === "stockfish" ? "Stockfish" : "Basic local engine";
    $("btn-to-lobby").classList.toggle("hidden", !state.is_host);

    const me = myPlayer();
    const caption = $("board-caption");
    if (!me) caption.textContent = "";
    else if (!me.alive) caption.textContent = "You are a ghost — click Haunt on a living player to speed up their clock.";
    else if (state.mode === "cards") {
      if (state.phase === "cards_peek") caption.textContent = "Board stays frozen until someone pulls the trigger. Study your colored arrows.";
      else if (state.phase === "cards_turn" && me.is_cards_active) caption.textContent = state.cards_must_call ? "Last hand left — you must call LIAR!" : "Click 1–" + state.cards_max_drop + " move cards above to drop face down, or call LIAR!";
      else if (state.phase === "cards_flip") caption.textContent = "Green arrows are safe moves. Red arrows are blunders.";
      else caption.textContent = "Shared board (White vs. Computer). Hover a card to highlight its arrow.";
    }
    else if (state.phase === "thinking" && !me.locked) caption.textContent = "You play White. Click a piece, then a highlighted square to lock in.";
    else if (state.phase === "thinking" && me.locked) caption.textContent = me.timed_out ? "You ran out of time." : `Locked in ${me.move_san || "your move"}. Waiting on the table…`;
    else caption.textContent = "Shared board (White vs. Computer).";

    renderBoard();
    renderHandTray();
    renderArrows();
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

    const onSimClock = me && me.alive && state.phase === "thinking";
    const onCardsClock = state.mode === "cards" && state.phase === "cards_turn";
    const activeCardsP = onCardsClock ? state.players.find((p) => p.is_cards_active) : null;

    const untimed = state.turn_seconds === 0;
    if (onSimClock && untimed) {
      $("clock-digits").textContent = "∞";
      $("clock-label").textContent = me.locked ? "Locked" : "No timer";
      strip.classList.remove("haunted", "urgent", "dead");
      strip.classList.toggle("locked", me.locked);
      $("clock-rate").classList.add("hidden");
      $("ghost-warning").classList.add("hidden");
      $("btn-slam").classList.add("hidden");
      $("lock-status").textContent = me.locked ? `Locked ${me.move_san || ""}` : "";
      lastTickWhole = -1;
    } else if (onSimClock) {
      const rem = me.locked ? (me.locked_clock_ms ?? me.clock_ms) : Math.max(0, me.clock_ms - elapsed * me.clock_rate);
      $("clock-digits").textContent = (rem / 1000).toFixed(1);
      $("clock-label").textContent = me.locked ? "Locked" : "Your clock";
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
        if (step !== lastTickWhole) { lastTickWhole = step; SFX.tick(haunted); }
      } else lastTickWhole = -1;
    } else if (onCardsClock && activeCardsP && untimed) {
      const isMine = activeCardsP.is_self;
      $("clock-label").textContent = isMine ? "Your turn" : `${activeCardsP.name}'s turn`;
      $("clock-digits").textContent = "∞";
      strip.classList.remove("haunted", "locked", "urgent", "dead");
      $("clock-rate").classList.add("hidden");
      $("ghost-warning").classList.add("hidden");
      $("btn-slam").classList.add("hidden");
      $("lock-status").textContent = isMine ? (state.cards_must_call ? "Must call LIAR!" : "No timer") : "";
      lastTickWhole = -1;
    } else if (onCardsClock && activeCardsP) {
      const rem = Math.max(0, activeCardsP.clock_ms - elapsed * activeCardsP.clock_rate);
      const isMine = activeCardsP.is_self;
      $("clock-label").textContent = isMine ? "Your turn clock" : `${activeCardsP.name}'s clock`;
      $("clock-digits").textContent = (rem / 1000).toFixed(1);
      const haunted = activeCardsP.haunted_by.length > 0;
      strip.classList.toggle("haunted", haunted);
      strip.classList.remove("locked", "dead");
      strip.classList.toggle("urgent", isMine && rem <= 4000);
      $("clock-rate").classList.toggle("hidden", !haunted);
      if (haunted) $("clock-rate").textContent = `${activeCardsP.clock_rate.toFixed(2)}×`;
      $("ghost-warning").classList.toggle("hidden", !haunted);
      if (haunted) $("ghost-warning").textContent = `${activeCardsP.haunted_by.join(", ")} haunting`;
      $("btn-slam").classList.toggle("hidden", !(isMine && haunted && !me.slam_used));
      $("lock-status").textContent = isMine ? (state.cards_must_call ? "Must call LIAR!" : "Your turn") : "";
      if (isMine && rem <= 4000 && rem > 0) {
        const step = Math.ceil(rem / (haunted ? 500 : 1000));
        if (step !== lastTickWhole) { lastTickWhole = step; SFX.tick(haunted); }
      } else lastTickWhole = -1;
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
      $("clock-label").textContent = "Clock";
      $("clock-digits").textContent = "—";
      strip.classList.remove("haunted", "locked", "urgent", "dead");
      $("clock-rate").classList.add("hidden");
      $("ghost-warning").classList.add("hidden");
      $("btn-slam").classList.add("hidden");
      $("lock-status").textContent = "";
    }

    const pt = $("phase-timer");
    const timedPhases = untimed
      ? ["cards_peek", "cards_flip", "resolve"]
      : ["confess", "accuse", "vote", "dof_first", "dof_second", "cards_peek", "cards_flip", "pull", "resolve"];
    if (timedPhases.includes(state.phase) && !state.pull_paused && state.phase_left_ms > 0) {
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
      if (state.turn_num !== prevTurn || state.phase === "cards_flip") {
        selectedCardIds.clear();
        hoveredCardId = null;
        cardsBaitToggle = false;
      }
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


    $("screen-home").classList.add("hidden");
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
      if (/not found/i.test(e.message)) { leaveLocal("That room closed."); return; }
    }
    pollTimer = setTimeout(pollOnce, state && state.phase === "lobby" ? 900 : 280);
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
    lastHandKey = "";
    lastArrowKey = "";
    selectedCardIds.clear();
    hoveredCardId = null;
    cardsBaitToggle = false;
    $("screen-home").classList.remove("hidden");
    $("screen-lobby").classList.add("hidden");
    $("screen-game").classList.add("hidden");
    $("home-error").textContent = msg;
  }

  async function leaveRoom() {
    if (roomCode && playerId) api("/api/leave", { room: roomCode, pid: playerId }).catch(() => {});
    leaveLocal("");
  }

  // --- Wire UI ---
  initBoard();
  const urlCode = new URLSearchParams(window.location.search).get("room");
  if (urlCode) {
    const cleanUrl = urlCode.trim().toUpperCase();
    $("input-code").value = cleanUrl;
    if (roomCode && roomCode !== cleanUrl) {
      roomCode = ""; playerId = "";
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
    } catch (e) { $("home-error").textContent = e.message; }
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
    } catch (e) { $("home-error").textContent = e.message; }
  });

  $("input-code").addEventListener("keydown", (e) => { if (e.key === "Enter") $("btn-join").click(); });

  $("btn-copy-link").addEventListener("click", async () => {
    const url = `${window.location.origin}/?room=${encodeURIComponent(roomCode)}`;
    try {
      await navigator.clipboard.writeText(url);
      $("btn-copy-link").textContent = "Copied!";
      setTimeout(() => { $("btn-copy-link").textContent = "Copy Invite Link"; }, 1400);
    } catch { prompt("Copy this invite link:", url); }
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

  if (roomCode && playerId) startPolling();
  requestAnimationFrame(function loop(now) { updateClocks(now); requestAnimationFrame(loop); });
})();
