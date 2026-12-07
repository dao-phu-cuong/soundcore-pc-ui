/* Soundcore PC — 1:1 Soundcore Android CH Play Interactive Controller */

const EQ_PRESETS_VI = {
  SoundcoreSignature: "Đặc trưng của Anker",
  Acoustic: "Âm thanh tự nhiên",
  BassBooster: "Tăng âm trầm",
  BassReducer: "Giảm âm trầm",
  Classical: "Cổ điển",
  Podcast: "Podcast",
  Dance: "Nhạc nhảy (Dance)",
  Deep: "Trầm sâu (Deep)",
  Electronic: "Điện tử (EDM)",
  Flat: "Phẳng (Flat)",
  HipHop: "Hip-Hop",
  Jazz: "Jazz",
  Latin: "Latin",
  Lounge: "Thư giãn (Lounge)",
  Piano: "Piano",
  Pop: "Pop",
  RnB: "R&B",
  Rock: "Rock",
  SmallSpeakers: "Loa nhỏ",
  SpokenWord: "Lời nói",
  TrebleBooster: "Tăng âm bổng",
  TrebleReducer: "Giảm âm bổng",
};

const ACTION_VI = {
  "": "Không có",
  VolumeUp: "Tăng âm lượng",
  VolumeDown: "Giảm âm lượng",
  PreviousSong: "Bài trước",
  NextSong: "Bài tiếp theo",
  AmbientSoundMode: "Âm thanh xung quanh",
  VoiceAssistant: "Trợ lý giọng nói",
  PlayPause: "Phát / Tạm dừng",
};

const SCENE_VI = {
  Transport: "Giao thông",
  Outdoor: "Ngoài trời",
  Indoor: "Trong nhà",
};

const ADAPTIVE_VI = {
  Weak: "Nhẹ",
  Moderate: "Trung bình",
  Strong: "Mạnh",
  VeryWeak: "Rất nhẹ",
  VeryStrong: "Rất mạnh",
};

const SPATIAL_VI = {
  Music: "Chế độ âm nhạc",
  Movie: "Chế độ phim ảnh",
  Gaming: "Chế độ chơi game",
};

const state = {
  screen: "home",
  devices: [],
  activeMac: null,
  deviceState: null,
  quickPresets: [],
  autostart: false,
  alwaysOnTop: false,
  hotkeysEnabled: true,
  touchSide: "left",
  fxExpanded: "preset", // 'spatial' | 'preset'
  eqDb: [0, 0, 0, 0, 0, 0, 0, 0],
  eqBandsHz: [100, 200, 400, 800, 1600, 3200, 6400, 12800],
  eqMinDb: -12,
  eqMaxDb: 13.4,
};

let toastTimer = null;
let eqSyncTimer = null;
let sliderSyncTimer = null;

const $ = (id) => document.getElementById(id);

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg, ms = 2200) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), ms);
}

function setSyncing(on, text = "Đang đồng bộ...") {
  const badge = $("syncBadge");
  badge.classList.toggle("hidden", !on);
  if (on) $("syncText").textContent = text;
  $("homeRefreshBtn").classList.toggle("spinning", on);
}

function navigate(screenName) {
  state.screen = screenName;
  document.querySelectorAll(".screen").forEach((s) => {
    s.classList.toggle("active", s.id === `screen-${screenName}`);
  });
  if (screenName === "devices") renderDevicesScreen();
  if (screenName === "sound-fx") renderSoundFxScreen();
  if (screenName === "custom-eq") renderCustomEqScreen();
  if (screenName === "controls") renderControlsScreen();
  if (screenName === "settings") renderSettingsScreen();
}

function shortModelName(dev) {
  if (!dev) return "R60i NC";
  if (dev.model === "SoundcoreD1202C") return "R60i NC";
  if (dev.model === "SoundcoreA3959") return "R50i NC";
  return (dev.displayName || "Soundcore").replace(/^Soundcore\s+/i, "");
}

function heroImageForModel(modelId) {
  if (modelId === "SoundcoreA3959") return "assets/r50i_hero.png";
  return "assets/r60i_hero.png";
}

function activeDeviceObj() {
  return state.devices.find((d) => d.mac === state.activeMac) || state.devices[0] || null;
}

function api() {
  return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
}

async function callApi(method, ...args) {
  const bridge = api();
  if (!bridge || typeof bridge[method] !== "function") {
    throw new Error("Cầu nối nền chưa sẵn sàng.");
  }
  return await bridge[method](...args);
}

window.__soundcoreExternalState = function (payload) {
  if (payload && payload.ok) {
    state.deviceState = payload;
    syncEqFromState();
    renderAllVisible();
    showToast("Đã đồng bộ từ khay hệ thống");
  }
};

window.__soundcorePinChanged = function (enabled) {
  state.alwaysOnTop = Boolean(enabled);
  syncPinVisuals();
};

function syncPinVisuals() {
  const btn = $("homePinBtn");
  if (btn) btn.classList.toggle("pinned", state.alwaysOnTop);
  const sw = $("setPinSwitch");
  if (sw) sw.checked = state.alwaysOnTop;
}

/* ===== BOOT ===== */
async function boot() {
  bindStaticEvents();
  buildCustomEqSliders();
  setSyncing(true, "Đang kết nối...");

  try {
    const init = await callApi("get_initial_state");
    state.autostart = Boolean(init.autostart);
    state.alwaysOnTop = Boolean(init.alwaysOnTop);
    state.hotkeysEnabled = init.hotkeysEnabled !== false;
    syncPinVisuals();
    state.quickPresets = init.quickPresets || [];
    state.devices = init.devices || [];
    state.activeMac = init.activeMac || (state.devices[0] ? state.devices[0].mac : null);

    if (init.deviceState) {
      handleDeviceResponse(init.deviceState);
      navigate("home");
    } else {
      navigate("devices");
    }
  } catch (err) {
    showOffline(String(err));
  } finally {
    setSyncing(false);
  }
}

function showOffline(msg) {
  $("offlineCard").classList.remove("hidden");
  $("offlineMsg").textContent = msg || "Hãy lấy tai nghe ra khỏi hộp sạc và kết nối trong Bluetooth Windows.";
}

function hideOffline() {
  $("offlineCard").classList.add("hidden");
}

function syncEqFromState() {
  const ds = state.deviceState;
  if (!ds || !ds.ok) return;
  const eqSpec = (ds.schema && ds.schema.volumeAdjustments && ds.schema.volumeAdjustments.setting) || {};
  const fd = eqSpec.fractionDigits ?? 1;
  const scale = Math.pow(10, fd);
  state.eqBandsHz = eqSpec.bandHz || [100, 200, 400, 800, 1600, 3200, 6400, 12800];
  state.eqMinDb = (eqSpec.min ?? -120) / scale;
  state.eqMaxDb = (eqSpec.max ?? 134) / scale;
  state.eqDb = Array.isArray(ds.eqDb) && ds.eqDb.length === state.eqBandsHz.length
    ? ds.eqDb.slice()
    : state.eqBandsHz.map(() => 0);

  const vals = ds.values || {};
  if (vals.spatialAudio) {
    state.fxExpanded = "spatial";
  } else {
    state.fxExpanded = "preset";
  }
}

function handleDeviceResponse(res) {
  if (!res) return;
  if (!res.ok) {
    state.deviceState = res;
    renderHomeHeaderIdentity();
    showOffline(res.error);
    return;
  }
  hideOffline();
  state.deviceState = res;
  syncEqFromState();
  renderAllVisible();
}

function renderAllVisible() {
  renderHomeScreen();
  if (state.screen === "devices") renderDevicesScreen();
  if (state.screen === "sound-fx") renderSoundFxScreen();
  if (state.screen === "custom-eq") renderCustomEqScreen();
  if (state.screen === "controls") renderControlsScreen();
  if (state.screen === "settings") renderSettingsScreen();
}

/* ===== SCREEN 1: MY DEVICES ===== */
function renderDevicesScreen() {
  const list = $("deviceCardsList");
  list.innerHTML = "";
  if (!state.devices.length) {
    list.innerHTML = `<div class="sc-card" style="text-align:center;color:#8E9297">Chưa tìm thấy tai nghe Soundcore nào ghép đôi trên Windows.</div>`;
    return;
  }

  for (const dev of state.devices) {
    const isConnected = (state.activeMac === dev.mac && state.deviceState && state.deviceState.ok) || Boolean(dev.btConnected);
    const btn = document.createElement("button");
    btn.className = "device-card";
    btn.innerHTML = `
      <img class="device-card-thumb" src="${heroImageForModel(dev.model)}" alt="${escapeHtml(shortModelName(dev))}" />
      <div class="device-card-info">
        <div class="device-card-name">${escapeHtml(shortModelName(dev))}</div>
        <div class="device-card-status ${isConnected ? "online" : ""}">
          ${isConnected ? "Đã kết nối" : "Không kết nối"}
        </div>
      </div>
    `;
    btn.addEventListener("click", async () => {
      state.activeMac = dev.mac;
      navigate("home");
      renderHomeHeaderIdentity();
      setSyncing(true, `Đang kết nối ${shortModelName(dev)}...`);
      try {
        const res = await callApi("select_device", dev.mac);
        handleDeviceResponse(res);
      } finally {
        setSyncing(false);
      }
    });
    list.appendChild(btn);
  }
}

/* ===== SCREEN 2: HOME ===== */
function renderHomeHeaderIdentity() {
  const dev = activeDeviceObj();
  $("homeModelName").textContent = shortModelName(dev);
  $("homeHeroImg").src = heroImageForModel(dev ? dev.model : "SoundcoreD1202C");
}

function setBatBar(textId, barId, pct, charging) {
  if (pct === null || pct === undefined) {
    $(textId).textContent = "--%";
    $(barId).style.width = "0%";
    $(barId).classList.remove("low");
    return;
  }
  $(textId).textContent = `${pct}%${charging ? "⚡" : ""}`;
  $(barId).style.width = `${pct}%`;
  $(barId).classList.toggle("low", pct <= 20);
}

function renderHomeScreen() {
  renderHomeHeaderIdentity();
  const ds = state.deviceState;
  if (!ds || !ds.ok) return;

  const vals = ds.values || {};
  const caps = ds.capabilities || {};
  const bat = ds.battery || {};

  // Battery
  setBatBar("batLeftText", "batLeftBar", bat.left, bat.chargingLeft);
  setBatBar("batRightText", "batRightBar", bat.right, bat.chargingRight);
  $("batCaseUnit").classList.toggle("hidden", !bat.hasCase);
  if (bat.hasCase) {
    setBatBar("batCaseText", "batCaseBar", bat.case, false);
  }

  // Ambient Sound 3 Circles
  const amb = vals.ambientSoundMode || "NoiseCanceling";
  document.querySelectorAll("#ambientCircles .anc-circle-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === amb);
  });

  $("ancInnerRows").classList.toggle("hidden", amb !== "NoiseCanceling");
  $("transparencyInnerRows").classList.toggle("hidden", amb !== "Transparency");
  $("normalInnerRows").classList.toggle("hidden", amb !== "Normal");

  // ANC Mode Summary Text
  const ncMode = vals.noiseCancelingMode || "Manual";
  if (ncMode === "Manual") {
    $("ncModeSummaryText").textContent = `Chế độ thủ công Lv(${vals.manualNoiseCanceling ?? 5})`;
  } else if (ncMode === "Adaptive") {
    const lv = ADAPTIVE_VI[vals.adaptiveNoiseCanceling] || vals.adaptiveNoiseCanceling || "Tự động";
    $("ncModeSummaryText").textContent = `Chống ồn thích ứng (${lv})`;
  } else {
    const sc = SCENE_VI[vals.multiSceneNoiseCanceling] || "Giao thông";
    $("ncModeSummaryText").textContent = `Đa bối cảnh · ${sc}`;
  }

  $("rtAdaptiveInnerRow").classList.toggle("hidden", !caps.realTimeAdaptive);
  if (caps.realTimeAdaptive) {
    $("rtAdaptiveSwitch").checked = Boolean(vals.realTimeAdaptiveNoiseCanceling);
  }
  $("windNoiseInnerRow").classList.toggle("hidden", !caps.windNoise);
  $("windNoiseSwitch").checked = Boolean(vals.windNoiseSuppression);

  // Transparency Rows
  $("openTransModeSheetBtn").classList.toggle("hidden", !caps.transparencyMode);
  $("transSimpleNoteRow").classList.toggle("hidden", caps.transparencyMode);
  if (caps.transparencyMode) {
    $("transModeSummaryText").textContent =
      vals.transparencyMode === "VocalMode" ? "Chế độ giọng nói" : "Hoàn toàn trong suốt";
  }

  // Sound Effects Subtitle
  if (caps.spatialAudio && vals.spatialAudio) {
    $("homeSoundFxSub").textContent = SPATIAL_VI[vals.spatialAudioMode] || "Âm thanh không gian";
  } else if (caps.surroundSound && vals.surroundSound) {
    $("homeSoundFxSub").textContent = "Âm thanh vòm 3D";
  } else if (vals.customEqualizerProfile) {
    $("homeSoundFxSub").textContent = `EQ cá nhân: ${vals.customEqualizerProfile}`;
  } else if (vals.presetEqualizerProfile) {
    $("homeSoundFxSub").textContent = EQ_PRESETS_VI[vals.presetEqualizerProfile] || vals.presetEqualizerProfile;
  } else {
    $("homeSoundFxSub").textContent = "EQ tùy chỉnh";
  }
}

/* ===== SCREEN 3: HIỆU ỨNG ÂM THANH ===== */
function renderSoundFxScreen() {
  const ds = state.deviceState;
  if (!ds || !ds.ok) return;
  const vals = ds.values || {};
  const caps = ds.capabilities || {};

  const spatialOn = caps.spatialAudio ? Boolean(vals.spatialAudio) : Boolean(vals.surroundSound);
  const hasSpatial = caps.spatialAudio || caps.surroundSound;
  $("fxSpatialCard").classList.toggle("hidden", !hasSpatial);
  $("fxSpatialTitle").textContent = caps.spatialAudio ? "Âm thanh không gian" : "Âm thanh vòm 3D";
  $("fxSpatialRadio").classList.toggle("checked", spatialOn);

  const showSpatialTiles = caps.spatialAudio && spatialOn;
  $("fxSpatialTiles").classList.toggle("hidden", !showSpatialTiles);
  if (caps.spatialAudio) {
    const smode = vals.spatialAudioMode || "Music";
    document.querySelectorAll("#fxSpatialTiles .spatial-tile").forEach((t) => {
      t.classList.toggle("active", t.dataset.spatial === smode);
    });
  }

  const activePreset = vals.presetEqualizerProfile || "";
  const activeCustom = vals.customEqualizerProfile || "";
  const isPresetActive = !spatialOn && Boolean(activePreset);
  const isCustomActive = !spatialOn && !activePreset;

  $("fxPresetRadio").classList.toggle("checked", isPresetActive);
  $("fxCustomRadio").classList.toggle("checked", isCustomActive);

  $("fxPresetCollapsedSub").textContent = EQ_PRESETS_VI[activePreset] || "Đặc trưng của Anker";
  $("fxCustomEqSub").textContent = activeCustom ? `Hồ sơ: ${activeCustom}` : "Tùy chỉnh";

  // Match Screenshots #4 and #5: expand Default Presets card when Spatial is off (or user tapped it)
  const expandPreset = !showSpatialTiles || state.fxExpanded === "preset";
  $("fxPresetExpanded").classList.toggle("hidden", !expandPreset);
  $("fxPresetCollapsedSub").classList.toggle("hidden", expandPreset);

  document.querySelectorAll("#fxPresetPills .eq-pill-btn[data-preset]").forEach((b) => {
    b.classList.toggle("active", b.dataset.preset === activePreset);
  });

  renderMiniEqCurve();
}

function buildSmoothPath(pts) {
  let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[Math.min(pts.length - 1, i + 2)];
    const c1x = p1.x + (p2.x - p0.x) / 6;
    const c1y = p1.y + (p2.y - p0.y) / 6;
    const c2x = p2.x - (p3.x - p1.x) / 6;
    const c2y = p2.y - (p3.y - p1.y) / 6;
    d += ` C ${c1x.toFixed(1)} ${c1y.toFixed(1)}, ${c2x.toFixed(1)} ${c2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
  }
  return d;
}

function renderMiniEqCurve() {
  const n = state.eqDb.length;
  const step = n > 1 ? 360 / (n - 1) : 0;
  const pts = state.eqDb.map((db, i) => {
    const clamped = Math.max(-12, Math.min(13.4, db));
    const norm = (13.4 - clamped) / 25.4;
    return { x: i * step, y: 12 + norm * 70 };
  });
  const line = buildSmoothPath(pts);
  $("miniEqLine").setAttribute("d", line);
  $("miniEqArea").setAttribute("d", `${line} L 360 90 L 0 90 Z`);
}

/* ===== SCREEN 3B: CUSTOM 8-BAND EQ ===== */
function formatHz(hz) {
  return hz >= 1000 ? `${(hz / 1000).toFixed(hz % 1000 === 0 ? 0 : 1)}k` : `${hz}`;
}

function buildCustomEqSliders() {
  const wrap = $("eqSliders8");
  wrap.innerHTML = "";
  state.eqBandsHz.forEach((hz, idx) => {
    const col = document.createElement("div");
    col.className = "eq-col";
    col.innerHTML = `
      <span class="eq-col-db" id="ceqDb_${idx}">0.0</span>
      <div class="eq-col-wrap">
        <input type="range" class="eq-vrange" id="ceqSl_${idx}" min="-12" max="13.4" step="0.2" value="0" />
      </div>
      <span class="eq-col-hz">${formatHz(hz)}</span>
    `;
    wrap.appendChild(col);
    const input = col.querySelector("input");
    input.addEventListener("input", () => {
      state.eqDb[idx] = parseFloat(input.value);
      updateCustomEqVisuals(idx);
      scheduleEqCommit();
    });
  });
}

function renderCustomEqScreen() {
  updateCustomEqVisuals();
  const wrap = $("customProfilesWrap");
  wrap.innerHTML = "";
  const ds = state.deviceState;
  const opts =
    (ds && ds.schema && ds.schema.customEqualizerProfile && ds.schema.customEqualizerProfile.setting && ds.schema.customEqualizerProfile.setting.options) ||
    [];
  const active = (ds && ds.values && ds.values.customEqualizerProfile) || "";

  if (!opts.length) {
    wrap.innerHTML = `<span class="inner-val">Chưa có hồ sơ EQ cá nhân nào.</span>`;
    return;
  }
  for (const name of opts) {
    const btn = document.createElement("button");
    btn.className = "profile-chip" + (active === name ? " active" : "");
    btn.innerHTML = `<span>${escapeHtml(name)}</span>`;
    btn.addEventListener("click", () => {
      commitSettings({ customEqualizerProfile: { op: "select", name } }, `Đã chọn EQ: ${name}`);
    });
    const x = document.createElement("span");
    x.className = "chip-x";
    x.textContent = "×";
    x.addEventListener("click", (e) => {
      e.stopPropagation();
      commitSettings({ customEqualizerProfile: { op: "remove", name } }, `Đã xóa hồ sơ ${name}`, true);
    });
    btn.appendChild(x);
    wrap.appendChild(btn);
  }
}

function updateCustomEqVisuals(skipIdx = -1) {
  state.eqDb.forEach((db, i) => {
    const t = $(`ceqDb_${i}`);
    if (t) t.textContent = `${db > 0 ? "+" : ""}${db.toFixed(1)}`;
    if (i !== skipIdx) {
      const s = $(`ceqSl_${i}`);
      if (s) {
        s.min = state.eqMinDb;
        s.max = state.eqMaxDb;
        s.value = db;
      }
    }
  });
  renderFullEqSvg();
}

function renderFullEqSvg() {
  const n = state.eqDb.length;
  const x0 = 36;
  const x1 = 350;
  const step = n > 1 ? (x1 - x0) / (n - 1) : 0;
  const pts = state.eqDb.map((db, i) => {
    const clamped = Math.max(-12, Math.min(13.4, db));
    const norm = (13.4 - clamped) / 25.4;
    return { x: x0 + i * step, y: 14 + norm * 126 };
  });
  const line = buildSmoothPath(pts);
  $("fullEqLine").setAttribute("d", line);
  $("fullEqArea").setAttribute("d", `${line} L ${x1} 146 L ${x0} 146 Z`);

  const g = $("fullEqHandles");
  g.innerHTML = "";
  pts.forEach((p, idx) => {
    const glow = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    glow.setAttribute("cx", p.x.toFixed(1));
    glow.setAttribute("cy", p.y.toFixed(1));
    glow.setAttribute("r", "11");
    glow.setAttribute("class", "eq-node-glow");

    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot.setAttribute("cx", p.x.toFixed(1));
    dot.setAttribute("cy", p.y.toFixed(1));
    dot.setAttribute("r", "5");
    dot.setAttribute("class", "eq-node-dot");

    const onDown = (ev) => {
      ev.preventDefault();
      const svg = $("fullEqSvg");
      const onMove = (m) => {
        const rect = svg.getBoundingClientRect();
        const sy = ((m.clientY - rect.top) / rect.height) * 156;
        const norm = Math.max(0, Math.min(1, (sy - 14) / 126));
        state.eqDb[idx] = Math.round((13.4 - norm * 25.4) * 5) / 5;
        updateCustomEqVisuals();
      };
      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        scheduleEqCommit(140);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    };
    glow.addEventListener("pointerdown", onDown);
    dot.addEventListener("pointerdown", onDown);
    g.appendChild(glow);
    g.appendChild(dot);
  });
}

function scheduleEqCommit(ms = 340) {
  clearTimeout(eqSyncTimer);
  eqSyncTimer = setTimeout(() => {
    commitSettings({ volumeAdjustments: state.eqDb.slice() }, "Đã cập nhật EQ lên tai nghe");
  }, ms);
}

/* ===== SCREEN 4: ĐIỀU KHIỂN CẢM ỨNG (Screenshot #6) ===== */
function renderControlsScreen() {
  const side = state.touchSide;
  $("touchBudsImg").src = side === "left" ? "assets/r60i_touch_left.png" : "assets/r60i_touch_right.png";
  document.querySelectorAll("#lrSegment .lr-seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.side === side);
  });

  const ds = state.deviceState;
  const vals = (ds && ds.values) || {};
  const schema = (ds && ds.schema) || {};
  const caps = (ds && ds.capabilities) || {};

  const prefix = side === "left" ? "left" : "right";
  const rows = [
    [`${prefix}SinglePress`, "Nhấn một lần", `<span class="g-dot"></span>`],
    [`${prefix}DoublePress`, "Nhấn hai lần", `<span class="g-dot"></span><span class="g-dot"></span>`],
    [`${prefix}TriplePress`, "Nhấn ba lần", `<span class="g-dot"></span><span class="g-dot"></span><span class="g-dot"></span>`],
    [`${prefix}LongPress`, "Nhấn giữ", `<span class="g-bar"></span>`],
  ];

  const stack = $("gestureCardsStack");
  stack.innerHTML = "";
  for (const [sid, title, glyphHtml] of rows) {
    if (ds && ds.ok && !schema[sid]) continue;
    const curVal = vals[sid] || "";
    const card = document.createElement("button");
    card.className = "gesture-card";
    card.innerHTML = `
      <div class="gesture-left">
        <div class="gesture-glyph">${glyphHtml}</div>
        <div>
          <div class="gesture-title">${title}</div>
          <div class="gesture-val">${escapeHtml(ACTION_VI[curVal] || curVal || "Không có")}</div>
        </div>
      </div>
      <span class="muted-chev">&rsaquo;</span>
    `;
    card.addEventListener("click", () => openGestureSheet(sid, title, schema[sid], curVal));
    stack.appendChild(card);
  }

  $("controlsCycleCard").classList.toggle("hidden", !caps.modeCycle);
  if (caps.modeCycle) {
    $("cycleNcSw").checked = Boolean(vals.noiseCancelingModeInCycle);
    $("cycleTransSw").checked = Boolean(vals.transparencyModeInCycle);
    $("cycleNormalSw").checked = Boolean(vals.normalModeInCycle);
  }
}

/* ===== SCREEN 5: CÀI ĐẶT ===== */
function renderSettingsScreen() {
  $("setAutostartSwitch").checked = state.autostart;
  $("setPinSwitch").checked = state.alwaysOnTop;
  $("setHotkeysSwitch").checked = state.hotkeysEnabled;
  const ds = state.deviceState;
  if (!ds || !ds.ok) return;
  const vals = ds.values || {};
  const schema = ds.schema || {};
  const caps = ds.capabilities || {};

  $("setDualCard").classList.toggle("hidden", !caps.dualConnections);
  if (caps.dualConnections) {
    $("setDualSwitch").checked = Boolean(vals.dualConnections);
    const meta = (schema.dualConnectionsDevices && schema.dualConnectionsDevices.setting) || {};
    const macs = meta.options || [];
    const names = meta.localizedOptions || [];
    const activeSet = new Set(Array.isArray(vals.dualConnectionsDevices) ? vals.dualConnectionsDevices : []);
    const list = $("setDualList");
    list.innerHTML = macs.length
      ? macs
          .map((m, i) => {
            const on = activeSet.has(m);
            return `<div class="dual-item">
              <div><div class="dual-name">${escapeHtml(names[i] || m)}</div><div class="dual-mac">${escapeHtml(m)}</div></div>
              <span class="dual-tag ${on ? "" : "idle"}">${on ? "Đang kết nối" : "Đã nhớ"}</span>
            </div>`;
          })
          .join("")
      : `<div class="inner-val">Chưa có thiết bị kết nối kép.</div>`;
  }

  $("setLdacRow").classList.toggle("hidden", !caps.ldac);
  if (caps.ldac) $("setLdacSwitch").checked = Boolean(vals.ldac);

  $("setLimitVolWrap").classList.toggle("hidden", !caps.limitHighVolume);
  if (caps.limitHighVolume) {
    const on = Boolean(vals.limitHighVolume);
    $("setLimitVolSwitch").checked = on;
    $("setLimitVolDetails").classList.toggle("hidden", !on);
    const lim = Number(vals.limitHighVolumeDbLimit ?? 90);
    $("setLimitVolSlider").value = lim;
    $("setLimitVolText").textContent = `${lim} dB`;
  }

  if (vals.autoPowerOff !== undefined) $("setAutoOffSelect").value = vals.autoPowerOff;
  $("setTouchToneSwitch").checked = Boolean(vals.touchTone);
  $("setLowBatSwitch").checked = Boolean(vals.lowBatteryPrompt);

  const infoRows = [
    ["Trạng thái 2 tai", vals.twsStatus === "Connected" ? "Đã đồng bộ" : vals.twsStatus || "--"],
    ["Firmware Trái / Phải", `${vals.firmwareVersionLeft || "--"} / ${vals.firmwareVersionRight || "--"}`],
    ["Số Serial", vals.serialNumber || "--"],
    ["Địa chỉ MAC", ds.mac || "--"],
  ];
  $("setInfoList").innerHTML = infoRows
    .map(([k, v]) => `<div class="info-kv"><span>${escapeHtml(k)}</span><strong>${escapeHtml(String(v))}</strong></div>`)
    .join("");
}

/* ===== BOTTOM SHEETS ===== */
function openSheet(title, renderFn) {
  $("sheetTitle").textContent = title;
  const content = $("sheetContent");
  content.innerHTML = "";
  renderFn(content);
  $("sheetBackdrop").classList.remove("hidden");
}

function closeSheet() {
  $("sheetBackdrop").classList.add("hidden");
}

function openNcModeSheet() {
  const ds = state.deviceState;
  const vals = (ds && ds.values) || {};
  const caps = (ds && ds.capabilities) || {};
  let activeTab = vals.noiseCancelingMode || "Manual";

  openSheet("Chế độ chống ồn", (box) => {
    const tabs = document.createElement("div");
    tabs.className = "sheet-tabs";
    tabs.innerHTML = `
      <button class="sheet-tab-btn" data-t="Manual">Thủ công</button>
      <button class="sheet-tab-btn" data-t="Adaptive">Thích ứng</button>
      <button class="sheet-tab-btn" data-t="MultiScene">Đa bối cảnh</button>
    `;
    const body = document.createElement("div");
    box.appendChild(tabs);
    box.appendChild(body);

    const drawTab = () => {
      tabs.querySelectorAll(".sheet-tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.t === activeTab));
      body.innerHTML = "";

      if (activeTab === "Manual") {
        const cur = Number(vals.manualNoiseCanceling ?? 5);
        body.innerHTML = `
          <div class="sheet-block">
            <div class="slider-top"><span>Cường độ chống ồn</span><strong class="cyan-text" id="shManualLbl">Mức ${cur} / 5</strong></div>
            <input type="range" class="sc-range" id="shManualSl" min="1" max="5" step="1" value="${cur}" />
            <div class="step-ticks"><span>1 · Nhẹ</span><span>2</span><span>3 · Vừa</span><span>4</span><span>5 · Tối đa</span></div>
          </div>
        `;
        const sl = body.querySelector("#shManualSl");
        sl.addEventListener("input", () => {
          const v = Number(sl.value);
          body.querySelector("#shManualLbl").textContent = `Mức ${v} / 5`;
          clearTimeout(sliderSyncTimer);
          sliderSyncTimer = setTimeout(() => {
            commitSettings({ noiseCancelingMode: "Manual", manualNoiseCanceling: v }, `Chống ồn thủ công Lv(${v})`);
          }, 180);
        });
      } else if (activeTab === "Adaptive") {
        const lv = ADAPTIVE_VI[vals.adaptiveNoiseCanceling] || vals.adaptiveNoiseCanceling || "Trung bình";
        body.innerHTML = `
          <div class="sheet-block">
            <div class="slider-top"><span>Mức tự động hiện tại</span><strong class="cyan-text">${escapeHtml(lv)}</strong></div>
            <div class="inner-val">Tai nghe tự đo độ ồn xung quanh và chọn cường độ chống ồn tối ưu.</div>
          </div>
        `;
        if (caps.adaptiveSensitivity) {
          const sv = Number(vals.adaptiveNoiseCancelingSensitivityLevel ?? 5);
          const extra = document.createElement("div");
          extra.className = "sheet-block";
          extra.style.marginTop = "8px";
          extra.innerHTML = `
            <div class="slider-top"><span>Độ nhạy thích ứng</span><strong class="cyan-text" id="shSensLbl">${sv} / 10</strong></div>
            <input type="range" class="sc-range" id="shSensSl" min="0" max="10" step="1" value="${sv}" />
          `;
          body.appendChild(extra);
          const sl = extra.querySelector("#shSensSl");
          sl.addEventListener("input", () => {
            extra.querySelector("#shSensLbl").textContent = `${sl.value} / 10`;
            clearTimeout(sliderSyncTimer);
            sliderSyncTimer = setTimeout(() => {
              commitSettings({ noiseCancelingMode: "Adaptive", adaptiveNoiseCancelingSensitivityLevel: Number(sl.value) });
            }, 220);
          });
        }
      } else {
        const curSc = vals.multiSceneNoiseCanceling || "Transport";
        const scenes = [
          ["Transport", "Giao thông", "Giảm tiếng động cơ xe, máy bay, tàu"],
          ["Outdoor", "Ngoài trời", "Giảm tạp âm đường phố và tiếng gió"],
          ["Indoor", "Trong nhà", "Giảm tiếng nói chuyện và quạt văn phòng"],
        ];
        scenes.forEach(([key, name, sub]) => {
          const btn = document.createElement("button");
          btn.className = "sheet-option" + (curSc === key ? " active" : "");
          btn.innerHTML = `<div><div>${name}</div><div class="sheet-option-sub">${sub}</div></div><span class="sheet-check">${curSc === key ? "✓" : ""}</span>`;
          btn.addEventListener("click", () => {
            closeSheet();
            commitSettings({ noiseCancelingMode: "MultiScene", multiSceneNoiseCanceling: key }, `Đa bối cảnh: ${name}`);
          });
          body.appendChild(btn);
        });
      }
    };

    tabs.querySelectorAll(".sheet-tab-btn").forEach((b) => {
      b.addEventListener("click", () => {
        activeTab = b.dataset.t;
        drawTab();
        if (activeTab === "Adaptive") {
          commitSettings({ noiseCancelingMode: "Adaptive" }, "Đã bật Chống ồn thích ứng");
        } else if (activeTab === "Manual") {
          commitSettings({ noiseCancelingMode: "Manual" });
        }
      });
    });
    drawTab();
  });
}

function openTransModeSheet() {
  const cur = (state.deviceState && state.deviceState.values && state.deviceState.values.transparencyMode) || "FullyTransparent";
  openSheet("Chế độ xuyên âm", (box) => {
    const items = [
      ["FullyTransparent", "Hoàn toàn trong suốt", "Nghe rõ toàn bộ âm thanh xung quanh tự nhiên"],
      ["VocalMode", "Chế độ giọng nói", "Tăng độ rõ giọng nói khi trò chuyện trực tiếp"],
    ];
    items.forEach(([key, name, sub]) => {
      const btn = document.createElement("button");
      btn.className = "sheet-option" + (cur === key ? " active" : "");
      btn.innerHTML = `<div><div>${name}</div><div class="sheet-option-sub">${sub}</div></div><span class="sheet-check">${cur === key ? "✓" : ""}</span>`;
      btn.addEventListener("click", () => {
        closeSheet();
        commitSettings({ transparencyMode: key }, `Xuyên âm: ${name}`);
      });
      box.appendChild(btn);
    });
  });
}

function openAllPresetsSheet() {
  const ds = state.deviceState;
  const opts =
    (ds && ds.schema && ds.schema.presetEqualizerProfile && ds.schema.presetEqualizerProfile.setting && ds.schema.presetEqualizerProfile.setting.options) ||
    Object.keys(EQ_PRESETS_VI);
  const cur = (ds && ds.values && ds.values.presetEqualizerProfile) || "";

  openSheet("Tất cả 22 chế độ EQ mặc định", (box) => {
    opts.forEach((key) => {
      const label = EQ_PRESETS_VI[key] || key;
      const btn = document.createElement("button");
      btn.className = "sheet-option" + (cur === key ? " active" : "");
      btn.innerHTML = `<span>${escapeHtml(label)}</span><span class="sheet-check">${cur === key ? "✓" : ""}</span>`;
      btn.addEventListener("click", () => {
        closeSheet();
        applyPresetEq(key, label);
      });
      box.appendChild(btn);
    });
  });
}

function openGestureSheet(settingId, title, meta, curVal) {
  const opts = (meta && meta.setting && meta.setting.options) || [
    "VolumeUp", "VolumeDown", "PreviousSong", "NextSong", "AmbientSoundMode", "VoiceAssistant", "PlayPause",
  ];
  const all = ["", ...opts];
  openSheet(`${title} (${state.touchSide === "left" ? "Tai trái" : "Tai phải"})`, (box) => {
    all.forEach((key) => {
      const active = (curVal || "") === key;
      const btn = document.createElement("button");
      btn.className = "sheet-option" + (active ? " active" : "");
      btn.innerHTML = `<span>${escapeHtml(ACTION_VI[key] || key)}</span><span class="sheet-check">${active ? "✓" : ""}</span>`;
      btn.addEventListener("click", () => {
        closeSheet();
        commitSettings({ [settingId]: key || null }, `Đã gán: ${ACTION_VI[key] || "Không có"}`);
      });
      box.appendChild(btn);
    });
  });
}

function openQuickPresetsSheet() {
  openSheet("Chế độ nhanh 1 chạm", (box) => {
    for (const p of state.quickPresets) {
      const btn = document.createElement("button");
      btn.className = "sheet-option";
      btn.innerHTML = `
        <div>
          <div>${escapeHtml(p.name)}</div>
          <div class="sheet-option-sub">${escapeHtml(p.subtitle || "")}</div>
        </div>
        <span class="sheet-check">${p.builtin ? "›" : "×"}</span>
      `;
      btn.addEventListener("click", async () => {
        closeSheet();
        if (!state.activeMac) return;
        setSyncing(true, `Đang bật ${p.name}...`);
        try {
          const res = await callApi("apply_quick_preset", state.activeMac, p.id);
          handleDeviceResponse(res);
          if (res.ok) {
            $("quickPresetBadge").textContent = p.name;
            showToast(`Đã áp dụng: ${p.name}`);
          }
        } finally {
          setSyncing(false);
        }
      });
      if (!p.builtin) {
        const xEl = btn.querySelector(".sheet-check");
        xEl.title = "Xóa chế độ này";
        xEl.addEventListener("click", async (e) => {
          e.stopPropagation();
          const r = await callApi("delete_quick_preset", p.id);
          state.quickPresets = r.quickPresets || [];
          openQuickPresetsSheet();
          showToast(`Đã xóa "${p.name}"`);
        });
      }
      box.appendChild(btn);
    }

    const addBtn = document.createElement("button");
    addBtn.className = "pill-btn cyan";
    addBtn.style.marginTop = "6px";
    addBtn.textContent = "+ Lưu trạng thái hiện tại thành Chế độ nhanh";
    addBtn.addEventListener("click", () => openSavePresetNameSheet());
    box.appendChild(addBtn);
  });
}

function openSavePresetNameSheet() {
  openSheet("Lưu Chế độ nhanh mới", (box) => {
    box.innerHTML = `
      <input type="text" class="sheet-input" id="spName" placeholder="Tên chế độ (ví dụ: Học online)" maxlength="40" />
      <input type="text" class="sheet-input" id="spSub" placeholder="Mô tả ngắn (không bắt buộc)" maxlength="60" />
      <button class="pill-btn cyan" id="spSaveBtn">Lưu chế độ nhanh</button>
    `;
    const input = box.querySelector("#spName");
    setTimeout(() => input.focus(), 30);
    box.querySelector("#spSaveBtn").addEventListener("click", async () => {
      const name = input.value.trim();
      if (!name) return;
      const vals = (state.deviceState && state.deviceState.values) || {};
      const snap = {
        ambientSoundMode: vals.ambientSoundMode,
        noiseCancelingMode: vals.noiseCancelingMode,
        manualNoiseCanceling: vals.manualNoiseCanceling,
        multiSceneNoiseCanceling: vals.multiSceneNoiseCanceling,
        transparencyMode: vals.transparencyMode,
        windNoiseSuppression: vals.windNoiseSuppression,
        spatialAudio: vals.spatialAudio,
        spatialAudioMode: vals.spatialAudioMode,
        surroundSound: vals.surroundSound,
      };
      if (vals.presetEqualizerProfile) snap.presetEqualizerProfile = vals.presetEqualizerProfile;
      else snap.volumeAdjustments = state.eqDb.slice();
      const res = await callApi("save_quick_preset", name, box.querySelector("#spSub").value.trim(), snap);
      if (res.ok) {
        state.quickPresets = res.quickPresets || [];
        closeSheet();
        showToast(`Đã lưu: ${name}`);
      }
    });
  });
}

function openSaveCustomEqSheet() {
  openSheet("Lưu hồ sơ EQ cá nhân", (box) => {
    box.innerHTML = `
      <input type="text" class="sheet-input" id="ceqName" placeholder="Ví dụ: Bass êm nhẹ" maxlength="36" />
      <button class="pill-btn cyan" id="ceqSaveBtn">Lưu vào tai nghe</button>
    `;
    const input = box.querySelector("#ceqName");
    setTimeout(() => input.focus(), 30);
    box.querySelector("#ceqSaveBtn").addEventListener("click", () => {
      const name = input.value.trim();
      if (!name) return;
      closeSheet();
      commitSettings({ customEqualizerProfile: { op: "add", name } }, `Đã lưu hồ sơ EQ: ${name}`, true);
    });
  });
}

/* ===== HARDWARE COMMIT HELPERS ===== */
async function commitSettings(updates, toastMsg = null, refreshSchema = false) {
  if (!state.activeMac) return;
  setSyncing(true, "Đang áp dụng...");
  try {
    const res = await callApi("set_settings", state.activeMac, updates, refreshSchema);
    handleDeviceResponse(res);
    if (res.ok && toastMsg) showToast(toastMsg);
  } catch (err) {
    showToast("Không gửi được lệnh tới tai nghe");
  } finally {
    setSyncing(false);
  }
}

function applyPresetEq(key, label) {
  const caps = (state.deviceState && state.deviceState.capabilities) || {};
  const payload = { presetEqualizerProfile: key };
  if (caps.spatialAudio) payload.spatialAudio = false;
  if (caps.surroundSound) payload.surroundSound = false;
  state.fxExpanded = "preset";
  commitSettings(payload, `EQ: ${label}`);
}

/* ===== STATIC EVENT BINDINGS ===== */
function bindStaticEvents() {
  // Navigation
  $("homeBackBtn").addEventListener("click", () => navigate("devices"));
  $("homeSettingsBtn").addEventListener("click", () => navigate("settings"));
  $("openSoundFxBtn").addEventListener("click", () => navigate("sound-fx"));
  $("openControlsBtn").addEventListener("click", () => navigate("controls"));
  $("fxBackBtn").addEventListener("click", () => navigate("home"));
  $("openCustomEqBtn").addEventListener("click", () => navigate("custom-eq"));
  $("customEqBackBtn").addEventListener("click", () => navigate("sound-fx"));
  $("controlsBackBtn").addEventListener("click", () => navigate("home"));
  $("settingsBackBtn").addEventListener("click", () => navigate("home"));

  // Bottom Nav on Screen 1
  $("bnavPresets").addEventListener("click", openQuickPresetsSheet);
  $("bnavActiveOrb").addEventListener("click", () => navigate("home"));
  $("bnavBluetooth").addEventListener("click", () => callApi("open_bluetooth_settings").catch(() => {}));
  $("bnavAppSettings").addEventListener("click", () => navigate("settings"));

  // Refresh / Rescan / Bluetooth
  const doRefresh = async () => {
    if (!state.activeMac) return;
    setSyncing(true, "Đang đồng bộ...");
    try {
      const res = await callApi("refresh_device", state.activeMac, true);
      handleDeviceResponse(res);
      if (res.ok) showToast("Đã cập nhật từ tai nghe");
    } finally {
      setSyncing(false);
    }
  };
  $("homeRefreshBtn").addEventListener("click", doRefresh);
  $("offlineRetryBtn").addEventListener("click", doRefresh);

  const openBt = () => callApi("open_bluetooth_settings").catch(() => {});
  $("offlineBtBtn").addEventListener("click", openBt);
  $("devOpenBtBtn").addEventListener("click", openBt);

  const doRescan = async () => {
    setSyncing(true, "Đang quét Bluetooth...");
    try {
      const res = await callApi("rescan_devices");
      state.devices = res.devices || [];
      state.activeMac = res.activeMac || state.activeMac;
      if (res.deviceState) handleDeviceResponse(res.deviceState);
      renderDevicesScreen();
      showToast(`Tìm thấy ${state.devices.length} tai nghe Soundcore`);
    } finally {
      setSyncing(false);
    }
  };
  $("devRescanBtn").addEventListener("click", doRescan);
  $("addDeviceBtn").addEventListener("click", () => {
    doRescan();
    openBt();
  });

  // Quick Presets Banner
  $("openQuickPresetsCard").addEventListener("click", openQuickPresetsSheet);

  // Ambient 3 Circles
  document.querySelectorAll("#ambientCircles .anc-circle-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.mode;
      document.querySelectorAll("#ambientCircles .anc-circle-btn").forEach((b) => b.classList.toggle("active", b === btn));
      $("ancInnerRows").classList.toggle("hidden", mode !== "NoiseCanceling");
      $("transparencyInnerRows").classList.toggle("hidden", mode !== "Transparency");
      $("normalInnerRows").classList.toggle("hidden", mode !== "Normal");
      const names = { NoiseCanceling: "Chống ồn", Normal: "Bình thường", Transparency: "Xuyên âm" };
      commitSettings({ ambientSoundMode: mode }, `Đã chuyển: ${names[mode]}`);
    });
  });

  $("openNcModeSheetBtn").addEventListener("click", openNcModeSheet);
  $("openTransModeSheetBtn").addEventListener("click", openTransModeSheet);
  $("rtAdaptiveSwitch").addEventListener("change", (e) => {
    commitSettings({ realTimeAdaptiveNoiseCanceling: e.target.checked });
  });
  $("windNoiseSwitch").addEventListener("change", (e) => {
    commitSettings({ windNoiseSuppression: e.target.checked }, e.target.checked ? "Đã bật Giảm tiếng gió" : "Đã tắt Giảm tiếng gió");
  });

  // Sound Effects Screen
  $("fxSpatialHeader").addEventListener("click", () => {
    const caps = (state.deviceState && state.deviceState.capabilities) || {};
    const vals = (state.deviceState && state.deviceState.values) || {};
    if (caps.spatialAudio) {
      const next = !vals.spatialAudio;
      state.fxExpanded = next ? "spatial" : "preset";
      commitSettings({ spatialAudio: next }, next ? "Đã bật Âm thanh không gian" : "Đã tắt Âm thanh không gian");
    } else if (caps.surroundSound) {
      const next = !vals.surroundSound;
      commitSettings({ surroundSound: next }, next ? "Đã bật Âm thanh vòm 3D" : "Đã tắt Âm thanh vòm 3D");
    }
  });

  document.querySelectorAll("#fxSpatialTiles .spatial-tile").forEach((tile) => {
    tile.addEventListener("click", () => {
      document.querySelectorAll("#fxSpatialTiles .spatial-tile").forEach((t) => t.classList.toggle("active", t === tile));
      commitSettings({ spatialAudio: true, spatialAudioMode: tile.dataset.spatial }, SPATIAL_VI[tile.dataset.spatial]);
    });
  });

  $("fxPresetHeader").addEventListener("click", () => {
    const caps = (state.deviceState && state.deviceState.capabilities) || {};
    const vals = (state.deviceState && state.deviceState.values) || {};
    state.fxExpanded = "preset";
    const key = vals.presetEqualizerProfile || "SoundcoreSignature";
    if ((caps.spatialAudio && vals.spatialAudio) || (caps.surroundSound && vals.surroundSound) || !vals.presetEqualizerProfile) {
      applyPresetEq(key, EQ_PRESETS_VI[key] || key);
    } else {
      renderSoundFxScreen();
    }
  });

  document.querySelectorAll("#fxPresetPills .eq-pill-btn[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.preset;
      applyPresetEq(key, EQ_PRESETS_VI[key] || key);
    });
  });
  $("openAllPresetsBtn").addEventListener("click", openAllPresetsSheet);

  // Custom EQ Screen
  $("customEqResetBtn").addEventListener("click", () => {
    state.eqDb = state.eqBandsHz.map(() => 0);
    updateCustomEqVisuals();
    commitSettings({ volumeAdjustments: state.eqDb.slice() }, "Đã đặt lại EQ về 0 dB");
  });
  $("saveCustomProfileBtn").addEventListener("click", openSaveCustomEqSheet);

  // Controls Screen
  document.querySelectorAll("#lrSegment .lr-seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.touchSide = btn.dataset.side;
      renderControlsScreen();
    });
  });
  $("resetControlsBtn").addEventListener("click", () => {
    commitSettings({ resetButtonsToDefault: true }, "Đã khôi phục cảm ứng mặc định");
  });
  $("cycleNcSw").addEventListener("change", (e) => commitSettings({ noiseCancelingModeInCycle: e.target.checked }));
  $("cycleTransSw").addEventListener("change", (e) => commitSettings({ transparencyModeInCycle: e.target.checked }));
  $("cycleNormalSw").addEventListener("change", (e) => commitSettings({ normalModeInCycle: e.target.checked }));

  // Settings Screen
  $("setDualSwitch").addEventListener("change", (e) => {
    commitSettings({ dualConnections: e.target.checked }, e.target.checked ? "Đã bật Kết nối kép" : "Đã tắt Kết nối kép", true);
  });
  $("setLdacSwitch").addEventListener("change", (e) => {
    commitSettings({ ldac: e.target.checked }, e.target.checked ? "Đã bật LDAC" : "Đã tắt LDAC");
  });
  $("setLimitVolSwitch").addEventListener("change", (e) => {
    $("setLimitVolDetails").classList.toggle("hidden", !e.target.checked);
    commitSettings({ limitHighVolume: e.target.checked });
  });
  $("setLimitVolSlider").addEventListener("input", (e) => {
    const v = Number(e.target.value);
    $("setLimitVolText").textContent = `${v} dB`;
    clearTimeout(sliderSyncTimer);
    sliderSyncTimer = setTimeout(() => commitSettings({ limitHighVolumeDbLimit: v }), 220);
  });
  $("setAutoOffSelect").addEventListener("change", (e) => commitSettings({ autoPowerOff: e.target.value }));
  $("setTouchToneSwitch").addEventListener("change", (e) => commitSettings({ touchTone: e.target.checked }));
  $("setLowBatSwitch").addEventListener("change", (e) => commitSettings({ lowBatteryPrompt: e.target.checked }));
  $("setAutostartSwitch").addEventListener("change", async (e) => {
    const res = await callApi("set_autostart", e.target.checked);
    state.autostart = Boolean(res.autostart);
    $("setAutostartSwitch").checked = state.autostart;
    showToast(state.autostart ? "Đã bật tự khởi động cùng Windows" : "Đã tắt tự khởi động cùng Windows");
  });

  const togglePin = async (nextVal) => {
    const res = await callApi("set_always_on_top", nextVal);
    state.alwaysOnTop = Boolean(res.alwaysOnTop);
    syncPinVisuals();
    showToast(state.alwaysOnTop ? "Đã ghim Soundcore PC luôn nổi trên cùng" : "Đã bỏ ghim cửa sổ");
  };
  $("homePinBtn").addEventListener("click", () => togglePin(!state.alwaysOnTop));
  $("setPinSwitch").addEventListener("change", (e) => togglePin(e.target.checked));

  $("setHotkeysSwitch").addEventListener("change", async (e) => {
    const res = await callApi("set_hotkeys_enabled", e.target.checked);
    state.hotkeysEnabled = Boolean(res.hotkeysEnabled);
    $("setHotkeysSwitch").checked = state.hotkeysEnabled;
    showToast(state.hotkeysEnabled ? "Đã bật phím tắt Ctrl+Alt+A / Ctrl+Alt+S" : "Đã tắt phím tắt toàn cục");
  });

  // PC Native Keyboard & Mouse Navigation (Esc, Alt+Left, F5, Mouse Back button, Scroll Wheel on Sliders)
  const goBackOneLevel = () => {
    if (!$("sheetBackdrop").classList.contains("hidden")) {
      closeSheet();
      return;
    }
    if (state.screen === "custom-eq") navigate("sound-fx");
    else if (state.screen === "sound-fx" || state.screen === "controls" || state.screen === "settings") navigate("home");
    else if (state.screen === "home") navigate("devices");
  };

  window.addEventListener("keydown", (e) => {
    if (e.target && (e.target.tagName === "INPUT" && e.target.type === "text")) return;
    if (e.key === "Escape") {
      e.preventDefault();
      goBackOneLevel();
    } else if (e.altKey && e.key === "ArrowLeft") {
      e.preventDefault();
      goBackOneLevel();
    } else if (e.key === "F5") {
      e.preventDefault();
      doRefresh();
    }
  });

  window.addEventListener("mouseup", (e) => {
    if (e.button === 3) {
      e.preventDefault();
      goBackOneLevel();
    }
  });

  document.addEventListener(
    "wheel",
    (e) => {
      const target = e.target;
      if (target && target.tagName === "INPUT" && target.type === "range") {
        e.preventDefault();
        const step = parseFloat(target.step || "1");
        const min = parseFloat(target.min || "0");
        const max = parseFloat(target.max || "100");
        const cur = parseFloat(target.value || "0");
        const dir = e.deltaY < 0 ? 1 : -1;
        const next = Math.max(min, Math.min(max, Math.round((cur + dir * step) * 100) / 100));
        if (next !== cur) {
          target.value = next;
          target.dispatchEvent(new Event("input", { bubbles: true }));
        }
      }
    },
    { passive: false }
  );

  // Bottom Sheet dismiss
  $("sheetCloseBtn").addEventListener("click", closeSheet);
  $("sheetBackdrop").addEventListener("click", (e) => {
    if (e.target === $("sheetBackdrop")) closeSheet();
  });
}

window.addEventListener("pywebviewready", boot);
