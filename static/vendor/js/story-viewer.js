/* Home story cards.
   1) Row: when the cards overflow (phones / many cards) the row slides to the next card every few seconds.
   2) Tap a card: glass lightbox with the full photo; stories advance by themselves (progress bars on top).
      Tap the photo or the green button -> WhatsApp. Hold / hover to pause. Arrows, swipe, <-/->, Esc work.
   Without JS the cards still link straight to WhatsApp. */
(function () {
  "use strict";
  var row = document.querySelector(".story-row");
  if (!row) return;
  var track = row.querySelector(".story-track") || row;
  var cards = Array.prototype.slice.call(row.querySelectorAll(".story-card"));
  if (!cards.length) return;

  var ROW_MS = 3500;     // row: slide to next card every 3.5 s
  var STORY_MS = 5000;   // viewer: each story stays 5 s
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var ov, photoBtn, img, cap, wa, closeBtn, barsEl, prevBtn, nextBtn;
  var idx = 0, lastFocus, holdStart = 0, isOpen = false, rowPausedUntil = 0, rowHover = false;

  /* ---------- row auto-advance ---------- */
  function rowTick() {
    if (reduce || isOpen || rowHover || document.hidden || Date.now() < rowPausedUntil) return;
    if (track.scrollWidth <= track.clientWidth + 4) return;           // everything already visible
    var cur = track.scrollLeft, atEnd = cur + track.clientWidth >= track.scrollWidth - 4;
    if (atEnd) { track.scrollTo({ left: 0, behavior: "smooth" }); return; }
    for (var i = 0; i < cards.length; i++) {
      if (cards[i].offsetLeft - cards[0].offsetLeft > cur + 8) {
        track.scrollTo({ left: cards[i].offsetLeft - cards[0].offsetLeft, behavior: "smooth" });
        return;
      }
    }
  }
  setInterval(rowTick, ROW_MS);
  track.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") rowHover = true; });
  track.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") rowHover = false; });
  ["touchstart", "wheel"].forEach(function (ev) {
    track.addEventListener(ev, function () { rowPausedUntil = Date.now() + 8000; }, { passive: true });
  });

  /* ---------- viewer ---------- */
  function build() {
    if (ov) return;
    ov = document.createElement("div");
    ov.className = "sv-overlay";
    ov.setAttribute("role", "dialog");
    ov.setAttribute("aria-modal", "true");
    ov.setAttribute("aria-label", "Öne çıkan görseller");
    ov.innerHTML =
      '<div class="sv-bars"></div>' +
      '<button type="button" class="sv-close" aria-label="Kapat">&times;</button>' +
      '<button type="button" class="sv-nav sv-prev" aria-label="Önceki">&#8249;</button>' +
      '<button type="button" class="sv-nav sv-next" aria-label="Sonraki">&#8250;</button>' +
      '<div class="sv-stage">' +
      '<button type="button" class="sv-photo" aria-label="WhatsApp\'tan sor"><img class="sv-img" alt=""></button>' +
      '<p class="sv-cap"></p>' +
      '<a class="sv-wa" href="#" target="_blank" rel="noopener noreferrer">WhatsApp\'tan sor</a>' +
      "</div>";
    document.body.appendChild(ov);
    barsEl = ov.querySelector(".sv-bars");
    photoBtn = ov.querySelector(".sv-photo");
    img = ov.querySelector(".sv-img");
    cap = ov.querySelector(".sv-cap");
    wa = ov.querySelector(".sv-wa");
    closeBtn = ov.querySelector(".sv-close");
    prevBtn = ov.querySelector(".sv-prev");
    nextBtn = ov.querySelector(".sv-next");
    ov.style.setProperty("--sv-dur", STORY_MS + "ms");

    var many = cards.length > 1;
    prevBtn.hidden = nextBtn.hidden = barsEl.hidden = !many;
    barsEl.innerHTML = cards.map(function () { return '<span class="sv-bar"><i></i></span>'; }).join("");
    barsEl.addEventListener("animationend", function (e) { if (e.target.parentNode.classList.contains("is-active")) go(1); });

    closeBtn.addEventListener("click", close);
    prevBtn.addEventListener("click", function () { go(-1); });
    nextBtn.addEventListener("click", function () { go(1); });
    ov.addEventListener("click", function (e) {
      if (e.target === ov || e.target.classList.contains("sv-stage")) close();
    });
    photoBtn.addEventListener("click", function () {
      if (Date.now() - holdStart > 350) return;          // it was a press-and-hold, not a tap
      window.open(wa.href, "_blank", "noopener");
      close();
    });
    wa.addEventListener("click", function () { setTimeout(close, 50); });

    // pause while holding / hovering (mouse only) the photo
    photoBtn.addEventListener("pointerdown", function () { holdStart = Date.now(); ov.classList.add("is-paused"); });
    ["pointerup", "pointercancel"].forEach(function (ev) {
      photoBtn.addEventListener(ev, function () { ov.classList.remove("is-paused"); });
    });
    photoBtn.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") ov.classList.add("is-paused"); });
    photoBtn.addEventListener("pointerleave", function () { ov.classList.remove("is-paused"); holdStart = 0; });

    // swipe
    var sx = null;
    ov.addEventListener("touchstart", function (e) { sx = e.touches[0].clientX; }, { passive: true });
    ov.addEventListener("touchend", function (e) {
      if (sx === null) return;
      var dx = e.changedTouches[0].clientX - sx; sx = null;
      if (Math.abs(dx) > 50) go(dx < 0 ? 1 : -1);
    }, { passive: true });

    document.addEventListener("keydown", onKey);
  }

  function onKey(e) {
    if (!isOpen) return;
    if (e.key === "Escape") { close(); return; }
    if (e.key === "ArrowRight") { go(1); return; }
    if (e.key === "ArrowLeft") { go(-1); return; }
    if (e.key === "Tab") {
      var f = [closeBtn, prevBtn, photoBtn, wa, nextBtn].filter(function (x) { return !x.hidden; });
      var i = f.indexOf(document.activeElement);
      e.preventDefault();
      f[(i + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
    }
  }

  function paintBars() {
    var bars = barsEl.children;
    for (var i = 0; i < bars.length; i++) {
      bars[i].classList.toggle("is-done", i < idx);
      bars[i].classList.remove("is-active");
    }
    void barsEl.offsetWidth;                      // restart the fill animation
    if (bars[idx]) bars[idx].classList.add("is-active");
  }

  function fill(card) {
    var src = card.querySelector(".story-img");
    var cat = card.querySelector(".story-cat");
    wa.href = card.href;
    img.alt = src.alt || "";
    cap.textContent = cat ? cat.textContent.trim() : "";
    cap.hidden = !cap.textContent;
    img.src = src.currentSrc || src.src;
  }

  function go(step) {
    idx = (idx + step + cards.length) % cards.length;      // loops
    fill(cards[idx]);
    paintBars();
    if (!reduce && img.animate) img.animate([{ opacity: 0, transform: "translateX(" + (step > 0 ? 24 : -24) + "px)" }, { opacity: 1, transform: "none" }], { duration: 260, easing: "ease-out" });
  }

  function open(card) {
    build();
    isOpen = true;
    idx = cards.indexOf(card);
    lastFocus = document.activeElement;
    fill(card);
    paintBars();
    var from = card.querySelector(".story-media").getBoundingClientRect();
    document.documentElement.classList.add("sv-lock");
    ov.classList.add("is-open");

    function play() {
      closeBtn.focus({ preventScroll: true });
      if (reduce || !img.animate) return;
      var to = img.getBoundingClientRect();
      if (!to.width) return;
      var dx = from.left + from.width / 2 - (to.left + to.width / 2);
      var dy = from.top + from.height / 2 - (to.top + to.height / 2);
      img.animate([{ transform: "translate(" + dx + "px," + dy + "px) scale(" + from.width / to.width + ")" }, { transform: "none" }],
        { duration: 380, easing: "cubic-bezier(.2,.8,.2,1)" });
    }
    img.onload = function () { img.onload = null; play(); };
    if (img.complete && img.naturalWidth) { img.onload = null; play(); }
  }

  function close() {
    if (!isOpen) return;
    isOpen = false;
    ov.classList.remove("is-open", "is-paused");
    document.documentElement.classList.remove("sv-lock");
    var bars = barsEl.children;
    for (var i = 0; i < bars.length; i++) bars[i].classList.remove("is-active");   // stop the timer
    if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
  }

  row.addEventListener("click", function (e) {
    var card = e.target.closest(".story-card");
    if (!card) return;
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    open(card);
  });
})();
