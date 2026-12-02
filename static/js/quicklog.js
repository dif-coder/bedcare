// ปุ่มลัดบันทึกด้วย fetch() — กดครั้งเดียวบันทึกเลย ไม่ต้องเปิดฟอร์ม
document.addEventListener('click', async (e) => {
  const btn = e.target.closest('[data-quicklog]');
  if (!btn) return;
  btn.classList.add('loading');
  try {
    const res = await BedCare.post(btn.dataset.quicklog, { [btn.dataset.field]: btn.dataset.value });
    BedCare.toast(res.message || 'บันทึกแล้ว');
    const total = document.querySelector('[data-fluid-total]');
    if (total && typeof res.fluid_total === 'number') {
      total.textContent = res.fluid_total;
      const bar = document.querySelector('[data-fluid-bar]');
      const goal = Number(btn.closest('[data-goal]')?.dataset.goal || 0);
      if (bar && goal) bar.style.width = Math.min(100, Math.round(res.fluid_total * 100 / goal)) + '%';
    }
  } catch (err) {
    BedCare.toast('บันทึกไม่สำเร็จ ลองใหม่อีกครั้ง');
  } finally {
    btn.classList.remove('loading');
  }
});

// ติ๊กเช็กลิสต์ / รายการเตรียมตัว แบบไม่โหลดหน้าใหม่
document.addEventListener('submit', async (e) => {
  const form = e.target.closest('[data-checklist-toggle]');
  if (!form) return;
  e.preventDefault();
  const btn = form.querySelector('.check-btn');
  try {
    const res = await BedCare.post(form.action, {});
    const done = 'done' in res ? res.done : res.checked;
    btn.classList.toggle('done', done);
    const who = form.querySelector('[data-who]');
    if (who) who.textContent = done && res.by ? `${res.by} ${res.at}` : '';
  } catch {
    BedCare.toast('บันทึกไม่สำเร็จ');
  }
});
