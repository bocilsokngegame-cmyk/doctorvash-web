(function () {
  const root = document.getElementById("dashboard-root");
  if (!root) return;

  const guildId = root.dataset.guildId;
  const guildName = root.dataset.guildName || "Kediaman Agung";
  const isPremium = root.dataset.isPremium === "true";

  const toastEl = document.getElementById("vash-toast");
  const unsavedBar = document.getElementById("unsaved-bar");

  function showToast(msg, isError) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.style.borderColor = isError ? "#8A4A4A" : "#E5E5E5";
    toastEl.classList.add("show");
    setTimeout(() => toastEl.classList.remove("show"), 4200);
  }

  // Tab navigation
  const navBtns = document.querySelectorAll(".dash-nav-btn");
  const tabPanels = document.querySelectorAll(".tab-panel");
  navBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      navBtns.forEach((b) => b.classList.toggle("active", b === btn));
      tabPanels.forEach((p) => p.classList.toggle("active", p.id === "tab-" + target));
      const url = new URL(window.location.href);
      url.searchParams.set("tab", target);
      window.history.replaceState({}, "", url.toString());
    });
  });

  // Track unsaved changes across all [data-config-field] controls
  const fields = document.querySelectorAll("[data-config-field]");
  const initialSnapshot = {};
  fields.forEach((el) => {
    initialSnapshot[el.dataset.configField] = el.type === "checkbox" ? el.checked : el.value;
  });

  function setDirty(dirty) {
    if (unsavedBar) unsavedBar.classList.toggle("visible", dirty);
  }

  fields.forEach((el) => {
    const evt = el.type === "checkbox" || el.tagName === "SELECT" ? "change" : "input";
    el.addEventListener(evt, () => {
      setDirty(true);
      if (el.dataset.preview === "welcome") {
        scheduleWelcomePreview();
      } else if (el.dataset.preview === "rank") {
        scheduleRankPreview();
      }
    });
  });

  // Quick variable chips
  document.querySelectorAll(".var-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const targetId = chip.dataset.target;
      const textarea = document.getElementById(targetId);
      if (!textarea) return;
      const token = chip.dataset.token;
      const start = textarea.selectionStart || textarea.value.length;
      const end = textarea.selectionEnd || textarea.value.length;
      textarea.value = textarea.value.slice(0, start) + token + textarea.value.slice(end);
      textarea.focus();
      setDirty(true);
      scheduleWelcomePreview();
    });
  });

  // Live Welcome Card & Discord Dark-Mode Preview
  let welcomeTimer = null;
  function renderDiscordLiveText() {
    const msgEl = document.getElementById("welcome_message");
    const previewMsgEl = document.getElementById("discord-live-message");
    const accentEl = document.getElementById("embed_accent_color");
    const embedCard = document.getElementById("discord-live-embed");
    if (msgEl && previewMsgEl) {
      let txt = msgEl.value || "";
      txt = txt
        .replace(/\{user\}/gi, "Tamu Terhormat")
        .replace(/\{mention\}/gi, "@Tamu Terhormat")
        .replace(/\{server\}/gi, guildName)
        .replace(/\{membercount\}/gi, "128")
        .replace(/\{inviter\}/gi, "Concierge Utama");
      previewMsgEl.textContent = txt;
    }
    if (embedCard && accentEl && isPremium) {
      embedCard.style.borderLeftColor = accentEl.value || "#E5E5E5";
    }
  }

  function scheduleWelcomePreview() {
    renderDiscordLiveText();
    clearTimeout(welcomeTimer);
    welcomeTimer = setTimeout(() => {
      const img = document.getElementById("welcome-card-preview-img");
      if (!img) return;
      const params = new URLSearchParams({
        username: "Tamu Terhormat",
        title: (document.getElementById("welcome_card_title") || {}).value || "SELAMAT DATANG",
        subtitle: (document.getElementById("welcome_card_subtitle") || {}).value || "",
        font: (document.getElementById("welcome_font_family") || {}).value || "serif",
        text_color: (document.getElementById("welcome_text_color") || {}).value || "#F5F5F0",
        frame_color: (document.getElementById("welcome_frame_color") || {}).value || "#E5E5E5",
        bg_url: (document.getElementById("welcome_bg_url") || {}).value || "",
        _t: String(Date.now()),
      });
      img.src = `/api/guilds/${guildId}/preview/welcome.png?${params.toString()}`;
    }, 280);
  }

  let rankTimer = null;
  function scheduleRankPreview() {
    clearTimeout(rankTimer);
    rankTimer = setTimeout(() => {
      const img = document.getElementById("rank-card-preview-img");
      if (!img) return;
      const params = new URLSearchParams({
        username: "Tamu Terhormat",
        font: (document.getElementById("rank_font_family") || {}).value || "serif",
        accent_color: (document.getElementById("rank_accent_color") || {}).value || "#E5E5E5",
        _t: String(Date.now()),
      });
      img.src = `/api/guilds/${guildId}/preview/rank.png?${params.toString()}`;
    }, 280);
  }

  renderDiscordLiveText();

  // Save & Revert Config
  const btnSave = document.getElementById("btn-save-config");
  const btnDiscard = document.getElementById("btn-discard-config");

  if (btnDiscard) {
    btnDiscard.addEventListener("click", () => {
      fields.forEach((el) => {
        const key = el.dataset.configField;
        if (el.type === "checkbox") el.checked = Boolean(initialSnapshot[key]);
        else el.value = initialSnapshot[key] ?? "";
      });
      setDirty(false);
      scheduleWelcomePreview();
    });
  }

  if (btnSave) {
    btnSave.addEventListener("click", async () => {
      const payload = {};
      fields.forEach((el) => {
        const key = el.dataset.configField;
        if (el.type === "checkbox") payload[key] = el.checked;
        else if (el.type === "number") payload[key] = Number(el.value || 0);
        else if (el.dataset.multiSelect === "true") {
          payload[key] = Array.from(el.selectedOptions).map((o) => o.value);
        } else payload[key] = el.value;
      });
      try {
        const res = await fetch(`/api/guilds/${guildId}/config`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Gagal menyimpan");
        fields.forEach((el) => {
          initialSnapshot[el.dataset.configField] = el.type === "checkbox" ? el.checked : el.value;
        });
        setDirty(false);
        showToast("Titah telah dilaksanakan. Pengaturan baru kini berlaku di kediaman Anda.", false);
      } catch (err) {
        showToast(
          err.message || "Mohon maaf, terjadi kekeliruan kecil di balik tirai. Silakan coba sesaat lagi.",
          true
        );
      }
    });
  }

  // Background Upload
  const bgUploadInput = document.getElementById("welcome-bg-upload");
  if (bgUploadInput) {
    bgUploadInput.addEventListener("change", async () => {
      if (!bgUploadInput.files || !bgUploadInput.files[0]) return;
      const form = new FormData();
      form.append("file", bgUploadInput.files[0]);
      try {
        const res = await fetch(`/api/guilds/${guildId}/upload-bg?target=welcome`, {
          method: "POST",
          body: form,
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Upload gagal");
        const bgUrlInput = document.getElementById("welcome_bg_url");
        if (bgUrlInput) bgUrlInput.value = data.url;
        initialSnapshot["welcome_bg_url"] = data.url;
        scheduleWelcomePreview();
        showToast("Latar belakang kartu berhasil diunggah.", false);
      } catch (err) {
        showToast(err.message || "Mohon maaf, terjadi kekeliruan kecil di balik tirai.", true);
      }
    });
  }

  // Create Role Panel
  const panelForm = document.getElementById("form-create-panel");
  if (panelForm) {
    panelForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const roleSelect = document.getElementById("panel-role-id");
      const selectedOpt = roleSelect.options[roleSelect.selectedIndex];
      const payload = {
        title: document.getElementById("panel-title").value,
        description: document.getElementById("panel-desc").value,
        channel_id: document.getElementById("panel-channel-id").value,
        ui_type: document.getElementById("panel-ui-type").value,
        mode: document.getElementById("panel-mode").value,
        items: [
          {
            role_id: roleSelect.value,
            role_name: selectedOpt ? selectedOpt.text : "Lencana",
            label: document.getElementById("panel-item-label").value || (selectedOpt ? selectedOpt.text : "Lencana"),
            emoji: document.getElementById("panel-item-emoji").value || null,
          },
        ],
      };
      try {
        const res = await fetch(`/api/guilds/${guildId}/panels`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Gagal membuat panel");
        window.location.href = `/dashboard/${guildId}?tab=roles`;
      } catch (err) {
        showToast(err.message, true);
      }
    });
  }

  // Delete / Publish Role Panel
  document.querySelectorAll("[data-delete-panel]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.deletePanel;
      const res = await fetch(`/api/guilds/${guildId}/panels/${id}`, { method: "DELETE" });
      if (res.ok) window.location.reload();
    });
  });

  document.querySelectorAll("[data-publish-panel]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.publishPanel;
      const res = await fetch(`/api/guilds/${guildId}/panels/${id}/publish`, { method: "POST" });
      const data = await res.json();
      if (res.ok) showToast(data.message || "Panel berhasil dikirim ke saluran Discord.", false);
      else showToast(data.detail || "Gagal menerbitkan panel.", true);
    });
  });

  // Send Custom Concierge DM
  const dmForm = document.getElementById("form-send-dm");
  if (dmForm) {
    dmForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        recipient_id: document.getElementById("dm-recipient-id").value,
        title: document.getElementById("dm-title").value,
        content: document.getElementById("dm-content").value,
        use_embed: document.getElementById("dm-use-embed").checked,
      };
      try {
        const res = await fetch(`/api/guilds/${guildId}/dm/send`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Gagal mengirim surat");
        showToast("Titah telah dilaksanakan. Surat Concierge tercatat di buku audit.", false);
        setTimeout(() => window.location.reload(), 900);
      } catch (err) {
        showToast(err.message, true);
      }
    });
  }

  // Custom Commands, Role Rewards, Shop Items, Social Feeds
  const ccForm = document.getElementById("form-custom-cmd");
  if (ccForm) {
    ccForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const res = await fetch(`/api/guilds/${guildId}/custom-commands`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          trigger: document.getElementById("cc-trigger").value,
          response: document.getElementById("cc-response").value,
          use_embed: document.getElementById("cc-embed").checked,
        }),
      });
      const data = await res.json();
      if (!res.ok) showToast(data.detail || "Gagal menambah perintah.", true);
      else window.location.href = `/dashboard/${guildId}?tab=utility`;
    });
  }

  document.querySelectorAll("[data-delete-cmd]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const res = await fetch(`/api/guilds/${guildId}/custom-commands/${btn.dataset.deleteCmd}`, {
        method: "DELETE",
      });
      if (res.ok) window.location.href = `/dashboard/${guildId}?tab=utility`;
    });
  });

  const feedForm = document.getElementById("form-social-feed");
  if (feedForm) {
    feedForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const res = await fetch(`/api/guilds/${guildId}/feeds`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          platform: document.getElementById("feed-platform").value,
          target_handle: document.getElementById("feed-target").value,
          discord_channel_id: document.getElementById("feed-channel").value,
          custom_message: document.getElementById("feed-message").value || null,
        }),
      });
      const data = await res.json();
      if (!res.ok) showToast(data.detail || "Gagal menambah notifikasi sosial.", true);
      else window.location.href = `/dashboard/${guildId}?tab=utility`;
    });
  }

  document.querySelectorAll("[data-delete-feed]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const res = await fetch(`/api/guilds/${guildId}/feeds/${btn.dataset.deleteFeed}`, {
        method: "DELETE",
      });
      if (res.ok) window.location.href = `/dashboard/${guildId}?tab=utility`;
    });
  });

  const rewardForm = document.getElementById("form-role-reward");
  if (rewardForm) {
    rewardForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const sel = document.getElementById("reward-role-id");
      const res = await fetch(`/api/guilds/${guildId}/role-rewards`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          level: Number(document.getElementById("reward-level").value),
          role_id: sel.value,
          role_name: sel.options[sel.selectedIndex]?.text || "Lencana",
        }),
      });
      if (res.ok) window.location.href = `/dashboard/${guildId}?tab=utility`;
    });
  }

  const shopForm = document.getElementById("form-shop-item");
  if (shopForm) {
    shopForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const res = await fetch(`/api/guilds/${guildId}/shop-items`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: document.getElementById("shop-name").value,
          price: Number(document.getElementById("shop-price").value),
          description: document.getElementById("shop-desc").value,
        }),
      });
      if (res.ok) window.location.href = `/dashboard/${guildId}?tab=utility`;
    });
  }
})();
