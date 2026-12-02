// ฟังก์ชันใช้ร่วมทุกหน้า
document.documentElement.classList.add('js');

window.BedCare = {
  csrf() {
    const m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    if (m) return decodeURIComponent(m[1]);
    const input = document.querySelector('input[name=csrfmiddlewaretoken]');
    return input ? input.value : '';
  },
  toast(text) {
    const el = document.createElement('div');
    el.className = 'toast';
    el.setAttribute('role', 'status');
    el.textContent = text;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 2600);
  },
  async post(url, data) {
    const body = new FormData();
    Object.entries(data || {}).forEach(([k, v]) => body.append(k, v));
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'X-CSRFToken': BedCare.csrf(), 'Accept': 'application/json' },
      body,
      credentials: 'same-origin',
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error('request failed'), { json });
    return json;
  },
};

// ยืนยันก่อนส่งฟอร์มที่ลบ/ถอดสิทธิ์
document.addEventListener('submit', (e) => {
  const msg = e.target.dataset.confirm;
  if (msg && !window.confirm(msg)) e.preventDefault();
});

// ปุ่มคัดลอกลิงก์เชิญ
document.addEventListener('click', async (e) => {
  const btn = e.target.closest('[data-copy]');
  if (!btn) return;
  const input = btn.parentElement.querySelector('[data-copy-source]');
  try {
    await navigator.clipboard.writeText(input.value);
    BedCare.toast('คัดลอกลิงก์แล้ว');
  } catch {
    input.select();
  }
});

// ปิดเมนูเมื่อกดที่อื่น
document.addEventListener('click', (e) => {
  document.querySelectorAll('details.menu[open]').forEach((d) => {
    if (!d.contains(e.target)) d.removeAttribute('open');
  });
});
