(() => {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  /* Scroll reveals, staggered per parent */
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      const siblings = $$(".reveal", e.target.parentElement);
      e.target.style.transitionDelay = `${Math.min(siblings.indexOf(e.target), 6) * 70}ms`;
      e.target.classList.add("is-in");
      io.unobserve(e.target);
      countUp(e.target);
    });
  }, { threshold: 0.14, rootMargin: "0px 0px -6% 0px" });
  $$(".reveal").forEach((el) => io.observe(el));

  /* Count-up stats */
  function countUp(root) {
    $$("[data-count]", root).forEach((el) => {
      const target = parseFloat(el.dataset.count);
      const dec = parseInt(el.dataset.decimals || "0", 10);
      if (reduce) { el.textContent = target.toFixed(dec); return; }
      const t0 = performance.now(), dur = 1600;
      const tick = (t) => {
        const p = Math.min((t - t0) / dur, 1);
        el.textContent = (target * (1 - Math.pow(1 - p, 4))).toFixed(dec);
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  }

  /* Spotlight follows the pointer */
  $$("[data-spot]").forEach((el) => {
    el.addEventListener("pointermove", (e) => {
      const r = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${e.clientX - r.left}px`);
      el.style.setProperty("--my", `${e.clientY - r.top}px`);
    });
  });

  /* Magnetic buttons */
  if (!reduce && matchMedia("(hover: hover)").matches) {
    $$("[data-magnetic]").forEach((el) => {
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        const x = (e.clientX - r.left - r.width / 2) * 0.18;
        const y = (e.clientY - r.top - r.height / 2) * 0.28;
        el.style.transform = `translate(${x}px, ${y}px)`;
      });
      el.addEventListener("pointerleave", () => { el.style.transform = ""; });
    });
  }

  /* Island nav: tuck on scroll, active link, mobile sheet */
  const island = $("[data-island]");
  const burger = $("[data-burger]");
  const sheet = $("[data-sheet]");
  new IntersectionObserver(([e]) => island.classList.toggle("is-tucked", !e.isIntersecting))
    .observe($(".hero-title"));
  const links = $$(".island-links a");
  const sectionObserver = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      links.forEach((a) => a.classList.toggle("is-active", a.getAttribute("href") === `#${e.target.id}`));
    });
  }, { rootMargin: "-45% 0px -50% 0px" });
  links.forEach((a) => { const s = $(a.getAttribute("href")); if (s) sectionObserver.observe(s); });

  const setSheet = (open) => {
    burger.setAttribute("aria-expanded", String(open));
    burger.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    if (open) { sheet.hidden = false; requestAnimationFrame(() => sheet.classList.add("is-open")); }
    else { sheet.classList.remove("is-open"); setTimeout(() => { sheet.hidden = true; }, 500); }
    document.body.style.overflow = open ? "hidden" : "";
  };
  burger.addEventListener("click", () => setSheet(burger.getAttribute("aria-expanded") !== "true"));
  $$("a", sheet).forEach((a) => a.addEventListener("click", () => setSheet(false)));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !sheet.hidden) setSheet(false); });

  /* How-it-works: progress line + current step */
  const steps = $$("[data-steps] .step");
  const bar = $("[data-progress]");
  const stepObserver = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      steps.forEach((s) => s.classList.toggle("is-current", s === e.target));
      bar.style.transform = `scaleX(${(steps.indexOf(e.target) + 1) / steps.length})`;
    });
  }, { rootMargin: "-40% 0px -45% 0px" });
  steps.forEach((s) => stepObserver.observe(s));

  /* Tabs with sliding ink */
  const tabs = $("[data-tabs]");
  const tabButtons = $$("[role=tab]", tabs);
  const ink = $(".tab-ink", tabs);
  const moveInk = (btn) => {
    ink.style.width = `${btn.offsetWidth}px`;
    ink.style.transform = `translateX(${btn.offsetLeft}px)`;
  };
  const select = (btn) => {
    tabButtons.forEach((b) => {
      const on = b === btn;
      b.setAttribute("aria-selected", String(on));
      b.tabIndex = on ? 0 : -1;
      $(`#${b.getAttribute("aria-controls")}`).hidden = !on;
    });
    moveInk(btn);
  };
  tabButtons.forEach((b, i) => {
    b.addEventListener("click", () => select(b));
    b.addEventListener("keydown", (e) => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      const next = tabButtons[(i + d + tabButtons.length) % tabButtons.length];
      select(next); next.focus();
    });
  });
  const settleInk = () => moveInk(tabButtons.find((b) => b.getAttribute("aria-selected") === "true"));
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(settleInk);
  window.addEventListener("resize", settleInk);

  /* Copy buttons: copy commands without the $ prompts */
  $$("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const text = $("code", btn.parentElement).innerText.replace(/^\$ /gm, "");
      try {
        await navigator.clipboard.writeText(text);
        btn.classList.add("is-done");
        btn.innerHTML = '<i class="ph-light ph-check" aria-hidden="true"></i>';
        setTimeout(() => { btn.classList.remove("is-done"); btn.innerHTML = '<i class="ph-light ph-copy" aria-hidden="true"></i>'; }, 1600);
      } catch (e) { /* clipboard unavailable: leave the text selectable */ }
    });
  });

  /* The verifier: an exact quote passes, a paraphrase is rejected, on a loop */
  const typed = $("[data-typed]");
  const span = $("[data-span]");
  const chip = $("[data-chip]");
  const meta = $("[data-meta]");
  const scan = $(".v-scan");
  const CASES = [
    { quote: "represents an area where all the entities are trusted to at least the level of the last PDP/PEP gateway",
      ok: true, label: "quote found · exact", meta: "d1:p56 · chars 31518–31622 · claim c2 stored" },
    { quote: "an area where everyone is trusted as much as the last checkpoint",
      ok: false, label: "rejected · not in source", meta: "paraphrases are never accepted" },
  ];
  const setChip = (state, icon, text) => {
    chip.className = `v-chip ${state}`;
    chip.innerHTML = `<i class="ph-light ${icon}" aria-hidden="true"></i><span>${text}</span>`;
  };
  async function play() {
    if (reduce) {
      typed.textContent = CASES[0].quote; span.classList.add("is-hit");
      setChip("is-ok", "ph-seal-check", CASES[0].label); meta.textContent = CASES[0].meta; meta.classList.add("is-on");
      return;
    }
    for (;;) {
      for (const c of CASES) {
        typed.textContent = ""; span.className = "v-span"; meta.classList.remove("is-on");
        setChip("", "ph-circle-dashed", "waiting for quote");
        for (const ch of c.quote) { typed.textContent += ch; await sleep(22 + Math.random() * 26); }
        await sleep(350);
        setChip("is-checking", "ph-circle-notch", "checking against stored text");
        scan.classList.remove("is-running"); void scan.offsetWidth; scan.classList.add("is-running");
        await sleep(1400);
        span.classList.add(c.ok ? "is-hit" : "is-miss");
        setChip(c.ok ? "is-ok" : "is-bad", c.ok ? "ph-seal-check" : "ph-x-circle", c.label);
        meta.textContent = c.meta; meta.classList.add("is-on");
        await sleep(3400);
      }
    }
  }
  const verifier = $(".verifier");
  const vio = new IntersectionObserver(([e]) => { if (e.isIntersecting) { vio.disconnect(); setTimeout(play, 700); } });
  vio.observe(verifier);
})();
