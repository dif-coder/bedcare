// ตัวนับถอยหลังพลิกตัว — เปลี่ยนสีเขียว → เหลือง → แดง ตามเวลาที่เหลือ
(function () {
  const card = document.querySelector('[data-turn-timer]');
  if (!card || !card.dataset.due || card.classList.contains('status-paused')) return;
  const due = new Date(card.dataset.due);
  const intervalMin = Number(card.dataset.interval || 120);
  const warnMs = Math.min(30, intervalMin / 4) * 60 * 1000;
  const out = card.querySelector('[data-countdown]');

  function fmt(ms) {
    const total = Math.floor(Math.abs(ms) / 60000);
    const h = Math.floor(total / 60);
    const m = total % 60;
    return (h ? `${h} ชม. ` : '') + `${m} นาที`;
  }

  function tick() {
    const left = due - Date.now();
    const level = left <= 0 ? 'red' : left <= warnMs ? 'yellow' : 'green';
    card.classList.remove('status-green', 'status-yellow', 'status-red');
    card.classList.add(`status-${level}`);
    out.textContent = left <= 0 ? `เลยเวลามา ${fmt(left)}` : `อีก ${fmt(left)}`;
  }

  tick();
  setInterval(tick, 30000);
})();
