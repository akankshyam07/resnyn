const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const parallaxItems = [...document.querySelectorAll("[data-parallax]")];
const heroCopy = document.querySelector("[data-hero-copy]");
const header = document.querySelector("[data-header]");
const outputCard = document.querySelector(".output-card");
const nodeGraph = document.querySelector(".node-graph");
const terminalCode = document.querySelector("[data-terminal-output] code");
const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");

let ticking = false;
let cursorGlow;
let cursorRing;
let cursorRaf = false;
let cursorX = -200;
let cursorY = -200;
let lastTrailTime = 0;
let terminalTimer;

function updateScrollEffects() {
  const scrollY = window.scrollY;
  const heroLimit = Math.min(window.innerHeight * 0.9, 760);
  const progress = Math.min(scrollY / heroLimit, 1);

  header?.classList.toggle("is-scrolled", scrollY > 18);

  if (!prefersReducedMotion.matches) {
    parallaxItems.forEach((item) => {
      const speed = Number(item.dataset.parallax || 0);
      const offset = Math.min(progress * speed * 92, 58);
      item.style.setProperty("--parallax-y", `${offset.toFixed(2)}px`);
    });

    if (heroCopy) {
      heroCopy.style.opacity = `${1 - progress * 0.18}`;
      heroCopy.style.transform = `translate3d(0, ${progress * -14}px, 0)`;
    }

    if (outputCard) {
      outputCard.style.setProperty("--doc-scale", `${(1 + progress * 0.035).toFixed(3)}`);
    }

    if (nodeGraph) {
      nodeGraph.style.setProperty("--node-glow", `${(0.2 + progress * 0.42).toFixed(2)}`);
    }
  }

  ticking = false;
}

function requestScrollUpdate() {
  if (!ticking) {
    window.requestAnimationFrame(updateScrollEffects);
    ticking = true;
  }
}

function resetMotionStyles() {
  parallaxItems.forEach((item) => {
    item.style.removeProperty("--parallax-y");
  });

  if (heroCopy) {
    heroCopy.style.opacity = "";
    heroCopy.style.transform = "";
  }

  outputCard?.style.removeProperty("--doc-scale");
  nodeGraph?.style.removeProperty("--node-glow");
  updateScrollEffects();
}

window.addEventListener("scroll", requestScrollUpdate, { passive: true });
window.addEventListener("resize", requestScrollUpdate);
prefersReducedMotion.addEventListener("change", () => {
  resetMotionStyles();
  syncCursorEffect();
  startTerminalTyping();
});
updateScrollEffects();

function canUseDecorativeMotion() {
  return finePointer.matches && !prefersReducedMotion.matches;
}

function syncCursorEffect() {
  if (canUseDecorativeMotion()) {
    setupCursorEffect();
    return;
  }

  teardownCursorEffect();
}

function setupCursorEffect() {
  if (cursorGlow || cursorRing) {
    return;
  }

  cursorGlow = document.createElement("div");
  cursorGlow.className = "cursor-glow";
  cursorRing = document.createElement("div");
  cursorRing.className = "cursor-ring";

  document.body.append(cursorGlow, cursorRing);
  window.addEventListener("pointermove", handlePointerMove, { passive: true });
  window.addEventListener("pointerleave", hideCursorEffect);
}

function teardownCursorEffect() {
  window.removeEventListener("pointermove", handlePointerMove);
  window.removeEventListener("pointerleave", hideCursorEffect);
  document.body.classList.remove("has-cursor-effect");
  cursorGlow?.remove();
  cursorRing?.remove();
  cursorGlow = undefined;
  cursorRing = undefined;
}

function handlePointerMove(event) {
  if (!canUseDecorativeMotion()) {
    return;
  }

  cursorX = event.clientX;
  cursorY = event.clientY;
  document.body.classList.add("has-cursor-effect");

  if (!cursorRaf) {
    window.requestAnimationFrame(updateCursorPosition);
    cursorRaf = true;
  }

  const now = performance.now();

  if (now - lastTrailTime > 58) {
    createCursorTrail(cursorX, cursorY);
    lastTrailTime = now;
  }
}

function updateCursorPosition() {
  if (!cursorGlow || !cursorRing) {
    cursorRaf = false;
    return;
  }

  const cursorTransform = `translate3d(${cursorX}px, ${cursorY}px, 0) translate(-50%, -50%)`;
  cursorGlow.style.transform = cursorTransform;
  cursorRing.style.transform = cursorTransform;
  cursorRaf = false;
}

function createCursorTrail(x, y) {
  const trail = document.createElement("span");
  trail.className = "cursor-trail";
  trail.style.left = `${x}px`;
  trail.style.top = `${y}px`;
  document.body.append(trail);
  window.setTimeout(() => trail.remove(), 700);
}

function hideCursorEffect() {
  document.body.classList.remove("has-cursor-effect");
}

finePointer.addEventListener("change", syncCursorEffect);
syncCursorEffect();

const terminalLines = [
  "> searching sources...",
  "> extracting notes...",
  "> reasoning over gaps...",
  "> drafting report...",
];

function startTerminalTyping() {
  window.clearTimeout(terminalTimer);

  if (!terminalCode) {
    return;
  }

  if (prefersReducedMotion.matches) {
    terminalCode.textContent = terminalLines[0];
    return;
  }

  let lineIndex = 0;
  let charIndex = 0;

  function typeNextCharacter() {
    const line = terminalLines[lineIndex];
    terminalCode.textContent = line.slice(0, charIndex);
    charIndex += 1;

    if (charIndex <= line.length) {
      terminalTimer = window.setTimeout(typeNextCharacter, 46);
      return;
    }

    terminalTimer = window.setTimeout(() => {
      lineIndex = (lineIndex + 1) % terminalLines.length;
      charIndex = 0;
      typeNextCharacter();
    }, 1280);
  }

  typeNextCharacter();
}

startTerminalTyping();
