// Step form เพิ่มผู้ป่วย — แสดงทีละขั้น ตรวจช่องบังคับก่อนไปขั้นถัดไป
// ถ้าปิด JavaScript ทุกขั้นจะแสดงในหน้าเดียวและยังส่งฟอร์มได้ตามปกติ
(function () {
  const form = document.querySelector('[data-step-form]');
  if (!form) return;
  const steps = [...form.querySelectorAll('fieldset[data-step]')];
  const labels = [...document.querySelectorAll('[data-step-label]')];
  const prev = form.querySelector('[data-prev]');
  const next = form.querySelector('[data-next]');
  const submit = form.querySelector('[data-submit]');
  const early = form.querySelector('[data-save-early]');
  const summary = form.querySelector('[data-summary]');
  let current = 0;

  // ถ้ามี error จากเซิร์ฟเวอร์ ให้เปิดขั้นแรกที่มี error
  const errorStep = steps.findIndex((s) => s.querySelector('.has-error, .error'));
  if (errorStep >= 0) current = errorStep;

  form.classList.add('step-form-ready');

  function show(i) {
    current = i;
    steps.forEach((s, n) => s.classList.toggle('active', n === i));
    labels.forEach((l, n) => {
      l.classList.toggle('active', n === i);
      l.classList.toggle('done', n < i);
    });
    prev.hidden = i === 0;
    next.hidden = i === steps.length - 1;
    submit.hidden = i !== steps.length - 1;
    if (early) early.hidden = i === steps.length - 1;
    if (i === steps.length - 1) buildSummary();
    form.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function valid(step) {
    const fields = [...step.querySelectorAll('input, select, textarea')];
    for (const f of fields) {
      if (!f.checkValidity()) {
        f.reportValidity();
        return false;
      }
    }
    return true;
  }

  function buildSummary() {
    summary.innerHTML = '';
    steps.slice(0, -1).forEach((step) => {
      step.querySelectorAll('.field').forEach((field) => {
        // แถวแพ้ยา / ผู้ติดต่อที่ยังไม่ได้กรอก ไม่ต้องแสดง
        const row = field.closest('.row-form');
        if (row && ![...row.querySelectorAll('input[type=text], input:not([type])')].some((i) => i.value.trim())) return;
        const label = field.querySelector('label, .label');
        let value = '';
        const checked = [...field.querySelectorAll('input:checked')];
        if (checked.length) {
          value = checked.map((c) => c.closest('label')?.innerText.trim() || 'ใช่').join(', ');
        } else {
          const input = field.querySelector('input:not([type=checkbox]):not([type=radio]), select, textarea');
          if (input && input.type === 'file') value = input.files[0]?.name || '';
          else if (input && input.tagName === 'SELECT') value = input.value ? input.selectedOptions[0].text : '';
          else if (input) value = input.value;
        }
        if (!label || !value || field.querySelector('[name$=DELETE]')) return;
        const dt = document.createElement('dt');
        dt.textContent = label.innerText.replace('*', '').trim();
        const dd = document.createElement('dd');
        dd.textContent = value;
        summary.append(dt, dd);
      });
    });
  }

  next.addEventListener('click', () => {
    if (valid(steps[current])) show(current + 1);
  });
  prev.addEventListener('click', () => show(current - 1));
  if (early) {
    early.addEventListener('click', (e) => {
      if (!valid(steps[0])) {
        e.preventDefault();
        show(0);
      }
    });
  }
  show(current);
})();
