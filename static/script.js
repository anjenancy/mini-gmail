// ============================================
//   MINI GMAIL — GEN-Z SCRIPTS
// ============================================

// === RELATIVE TIME ===
function relativeTime(dateStr) {
  if (!dateStr) return '';
  const date = new Date(dateStr.replace(' ', 'T'));
  const now = new Date();
  const diff = (now - date) / 1000;

  if (diff < 60) return 'just now';
  if (diff < 3600) return Math.floor(diff / 60) + 'm ago';
  if (diff < 86400) return Math.floor(diff / 3600) + 'h ago';
  if (diff < 172800) return 'Yesterday';
  if (diff < 604800) return Math.floor(diff / 86400) + 'd ago';

  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

// Apply to all .mail-time elements
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-time]').forEach(el => {
    const raw = el.getAttribute('data-time');
    el.textContent = relativeTime(raw);
    el.title = raw; // show full time on hover
  });
});


// === DARK / LIGHT MODE ===
const themeBtn = document.getElementById('theme-toggle');
const savedTheme = localStorage.getItem('mg_theme') || 'dark';

if (savedTheme === 'light') document.body.classList.add('light-mode');
if (themeBtn) {
  themeBtn.textContent = savedTheme === 'light' ? '🌙' : '☀️';
  themeBtn.addEventListener('click', () => {
    document.body.classList.toggle('light-mode');
    const isLight = document.body.classList.contains('light-mode');
    localStorage.setItem('mg_theme', isLight ? 'light' : 'dark');
    themeBtn.textContent = isLight ? '🌙' : '☀️';
  });
}


// === FLOATING PARTICLES ===
const particles = ['💌', '📩', '✨', '⭐', '📧', '💜'];

function spawnParticle() {
  const el = document.createElement('div');
  el.className = 'particle';
  el.textContent = particles[Math.floor(Math.random() * particles.length)];
  el.style.left = Math.random() * 100 + 'vw';
  el.style.bottom = '-30px';
  el.style.fontSize = (12 + Math.random() * 10) + 'px';
  el.style.animationDuration = (6 + Math.random() * 8) + 's';
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 14000);
}

setInterval(spawnParticle, 1800);


// === NOTIFICATION COUNT ===
async function updateNotifCount() {
  try {
    const res = await fetch('/api/unread_count');
    const data = await res.json();
    document.querySelectorAll('.notif-count').forEach(el => {
      if (data.count > 0) {
        el.textContent = data.count > 99 ? '99+' : data.count;
        el.style.display = 'flex';
      } else {
        el.style.display = 'none';
      }
    });
    // Update sidebar badge
    const badge = document.getElementById('inbox-badge');
    if (badge) {
      badge.textContent = data.count || '';
      badge.style.display = data.count > 0 ? 'block' : 'none';
    }
  } catch (e) {}
}

// Poll every 30 seconds
updateNotifCount();
setInterval(updateNotifCount, 30000);


// === INLINE REPLY ===
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.reply-toggle-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const mailId = btn.dataset.mailId;
      const box = document.getElementById('reply-box-' + mailId);
      if (!box) return;
      const isOpen = box.classList.contains('open');
      // Close all
      document.querySelectorAll('.inline-reply').forEach(b => b.classList.remove('open'));
      if (!isOpen) box.classList.add('open');
    });
  });

  document.querySelectorAll('.inline-reply-form').forEach(form => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const mailId = form.dataset.mailId;
      const textarea = form.querySelector('textarea');
      const msg = textarea.value.trim();
      if (!msg) return;

      form.classList.add('reply-sending');

      const fd = new FormData();
      fd.append('message', msg);

      try {
        const res = await fetch(`/reply_inline/${mailId}`, { method: 'POST', body: fd });
        const data = await res.json();

        if (data.success) {
          // Inject new bubble
          const thread = document.getElementById('thread-container');
          const bubble = document.createElement('div');
          bubble.className = 'thread-bubble mine';
          bubble.innerHTML = `
            <div class="thread-meta">
              <div class="thread-avatar">Y</div>
              <span class="thread-sender">You</span>
              <span class="thread-time">${data.time}</span>
            </div>
            <div class="thread-body">${escapeHtml(data.message)}</div>
          `;
          thread.appendChild(bubble);
          textarea.value = '';
          form.parentElement.classList.remove('open');
          showFlash('Reply sent 🔥');
        }
      } catch (err) {
        showFlash('Failed to send 😕');
      }

      form.classList.remove('reply-sending');
    });
  });
});

function escapeHtml(str) {
  return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function showFlash(msg) {
  const container = document.getElementById('flash-container');
  if (!container) return;
  const el = document.createElement('div');
  el.className = 'flash';
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}


// === BULK ACTIONS ===
document.addEventListener('DOMContentLoaded', () => {
  const bulkBar = document.getElementById('bulk-bar');
  const bulkCount = document.getElementById('bulk-count');
  const checkboxes = document.querySelectorAll('.mail-check');
  const selectAll = document.getElementById('select-all');

  function updateBulkBar() {
    const checked = document.querySelectorAll('.mail-check:checked');
    if (checked.length > 0) {
      bulkBar && (bulkBar.style.display = 'flex');
      bulkCount && (bulkCount.textContent = checked.length + ' selected');
    } else {
      bulkBar && (bulkBar.style.display = 'none');
    }
  }

  checkboxes.forEach(cb => cb.addEventListener('change', updateBulkBar));

  if (selectAll) {
    selectAll.addEventListener('change', () => {
      checkboxes.forEach(cb => cb.checked = selectAll.checked);
      updateBulkBar();
    });
  }
});


// === MOBILE SIDEBAR TOGGLE ===
function toggleSidebar() {
  document.querySelector('.sidebar')?.classList.toggle('open');
}

function closeReplyBox(id) {
    document.getElementById("reply-box-" + id).classList.remove("open");
}
// === ACTIVITY CHART ===
document.addEventListener('DOMContentLoaded', () => {
  const bars = document.querySelectorAll('.activity-bar');
  const max = Math.max(...Array.from(bars).map(b => parseInt(b.dataset.count) || 0), 1);
  bars.forEach(bar => {
    const count = parseInt(bar.dataset.count) || 0;
    const pct = Math.max((count / max) * 100, count > 0 ? 8 : 4);
    bar.style.height = pct + '%';
    if (count > 0) bar.classList.add('has-data');
    bar.title = count + ' mail' + (count !== 1 ? 's' : '');
  });
});


// === COMPOSE — ATTACHMENT FAKE UI ===
document.addEventListener('DOMContentLoaded', () => {
  const attachInput = document.getElementById('attachment-input');
  const attachPreview = document.getElementById('attachment-preview');
  const attachHidden = document.getElementById('attachment-hidden');

  if (attachInput) {
    attachInput.addEventListener('change', () => {
      const file = attachInput.files[0];
      if (file && attachPreview) {
        attachPreview.textContent = '📎 ' + file.name;
        attachPreview.style.display = 'inline-flex';
        if (attachHidden) attachHidden.value = file.name;
      }
    });
  }
});