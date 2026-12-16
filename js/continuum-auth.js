/**
 * MERIDIENS // CONTINUUM — Header Access Trigger & Credential Modal
 * Injects the role-gated authentication modal across editorial pages without
 * embedding any secrets or restricted log content in static HTML/JS.
 */
(function () {
  const STORAGE_KEYS = {
    token: "meridiens_continuum_session",
    user: "meridiens_continuum_user",
    apiBase: "meridiens_continuum_api_base"
  };

  function resolveDefaultApiBase() {
    const saved = sessionStorage.getItem(STORAGE_KEYS.apiBase);
    if (saved) return saved;
    const meta = document.querySelector('meta[name="continuum-api"]');
    if (meta && meta.content) return meta.content.replace(/\/+$/, "");
    return "";
  }

  function buildModal() {
    if (document.getElementById("continuum-auth-modal")) return;

    const overlay = document.createElement("div");
    overlay.id = "continuum-auth-modal";
    overlay.className = "continuum-modal-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "continuum-modal-title");
    overlay.hidden = true;

    overlay.innerHTML = `
      <div class="continuum-modal-panel">
        <div class="continuum-modal-header">
          <div>
            <span class="continuum-modal-eyebrow">MERIDIENS // CONTINUUM &middot; RBAC ACCESS</span>
            <h2 id="continuum-modal-title" class="continuum-modal-title">Lab Access &mdash; Metaprogramming Mode</h2>
          </div>
          <button type="button" class="continuum-modal-close" id="continuum-modal-close" aria-label="Close modal">&times;</button>
        </div>

        <p class="continuum-modal-desc">
          Enter your issued identifier and role-scoped access key (<code>L0</code>&ndash;<code>L3</code>) to enter the institutional memory and metaprogramming logbook.
        </p>

        <form id="continuum-modal-form" class="continuum-modal-form" autocomplete="off">
          <div class="continuum-modal-field">
            <label for="cm-identifier">Identifier / Email</label>
            <input type="text" id="cm-identifier" name="identifier" placeholder="name@institution.org" required>
          </div>
          <div class="continuum-modal-field">
            <label for="cm-token">Access Token / Key</label>
            <input type="password" id="cm-token" name="access_token" placeholder="Issued role access key" required>
          </div>
          <details class="continuum-modal-endpoint">
            <summary>RBAC Endpoint Configuration</summary>
            <div class="continuum-modal-field" style="margin-top: 0.65rem;">
              <label for="cm-api-base">Continuum RBAC API URL</label>
              <input type="url" id="cm-api-base" name="api_base" value="${resolveDefaultApiBase()}" placeholder="https://api.meridiens.co">
            </div>
          </details>

          <div id="cm-error" class="continuum-modal-error" hidden></div>

          <div class="continuum-modal-actions">
            <button type="submit" class="continuum-modal-submit" id="cm-submit">Authenticate &amp; Enter Console &rarr;</button>
            <a href="continuum.html" class="continuum-modal-secondary">Open Gate Page</a>
          </div>
        </form>
      </div>
    `;

    document.body.appendChild(overlay);

    const closeBtn = document.getElementById("continuum-modal-close");
    const form = document.getElementById("continuum-modal-form");
    const errorEl = document.getElementById("cm-error");
    const submitBtn = document.getElementById("cm-submit");

    function closeModal() {
      overlay.hidden = true;
      document.body.style.overflow = "";
    }

    closeBtn.addEventListener("click", closeModal);
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) closeModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !overlay.hidden) closeModal();
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      errorEl.hidden = true;
      const identifier = document.getElementById("cm-identifier").value.trim();
      const accessToken = document.getElementById("cm-token").value.trim();
      const apiBase = document.getElementById("cm-api-base").value.trim().replace(/\/+$/, "");

      if (!apiBase) {
        errorEl.textContent = "Configure your deployed Continuum RBAC API URL under Endpoint Configuration, or request institutional access via info@meridiens.co.";
        errorEl.hidden = false;
        return;
      }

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
        sessionStorage.setItem(STORAGE_KEYS.token, data.session_token);
        sessionStorage.setItem(STORAGE_KEYS.user, JSON.stringify(data.user));
        sessionStorage.setItem(STORAGE_KEYS.apiBase, apiBase);
        window.location.href = "continuum.html";
      } catch (err) {
        errorEl.textContent = err.message === "Failed to fetch"
          ? `Cannot reach the configured Continuum RBAC API at ${apiBase}. Verify the endpoint URL or contact info@meridiens.co.`
          : err.message;
        errorEl.hidden = false;
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Authenticate & Enter Console \u2192";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const triggers = document.querySelectorAll("[data-open-continuum]");
    if (!triggers.length) return;
    buildModal();
    const overlay = document.getElementById("continuum-auth-modal");
    const identInput = document.getElementById("cm-identifier");

    triggers.forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.preventDefault();
        // If a valid session token is already in sessionStorage, jump straight to console
        if (sessionStorage.getItem(STORAGE_KEYS.token)) {
          window.location.href = "continuum.html";
          return;
        }
        overlay.hidden = false;
        document.body.style.overflow = "hidden";
        if (identInput) identInput.focus();
      });
    });
  });
})();
