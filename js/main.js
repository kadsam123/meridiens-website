/**
 * Meridiens - Central Website Script
 * Handles product filtering, dynamic card rendering, active navigation states,
 * and contact form pre-fills.
 */

document.addEventListener("DOMContentLoaded", () => {
    initNavbarShadow();
    initActiveLink();
    const initialCategory = getInitialCategoryFromUrl();
    initProductFilters(initialCategory);
    renderProducts(initialCategory);
    scrollToHashTarget();
    renderServices();
    initContactForm();
});

/**
 * Navigation Bar Scroll Effect
 */
function initNavbarShadow() {
  const header = document.querySelector('header');
  if (!header) return;
  window.addEventListener('scroll', () => {
    if (window.scrollY > 20) {
      header.classList.add('scroll-shadow');
    } else {
      header.classList.remove('scroll-shadow');
    }
  });
}

/**
 * Highlights the active link in the navigation
 */
function initActiveLink() {
  const currentPath = window.location.pathname;
  const pageName = currentPath.substring(currentPath.lastIndexOf('/') + 1);
  const navLinks = document.querySelectorAll('.nav-links a, .nav-menu a');

  navLinks.forEach(link => {
    const linkHref = link.getAttribute('href');
    if (pageName === linkHref || (pageName === '' && linkHref === 'index.html')) {
      link.classList.add('active');
    } else {
      link.classList.remove('active');
    }
  });
}

/**
 * Read optional ?cat=<id> query parameter and validate against ECOSYSTEM_CATEGORIES
 */
function getInitialCategoryFromUrl() {
    if (typeof ECOSYSTEM_CATEGORIES === "undefined") return "all";
    const catParam = new URLSearchParams(window.location.search).get("cat");
    if (!catParam) return "all";
    const isValid = ECOSYSTEM_CATEGORIES.some(c => c.id === catParam);
    return isValid ? catParam : "all";
}

/**
 * Scroll smoothly to a URL hash target after dynamic cards are rendered
 */
function scrollToHashTarget() {
    const hash = window.location.hash;
    if (!hash || hash.length < 2) return;
    const target = document.getElementById(hash.slice(1));
    if (target) {
        requestAnimationFrame(() => {
            target.scrollIntoView({ behavior: "smooth", block: "center" });
        });
    }
}

/**
 * Initialize dynamic filters for Product / Systems Lab
 */
function initProductFilters(activeCategory = "all") {
    const filterContainer = document.getElementById("filter-container");
    if (!filterContainer) return;

    filterContainer.innerHTML = ECOSYSTEM_CATEGORIES.map(cat => `
        <button class="filter-btn ${cat.id === activeCategory ? 'active' : ''}" data-category="${cat.id}">
            ${cat.label}
        </button>
    `).join("");

    filterContainer.addEventListener("click", (e) => {
        if (!e.target.classList.contains("filter-btn")) return;
        
        document.querySelectorAll(".filter-btn").forEach(btn => btn.classList.remove("active"));
        e.target.classList.add("active");

        const selectedCategory = e.target.getAttribute("data-category");
        renderProducts(selectedCategory);
    });
}

/**
 * Render dynamic products in grid
 */
function renderProducts(category = "all") {
    const container = document.getElementById("products-container");
    if (!container) return;

    const filtered = category === "all" 
        ? PRODUCTS_DATA 
        : PRODUCTS_DATA.filter(item => item.category === category);

    if (filtered.length === 0) {
        container.innerHTML = `<div style="grid-column: 1/-1; text-align: center; color: var(--color-text-muted); padding: var(--spacing-xl);">No projects found in this category.</div>`;
        return;
    }

    container.innerHTML = filtered.map(item => {
        const isExternal = /^https?:\/\//i.test(item.url);
        const linkAttrs = isExternal ? ' target="_blank" rel="noopener noreferrer"' : '';
        return `
        <article class="card product-card" id="${item.id}">
            <div class="card-header">
                <span class="badge ${item.category}">${item.badge}</span>
                <span class="status-indicator">${item.status}</span>
            </div>
            <h3 class="card-title">${item.title}</h3>
            <p class="card-summary"><strong>${item.summary}</strong></p>
            <p class="card-description">${item.description}</p>
            <div class="tech-tags">
                ${item.techStack.map(t => `<span class="tag">${t}</span>`).join("")}
            </div>
            <div class="card-footer">
                <a href="${item.url}" class="cta-link"${linkAttrs}>${item.linkText} &rarr;</a>
            </div>
        </article>
        `;
    }).join("");
}

/**
 * Render dynamic services / advisory deliverables
 */
function renderServices() {
  const container = document.getElementById("services-container");
  if (!container) return;

  if (typeof SERVICES_DATA === "undefined" || SERVICES_DATA.length === 0) {
      container.innerHTML = `<div style="grid-column: 1/-1; text-align: center; color: var(--color-text-muted); padding: var(--spacing-xl);">Loading services...</div>`;
      return;
  }

  container.innerHTML = SERVICES_DATA.map(service => `
    <article class="card service-card" id="${service.id}">
        <div class="card-header">
            <span class="badge consulting">${service.badge}</span>
            <span class="status-indicator">${service.timeline}</span>
        </div>
        <h3 class="card-title">${service.title}</h3>
        <p class="card-summary"><strong>Deliverable: ${service.deliverable}</strong></p>
        <p class="card-description">${service.description}</p>
        <div class="card-footer" style="margin-top: var(--spacing-sm);">
            <a href="contact.html?subject=${encodeURIComponent('Inquiry: ' + service.title)}" class="cta-link">Request Engagement &rarr;</a>
        </div>
    </article>
  `).join("");
}

/**
 * Contact Form Subject Autofill & Direct mailto: Composer
 */
function initContactForm() {
  const contactForm = document.getElementById('contact-form');
  if (!contactForm) return;

  const urlParams = new URLSearchParams(window.location.search);
  const subjectParam = urlParams.get('subject');
  if (subjectParam) {
    const subjectField = contactForm.querySelector('input[name="subject"]');
    const messageField = contactForm.querySelector('textarea[name="message"]');
    if (subjectField && !subjectField.value) {
      subjectField.value = subjectParam;
    }
    if (messageField && !messageField.value) {
      messageField.value = `I am interested in learning more about: ${subjectParam}.\n\n`;
      messageField.focus();
    }
  }

  contactForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const name = contactForm.querySelector('input[name="name"]').value.trim();
    const email = contactForm.querySelector('input[type="email"]').value.trim();
    const companyField = contactForm.querySelector('input[name="company"]');
    const company = companyField ? companyField.value.trim() : '';
    const subjectField = contactForm.querySelector('input[name="subject"]');
    const subject = subjectField ? subjectField.value.trim() : 'Meridiens Studio Inquiry';
    const message = contactForm.querySelector('textarea[name="message"]').value.trim();

    if (!name || !email || !message) {
      alert('Please fill out all required fields (Name, Email, and Message).');
      return;
    }

    const bodyLines = [
      `Name: ${name}`,
      `Email: ${email}`,
      company ? `Organization: ${company}` : null,
      '',
      message
    ].filter((line) => line !== null).join('\n');

    window.location.href = `mailto:info@meridiens.co?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(bodyLines)}`;
  });
}
