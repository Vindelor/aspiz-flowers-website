
/* Dekor bannerı: fotoğrafları ve yandaki iki ürün kartını otomatik değiştirir.

   Fare banner'ın veya kartın üstündeyken ve dokunma sırasında durur. */
(function () {
  var root = document.querySelector('[data-hs]');
  if (!root) return;
  var slides = [].slice.call(root.querySelectorAll('[data-hs-slide]'));
  var dots = [].slice.call(root.querySelectorAll('[data-hs-dot]'));
  var cards = [].slice.call(root.querySelectorAll('[data-hs-card]'));
  var bar = root.querySelector('[data-hs-bar]');

  var SLIDE_MS = 5500, CARD_MS = 3500, PER_PAGE = 2;   // yanda aynı anda 2 kart

  var cur = 0, cardIdx = 0, paused = false, tSlide, tCard;
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  function cardsOf(i) { return cards.filter(function (c) { return +c.dataset.slide === i; }); }

  function showCard() {
    if (!cards.length) return;
    var list = cardsOf(cur), n = list.length;
    cards.forEach(function (c) { c.classList.remove('is-on', 'is-solo'); });
    if (!n) return;
    var pages = Math.ceil(n / PER_PAGE), page = cardIdx % pages;
    // son sayfada tek kart kalırsa bir önceki karttan başlayıp 2 kartı tamamla (boş yer kalmasın)
    var start = Math.min(page * PER_PAGE, Math.max(0, n - PER_PAGE));
    list.slice(start, start + PER_PAGE).forEach(function (c) { c.classList.add('is-on'); });
    if (n === 1) list[0].classList.add('is-solo');

  }

  function restartBar() {
    if (!bar) return;
    bar.style.transition = 'none'; bar.style.width = '0';
    if (reduce || paused) return;
    requestAnimationFrame(function () { requestAnimationFrame(function () {
      bar.style.transition = 'width ' + SLIDE_MS + 'ms linear'; bar.style.width = '100%';
    }); });
  }

  function show(i) {
    cur = (i + slides.length) % slides.length; cardIdx = 0;
    slides.forEach(function (s, k) {
      var on = k === cur; s.classList.toggle('is-on', on);
      if (on) { s.removeAttribute('aria-hidden'); s.removeAttribute('tabindex'); }
      else { s.setAttribute('aria-hidden', 'true'); s.setAttribute('tabindex', '-1'); }
    });
    dots.forEach(function (d, k) { d.classList.toggle('is-on', k === cur); });
    showCard(); restartBar();
  }

  function start() {
    stop(); if (reduce) return;
    if (slides.length > 1) tSlide = setInterval(function () { if (!paused) show(cur + 1); }, SLIDE_MS);
    if (cards.length) tCard = setInterval(function () { if (!paused) { cardIdx++; showCard(); } }, CARD_MS);
  }
  function stop() { clearInterval(tSlide); clearInterval(tCard); }

  dots.forEach(function (d) { d.addEventListener('click', function () { show(+d.dataset.hsDot); start(); }); });
  ['mouseenter', 'focusin', 'touchstart'].forEach(function (e) {
    root.addEventListener(e, function () { paused = true; if (bar) { bar.style.transition = 'none'; } }, { passive: true });
  });
  ['mouseleave', 'focusout', 'touchend'].forEach(function (e) {
    root.addEventListener(e, function () { paused = false; show(cur); start(); }, { passive: true });
  });
  document.addEventListener('visibilitychange', function () { document.hidden ? stop() : (show(cur), start()); });


  showCard(); restartBar(); start();

})();
