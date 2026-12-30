// SSS kutusu: kullanıcı dokunmuyorsa yavaşça kayar.
document.querySelectorAll("[data-faq-scroll]").forEach((box) => {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const SPEED = 14; // piksel / saniye
  const WAIT = 3000; // dokunduktan sonra bekleme
  let position = 0;
  let direction = 1;
  let pausedUntil = 0;
  let previous = performance.now();
  let hovering = false;
  const pause = () => { pausedUntil = performance.now() + WAIT; };
  ["wheel", "touchstart", "touchmove", "touchend", "pointerdown", "keydown"].forEach((name) =>
    box.addEventListener(name, pause, { passive: true }));
  box.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") hovering = true; });
  box.addEventListener("pointerleave", () => { hovering = false; pause(); });

  const step = (now) => {
    const elapsed = Math.min(now - previous, 100) / 1000;
    previous = now;
    const end = box.scrollHeight - box.clientHeight;
    if (hovering || now < pausedUntil) {
      position = box.scrollTop;
    } else if (end > 0) {
      position = Math.max(0, Math.min(end, position + direction * SPEED * elapsed));
      box.scrollTop = position;
      if (position >= end || position <= 0) {
        direction = position <= 0 ? 1 : -1;
        pausedUntil = now + 2000;
      }
    }
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
});
