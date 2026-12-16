/**
 * MERIDIENS // CONTINUUM — Metaprogramming Console Controller
 * Fetches role-filtered institutional logbook entries from FastAPI RBAC backend,
 * renders timeline dependency graph, L0 hold-point validation sign-offs,
 * L0 entry composer & token manager, and L0/L1 peer annotations.
 */
(function () {
  const STORAGE_KEYS = {
    token: "meridiens_continuum_session",
    user: "meridiens_continuum_user",
    apiBase: "meridiens_continuum_api_base"
  };

  const ROLE_DESCRIPTIONS = {
    L0: "Architect Clearance — Full visibility of drafts & validated records, hold-point sign-off ([ VALIDATE & LOCK ENTRY ]), logbook authoring, and L1–L3 token governance.",
    L1: "Collaborator Clearance — Access to technical engineering logs, cross-audit diffs, open RFC architecture questions, and structured PEER_ANNOTATION submission.",
    L2: "Institutional Partner Clearance — Read-only view of Issam-validated continuum milestones, verification proofs, and OTVB roadmap provenance (internal drafts hidden).",
    L3: "Curated Reader Clearance — Read-only view of curated, validated institutional continuum chronicles."
  };

  let state = {
    apiBase: "",
    sessionToken: null,
    user: null,
    entries: []
  };

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function resolveApiBase() {
    const saved = sessionStorage.getItem(STORAGE_KEYS.apiBase);
    if (saved) return saved.replace(/\/+$/, "");
    const meta = document.querySelector('meta[name="continuum-api"]');
    if (meta && meta.content) return meta.content.replace(/\/+$/, "");
    return "";
  }

  async function apiFetch(path, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (state.sessionToken) {
      headers["Authorization"] = `Bearer ${state.sessionToken}`;
    }
    const res = await fetch(`${state.apiBase}${path}`, Object.assign({}, options, { headers }));
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(data.detail || `Request failed (HTTP ${res.status})`);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  function clearSessionAndShowGate(message) {
    sessionStorage.removeItem(STORAGE_KEYS.token);
    sessionStorage.removeItem(STORAGE_KEYS.user);
    state.sessionToken = null;
    state.user = null;
    state.entries = [];

    document.getElementById("console-view").hidden = true;
    document.getElementById("session-user-badge").hidden = true;
    document.getElementById("btn-logout").hidden = true;
    document.getElementById("auth-gate-view").hidden = false;

    const errBox = document.getElementById("gate-error");
    if (message) {
      errBox.textContent = message;
      errBox.hidden = false;
    } else {
      errBox.hidden = true;
    }
  }

  async function refreshHealthPill() {
    try {
      const h = await apiFetch("/api/health");
      const pill = document.getElementById("otc-sync-pill");
      if (pill && h.otc_target) {
        const syncText = h.otc_logbook_synced ? "LOGBOOK SYNCED" : "LOCAL MODE";
        pill.innerHTML = `<span class="meta-dot"></span>OTC ${escapeHtml(h.otc_target)} &middot; ${syncText}`;
      }
    } catch (_) {
      // Non-fatal
    }
  }

  function renderTimeline(entries) {
    const rail = document.getElementById("continuum-timeline");
    if (!entries.length) {
      rail.innerHTML = `<div class="meta-empty">No entries visible for your current access tier.</div>`;
      return;
    }

    rail.innerHTML = entries
      .map((entry, idx) => {
        const isValidated = entry.governance_status === "VALIDATED_BY_ISSAM";
        const statusCls = isValidated ? "node-validated" : "node-pending";
        const arrow = idx < entries.length - 1 ? `<div class="meta-timeline-edge" aria-hidden="true"></div>` : "";
        return `
          <a href="#${escapeHtml(entry.entry_id)}" class="meta-timeline-node ${statusCls}">
            <div class="meta-node-top">
              <span class="meta-node-stage">${escapeHtml(entry.stage_label)}</span>
              <span class="meta-node-dot"></span>
            </div>
            <div class="meta-node-id">${escapeHtml(entry.entry_id)}</div>
            <div class="meta-node-date">${escapeHtml(entry.entry_date)} &middot; ${escapeHtml(entry.visibility)}</div>
          </a>
          ${arrow}
        `;
      })
      .join("");
  }

  function renderEntries(entries) {
    const container = document.getElementById("entries-stream");
    const role = state.user.role;
    const isL0 = role === "L0";
    const canAnnotate = role === "L0" || role === "L1";

    const validatedCount = entries.filter((e) => e.governance_status === "VALIDATED_BY_ISSAM").length;
    const pendingCount = entries.length - validatedCount;
    document.getElementById("metric-visible").textContent = String(entries.length);
    document.getElementById("metric-validated").textContent = String(validatedCount);
    document.getElementById("metric-pending").textContent = String(pendingCount);

    if (!entries.length) {
      container.innerHTML = `<div class="meta-empty">No institutional log entries are assigned to tier ${escapeHtml(role)}.</div>`;
      return;
    }

    container.innerHTML = entries
      .map((entry) => {
        const isValidated = entry.governance_status === "VALIDATED_BY_ISSAM";
        const govBadgeClass = isValidated ? "badge-validated" : "badge-pending";
        const commitBadges = (entry.commit_refs || [])
          .map(
            (c) => `
              <span class="meta-commit-chip" title="${escapeHtml(c.note || "")}">
                <strong>${escapeHtml(c.repo)}</strong> :: ${escapeHtml(c.ref)}
              </span>
            `
          )
          .join("");

        const sealBlock = isValidated && entry.validation_seal_sha256
          ? `
            <div class="meta-seal-strip">
              <span><strong>SEALED BY:</strong> ${escapeHtml(entry.validated_by || "Issam Kadri")}</span>
              <span><strong>UTC:</strong> ${escapeHtml(entry.validated_at || "")}</span>
              <span class="meta-seal-hash"><strong>SHA-256:</strong> ${escapeHtml(entry.validation_seal_sha256.slice(0, 24))}&hellip;</span>
            </div>
          `
          : "";

        const l0ValidateControl = isL0 && !isValidated
          ? `
            <div class="meta-holdpoint-bar">
              <div class="meta-holdpoint-controls">
                <label for="promote-${escapeHtml(entry.entry_id)}">Visibility on lock:</label>
                <select id="promote-${escapeHtml(entry.entry_id)}" class="meta-inline-select">
                  <option value="L1_COLLAB" ${entry.visibility === "L1_COLLAB" ? "selected" : ""}>L1_COLLAB</option>
                  <option value="L2_PARTNER" ${entry.visibility === "L2_PARTNER" ? "selected" : ""}>L2_PARTNER</option>
                  <option value="L3_CURATED" ${entry.visibility === "L3_CURATED" ? "selected" : ""}>L3_CURATED</option>
                </select>
                <button type="button" class="meta-btn meta-btn-gold" data-validate-id="${escapeHtml(entry.entry_id)}">
                  [ VALIDATE &amp; LOCK ENTRY ]
                </button>
              </div>
              <span class="meta-holdpoint-hint">Hold-point sign-off computes deterministic SHA-256 seal &amp; audit event.</span>
            </div>
          `
          : "";

        const rfcBlock = canAnnotate && entry.rfc_questions && entry.rfc_questions.length
          ? `
            <div class="meta-rfc-zone">
              <div class="meta-subzone-title">OPEN ARCHITECTURE RFC QUESTIONS (L0&ndash;L1 COLLABORATION)</div>
              <ol class="meta-rfc-list">
                ${entry.rfc_questions.map((q) => `<li>${escapeHtml(q)}</li>`).join("")}
              </ol>
            </div>
          `
          : "";

        const annItems = (entry.peer_annotations || [])
          .map(
            (a) => `
              <div class="meta-ann-item">
                <div class="meta-ann-meta">
                  <span class="meta-ann-cat">${escapeHtml(a.category)}</span>
                  <strong>${escapeHtml(a.author_name)}</strong> (${escapeHtml(a.author_role)})
                  <span>&middot; ${escapeHtml(a.created_at)}</span>
                </div>
                <p class="meta-ann-body">${escapeHtml(a.body)}</p>
              </div>
            `
          )
          .join("");

        const annBlock = canAnnotate
          ? `
            <div class="meta-annotations-zone">
              <div class="meta-subzone-title">PEER ANNOTATIONS (${(entry.peer_annotations || []).length})</div>
              <div class="meta-ann-list">
                ${annItems || `<div class="meta-ann-empty">No peer annotations recorded yet.</div>`}
              </div>
              <form class="meta-ann-form" data-annotate-entry="${escapeHtml(entry.entry_id)}">
                <select name="category" class="meta-inline-select">
                  <option value="RFC_RESPONSE">RFC_RESPONSE</option>
                  <option value="AUDIT_NOTE">AUDIT_NOTE</option>
                  <option value="EDGE_CASE">EDGE_CASE</option>
                  <option value="DESIGN_NOTE">DESIGN_NOTE</option>
                </select>
                <input type="text" name="body" placeholder="Attach structured PEER_ANNOTATION to ${escapeHtml(entry.entry_id)}..." required minlength="4">
                <button type="submit" class="meta-btn meta-btn-outline">Submit Annotation</button>
              </form>
            </div>
          `
          : "";

        return `
          <article class="meta-log-entry ${isValidated ? "entry-validated" : "entry-pending"}" id="${escapeHtml(entry.entry_id)}">
            <header class="meta-entry-header">
              <div class="meta-entry-id-row">
                <span class="meta-stage-tag">${escapeHtml(entry.stage_label)}</span>
                <span class="meta-entry-id">${escapeHtml(entry.entry_id)}</span>
                <span class="meta-entry-date">${escapeHtml(entry.entry_date)}</span>
                ${entry.parent_id ? `<span class="meta-parent-ref">&larr; ${escapeHtml(entry.parent_id)}</span>` : ""}
              </div>
              <div class="meta-entry-badges">
                <span class="meta-gov-badge ${govBadgeClass}">${escapeHtml(entry.governance_status)}</span>
                <span class="meta-vis-badge">${escapeHtml(entry.visibility)}</span>
              </div>
            </header>

            <h2 class="meta-entry-title">${escapeHtml(entry.title)}</h2>

            <div class="meta-four-grid">
              <div class="meta-quad quad-intuition">
                <span class="meta-quad-label">01 // INTUITION</span>
                <p>${escapeHtml(entry.intuition)}</p>
              </div>
              <div class="meta-quad quad-audit">
                <span class="meta-quad-label">02 // FALSIFICATION / AUDIT</span>
                <p>${escapeHtml(entry.falsification_audit)}</p>
              </div>
              <div class="meta-quad quad-invariant">
                <span class="meta-quad-label">03 // INVARIANT LOCKED</span>
                <p>${escapeHtml(entry.invariant_locked)}</p>
              </div>
              <div class="meta-quad quad-governance">
                <span class="meta-quad-label">04 // GOVERNANCE &amp; PROVENANCE</span>
                <div class="meta-commits-wrap">${commitBadges || `<span class="meta-field-hint">No linked commits</span>`}</div>
                ${sealBlock}
              </div>
            </div>

            ${l0ValidateControl}
            ${rfcBlock}
            ${annBlock}
          </article>
        `;
      })
      .join("");

    // Bind L0 [ VALIDATE & LOCK ENTRY ] buttons
    container.querySelectorAll("[data-validate-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const entryId = btn.getAttribute("data-validate-id");
        const promoteEl = document.getElementById(`promote-${entryId}`);
        const promoteVisibility = promoteEl ? promoteEl.value : undefined;
        btn.disabled = true;
        btn.textContent = "Sealing SHA-256...";
        try {
          await apiFetch(`/api/entries/${encodeURIComponent(entryId)}/validate`, {
            method: "POST",
            body: JSON.stringify({ promote_visibility: promoteVisibility })
          });
          await loadEntries();
        } catch (err) {
          alert(err.message);
          btn.disabled = false;
          btn.textContent = "[ VALIDATE & LOCK ENTRY ]";
        }
      });
    });

    // Bind L0/L1 PEER_ANNOTATION forms
    container.querySelectorAll("[data-annotate-entry]").forEach((form) => {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const entryId = form.getAttribute("data-annotate-entry");
        const category = form.querySelector('select[name="category"]').value;
        const bodyInput = form.querySelector('input[name="body"]');
        const body = bodyInput.value.trim();
        if (!body) return;
        const btn = form.querySelector('button[type="submit"]');
        btn.disabled = true;
        try {
          await apiFetch(`/api/entries/${encodeURIComponent(entryId)}/annotations`, {
            method: "POST",
            body: JSON.stringify({ category, body })
          });
          bodyInput.value = "";
          await loadEntries();
        } catch (err) {
          alert(err.message);
        } finally {
          btn.disabled = false;
        }
      });
    });
  }

  async function loadEntries() {
    const data = await apiFetch("/api/entries");
    state.entries = data.entries || [];
    renderTimeline(state.entries);
    renderEntries(state.entries);
  }

  async function loadTokensTable() {
    if (!state.user || state.user.role !== "L0") return;
    const tbody = document.getElementById("tokens-table-body");
    try {
      const data = await apiFetch("/api/tokens");
      const tokens = data.tokens || [];
      tbody.innerHTML = tokens
        .map((t) => {
          const isRevoked = Boolean(t.revoked_at);
          const actionCell = isRevoked || t.role === "L0"
            ? `<span class="meta-field-hint">${t.role === "L0" ? "CLI-managed" : "Revoked"}</span>`
            : `<button type="button" class="meta-btn meta-btn-danger meta-btn-xs" data-revoke-token="${t.id}">Revoke</button>`;
          return `
            <tr>
              <td>#${t.id}</td>
              <td><span class="meta-role-chip">${escapeHtml(t.role)}</span></td>
              <td><strong>${escapeHtml(t.display_name)}</strong><br><span class="meta-field-hint">${escapeHtml(t.identifier)}</span></td>
              <td><code>${escapeHtml(t.token_prefix)}&hellip;</code></td>
              <td>${escapeHtml(t.label || "—")}</td>
              <td>${isRevoked ? `<span class="meta-val-terracotta">REVOKED</span>` : `<span class="meta-val-gold">ACTIVE</span>`}</td>
              <td>${actionCell}</td>
            </tr>
          `;
        })
        .join("");

      tbody.querySelectorAll("[data-revoke-token]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = btn.getAttribute("data-revoke-token");
          btn.disabled = true;
          try {
            await apiFetch(`/api/tokens/${id}`, { method: "DELETE" });
            await loadTokensTable();
          } catch (err) {
            alert(err.message);
            btn.disabled = false;
          }
        });
      });
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="7">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  async function enterAuthenticatedConsole() {
    const me = await apiFetch("/api/auth/me");
    state.user = me.user;
    sessionStorage.setItem(STORAGE_KEYS.user, JSON.stringify(me.user));

    document.getElementById("auth-gate-view").hidden = true;
    document.getElementById("console-view").hidden = false;
    document.getElementById("session-user-badge").hidden = false;
    document.getElementById("btn-logout").hidden = false;

    document.getElementById("session-role-chip").textContent = `${state.user.role} // ${state.user.role_label}`;
    document.getElementById("session-user-name").textContent = state.user.display_name;
    document.getElementById("metric-role").textContent = `${state.user.role} (${state.user.role_label})`;
    document.getElementById("role-scope-summary").textContent = ROLE_DESCRIPTIONS[state.user.role] || "";

    const isL0 = state.user.role === "L0";
    document.getElementById("l0-controls-bar").hidden = !isL0;
    document.getElementById("new-entry-drawer").hidden = true;
    document.getElementById("tokens-drawer").hidden = true;

    await Promise.all([refreshHealthPill(), loadEntries()]);
  }

  document.addEventListener("DOMContentLoaded", async () => {
    state.apiBase = resolveApiBase();
    const apiInput = document.getElementById("gate-api-base");
    if (apiInput) apiInput.value = state.apiBase;

    const todayStr = new Date().toISOString().slice(0, 10);
    const neDate = document.getElementById("ne-date");
    if (neDate) neDate.value = todayStr;

    // Gate Login Form
    const gateForm = document.getElementById("continuum-gate-form");
    gateForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("gate-error");
      const submitBtn = document.getElementById("gate-submit-btn");
      errBox.hidden = true;

      const identifier = document.getElementById("gate-identifier").value.trim();
      const accessToken = document.getElementById("gate-token").value.trim();
      const apiBase = document.getElementById("gate-api-base").value.trim().replace(/\/+$/, "") || resolveApiBase();

      if (!apiBase) {
        errBox.textContent = "Please provide the deployed Continuum RBAC API URL, or request institutional access via info@meridiens.co.";
        errBox.hidden = false;
        return;
      }

      state.apiBase = apiBase;
      sessionStorage.setItem(STORAGE_KEYS.apiBase, apiBase);
      submitBtn.disabled = true;
      submitBtn.textContent = "Verifying RBAC Token...";

      try {
        const res = await fetch(`${apiBase}/api/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ identifier, access_token: accessToken })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(data.detail || `Authentication failed (HTTP ${res.status})`);
        }
        state.sessionToken = data.session_token;
        sessionStorage.setItem(STORAGE_KEYS.token, data.session_token);
        sessionStorage.setItem(STORAGE_KEYS.user, JSON.stringify(data.user));
        document.getElementById("gate-token").value = "";
        await enterAuthenticatedConsole();
      } catch (err) {
        errBox.textContent = err.message === "Failed to fetch"
          ? `Cannot reach the configured Continuum RBAC API at ${apiBase}. Verify the endpoint URL or contact info@meridiens.co.`
          : err.message;
        errBox.hidden = false;
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Verify Credentials & Enter";
      }
    });

    // Logout
    document.getElementById("btn-logout").addEventListener("click", async () => {
      try {
        await apiFetch("/api/auth/logout", { method: "POST" });
      } catch (_) {}
      clearSessionAndShowGate("Session locked. Re-authenticate to enter Metaprogramming Mode.");
    });

    // L0 Drawers
    const newEntryDrawer = document.getElementById("new-entry-drawer");
    const tokensDrawer = document.getElementById("tokens-drawer");

    document.getElementById("btn-toggle-new-entry").addEventListener("click", () => {
      tokensDrawer.hidden = true;
      newEntryDrawer.hidden = !newEntryDrawer.hidden;
    });
    document.getElementById("btn-close-new-entry").addEventListener("click", () => {
      newEntryDrawer.hidden = true;
    });
    document.getElementById("btn-toggle-tokens").addEventListener("click", async () => {
      newEntryDrawer.hidden = true;
      tokensDrawer.hidden = !tokensDrawer.hidden;
      if (!tokensDrawer.hidden) await loadTokensTable();
    });
    document.getElementById("btn-close-tokens").addEventListener("click", () => {
      tokensDrawer.hidden = true;
    });

    // L0 New Entry Submission
    document.getElementById("new-entry-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fb = document.getElementById("ne-feedback");
      fb.hidden = true;

      const commitLines = document.getElementById("ne-commits").value
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean)
        .map((line) => {
          const [repo, ref, note] = line.split("|").map((s) => (s || "").trim());
          return { repo: repo || "repo", ref: ref || "main", note: note || "" };
        });

      const rfcLines = document.getElementById("ne-rfcs").value
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean);

      const payload = {
        entry_id: document.getElementById("ne-id").value.trim(),
        stage_label: document.getElementById("ne-stage").value.trim(),
        title: document.getElementById("ne-title").value.trim(),
        entry_date: document.getElementById("ne-date").value,
        parent_id: document.getElementById("ne-parent").value.trim() || null,
        visibility: document.getElementById("ne-visibility").value,
        intuition: document.getElementById("ne-intuition").value.trim(),
        falsification_audit: document.getElementById("ne-audit").value.trim(),
        invariant_locked: document.getElementById("ne-invariant").value.trim(),
        commit_refs: commitLines,
        rfc_questions: rfcLines
      };

      try {
        await apiFetch("/api/entries", { method: "POST", body: JSON.stringify(payload) });
        e.target.reset();
        if (neDate) neDate.value = todayStr;
        newEntryDrawer.hidden = true;
        await loadEntries();
      } catch (err) {
        fb.className = "meta-alert meta-alert-error";
        fb.textContent = err.message;
        fb.hidden = false;
      }
    });

    // L0 Issue Token Form
    document.getElementById("issue-token-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const box = document.getElementById("tok-issued-box");
      box.hidden = true;

      const payload = {
        identifier: document.getElementById("tok-identifier").value.trim(),
        display_name: document.getElementById("tok-name").value.trim(),
        role: document.getElementById("tok-role").value,
        affiliation: document.getElementById("tok-affiliation").value.trim(),
        label: document.getElementById("tok-label").value.trim()
      };

      try {
        const res = await apiFetch("/api/tokens", { method: "POST", body: JSON.stringify(payload) });
        box.className = "meta-alert meta-alert-success";
        box.innerHTML = `<strong>One-time key issued for ${escapeHtml(res.identifier)} (${escapeHtml(res.role)}):</strong> <code>${escapeHtml(res.access_token)}</code> &mdash; ${escapeHtml(res.notice)}`;
        box.hidden = false;
        e.target.reset();
        await loadTokensTable();
      } catch (err) {
        box.className = "meta-alert meta-alert-error";
        box.textContent = err.message;
        box.hidden = false;
      }
    });

    // Auto-resume existing sessionStorage token if valid
    const storedToken = sessionStorage.getItem(STORAGE_KEYS.token);
    if (storedToken) {
      state.sessionToken = storedToken;
      try {
        await enterAuthenticatedConsole();
        return;
      } catch (_) {
        clearSessionAndShowGate("Previous session expired or revoked. Please authenticate again.");
      }
    } else {
      clearSessionAndShowGate("");
    }
  });
})();
