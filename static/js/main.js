// PathStories — main.js

// ── Theme Toggle ──
const THEME_KEY = 'ps-theme';
const savedTheme = localStorage.getItem(THEME_KEY) || 'light';
document.documentElement.setAttribute('data-theme', savedTheme);

function toggleTheme() {
  const current = document.documentElement.getAttribute('data-theme');
  const next = current === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem(THEME_KEY, next);
  const icon = document.getElementById('theme-icon');
  if (icon) icon.textContent = next === 'dark' ? '☀️' : '🌙';
}

window.addEventListener('DOMContentLoaded', () => {
  const icon = document.getElementById('theme-icon');
  if (icon) icon.textContent = savedTheme === 'dark' ? '☀️' : '🌙';

  // ── Mobile Nav ──
  const hamburger = document.querySelector('.hamburger');
  const navLinks = document.querySelector('.nav-links');
  if (hamburger && navLinks) {
    hamburger.addEventListener('click', () => {
      navLinks.classList.toggle('open');
    });
    document.addEventListener('click', (e) => {
      if (!hamburger.contains(e.target) && !navLinks.contains(e.target)) {
        navLinks.classList.remove('open');
      }
    });
  }

  // ── Auto-dismiss flash messages ──
  document.querySelectorAll('.alert[data-auto-dismiss]').forEach(el => {
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transition = 'opacity .4s';
      setTimeout(() => el.remove(), 400);
    }, 4000);
  });

  // ── Lightbox ──
  const lightbox = document.getElementById('lightbox');
  const lightboxImg = document.getElementById('lightbox-img');
  if (lightbox && lightboxImg) {
    document.querySelectorAll('.photo-gallery img, [data-lightbox]').forEach(img => {
      img.addEventListener('click', () => {
        lightboxImg.src = img.dataset.full || img.src;
        lightbox.classList.add('active');
      });
    });
    lightbox.addEventListener('click', (e) => {
      if (e.target === lightbox || e.target.classList.contains('lightbox-close')) {
        lightbox.classList.remove('active');
      }
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') lightbox.classList.remove('active');
    });
  }

  // ── Reply toggle ──
  document.querySelectorAll('.reply-toggle').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = document.getElementById(btn.dataset.target);
      if (target) target.classList.toggle('active');
    });
  });

  // ── Itinerary Builder ──
  const addDayBtn = document.getElementById('add-day');
  const itineraryContainer = document.getElementById('itinerary-days');
  if (addDayBtn && itineraryContainer) {
    let dayCount = itineraryContainer.querySelectorAll('.itinerary-entry').length;
    addDayBtn.addEventListener('click', () => {
      dayCount++;
      const div = document.createElement('div');
      div.className = 'itinerary-entry card p-2 mb-2';
      div.innerHTML = `
        <div class="flex-between mb-1">
          <span class="badge badge-primary">Day ${dayCount}</span>
          <button type="button" class="btn btn-sm btn-danger remove-day">Remove</button>
        </div>
        <div class="form-group">
          <input type="text" name="day_title[]" class="form-control" placeholder="Day title (e.g. Arrival & Exploration)" required>
        </div>
        <div class="form-group">
          <textarea name="day_desc[]" class="form-control" placeholder="Describe what you did this day..." rows="2"></textarea>
        </div>`;
      itineraryContainer.appendChild(div);
      div.querySelector('.remove-day').addEventListener('click', () => {
        div.remove();
        renumberDays();
      });
    });

    itineraryContainer.querySelectorAll('.remove-day').forEach(btn => {
      btn.addEventListener('click', () => {
        btn.closest('.itinerary-entry').remove();
        renumberDays();
      });
    });

    function renumberDays() {
      itineraryContainer.querySelectorAll('.itinerary-entry .badge').forEach((badge, i) => {
        badge.textContent = `Day ${i + 1}`;
      });
      dayCount = itineraryContainer.querySelectorAll('.itinerary-entry').length;
    }
  }

  // ── Budget auto-sum ──
  const budgetFields = ['transport_expenses', 'food_expenses', 'accommodation_expenses', 'activity_expenses'];
  const totalField = document.getElementById('total_budget');
  if (totalField) {
    budgetFields.forEach(name => {
      const field = document.querySelector(`[name="${name}"]`);
      if (field) {
        field.addEventListener('input', updateTotal);
      }
    });
    function updateTotal() {
      let total = 0;
      budgetFields.forEach(name => {
        const f = document.querySelector(`[name="${name}"]`);
        if (f) total += parseInt(f.value) || 0;
      });
      totalField.value = total;
    }
  }

  // ── Photo preview ──
  const photoInput = document.getElementById('photos-input');
  const photoPreview = document.getElementById('photo-preview');
  if (photoInput && photoPreview) {
    photoInput.addEventListener('change', () => {
      photoPreview.innerHTML = '';
      Array.from(photoInput.files).forEach(file => {
        if (file.type.startsWith('image/')) {
          const reader = new FileReader();
          reader.onload = (e) => {
            const img = document.createElement('img');
            img.src = e.target.result;
            img.style.cssText = 'width:80px;height:60px;object-fit:cover;border-radius:4px;border:1px solid var(--border)';
            photoPreview.appendChild(img);
          };
          reader.readAsDataURL(file);
        }
      });
    });
  }

  // ── Profile tab switch ──
  document.querySelectorAll('.profile-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.profile-tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.profile-panel').forEach(p => p.classList.add('hidden'));
      tab.classList.add('active');
      const target = document.getElementById(tab.dataset.panel);
      if (target) target.classList.remove('hidden');
    });
  });

  // ── Category chips ──
  document.querySelectorAll('.chip[data-filter]').forEach(chip => {
    chip.addEventListener('click', () => {
      const url = new URL(window.location.href);
      const key = chip.dataset.filter;
      const val = chip.dataset.value;
      if (url.searchParams.get(key) === val) {
        url.searchParams.delete(key);
      } else {
        url.searchParams.set(key, val);
      }
      window.location.href = url.toString();
    });
  });

  // ── Confirm delete forms ──
  document.querySelectorAll('form[data-confirm]').forEach(form => {
    form.addEventListener('submit', (e) => {
      if (!confirm(form.dataset.confirm)) e.preventDefault();
    });
  });

  // ── Character counter ──
  document.querySelectorAll('[data-maxlength]').forEach(el => {
    const max = parseInt(el.dataset.maxlength);
    const counter = document.createElement('small');
    counter.className = 'text-muted';
    el.parentNode.appendChild(counter);
    const update = () => counter.textContent = `${el.value.length}/${max}`;
    el.addEventListener('input', update);
    update();
  });
});
