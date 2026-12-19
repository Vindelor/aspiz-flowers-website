/* Başlık + açılır metin: tıklama / dokunma ile açıp kapatır (hover CSS ile çalışır). */
document.addEventListener('click', function (e) {
  var btn = e.target.closest('[data-acc-btn]');
  if (!btn) return;
  var box = btn.closest('[data-acc]');
  var open = box.classList.toggle('is-open');
  btn.setAttribute('aria-expanded', open ? 'true' : 'false');
});
