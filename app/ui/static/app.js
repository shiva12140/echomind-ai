// EchoMind AI Frontend Controller
const API_BASE = "http://127.0.0.1:8765/api";

let activeTone = "natural";
let contactsCache = [];
let settingsCache = {};
let currentDraftResult = null;
let activeMemoryContactId = null;

document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initThemeToggle();
  initToneChips();
  initEmergencyStop();
  initComposer();
  initSettingsAndContacts();
  initImport();
  initMemoryModal();
  refreshAll();
  // Auto-refresh status & drafts every 8s
  setInterval(() => {
    loadStatus();
    loadDrafts();
  }, 8000);
});

async function refreshAll() {
  await loadSettings();
  await loadStatus();
  await loadContacts();
  await loadWhatsAppChats();
  await loadDrafts();
  await loadReport();
}

function switchTab(tabName) {
  document.querySelectorAll(".nav-btn").forEach(b => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-pane").forEach(p => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
}

function initTabs() {
  document.querySelectorAll(".nav-btn").forEach(btn => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
}

function initToneChips() {
  document.querySelectorAll(".chip").forEach(chip => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".chip").forEach(c => c.classList.remove("active"));
      chip.classList.add("active");
      activeTone = chip.dataset.tone;
    });
  });
}

function initThemeToggle() {
  document.getElementById("themeToggle").addEventListener("click", () => {
    document.body.classList.toggle("light-theme");
  });
}

function initEmergencyStop() {
  document.getElementById("emergencyBtn").addEventListener("click", async () => {
    try {
      const statusRes = await fetch(`${API_BASE}/status`).then(r => r.json());
      const endpoint = statusRes.status === "operational" ? "emergency_stop" : "resume";
      await fetch(`${API_BASE}/${endpoint}`, { method: "POST" });
      showToast(endpoint === "emergency_stop" ? "🚨 Emergency Stop Activated." : "✅ EchoMind Resumed.");
      loadStatus();
    } catch (e) {
      showToast("Error toggling safety state: " + e.message);
    }
  });
}

async function loadStatus() {
  try {
    const res = await fetch(`${API_BASE}/status`);
    const data = await res.json();
    const ind = document.getElementById("systemStatus");
    const emgBtn = document.getElementById("emergencyBtn");

    if (data.status === "operational") {
      ind.textContent = "Ready";
      ind.className = "status-indicator live";
      emgBtn.textContent = "🚨 Emergency Stop";
    } else {
      ind.textContent = "Halted / Paused";
      ind.className = "status-indicator stopped";
      emgBtn.textContent = "▶️ Resume System";
    }

    document.getElementById("draftBadge").textContent = data.pending_drafts || 0;
    document.getElementById("ownerBadge").textContent = `${data.owner_name || "Personal"} • Antigravity`;

    const aiDot = document.getElementById("aiDot");
    const aiText = document.getElementById("aiStatusText");
    if (data.antigravity_connected) {
      aiDot.className = "pill-dot green";
      aiText.textContent = "Antigravity Live";
    } else {
      aiDot.className = "pill-dot amber";
      aiText.textContent = "Offline Fallback";
      aiText.title = data.antigravity_reason || "Launch inside Antigravity for Cloud AI";
    }

    const waDot = document.getElementById("waDot");
    const waText = document.getElementById("waStatusText");
    const waBanner = document.getElementById("waPermissionBanner");
    const waBannerTitle = document.getElementById("waBannerTitle");
    const waBannerText = document.getElementById("waBannerText");
    if (data.whatsapp_db_available) {
      waDot.className = "pill-dot green";
      waText.textContent = `Monitoring ${data.monitored_sessions_count || 0}`;
      waText.title = data.whatsapp_message || "";
      if (waBanner) waBanner.style.display = "none";
    } else if (data.whatsapp_reason === "permission_denied") {
      waDot.className = "pill-dot amber";
      waText.textContent = "Privacy Blocked";
      waText.title = data.whatsapp_message || "";
      if (waBanner && waBannerText) {
        waBannerTitle.textContent = "🔒 macOS Privacy Blocked WhatsApp DB (Full Disk Access Needed)";
        waBannerText.textContent =
          "Open macOS System Settings → Privacy & Security → Full Disk Access, enable Antigravity (and Terminal if using Terminal), then run ./scripts/stop.sh && ./scripts/start.sh --keep-awake. Or upload a .zip/.txt export in Import Chats right now!";
        waBanner.style.display = "block";
      }
    } else {
      waDot.className = "pill-dot amber";
      waText.textContent = data.whatsapp_reason === "unsupported_os" ? "macOS Only" : "No Desktop DB";
      waText.title = data.whatsapp_message || "";
      if (waBanner) waBanner.style.display = "none";
    }
  } catch (e) {
    document.getElementById("systemStatus").textContent = "Offline";
  }
}

async function loadSettings() {
  try {
    const res = await fetch(`${API_BASE}/settings`);
    const data = await res.json();
    settingsCache = data.settings || {};
    document.getElementById("ownerNameInput").value = settingsCache.owner_name || "";
    document.getElementById("senderHintInput").value = settingsCache.sender_match_hint || "";
    document.getElementById("globalStyleInput").value = settingsCache.global_style_notes || "";
    const hintBox = document.getElementById("importMyNameHint");
    if (!hintBox.value) {
      hintBox.value = settingsCache.sender_match_hint || settingsCache.owner_name || "";
    }
  } catch (e) {}
}

async function loadWhatsAppChats() {
  try {
    const res = await fetch(`${API_BASE}/whatsapp/chats`);
    const data = await res.json();
    const grp = document.getElementById("waPickerGroup");
    const sel = document.getElementById("waChatPicker");
    if (data.available && data.chats && data.chats.length > 0) {
      grp.style.display = "block";
      sel.innerHTML = '<option value="">-- Pick an existing WhatsApp chat --</option>';
      data.chats.forEach(c => {
        const opt = document.createElement("option");
        opt.value = c.partner_name;
        opt.textContent = c.partner_name;
        sel.appendChild(opt);
      });
    } else {
      grp.style.display = "none";
    }
  } catch (e) {}
}

function initSettingsAndContacts() {
  document.getElementById("waChatPicker").addEventListener("change", (e) => {
    if (e.target.value) {
      document.getElementById("newContactName").value = e.target.value;
    }
  });

  document.getElementById("saveSettingsBtn").addEventListener("click", async () => {
    const payload = {
      owner_name: document.getElementById("ownerNameInput").value.trim(),
      sender_match_hint: document.getElementById("senderHintInput").value.trim(),
      global_style_notes: document.getElementById("globalStyleInput").value.trim(),
    };
    const res = await fetch(`${API_BASE}/settings`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).then(r => r.json());

    if (res.success) {
      showToast("✅ Profile saved!");
      await loadSettings();
      await loadStatus();
    }
  });

  document.getElementById("addContactBtn").addEventListener("click", async () => {
    const displayName = document.getElementById("newContactName").value.trim();
    if (!displayName) {
      showToast("Please enter a contact name.");
      return;
    }
    const payload = {
      display_name: displayName,
      whatsapp_partner_name: displayName,
      platform: document.getElementById("newContactPlatform").value,
      relationship: document.getElementById("newContactRel").value,
      tone: document.getElementById("newContactTone").value,
      preferred_language: document.getElementById("newContactLang").value,
      notes: document.getElementById("newContactNotes").value.trim(),
      allow_analysis: true,
    };

    const res = await fetch(`${API_BASE}/contacts/create`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).then(r => r.json());

    if (res.success) {
      showToast(`✅ Added ${displayName} to allowlist!`);
      document.getElementById("newContactName").value = "";
      document.getElementById("newContactNotes").value = "";
      await loadContacts();
      await loadStatus();
    } else {
      showToast("❌ " + (res.error || "Failed to add contact"));
    }
  });
}

async function loadContacts() {
  try {
    const res = await fetch(`${API_BASE}/contacts`);
    const data = await res.json();
    contactsCache = data.contacts || [];

    const sel = document.getElementById("contactSelect");
    const impSel = document.getElementById("importContactSelect");
    sel.innerHTML = "";
    impSel.innerHTML = "";

    const banner = document.getElementById("noContactsAlert");
    if (contactsCache.length === 0) {
      banner.style.display = "block";
    } else {
      banner.style.display = "none";
    }

    contactsCache.forEach(c => {
      const opt = document.createElement("option");
      opt.value = c.id;
      opt.textContent = `${c.display_name} (${c.relationship})`;
      sel.appendChild(opt);
      impSel.appendChild(opt.cloneNode(true));
    });

    renderContactsGrid();
  } catch (e) {
    console.error("Failed to load contacts", e);
  }
}

async function renderContactsGrid() {
  const grid = document.getElementById("contactsGrid");
  grid.innerHTML = "";

  if (contactsCache.length === 0) {
    grid.innerHTML = `<div class="contact-card"><p style="color:var(--text-secondary);">No contacts added yet. Use the form above to add your girlfriend or friends.</p></div>`;
    return;
  }

  for (const c of contactsCache) {
    let profile = null;
    try {
      const pdata = await fetch(`${API_BASE}/style/${c.id}`).then(r => r.json());
      profile = pdata.profile;
    } catch (e) {}

    const activeFlag = !!c.allow_analysis;
    const card = document.createElement("div");
    card.className = "contact-card";
    card.innerHTML = `
      <div class="result-header" style="margin-bottom:8px;">
        <h3>${escapeHtml(c.display_name)}</h3>
        <span class="badge" style="background:${activeFlag ? "rgba(16,185,129,0.2)" : "rgba(239,68,68,0.2)"};color:${activeFlag ? "#34d399" : "#f87171"};">
          ${activeFlag ? "Monitoring Active" : "Paused"}
        </span>
      </div>
      <div class="contact-meta">${escapeHtml(c.platform.toUpperCase())} • ${escapeHtml(c.relationship)} • Tone: ${escapeHtml(c.tone)}</div>
      <p style="font-size: 13px; margin-bottom: 12px; color: var(--text-secondary);">${escapeHtml(c.notes || "No context notes added yet.")}</p>
      <div class="style-stats">
        <div class="stat-item">
          <span class="stat-num">${profile?.total_sent_analyzed || 0}</span>
          <span class="stat-lbl">Messages</span>
        </div>
        <div class="stat-item">
          <span class="stat-num">${profile?.avg_words_per_message || 0}</span>
          <span class="stat-lbl">Avg Words</span>
        </div>
        <div class="stat-item">
          <span class="stat-num">${(profile?.top_emojis || []).slice(0, 3).join(" ") || "—"}</span>
          <span class="stat-lbl">Top Emojis</span>
        </div>
      </div>
      <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 14px;">
        <strong>Top Words:</strong> ${(profile?.top_vocabulary || []).slice(0, 8).join(", ") || "Import chat to learn"}
      </div>
      <div class="contact-actions">
        <button class="btn mini-btn" onclick="openMemoryModal(${c.id}, '${encodeURIComponent(c.display_name)}')">🧠 Memories</button>
        <button class="btn mini-btn" onclick="calibrateContact(${c.id})">✨ AI Calibrate</button>
        <button class="btn mini-btn" onclick="toggleContact(${c.id}, ${activeFlag ? 0 : 1})">${activeFlag ? "⏸ Pause" : "▶️ Resume"}</button>
        <button class="btn mini-btn danger-mini" onclick="removeContact(${c.id}, '${encodeURIComponent(c.display_name)}')">🗑 Forget</button>
      </div>
    `;
    grid.appendChild(card);
  }
}

async function calibrateContact(contactId) {
  showToast("⏳ Analyzing chat archive with Antigravity AI...");
  try {
    const res = await fetch(`${API_BASE}/contacts/calibrate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contact_id: contactId }),
    }).then(r => r.json());
    if (res.success && res.ai_style_dna) {
      showToast("✅ AI Persona DNA calibrated and saved!");
    } else {
      showToast(res.warning || res.error || "Could not calibrate.");
    }
    renderContactsGrid();
  } catch (e) {
    showToast("Error calibrating: " + e.message);
  }
}

async function toggleContact(contactId, newState) {
  await fetch(`${API_BASE}/contacts/update`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ contact_id: contactId, allow_analysis: Boolean(newState) }),
  });
  showToast(newState ? "▶️ Contact monitoring resumed." : "⏸ Contact paused.");
  await loadContacts();
  await loadStatus();
}

async function removeContact(contactId, encodedName) {
  const name = decodeURIComponent(encodedName);
  if (!confirm(`Forget and permanently wipe all local messages, drafts, and memories for ${name}?`)) {
    return;
  }
  await fetch(`${API_BASE}/contacts/delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ contact_id: contactId }),
  });
  showToast(`🗑 Wiped all local data for ${name}.`);
  await loadContacts();
  await loadDrafts();
  await loadStatus();
}

// Memory Modal
function initMemoryModal() {
  document.getElementById("addMemoryBtn").addEventListener("click", async () => {
    const content = document.getElementById("newMemoryContent").value.trim();
    const category = document.getElementById("newMemoryCat").value;
    if (!content || !activeMemoryContactId) return;

    await fetch(`${API_BASE}/memories/add`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contact_id: activeMemoryContactId, category, content }),
    });
    document.getElementById("newMemoryContent").value = "";
    await refreshMemoryList();
    showToast("🧠 Memory saved.");
  });
}

async function openMemoryModal(contactId, encodedName) {
  activeMemoryContactId = contactId;
  document.getElementById("memoryModalTitle").textContent = `Memories — ${decodeURIComponent(encodedName)}`;
  document.getElementById("memoryModal").style.display = "flex";
  await refreshMemoryList();
}

function closeMemoryModal() {
  document.getElementById("memoryModal").style.display = "none";
  activeMemoryContactId = null;
}

async function refreshMemoryList() {
  if (!activeMemoryContactId) return;
  const data = await fetch(`${API_BASE}/memories/${activeMemoryContactId}`).then(r => r.json());
  const list = document.getElementById("memoryList");
  const mems = data.memories || [];
  if (mems.length === 0) {
    list.innerHTML = `<div class="memory-item" style="color:var(--text-secondary);">No facts or memories stored yet.</div>`;
    return;
  }
  list.innerHTML = mems
    .map(
      m => `
      <div class="memory-item">
        <div>
          <span class="badge" style="margin-right:6px;">${escapeHtml(m.category)}</span>
          <span>${escapeHtml(m.content)}</span>
        </div>
        <button class="btn mini-btn danger-mini" onclick="deleteMemoryItem(${m.id})">✕</button>
      </div>`
    )
    .join("");
}

async function deleteMemoryItem(memoryId) {
  await fetch(`${API_BASE}/memories/delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ memory_id: memoryId }),
  });
  await refreshMemoryList();
}

// Composer & Reply Generation
function initComposer() {
  const genBtn = document.getElementById("generateBtn");
  const copyBtn = document.getElementById("copyBtn");
  const insertBtn = document.getElementById("insertBtn");

  genBtn.addEventListener("click", async () => {
    const contactId = document.getElementById("contactSelect").value;
    const msg = document.getElementById("incomingMsg").value.trim();
    const custom = document.getElementById("customInstr").value.trim();

    if (!contactId) {
      showToast("Add a contact first in Contacts & Setup.");
      return;
    }
    if (!msg) {
      showToast("Please paste an incoming message first.");
      return;
    }

    genBtn.textContent = "⏳ Generating via Antigravity...";
    genBtn.disabled = true;

    try {
      const data = await fetch(`${API_BASE}/drafts/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          contact_id: contactId,
          incoming_text: msg,
          tone: activeTone,
          custom_instruction: custom,
        }),
      }).then(r => r.json());

      if (data.success) {
        currentDraftResult = data;
        displayDraftResult(data);
        loadDrafts();
        loadStatus();
      } else {
        showToast("Generation error: " + (data.error || "Unknown error"));
      }
    } catch (e) {
      showToast("Request failed: " + e.message);
    } finally {
      genBtn.textContent = "✨ Generate Reply Draft";
      genBtn.disabled = false;
    }
  });

  copyBtn.addEventListener("click", async () => {
    if (!currentDraftResult) return;
    const contactId = Number(document.getElementById("contactSelect").value || 0);
    const data = await fetch(`${API_BASE}/drafts/copy`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: currentDraftResult.recommended_draft,
        contact_id: contactId,
        queue: true,
      }),
    }).then(r => r.json());
    showToast("📋 " + data.message);
  });

  insertBtn.addEventListener("click", async () => {
    if (!currentDraftResult) return;
    const data = await fetch(`${API_BASE}/drafts/insert`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: currentDraftResult.recommended_draft, platform: "whatsapp" }),
    }).then(r => r.json());
    showToast(data.message);
  });
}

function displayDraftResult(data) {
  const card = document.getElementById("resultCard");
  const bubbleContainer = document.getElementById("recommendedBubble");
  const altContainer = document.getElementById("altList");

  card.style.display = "block";
  document.getElementById("resContactName").textContent = data.contact_name;

  const parts = data.recommended_draft.split("\n").filter(Boolean);
  bubbleContainer.innerHTML = parts.map(p => `<div class="bubble">${escapeHtml(p)}</div>`).join("");

  if (data.alternatives && data.alternatives.length > 0) {
    altContainer.innerHTML = data.alternatives
      .filter(Boolean)
      .map(alt => `<div class="alt-item" onclick="selectAlternative('${encodeURIComponent(alt)}')">${escapeHtml(alt)}</div>`)
      .join("");
  } else {
    altContainer.innerHTML = "<div style='font-size:12px;color:var(--text-secondary);'>None generated</div>";
  }
}

function selectAlternative(encodedAlt) {
  const alt = decodeURIComponent(encodedAlt);
  if (currentDraftResult) {
    currentDraftResult.recommended_draft = alt;
    displayDraftResult(currentDraftResult);
    showToast("Selected alternative draft.");
  }
}

async function loadDrafts() {
  try {
    const data = await fetch(`${API_BASE}/drafts`).then(r => r.json());
    const tbody = document.querySelector("#draftsTable tbody");
    tbody.innerHTML = "";

    (data.drafts || []).forEach(d => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${escapeHtml(d.display_name)}</strong><br><span style="font-size:11px;color:var(--text-secondary);">${escapeHtml(d.platform)}</span></td>
        <td style="max-width: 220px; word-break: break-word;">${escapeHtml(d.incoming_text)}</td>
        <td style="max-width: 260px; font-weight: 500;">${escapeHtml(d.recommended_draft).replace(/\n/g, "<br>")}</td>
        <td><span class="badge" style="background:var(--accent-light);color:var(--accent);">${escapeHtml(d.tone)}</span></td>
        <td style="white-space:nowrap;">
          <button class="btn mini-btn" style="background:var(--accent);color:white;" onclick="copyDraftById('${encodeURIComponent(d.recommended_draft)}', ${d.contact_id})">Copy 1-by-1</button>
          <button class="btn mini-btn" onclick="draftFeedback(${d.id}, 'approved_example')">👍 Learn</button>
          <button class="btn mini-btn danger-mini" onclick="draftFeedback(${d.id}, 'discarded')">✕</button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (e) {}
}

function copyDraftById(encodedText, contactId) {
  const text = decodeURIComponent(encodedText);
  fetch(`${API_BASE}/drafts/copy`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, contact_id: contactId || 0, queue: true }),
  })
    .then(r => r.json())
    .then(d => showToast("📋 " + (d.message || "Draft copied.")));
}

async function draftFeedback(draftId, action) {
  await fetch(`${API_BASE}/drafts/action`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ draft_id: draftId, action }),
  });
  showToast(action === "approved_example" ? "👍 Saved as preferred style example!" : "Draft archived.");
  loadDrafts();
  loadStatus();
}

async function loadReport() {
  try {
    const data = await fetch(`${API_BASE}/reports/daily`).then(r => r.json());
    document.getElementById("reportContent").textContent = JSON.stringify(data.report, null, 2);
  } catch (e) {}
}

function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result || "";
      const base64 = result.split(",")[1] || "";
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

function initImport() {
  const btn = document.getElementById("importBtn");
  btn.addEventListener("click", async () => {
    const cid = document.getElementById("importContactSelect").value;
    const fileInput = document.getElementById("importFileInput");
    const path = document.getElementById("importFilePath").value.trim();
    const raw = document.getElementById("importRawText").value.trim();
    const myNameHint = document.getElementById("importMyNameHint").value.trim();
    const resBox = document.getElementById("importResult");

    if (!cid) {
      showToast("Please add & select a contact first.");
      return;
    }

    btn.textContent = "⏳ Importing & Calibrating Style...";
    btn.disabled = true;

    try {
      const payload = {
        contact_id: cid,
        file_path: path,
        chat_text: raw,
        my_name_hint: myNameHint,
        calibrate_ai: true,
      };

      if (fileInput.files && fileInput.files.length > 0) {
        const file = fileInput.files[0];
        payload.file_name = file.name;
        payload.file_base64 = await readFileAsBase64(file);
      }

      const data = await fetch(`${API_BASE}/import/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).then(r => r.json());

      if (data.success) {
        let msg = `✅ Imported ${data.inserted} messages (${data.duplicates_skipped} duplicates skipped). Messages detected as yours: ${data.sent_by_me_count}.`;
        if (data.sent_by_me_count === 0 && data.detected_senders && data.detected_senders.length > 0) {
          msg += `\n⚠️ 0 messages matched '${myNameHint}'. Senders found in export: ${data.detected_senders.join(", ")}. Update 'Your Name in This Chat Export' above if needed!`;
        }
        if (data.ai_style_dna) {
          msg += `\n✨ Antigravity calibrated your personal texting DNA!`;
        }
        resBox.style.whiteSpace = "pre-wrap";
        resBox.textContent = msg;
        await loadContacts();
      } else {
        resBox.textContent = `❌ Import failed: ${data.error}`;
      }
    } catch (e) {
      resBox.textContent = `❌ Error: ${e.message}`;
    } finally {
      btn.textContent = "📥 Import & Calibrate Personal Style";
      btn.disabled = false;
    }
  });
}

function showToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 3200);
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}
