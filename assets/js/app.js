(() => {
  const payloadEl = document.getElementById("cite-data");
  const SITE_DATA = payloadEl ? JSON.parse(payloadEl.textContent) : { publications: [] };
  const { publications, emailUser, emailDomain } = SITE_DATA;
  const $ = (sel) => document.querySelector(sel);

  const state = {
    roleFilter: "all",
    query: "",
    activePub: null,
    citeFmt: "bibtex",
    cmdIdx: 0,
    lastFocused: null
  };

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatApaAuthors(authors) {
    if (!authors.length) return "";
    if (authors.length === 1) return authors[0];
    if (authors.length === 2) return `${authors[0]}, & ${authors[1]}`;
    return `${authors.slice(0, -1).join(", ")}, & ${authors[authors.length - 1]}`;
  }

  function formatCitation(pub, fmt) {
    const authors = pub.authors || [];
    if (fmt === "apa") {
      let venue = pub.journal;
      if (pub.volume && pub.issue) venue += `, ${pub.volume}(${pub.issue})`;
      else if (pub.volume) venue += `, ${pub.volume}`;
      if (pub.pages) venue += `, ${pub.pages}`;
      return `${formatApaAuthors(authors)} (${pub.year}). ${pub.title}. ${venue}. https://doi.org/${pub.doi}`;
    }

    if (fmt === "ris") {
      const ty = pub.type === "inproceedings" ? "CONF" : "JOUR";
      const lines = [
        `TY  - ${ty}`,
        `TI  - ${pub.title}`,
        ...authors.map((a) => `AU  - ${a}`),
        `JO  - ${pub.journal}`,
        `PY  - ${pub.year}`
      ];
      if (pub.volume) lines.push(`VL  - ${pub.volume}`);
      if (pub.issue) lines.push(`IS  - ${pub.issue}`);
      if (pub.pages) {
        const parts = String(pub.pages).split(/[-–]/);
        lines.push(`SP  - ${parts[0]}`);
        if (parts[1]) lines.push(`EP  - ${parts[1]}`);
      }
      lines.push(`DO  - ${pub.doi}`, `UR  - https://doi.org/${pub.doi}`, "ER  - ");
      return lines.join("\n");
    }

    const type = pub.type === "inproceedings" ? "inproceedings" : "article";
    const field = type === "inproceedings" ? "booktitle" : "journal";
    const lines = [
      `@${type}{${pub.id.replace(/[^a-zA-Z0-9]/g, "")},`,
      `  title   = {${pub.title}},`,
      `  author  = {${authors.join(" and ")}},`,
      `  ${field.padEnd(7)} = {${pub.journal}},`
    ];
    if (pub.volume) lines.push(`  volume  = {${pub.volume}},`);
    if (pub.issue) lines.push(`  number  = {${pub.issue}},`);
    if (pub.pages) lines.push(`  pages   = {${pub.pages.replace(/–/g, "--")}},`);
    lines.push(`  year    = {${pub.year}},`, `  doi     = {${pub.doi}},`, `  url     = {https://doi.org/${pub.doi}}`, "}");
    return lines.join("\n");
  }

  function filterPublications() {
    const q = state.query.trim().toLowerCase();
    const items = [...document.querySelectorAll("#pub-catalog .pub-item")];
    let visible = 0;

    items.forEach((el) => {
      const roleMatch = state.roleFilter === "all" || el.dataset.role === state.roleFilter;
      const textMatch = !q || el.textContent.toLowerCase().includes(q);
      const show = roleMatch && textMatch;
      el.hidden = !show;
      if (show) visible++;
    });

    $("#pub-filter-status").textContent = visible
      ? `Showing ${visible} of ${items.length} works`
      : "No matching publications found.";
    $("#pub-empty").hidden = visible > 0;
  }

  function initEmailLinks() {
    if (!emailUser || !emailDomain) return;
    const addr = `${emailUser}@${emailDomain}`;
    document.querySelectorAll(".js-email-link").forEach((el) => {
      el.href = `mailto:${addr}`;
    });
    document.querySelectorAll(".js-email-text").forEach((el) => {
      el.href = `mailto:${addr}`;
      el.textContent = addr;
    });
  }

  function initTheme() {
    const btn = $("#theme-toggle");
    const updateLabel = () => {
      const dark = document.documentElement.getAttribute("data-theme") === "dark";
      btn.lastChild.textContent = dark ? " Light mode" : " Dark mode";
    };
    updateLabel();
    btn.addEventListener("click", () => {
      const curr = document.documentElement.getAttribute("data-theme");
      const next = curr === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      try {
        localStorage.setItem("theme", next);
      } catch {
        // Storage blocked
      }
      updateLabel();
    });
  }

  function setActiveNav(id) {
    document.querySelectorAll("[data-spy]").forEach((el) => {
      const isActive = el.dataset.spy === id;
      el.classList.toggle("active", isActive);
      if (isActive && el.closest(".mobile-nav-scroll")) {
        el.scrollIntoView({ inline: "nearest", block: "nearest" });
      }
    });
  }

  function initScrollSpy() {
    const ids = ["about", "publications", "projects", "cv"];
    const sections = ids.map((id) => document.getElementById(id)).filter(Boolean);
    if (!sections.length) return;

    let ticking = false;
    const updateActive = () => {
      ticking = false;
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 40) {
        setActiveNav(sections[sections.length - 1].id);
        return;
      }
      const offset = 140;
      let current = sections[0].id;
      for (const sec of sections) {
        if (sec.getBoundingClientRect().top <= offset) {
          current = sec.id;
        }
      }
      setActiveNav(current);
    };

    window.addEventListener(
      "scroll",
      () => {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(updateActive);
        }
      },
      { passive: true }
    );
    updateActive();
  }

  function openModal(modal, focusTarget) {
    state.lastFocused = document.activeElement;
    modal.classList.add("open");
    const target = focusTarget || modal.querySelector("button, input, [href]");
    if (target) target.focus();
  }

  function closeAllModals(skipRestore = false) {
    document.querySelectorAll(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
    if (!skipRestore && state.lastFocused && typeof state.lastFocused.focus === "function") {
      state.lastFocused.focus();
    }
    state.lastFocused = null;
  }

  function trapFocus(e) {
    const openModalEl = document.querySelector(".modal-backdrop.open");
    if (!openModalEl || e.key !== "Tab") return;
    const focusables = [...openModalEl.querySelectorAll("button:not([disabled]), input, a[href]")];
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  }

  function initInteractions() {
    document.querySelectorAll("[data-role-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-role-filter]").forEach((b) => b.setAttribute("aria-pressed", "false"));
        btn.setAttribute("aria-pressed", "true");
        state.roleFilter = btn.dataset.roleFilter;
        filterPublications();
      });
    });

    $("#pub-search").addEventListener("input", (e) => {
      state.query = e.target.value;
      filterPublications();
    });

    const bibModal = $("#bib-modal");
    const lightboxModal = $("#lightbox-modal");
    const cmdModal = $("#cmd-modal");

    document.addEventListener("click", (e) => {
      const bibBtn = e.target.closest("[data-bib]");
      if (bibBtn) {
        const pub = publications.find((p) => p.id === bibBtn.dataset.bib);
        if (pub) {
          state.activePub = pub;
          $("#bib-content").textContent = formatCitation(pub, state.citeFmt);
          openModal(bibModal, bibModal.querySelector("[data-close-modal]"));
        }
      }

      const fmtBtn = e.target.closest("[data-cite-fmt]");
      if (fmtBtn && state.activePub) {
        document.querySelectorAll("[data-cite-fmt]").forEach((b) => b.setAttribute("aria-pressed", "false"));
        fmtBtn.setAttribute("aria-pressed", "true");
        state.citeFmt = fmtBtn.dataset.citeFmt;
        $("#bib-content").textContent = formatCitation(state.activePub, state.citeFmt);
      }

      const photoCard = e.target.closest("[data-lightbox]");
      if (photoCard) {
        $("#lightbox-img").src = photoCard.dataset.lightbox;
        $("#lightbox-cap").textContent = photoCard.dataset.caption || "";
        openModal(lightboxModal);
      }

      if (e.target.classList.contains("modal-backdrop") || e.target.closest("[data-close-modal]")) {
        closeAllModals();
      }
    });

    document.querySelectorAll("[data-lightbox]").forEach((el) => {
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          $("#lightbox-img").src = el.dataset.lightbox;
          $("#lightbox-cap").textContent = el.dataset.caption || "";
          openModal(lightboxModal);
        }
      });
    });

    $("#copy-bib-btn").addEventListener("click", async () => {
      const btn = $("#copy-bib-btn");
      try {
        await navigator.clipboard.writeText($("#bib-content").textContent);
        btn.textContent = "Copied!";
      } catch {
        btn.textContent = "Copy failed";
      }
      setTimeout(() => (btn.textContent = "Copy Citation"), 1400);
    });

    const commands = [
      { label: "§1 About", action: () => (location.hash = "#about") },
      { label: "§2 Publications", action: () => (location.hash = "#publications") },
      { label: "§3 Projects & Code", action: () => (location.hash = "#projects") },
      { label: "§4 CV", action: () => (location.hash = "#cv") },
      { label: "Download CV (PDF)", action: () => window.open("assets/Abhishek_Yadav_CV.pdf", "_blank") },
      ...publications.map((p) => ({
        label: `Paper: ${p.title.slice(0, 62)}…`,
        action: () => window.open(`https://doi.org/${p.doi}`, "_blank")
      }))
    ];

    let currentHits = [];

    function renderCommands(q = "") {
      const term = q.trim().toLowerCase();
      currentHits = commands.filter((c) => c.label.toLowerCase().includes(term)).slice(0, 10);
      state.cmdIdx = 0;
      $("#cmd-list").innerHTML = currentHits
        .map(
          (c, i) =>
            `<button class="cmd-item${i === 0 ? " active" : ""}" data-cmd-i="${i}"><span>${escapeHtml(c.label)}</span><span>↵</span></button>`
        )
        .join("");
      $("#cmd-list").querySelectorAll(".cmd-item").forEach((el, idx) => {
        el.addEventListener("click", () => {
          closeAllModals(true);
          currentHits[idx].action();
        });
      });
    }

    function updateCmdHighlight() {
      $("#cmd-list").querySelectorAll(".cmd-item").forEach((el, i) => {
        el.classList.toggle("active", i === state.cmdIdx);
      });
    }

    $("#cmd-open-btn")?.addEventListener("click", () => {
      $("#cmd-input").value = "";
      renderCommands();
      openModal(cmdModal, $("#cmd-input"));
    });

    $("#cmd-input").addEventListener("input", (e) => renderCommands(e.target.value));
    $("#cmd-input").addEventListener("keydown", (e) => {
      if (!currentHits.length) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        state.cmdIdx = (state.cmdIdx + 1) % currentHits.length;
        updateCmdHighlight();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        state.cmdIdx = (state.cmdIdx - 1 + currentHits.length) % currentHits.length;
        updateCmdHighlight();
      } else if (e.key === "Enter") {
        e.preventDefault();
        const hit = currentHits[state.cmdIdx];
        closeAllModals(true);
        if (hit) hit.action();
      }
    });

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (cmdModal.classList.contains("open")) {
          closeAllModals();
        } else {
          $("#cmd-input").value = "";
          renderCommands();
          openModal(cmdModal, $("#cmd-input"));
        }
      } else if (e.key === "Escape") {
        closeAllModals();
      } else {
        trapFocus(e);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initEmailLinks();
    initTheme();
    initScrollSpy();
    initInteractions();
  });
})();
