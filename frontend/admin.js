(function () {
  "use strict";

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function resetConfirmButton(btn, defaultTextColor, defaultBorderColor) {
    btn.classList.remove("confirming");
    btn.innerHTML = btn.dataset.originalText || btn.dataset.defaultLabel || "Confirm";
    btn.style.background = "";
    btn.style.color = defaultTextColor;
    btn.style.borderColor = defaultBorderColor;
  }

  function armTwoStepConfirm(btn, confirmLabel, defaultTextColor, defaultBorderColor) {
    if (btn.classList.contains("confirming")) {
      clearTimeout(btn._revertTimer);
      return true;
    }

    document.querySelectorAll(".confirming").forEach(other => {
      if (other !== btn) {
        clearTimeout(other._revertTimer);
        resetConfirmButton(other, other.dataset.defaultColor || "", other.dataset.defaultBorder || "");
      }
    });

    btn.classList.add("confirming");
    btn.dataset.originalText = btn.innerHTML;
    btn.dataset.defaultColor = defaultTextColor;
    btn.dataset.defaultBorder = defaultBorderColor;
    btn.innerHTML = confirmLabel;
    btn.style.background = "var(--accent-rose)";
    btn.style.color = "#ffffff";
    btn.style.borderColor = "var(--accent-rose)";

    btn._revertTimer = setTimeout(() => {
      resetConfirmButton(btn, defaultTextColor, defaultBorderColor);
    }, 4000);
    return false;
  }

  // ===== Tab Switching =====
  const navItems = document.querySelectorAll(".nav-item");
  const tabContents = document.querySelectorAll(".tab-content");
  const pageHeading = document.getElementById("pageHeading");
  const pageSubheading = document.getElementById("pageSubheading");

  const tabTitles = {
    "tab-overview": { title: "Resolution & Actions", sub: "Feedback surveys and action tracking" },
    "tab-telemetry": { title: "Live Query Monitor", sub: "Real-time queries, scores, and latency" },
    "tab-persona": { title: "Persona & Tone", sub: "Conversation style and prompt settings" },
    "tab-knowledge": { title: "Knowledge Base", sub: "Document ingestion and vector storage" },
    "tab-widget": { title: "Widget & Embed Code", sub: "Configure and embed the chatbot widget" }
  };

  navItems.forEach(item => {
    item.addEventListener("click", () => {
      const targetTab = item.getAttribute("data-tab");
      navItems.forEach(n => n.classList.remove("active"));
      item.classList.add("active");
      tabContents.forEach(tc => tc.classList.toggle("active", tc.id === targetTab));

      if (tabTitles[targetTab]) {
        if (pageHeading) pageHeading.textContent = tabTitles[targetTab].title;
        if (pageSubheading) pageSubheading.textContent = tabTitles[targetTab].sub;
      }

      if (targetTab === "tab-overview") loadAnalytics();
      if (targetTab === "tab-telemetry") loadTelemetry();
      if (targetTab === "tab-persona") loadPersonaConfig();
      if (targetTab === "tab-knowledge") loadDocuments();
    });
  });

  // ===== Analytics =====
  async function loadAnalytics() {
    try {
      const res = await fetch("/api/admin/analytics");
      if (!res.ok) return;
      const data = await res.json();
      const m = data.metrics || {};

      document.getElementById("kpiResolutionRate").textContent = `${m.resolution_rate_pct}%`;
      document.getElementById("kpiSurveysCount").textContent = `${m.total_surveys} surveys`;
      document.getElementById("kpiAvgRating").textContent = `${m.avg_rating} / 5.0`;
      document.getElementById("kpiPendingActions").textContent = m.pending_actions_count;
      document.getElementById("sidebarActionCount").textContent = m.pending_actions_count;
      const topCsatChip = document.getElementById("topCsatChip");
      if (topCsatChip) topCsatChip.textContent = `CSAT: ${m.avg_rating} / 5.0 ★`;

      const actionsTbody = document.getElementById("actionsQueueTableBody");
      const pending = data.pending_actions || [];

      if (pending.length === 0) {
        actionsTbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:24px;color:var(--text-dim);">✓ All inquiries resolved.</td></tr>`;
      } else {
        actionsTbody.innerHTML = pending.map(item => `
          <tr>
            <td style="font-family:'JetBrains Mono',monospace;font-size:11.5px;color:var(--text-muted);">${escapeHtml(item.timestamp.split(' ')[1] || item.timestamp)}</td>
            <td><strong>${escapeHtml(item.query)}</strong></td>
            <td style="color:var(--accent-rose);font-size:12.5px;">${escapeHtml(item.feedback_text || "Unresolved")}</td>
            <td class="text-center"><span style="color:var(--accent-amber);letter-spacing:1px;font-size:12px;">${'★'.repeat(item.rating)}${'☆'.repeat(5 - item.rating)}</span></td>
            <td class="text-center"><span class="status-pill routed">Action Required</span></td>
            <td class="text-center"><button type="button" class="btn-action-outline resolve-btn" data-id="${escapeHtml(item.id)}" style="padding:4px 11px;font-size:11px;font-weight:600;">Mark Done</button></td>
          </tr>
        `).join("");
      }

      const fbTbody = document.getElementById("feedbackLogsTableBody");
      const recentFb = data.recent_feedbacks || [];

      if (recentFb.length === 0) {
        fbTbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:24px;color:var(--text-dim);">No feedback yet.</td></tr>`;
      } else {
        fbTbody.innerHTML = recentFb.map(f => `
          <tr>
            <td style="font-family:'JetBrains Mono',monospace;font-size:11.5px;color:var(--text-dim);">${escapeHtml(f.timestamp.split(' ')[1] || f.timestamp)}</td>
            <td><strong>${escapeHtml(f.query)}</strong></td>
            <td class="text-center">${f.is_resolved ? '<span class="status-pill grounded">Solved</span>' : '<span class="status-pill routed">Not Solved</span>'}</td>
            <td class="text-center"><span style="color:var(--accent-amber);letter-spacing:1px;font-size:12px;">${'★'.repeat(f.rating)}${'☆'.repeat(5 - f.rating)}</span></td>
            <td style="color:var(--text-muted);font-size:12.5px;">${escapeHtml(f.feedback_text || "-")}</td>
            <td class="text-center">${f.action_taken ? '<span class="status-pill grounded">✓ Done</span>' : '<span class="status-pill routed">Pending</span>'}</td>
          </tr>
        `).join("");
      }
    } catch (e) {
      console.error("Analytics error:", e);
    }
  }

  const actionsQueueBody = document.getElementById("actionsQueueTableBody");
  if (actionsQueueBody) {
    actionsQueueBody.addEventListener("click", async function (e) {
      const btn = e.target.closest(".resolve-btn");
      if (!btn) return;
      const id = btn.getAttribute("data-id");
      const note = prompt("Action taken:", "Updated knowledge base");
      if (note !== null) {
        await fetch(`/api/admin/actions/${encodeURIComponent(id)}/resolve`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action_note: note })
        });
        loadAnalytics();
      }
    });
  }

  document.getElementById("refreshActionsBtn").addEventListener("click", loadAnalytics);

  // ===== Documents =====
  function showDocAlert(msg, type = "success") {
    const alertBox = document.getElementById("platformUploadAlert");
    if (!alertBox) return;
    alertBox.style.display = "block";
    if (type === "success") {
      alertBox.style.background = "rgba(16,185,129,0.12)";
      alertBox.style.color = "#059669";
      alertBox.style.border = "1px solid rgba(16,185,129,0.3)";
    } else if (type === "error") {
      alertBox.style.background = "rgba(225,29,72,0.12)";
      alertBox.style.color = "#e11d48";
      alertBox.style.border = "1px solid rgba(225,29,72,0.3)";
    } else {
      alertBox.style.background = "rgba(59,130,246,0.12)";
      alertBox.style.color = "#2563eb";
      alertBox.style.border = "1px solid rgba(59,130,246,0.3)";
    }
    alertBox.textContent = msg;
    setTimeout(() => {
      if (alertBox.textContent === msg) alertBox.style.display = "none";
    }, 4000);
  }

  async function loadDocuments() {
    try {
      const res = await fetch("/api/admin/documents");
      if (!res.ok) return;
      const data = await res.json();

      const kpi = document.getElementById("kpiChunksCount");
      if (kpi) kpi.textContent = data.total_chunks;
      const sb = document.getElementById("sidebarChunkCount");
      if (sb) sb.textContent = `${data.total_chunks}`;

      const tbody = document.getElementById("documentsTableBody");
      if (!tbody) return;

      if (!data.documents || data.documents.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:24px;color:var(--text-dim);">No documents in vector database. Upload files above.</td></tr>`;
        return;
      }

      tbody.innerHTML = data.documents.map(doc => {
        const safeName = escapeHtml(doc.source_name);
        const ext = escapeHtml(doc.source_name.split('.').pop().toUpperCase());
        return `
          <tr>
            <td><strong>${safeName}</strong></td>
            <td><span class="status-pill badge-mono">${ext}</span></td>
            <td><strong>${escapeHtml(doc.chunk_count)}</strong></td>
            <td style="color:var(--accent-emerald);font-weight:500;">ChromaDB</td>
            <td><span class="status-pill grounded">● Active</span></td>
            <td>
              <button type="button" class="btn-action-outline delete-doc-btn" data-doc="${safeName}" title="Delete this document and all its chunks" style="padding:4px 11px;font-size:11.5px;color:var(--accent-rose);font-weight:600;border-color:rgba(225,29,72,0.35);cursor:pointer;transition:all 0.15s ease;">
                🗑️ Delete
              </button>
            </td>
          </tr>
        `;
      }).join("");
    } catch (e) {
      console.error("Documents error:", e);
    }
  }

  const docsTableBody = document.getElementById("documentsTableBody");
  if (docsTableBody) {
    docsTableBody.addEventListener("click", async function (e) {
      const btn = e.target.closest(".delete-doc-btn");
      if (!btn) return;
      const docName = btn.getAttribute("data-doc");
      if (!docName) return;

      if (!armTwoStepConfirm(btn, "⚠️ Confirm?", "var(--accent-rose)", "rgba(225,29,72,0.35)")) {
        return;
      }

      btn.disabled = true;
      btn.innerHTML = "Deleting...";
      btn.style.opacity = "0.7";

      try {
        const res = await fetch(`/api/admin/documents/${encodeURIComponent(docName)}`, { method: "DELETE" });
        const result = await res.json();
        if (res.ok) {
          showDocAlert(`✓ Deleted '${docName}' (${result.chunks_deleted || 0} chunks removed)`, "success");
        } else {
          showDocAlert(`Failed to delete '${docName}': ${result.detail || "Server error"}`, "error");
        }
      } catch (err) {
        showDocAlert(`Network error: ${err.message}`, "error");
      } finally {
        await loadDocuments();
      }
    });
  }

  // ===== Telemetry =====
  async function loadTelemetry() {
    try {
      const res = await fetch("/api/admin/logs?limit=50");
      if (!res.ok) return;
      const data = await res.json();

      document.getElementById("sidebarLogCount").textContent = (data.metrics && data.metrics.total_queries) || 0;

      const fullTable = document.getElementById("telemetryFullLogsTable");
      if (data.logs.length === 0) {
        fullTable.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-dim);padding:24px;">No queries yet.</td></tr>`;
      } else {
        fullTable.innerHTML = data.logs.map(l => `
          <tr>
            <td style="font-family:'JetBrains Mono',monospace;font-size:11px;color:var(--text-dim);">${escapeHtml(l.timestamp.split(' ')[1] || l.timestamp)}</td>
            <td><strong>${escapeHtml(l.query)}</strong></td>
            <td>${l.is_fallback ? '<span class="status-pill routed">Routed</span>' : '<span class="status-pill grounded">Grounded</span>'}</td>
            <td>${l.is_fallback ? '0%' : `<strong>${Math.round(l.top_similarity * 100)}%</strong> (${escapeHtml(l.sources_count)})`}</td>
            <td>${l.routed_department ? `<strong>${escapeHtml(l.routed_department)}</strong>` : '<span style="color:var(--text-dim);">-</span>'}</td>
            <td style="font-family:'JetBrains Mono',monospace;font-size:11px;">${escapeHtml(l.latency_ms)} ms</td>
          </tr>
        `).join("");
      }
    } catch (e) {
      console.error("Telemetry error:", e);
    }
  }

  setInterval(() => {
    if (document.hidden) return;
    const autoCheckbox = document.getElementById("autoRefreshCheckbox");
    if (autoCheckbox && autoCheckbox.checked) {
      const overviewActive = document.getElementById("tab-overview").classList.contains("active");
      const telemetryActive = document.getElementById("tab-telemetry").classList.contains("active");
      if (telemetryActive) loadTelemetry();
      if (overviewActive) loadAnalytics();
    }
  }, 3000);

  document.getElementById("manualRefreshLogsBtn").addEventListener("click", loadTelemetry);
  document.getElementById("clearLogsBtn").addEventListener("click", async () => {
    await fetch("/api/admin/logs", { method: "DELETE" });
    loadTelemetry();
  });

  // ===== File Upload =====
  const dropzone = document.getElementById("platformDropzone");
  const fileInput = document.getElementById("platformFileInput");
  const alertBox = document.getElementById("platformUploadAlert");

  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) uploadFile(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) uploadFile(fileInput.files[0]);
  });

  async function uploadFile(file) {
    alertBox.style.display = "block";
    alertBox.style.background = "rgba(59,130,246,0.1)";
    alertBox.style.color = "#2563eb";
    alertBox.textContent = `Uploading '${file.name}'...`;

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/admin/upload", { method: "POST", body: formData });
      const data = await res.json();
      if (res.ok) {
        alertBox.style.background = "rgba(16,185,129,0.1)";
        alertBox.style.color = "#059669";
        alertBox.textContent = `'${data.filename}' indexed — ${data.chunks_added} chunks added.`;
        loadDocuments();
      } else {
        alertBox.style.background = "rgba(225,29,72,0.1)";
        alertBox.style.color = "#e11d48";
        alertBox.textContent = `Error: ${data.detail || "Upload failed"}`;
      }
    } catch (e) {
      alertBox.style.background = "rgba(225,29,72,0.1)";
      alertBox.style.color = "#e11d48";
      alertBox.textContent = `Network error: ${e.message}`;
    }
  }

  const clearAllBtn = document.getElementById("clearAllDocsBtn");
  if (clearAllBtn) {
    clearAllBtn.addEventListener("click", async () => {
      if (!armTwoStepConfirm(clearAllBtn, "⚠️ Confirm Clear All?", "#e11d48", "")) {
        return;
      }

      clearAllBtn.disabled = true;
      clearAllBtn.innerHTML = "Clearing...";

      try {
        const res = await fetch("/api/admin/documents", { method: "DELETE" });
        const data = await res.json();
        if (res.ok) {
          showDocAlert("✓ Knowledge base cleared successfully.", "success");
        } else {
          showDocAlert(`Failed to clear: ${data.detail || "Server error"}`, "error");
        }
      } catch (err) {
        showDocAlert(`Network error: ${err.message}`, "error");
      } finally {
        clearAllBtn.disabled = false;
        resetConfirmButton(clearAllBtn, "#e11d48", "");
        await loadDocuments();
      }
    });
  }

  const refreshDocsBtn = document.getElementById("refreshDocsBtn");
  if (refreshDocsBtn) {
    refreshDocsBtn.addEventListener("click", async () => {
      refreshDocsBtn.disabled = true;
      const origText = refreshDocsBtn.innerHTML;
      refreshDocsBtn.innerHTML = "⟳ Refreshing...";
      try {
        await loadDocuments();
        showDocAlert("✓ Document list refreshed", "info");
      } finally {
        refreshDocsBtn.innerHTML = origText;
        refreshDocsBtn.disabled = false;
      }
    });
  }

  // ===== Widget Configurator =====
  function updateEmbedSnippet() {
    const rawOrigin = (document.getElementById("cfgApiUrl")?.value || "https://ai.ukm.edu.pk").trim();
    const origin = rawOrigin.replace(/\/+$/, "") || "https://ai.ukm.edu.pk";
    const uName = document.getElementById("cfgUniversityName").value || "University of Kamalia";
    const bName = document.getElementById("cfgBotName").value || "UKM Assistant";
    const color = document.getElementById("cfgPrimaryColor").value || "#0f223d";
    const pos = document.getElementById("cfgPosition").value || "bottom-right";

    document.getElementById("generatedEmbedCode").textContent =
      `<!-- UKM AI Chatbot Widget (Web Component & Shadow DOM) -->\n<script\n  src="${origin}/chatbot-widget.min.js"\n  data-api-url="${origin}"\n  data-site-key="ukm_live_widget_key_2026"\n  data-bot-name="${bName}"\n  data-university-name="${uName}"\n  data-primary-color="${color}"\n  data-position="${pos}"\n  defer>\n<\/script>`;
  }

  ["cfgApiUrl", "cfgUniversityName", "cfgBotName", "cfgPrimaryColor", "cfgPosition"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("input", updateEmbedSnippet);
  });
  updateEmbedSnippet();

  document.getElementById("copyEmbedBtn").addEventListener("click", () => {
    const code = document.getElementById("generatedEmbedCode").textContent;
    navigator.clipboard.writeText(code).then(() => {
      const btn = document.getElementById("copyEmbedBtn");
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = "Copy"; }, 2000);
    });
  });

  // ===== Chat Widget Preview =====
  function openChatWidget() {
    const host = document.getElementById("university-chatbot-host");
    if (host && host.shadowRoot) {
      const launcher = host.shadowRoot.getElementById("launcherBtn");
      if (launcher) launcher.click();
    }
  }

  document.getElementById("openChatbotPreviewBtn").addEventListener("click", openChatWidget);

  // ===== Persona =====
  let selectedTone = "empathetic";
  let selectedLength = "balanced";
  let selectedStrictness = "conversational";

  const toneCards = document.querySelectorAll(".tone-card");
  toneCards.forEach(card => {
    card.addEventListener("click", function () {
      toneCards.forEach(c => c.classList.remove("selected"));
      this.classList.add("selected");
      selectedTone = this.getAttribute("data-tone");
    });
  });

  const lenButtons = [
    document.getElementById("lenBtnConcise"),
    document.getElementById("lenBtnBalanced"),
    document.getElementById("lenBtnDetailed")
  ];
  lenButtons.forEach(btn => {
    if (!btn) return;
    btn.addEventListener("click", function () {
      lenButtons.forEach(b => b && b.classList.remove("active"));
      this.classList.add("active");
      selectedLength = this.getAttribute("data-len");
    });
  });

  const strictButtons = [
    document.getElementById("strictBtnConversational"),
    document.getElementById("strictBtnGuided"),
    document.getElementById("strictBtnStrict")
  ];
  strictButtons.forEach(btn => {
    if (!btn) return;
    btn.addEventListener("click", function () {
      strictButtons.forEach(b => b && b.classList.remove("active"));
      this.classList.add("active");
      selectedStrictness = this.getAttribute("data-strict");
    });
  });

  async function loadPersonaConfig() {
    try {
      const res = await fetch("/api/admin/persona/config");
      if (!res.ok) return;
      const data = await res.json();

      selectedTone = data.tone || "empathetic";
      selectedLength = data.response_length || "balanced";
      selectedStrictness = data.strictness || "conversational";

      toneCards.forEach(c => c.classList.toggle("selected", c.getAttribute("data-tone") === selectedTone));
      lenButtons.forEach(b => { if (b) b.classList.toggle("active", b.getAttribute("data-len") === selectedLength); });
      strictButtons.forEach(b => { if (b) b.classList.toggle("active", b.getAttribute("data-strict") === selectedStrictness); });

      if (data.greeting !== undefined) document.getElementById("personaGreetingInput").value = data.greeting;
      if (data.fallback_message !== undefined) document.getElementById("personaFallbackInput").value = data.fallback_message;
      if (data.custom_system_prompt !== undefined) document.getElementById("personaCustomPrompt").value = data.custom_system_prompt;
    } catch (e) {
      console.error("Persona error:", e);
    }
  }

  document.getElementById("savePersonaBtn").addEventListener("click", async () => {
    const statusEl = document.getElementById("personaSaveStatus");
    statusEl.textContent = "Saving...";
    statusEl.style.color = "#2563eb";

    try {
      const res = await fetch("/api/admin/persona/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tone: selectedTone,
          response_length: selectedLength,
          strictness: selectedStrictness,
          greeting: document.getElementById("personaGreetingInput").value.trim(),
          fallback_message: document.getElementById("personaFallbackInput").value.trim(),
          custom_system_prompt: document.getElementById("personaCustomPrompt").value.trim()
        })
      });
      if (res.ok) {
        statusEl.textContent = "✓ Saved";
        statusEl.style.color = "#059669";
        setTimeout(() => { statusEl.textContent = ""; }, 3000);
      } else {
        statusEl.textContent = "Error saving";
        statusEl.style.color = "#e11d48";
      }
    } catch (e) {
      statusEl.textContent = `Error: ${e.message}`;
      statusEl.style.color = "#e11d48";
    }
  });

  // ===== Init =====
  loadAnalytics();
  loadDocuments();
  loadTelemetry();
  loadPersonaConfig();
})();

