/* Admin: SEO alanlarının altında canlı karakter / kelime sayacı.
   data-seo-counter="30-60"  -> karakter sayısı, aralık dışındaysa turuncu
   data-seo-words="60"       -> kelime sayısı, minimumun altındaysa turuncu */
(function () {
  function words(t) { var m = t.replace(/<[^>]*>/g, " ").match(/[\p{L}\p{N}’']+/gu); return m ? m.length : 0; }
  function attach(el) {
    if (el.dataset.seoBound) return; el.dataset.seoBound = "1";
    var tag = document.createElement("span");
    tag.style.cssText = "font-weight:700;margin-right:8px;";
    var row = el.closest(".form-row, .fieldBox, .field-box") || el.parentNode;
    var help = row.querySelector(".help");          // sayaç, alanın yardım metninin başına konur (hizası bozulmasın)
    if (help) { help.insertAdjacentElement("afterbegin", tag); }
    else { el.insertAdjacentElement("afterend", tag); tag.style.display = "block"; }
    function paint() {
      var ok = true, txt;
      if (el.dataset.seoCounter) {
        var r = el.dataset.seoCounter.split("-").map(Number), n = el.value.length;
        ok = n >= r[0] && n <= r[1]; txt = n + " karakter (ideal " + r[0] + "–" + r[1] + ")";
      } else {
        var min = +el.dataset.seoWords, w = words(el.value);
        ok = w >= min; txt = w + " kelime (en az " + min + " önerilir)";
      }
      tag.textContent = txt; tag.style.color = ok ? "#1a7f4b" : "#b45309";
    }
    el.addEventListener("input", paint); paint();
  }
  function scan(root) { (root || document).querySelectorAll("[data-seo-counter],[data-seo-words]").forEach(attach); }
  document.addEventListener("DOMContentLoaded", function () { scan(); });
  document.addEventListener("formset:added", function (e) { scan(e.target); });
})();
