/**
 * WATER-INTEL ENTERPRISE DASHBOARD — APPLICATION LOGIC
 * Single-Page Architecture | Zero Bloat | Reactive Async Data Fetching
 */

const state = {
  activeTab: 'dashboard',
  companies: {
    page: 1,
    pageSize: 20,
    total: 0,
    pages: 1,
    search: '',
    category: '',
    classification: '',
    city: '',
    needsReview: '',
    sortBy: 'id',
    sortOrder: 'desc',
    items: [],
  },
  currentCompanyId: null,
  activeDiscoveryTaskId: null,
  discoveryPollInterval: null,
  reviewQueueReasonFilter: '',
};

const CATEGORY_NAMES = {
  packaged_water: 'Packaged Drinking Water',
  rfc: 'Automatic RFC Plant',
  bopp: 'BOPP Labelling Machine',
  shrink_wrapping: 'Automatic Shrink Wrapping',
  jar: '20L Jar Filling Machine',
};

// ============================================================================
// Initialization
// ============================================================================
document.addEventListener('DOMContentLoaded', () => {
  initNavigation();
  initExplorerFilters();
  initDiscoveryControls();
  initExcelExport();
  initCompanyDrawer();
  initReviewModal();

  // Load initial dashboard data
  loadDashboardStats();
  loadDiscoveryOptions();
  loadCompanies();
});

// ============================================================================
// Navigation & Tab Switching
// ============================================================================
function initNavigation() {
  const navLinks = document.querySelectorAll('.nav-link');
  navLinks.forEach((link) => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const tab = link.getAttribute('data-tab');
      switchTab(tab);
    });
  });
}

function switchTab(tabId) {
  state.activeTab = tabId;

  // Update nav links
  document.querySelectorAll('.nav-link').forEach((l) => {
    l.classList.toggle('active', l.getAttribute('data-tab') === tabId);
  });

  // Update tab views
  document.querySelectorAll('.tab-pane').forEach((pane) => {
    pane.classList.remove('active');
  });

  const activePane = document.getElementById(`view-${tabId}`);
  if (activePane) {
    activePane.classList.add('active');
  }

  // Update header title
  const titles = {
    dashboard: 'Executive Dashboard',
    explorer: 'Company Intelligence Explorer',
    discovery: 'Automated Discovery Engine',
    'review-queue': 'Human Verification & Review Queue',
    export: 'Excel Intelligence Export Hub',
  };
  const titleEl = document.getElementById('current-page-title');
  if (titleEl) titleEl.textContent = titles[tabId] || 'Executive Dashboard';

  // Trigger tab-specific loads
  if (tabId === 'dashboard') {
    loadDashboardStats();
  } else if (tabId === 'explorer') {
    loadCompanies();
  } else if (tabId === 'review-queue') {
    loadReviewQueue();
  }
}

// ============================================================================
// 1. Dashboard Statistics
// ============================================================================
async function loadDashboardStats() {
  try {
    const res = await fetch('/api/stats');
    if (!res.ok) throw new Error('Failed to fetch stats');
    const data = await res.json();

    // Key totals
    document.getElementById('stat-total-companies').textContent = data.totals.companies.toLocaleString();
    document.getElementById('stat-needs-review').textContent = data.totals.needs_review.toLocaleString();
    document.getElementById('stat-verified-companies').textContent = data.totals.verified.toLocaleString();
    document.getElementById('stat-total-contacts').textContent = data.totals.contacts.toLocaleString();
    document.getElementById('stat-total-products').textContent = data.totals.products.toLocaleString();
    document.getElementById('stat-total-provenance').textContent = data.totals.discovery_provenance.toLocaleString();

    // Update review badges
    const badgeEl = document.getElementById('sidebar-review-badge');
    if (badgeEl) badgeEl.textContent = data.totals.needs_review;

    const bannerCountEl = document.getElementById('review-banner-count');
    if (bannerCountEl) bannerCountEl.textContent = `${data.totals.needs_review} Items`;

    // Category Distribution Bars
    const catListEl = document.getElementById('category-distribution-list');
    catListEl.innerHTML = '';
    const maxCatCount = Math.max(...Object.values(data.category_distribution), 1);

    for (const [code, count] of Object.entries(data.category_distribution)) {
      const pct = Math.round((count / maxCatCount) * 100);
      const name = CATEGORY_NAMES[code] || code;

      const itemEl = document.createElement('div');
      itemEl.className = 'category-bar-item';
      itemEl.innerHTML = `
        <div class="category-bar-info">
          <span class="category-name">${name}</span>
          <span class="category-count">${count} detected</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width: ${pct}%"></div>
        </div>
      `;
      catListEl.appendChild(itemEl);
    }

    // Classifications Chips
    const clsContainer = document.getElementById('classification-chips-cloud');
    clsContainer.innerHTML = '';
    for (const [clsName, count] of Object.entries(data.classification_distribution)) {
      const chip = document.createElement('div');
      chip.className = 'chip';
      chip.innerHTML = `
        <span>${clsName.replace('_', ' ').toUpperCase()}</span>
        <span class="chip-count">${count}</span>
      `;
      clsContainer.appendChild(chip);
    }

    // Cities Chips
    const cityContainer = document.getElementById('city-chips-cloud');
    cityContainer.innerHTML = '';
    for (const item of data.city_distribution) {
      const chip = document.createElement('div');
      chip.className = 'chip';
      chip.innerHTML = `
        <span>${item.city}</span>
        <span class="chip-count">${item.count}</span>
      `;
      cityContainer.appendChild(chip);
    }

    // Update system status
    const status = data.system_status;
    const placesPill = document.getElementById('places-status-pill');
    if (placesPill) {
      if (status.google_places_active) {
        placesPill.className = 'status-pill active';
        placesPill.innerHTML = '<span>🗺️ Google Places Ready</span>';
      } else {
        placesPill.className = 'status-pill';
        placesPill.innerHTML = '<span>🗺️ Places Not Configured</span>';
      }
    }
  } catch (err) {
    console.error('Error loading dashboard stats:', err);
  }
}

// ============================================================================
// 2. Company Explorer & Data Table
// ============================================================================
function initExplorerFilters() {
  const searchInput = document.getElementById('filter-search-input');
  let debounceTimer;
  searchInput.addEventListener('input', (e) => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      state.companies.search = e.target.value.trim();
      state.companies.page = 1;
      loadCompanies();
    }, 280);
  });

  const catSelect = document.getElementById('filter-category-select');
  catSelect.addEventListener('change', (e) => {
    state.companies.category = e.target.value;
    state.companies.page = 1;
    loadCompanies();
  });

  const clsSelect = document.getElementById('filter-classification-select');
  clsSelect.addEventListener('change', (e) => {
    state.companies.classification = e.target.value;
    state.companies.page = 1;
    loadCompanies();
  });

  const reviewSelect = document.getElementById('filter-review-select');
  reviewSelect.addEventListener('change', (e) => {
    state.companies.needsReview = e.target.value;
    state.companies.page = 1;
    loadCompanies();
  });

  const citySelect = document.getElementById('filter-city-select');
  citySelect.addEventListener('change', (e) => {
    state.companies.city = e.target.value;
    state.companies.page = 1;
    loadCompanies();
  });

  const sortSelect = document.getElementById('filter-sort-select');
  sortSelect.addEventListener('change', (e) => {
    const [field, order] = e.target.value.split('-');
    state.companies.sortBy = field;
    state.companies.sortOrder = order;
    state.companies.page = 1;
    loadCompanies();
  });

  document.getElementById('btn-reset-filters').addEventListener('click', () => {
    searchInput.value = '';
    catSelect.value = '';
    clsSelect.value = '';
    reviewSelect.value = '';
    citySelect.value = '';
    sortSelect.value = 'id-desc';

    state.companies.search = '';
    state.companies.category = '';
    state.companies.classification = '';
    state.companies.needsReview = '';
    state.companies.city = '';
    state.companies.sortBy = 'id';
    state.companies.sortOrder = 'desc';
    state.companies.page = 1;
    loadCompanies();
  });

  // Pagination buttons
  document.getElementById('btn-prev-page').addEventListener('click', () => {
    if (state.companies.page > 1) {
      state.companies.page--;
      loadCompanies();
    }
  });

  document.getElementById('btn-next-page').addEventListener('click', () => {
    if (state.companies.page < state.companies.pages) {
      state.companies.page++;
      loadCompanies();
    }
  });
}

async function loadCompanies() {
  const tbody = document.getElementById('companies-table-body');
  tbody.innerHTML = `
    <tr>
      <td colspan="8" style="text-align:center; padding: 36px;">
        <div class="spinner"></div> Loading companies...
      </td>
    </tr>
  `;

  const params = new URLSearchParams({
    page: state.companies.page,
    page_size: state.companies.pageSize,
    sort_by: state.companies.sortBy,
    sort_order: state.companies.sortOrder,
  });

  if (state.companies.search) params.append('search', state.companies.search);
  if (state.companies.category) params.append('category', state.companies.category);
  if (state.companies.classification) params.append('classification', state.companies.classification);
  if (state.companies.city) params.append('city', state.companies.city);
  if (state.companies.needsReview !== '') params.append('needs_review', state.companies.needsReview);

  try {
    const res = await fetch(`/api/companies?${params.toString()}`);
    if (!res.ok) throw new Error('Failed to fetch companies');
    const data = await res.json();

    state.companies.items = data.items;
    state.companies.total = data.total;
    state.companies.pages = data.pages;

    renderCompaniesTable(data);
  } catch (err) {
    console.error('Error loading companies:', err);
    tbody.innerHTML = `
      <tr>
        <td colspan="8" style="text-align:center; color:var(--rose-danger); padding:30px;">
          Failed to load companies: ${err.message}
        </td>
      </tr>
    `;
  }
}

function renderCompaniesTable(data) {
  const tbody = document.getElementById('companies-table-body');
  if (!data.items || data.items.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" style="text-align:center; padding:40px; color:var(--text-muted);">
          No matching companies found for the selected criteria.
        </td>
      </tr>
    `;
    updatePaginationUI();
    return;
  }

  tbody.innerHTML = '';
  data.items.forEach((c) => {
    const tr = document.createElement('tr');

    // Category pills
    const catPills = c.detected_categories && c.detected_categories.length > 0
      ? c.detected_categories.map((cat) => `<span class="cat-pill ${cat}">${cat}</span>`).join('')
      : '<span style="color:var(--text-muted); font-size:12px;">--</span>';

    // Classification badges
    const clsBadges = c.active_classifications && c.active_classifications.length > 0
      ? c.active_classifications.map((cl) => `<span class="cat-pill">${cl}</span>`).join('')
      : '<span style="color:var(--text-muted); font-size:12px;">--</span>';

    // Status badge
    const statusBadge = c.needs_review
      ? `<span class="badge badge-review">⚠️ Review (${c.review_reasons?.length || 1})</span>`
      : `<span class="badge badge-verified">✓ Verified</span>`;

    // Provenance indicator
    const provBadge = c.has_provenance
      ? `<span class="badge badge-prov" title="Google Places Provenance Stored">📍 Places</span>`
      : '';

    tr.innerHTML = `
      <td style="font-family:var(--font-mono); color:var(--text-muted);">${c.id}</td>
      <td>
        <div class="company-title-cell">
          <span class="company-name-link" onclick="openCompanyDrawer(${c.id})">${escapeHtml(c.canonical_name)}</span>
          <span class="company-domain-sub">${c.domain || c.website || 'No domain recorded'}</span>
        </div>
      </td>
      <td>
        <div>${c.city || 'Tamil Nadu'}</div>
        <div style="font-size:11px; color:var(--text-muted);">${c.state || 'India'}</div>
      </td>
      <td>${catPills}</td>
      <td>${clsBadges}</td>
      <td style="text-align:center;">
        <span style="font-weight:600; color:var(--text-cyan);">${c.contacts_count}</span>
      </td>
      <td>
        <div style="display:flex; flex-direction:column; gap:4px;">
          ${statusBadge}
          ${provBadge}
        </div>
      </td>
      <td>
        <button class="btn-inspect" onclick="openCompanyDrawer(${c.id})">Inspect</button>
      </td>
    `;
    tbody.appendChild(tr);
  });

  updatePaginationUI();
}

function updatePaginationUI() {
  const { page, pages, total, pageSize } = state.companies;
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);

  document.getElementById('pagination-info').textContent = `Showing ${start}–${end} of ${total} companies`;
  document.getElementById('pagination-page-indicator').textContent = `Page ${page} of ${pages}`;

  document.getElementById('btn-prev-page').disabled = page <= 1;
  document.getElementById('btn-next-page').disabled = page >= pages;
}

// ============================================================================
// 3. Discovery Controls & Engine
// ============================================================================
async function loadDiscoveryOptions() {
  try {
    const res = await fetch('/api/discovery/options');
    if (!res.ok) return;
    const data = await res.json();

    // Populate City dropdown in Explorer & Discovery
    const filterCitySelect = document.getElementById('filter-city-select');
    const exportCitySelect = document.getElementById('export-filter-city');
    const discCitySelect = document.getElementById('disc-city');

    if (data.cities) {
      data.cities.forEach((city) => {
        const opt1 = new Option(city, city);
        const opt2 = new Option(city, city);
        filterCitySelect.appendChild(opt1);
        exportCitySelect.appendChild(opt2);
      });
    }
  } catch (err) {
    console.error('Error loading discovery options:', err);
  }
}

function initDiscoveryControls() {
  const btnLaunch = document.getElementById('btn-launch-discovery');
  btnLaunch.addEventListener('click', async () => {
    const category = document.getElementById('disc-category').value;
    const city = document.getElementById('disc-city').value;
    const maxQueries = parseInt(document.getElementById('disc-max-queries').value, 10) || 1;
    const maxResults = parseInt(document.getElementById('disc-max-results').value, 10) || 5;
    const noCrawl = document.getElementById('disc-no-crawl').checked;
    const provider = document.getElementById('disc-provider').value;

    const consoleBox = document.getElementById('discovery-console');
    const summaryBox = document.getElementById('discovery-summary-box');
    summaryBox.style.display = 'none';

    btnLaunch.disabled = true;
    btnLaunch.innerHTML = '<div class="spinner"></div> Launching Discovery Pipeline...';

    appendConsoleLine(`[DISCOVERY] Dispatching pipeline run: Category=${category}, City=${city}, MaxQueries=${maxQueries}, MaxResults=${maxResults}, NoCrawl=${noCrawl}, Provider=${provider}`);

    try {
      const res = await fetch('/api/discovery/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          category,
          city,
          max_queries: maxQueries,
          max_results: maxResults,
          no_crawl: noCrawl,
          provider,
        }),
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Discovery execution rejected');
      }

      const taskData = await res.json();
      state.activeDiscoveryTaskId = taskData.task_id;
      appendConsoleLine(`[TASK ${taskData.task_id}] Job registered in background. Polling live status...`);

      // Start polling
      startDiscoveryPolling(taskData.task_id);
    } catch (err) {
      appendConsoleLine(`[ERROR] Execution failed: ${err.message}`);
      btnLaunch.disabled = false;
      btnLaunch.innerHTML = '<span>🚀 Launch Discovery Pipeline</span>';
    }
  });
}

function startDiscoveryPolling(taskId) {
  if (state.discoveryPollInterval) clearInterval(state.discoveryPollInterval);

  state.discoveryPollInterval = setInterval(async () => {
    try {
      const res = await fetch(`/api/discovery/tasks/${taskId}`);
      if (!res.ok) return;
      const task = await res.json();

      if (task.logs && task.logs.length > 0) {
        task.logs.forEach((log) => appendConsoleLine(`[TASK] ${log}`));
      }

      if (task.status === 'completed' || task.status === 'failed') {
        clearInterval(state.discoveryPollInterval);
        state.discoveryPollInterval = null;

        const btnLaunch = document.getElementById('btn-launch-discovery');
        btnLaunch.disabled = false;
        btnLaunch.innerHTML = '<span>🚀 Launch Discovery Pipeline</span>';

        if (task.status === 'completed' && task.summary) {
          appendConsoleLine(`[SUCCESS] Pipeline execution finished!`);
          renderDiscoverySummary(task.summary);
          // Refresh background stats and explorer
          loadDashboardStats();
          loadCompanies();
        } else if (task.status === 'failed') {
          appendConsoleLine(`[FAILED] Task halted with error: ${task.error}`);
        }
      }
    } catch (err) {
      console.error('Error polling discovery task:', err);
    }
  }, 2000);
}

function appendConsoleLine(text) {
  const consoleBox = document.getElementById('discovery-console');
  const line = document.createElement('div');
  line.className = 'console-line';
  line.textContent = text;
  consoleBox.appendChild(line);
  consoleBox.scrollTop = consoleBox.scrollHeight;
}

function renderDiscoverySummary(summary) {
  const summaryBox = document.getElementById('discovery-summary-box');
  summaryBox.style.display = 'block';

  document.getElementById('sum-discovered').textContent = summary.candidates_discovered || 0;
  document.getElementById('sum-matched').textContent = summary.companies_matched || 0;
  document.getElementById('sum-created').textContent = summary.companies_created || 0;
  document.getElementById('sum-crawled').textContent = summary.websites_crawled || 0;
  document.getElementById('sum-classifications').textContent = summary.classifications_created || 0;
  document.getElementById('sum-review').textContent = summary.review_queue_items || 0;
}

// ============================================================================
// 4. Needs Review Queue View
// ============================================================================
async function loadReviewQueue(reasonFilter = '') {
  const container = document.getElementById('review-items-container');
  container.innerHTML = `
    <div style="text-align:center; padding:36px;">
      <div class="spinner"></div> Fetching verification queue...
    </div>
  `;

  let url = '/api/review-queue?limit=50';
  if (reasonFilter) url += `&reason=${encodeURIComponent(reasonFilter)}`;

  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error('Failed to load review queue');
    const data = await res.json();

    // Render filter pills
    renderReviewReasonPills(data.reason_summary, reasonFilter);

    if (!data.items || data.items.length === 0) {
      container.innerHTML = `
        <div style="text-align:center; padding:48px; background:var(--bg-card); border-radius:var(--radius-lg); border:1px solid var(--border-subtle);">
          <div style="font-size:32px; margin-bottom:12px;">🎉</div>
          <div style="font-size:16px; font-weight:600; margin-bottom:6px;">Review Queue Clean!</div>
          <div style="font-size:13px; color:var(--text-muted);">No companies currently match the specified review criteria.</div>
        </div>
      `;
      return;
    }

    container.innerHTML = '';
    data.items.forEach((item) => {
      const card = document.createElement('div');
      card.className = 'review-item-card';

      const reasonsTags = (item.review_reasons || [])
        .map((r) => `<span class="reason-tag">${escapeHtml(r)}</span>`)
        .join('');

      card.innerHTML = `
        <div class="review-item-header">
          <div>
            <div class="review-company-name">${escapeHtml(item.canonical_name)}</div>
            <div style="font-family:var(--font-mono); font-size:12px; color:var(--text-muted); margin-top:2px;">
              ${item.domain || 'No domain'} • ${item.city || 'Tamil Nadu'}
            </div>
          </div>
          <div>
            <span class="badge badge-review">Confidence: ${(item.overall_confidence || 1.0).toFixed(2)}</span>
          </div>
        </div>

        <div>
          <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.04em; color:var(--text-muted); margin-bottom:6px;">Flagged Reasons</div>
          <div class="reasons-tags-list">${reasonsTags}</div>
        </div>

        <div class="review-actions-group">
          <button class="btn-inspect" onclick="openCompanyDrawer(${item.company_id})">Inspect Full Evidence</button>
          <button class="btn-resolve" onclick="openReviewModal(${item.company_id}, '${escapeHtml(item.canonical_name)}')">Resolve Review</button>
        </div>
      `;
      container.appendChild(card);
    });
  } catch (err) {
    console.error('Error loading review queue:', err);
    container.innerHTML = `<div style="color:var(--rose-danger); text-align:center; padding:20px;">Failed to load queue: ${err.message}</div>`;
  }
}

function renderReviewReasonPills(summary, currentFilter) {
  const bar = document.getElementById('review-reason-pills');
  bar.innerHTML = '';

  const pillAll = document.createElement('button');
  pillAll.className = `chip ${!currentFilter ? 'active' : ''}`;
  pillAll.style.cursor = 'pointer';
  pillAll.innerHTML = `<span>All Flagged</span>`;
  pillAll.onclick = () => {
    state.reviewQueueReasonFilter = '';
    loadReviewQueue('');
  };
  bar.appendChild(pillAll);

  for (const [key, count] of Object.entries(summary || {})) {
    if (count === 0) continue;
    const label = key.replace(/_/g, ' ');
    const pill = document.createElement('button');
    pill.className = `chip ${currentFilter === key ? 'active' : ''}`;
    pill.style.cursor = 'pointer';
    pill.innerHTML = `
      <span>${label}</span>
      <span class="chip-count">${count}</span>
    `;
    pill.onclick = () => {
      state.reviewQueueReasonFilter = key;
      loadReviewQueue(key);
    };
    bar.appendChild(pill);
  }
}

// ============================================================================
// 5. Company Details Slide-Over Drawer
// ============================================================================
function initCompanyDrawer() {
  const backdrop = document.getElementById('company-drawer-backdrop');
  const btnClose = document.getElementById('btn-close-drawer');

  btnClose.addEventListener('click', closeCompanyDrawer);
  backdrop.addEventListener('click', (e) => {
    if (e.target === backdrop) closeCompanyDrawer();
  });

  // Drawer tab buttons
  document.querySelectorAll('.drawer-tab-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.drawer-tab-btn').forEach((b) => b.classList.remove('active'));
      document.querySelectorAll('.drawer-section').forEach((s) => s.classList.remove('active'));

      btn.classList.add('active');
      const targetId = btn.getAttribute('data-drawer-tab');
      const targetSec = document.getElementById(targetId);
      if (targetSec) targetSec.classList.add('active');
    });
  });

  document.getElementById('btn-drawer-review-action').addEventListener('click', () => {
    if (state.currentCompanyId) {
      const title = document.getElementById('drawer-company-title').textContent;
      openReviewModal(state.currentCompanyId, title);
    }
  });
}

async function openCompanyDrawer(companyId) {
  state.currentCompanyId = companyId;
  const backdrop = document.getElementById('company-drawer-backdrop');
  backdrop.classList.add('open');

  // Reset to first tab
  document.querySelectorAll('.drawer-tab-btn').forEach((b, idx) => b.classList.toggle('active', idx === 0));
  document.querySelectorAll('.drawer-section').forEach((s, idx) => s.classList.toggle('active', idx === 0));

  try {
    const res = await fetch(`/api/companies/${companyId}`);
    if (!res.ok) throw new Error('Company not found');
    const c = await res.json();

    // Header
    document.getElementById('drawer-company-title').textContent = c.canonical_name;
    document.getElementById('drawer-company-domain').textContent = c.domain || c.website || 'No website registered';

    const btnReview = document.getElementById('btn-drawer-review-action');
    if (c.needs_review) {
      btnReview.textContent = 'Mark Verified';
      btnReview.style.background = 'var(--emerald-success)';
    } else {
      btnReview.textContent = 'Flag for Review';
      btnReview.style.background = 'var(--amber-warning)';
    }

    // Counts
    document.getElementById('drawer-contacts-count').textContent = c.contacts?.length || 0;
    document.getElementById('drawer-evidence-count').textContent = c.evidence?.length || 0;

    // Overview Tab
    document.getElementById('d-name').textContent = c.canonical_name;
    document.getElementById('d-norm-name').textContent = c.normalized_name;
    document.getElementById('d-website').innerHTML = c.website
      ? `<a href="${c.website}" target="_blank" rel="noopener noreferrer">${c.website}</a>`
      : 'None';
    document.getElementById('d-location').textContent = `${c.city || 'N/A'}, ${c.state || 'Tamil Nadu'}`;
    document.getElementById('d-address').textContent = c.address || 'No physical address stored';
    document.getElementById('d-gstin').textContent = c.gstin || 'None recorded';
    document.getElementById('d-confidence').textContent = (c.overall_confidence || 1.0).toFixed(2);
    document.getElementById('d-review-status').innerHTML = c.needs_review
      ? `<span class="badge badge-review">Needs Human Review</span>`
      : `<span class="badge badge-verified">Clean & Verified</span>`;

    // Review Reasons List
    const reasonsContainer = document.getElementById('d-review-reasons-list');
    reasonsContainer.innerHTML = '';
    if (c.review_reasons && c.review_reasons.length > 0) {
      c.review_reasons.forEach((r) => {
        const item = document.createElement('div');
        item.className = 'reason-tag';
        item.textContent = r;
        reasonsContainer.appendChild(item);
      });
    } else {
      reasonsContainer.innerHTML = '<span style="color:var(--text-muted); font-size:13px;">No active review flags</span>';
    }

    // Tab 2: Discovery Provenance
    const provContainer = document.getElementById('drawer-provenance-content');
    provContainer.innerHTML = '';
    if (c.discovery_provenance && c.discovery_provenance.length > 0) {
      c.discovery_provenance.forEach((p) => {
        const card = document.createElement('div');
        card.className = 'provenance-card';
        const d = p.details || {};
        const typesStr = Array.isArray(d.place_types) ? d.place_types.join(', ') : (d.place_types || 'None');

        card.innerHTML = `
          <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:12px;">
            <div style="font-weight:700; color:var(--cyan-bright); font-size:16px;">
              📍 ${escapeHtml(d.business_name || c.canonical_name)}
            </div>
            <span class="badge badge-prov">${escapeHtml(d.provider || 'google_places')}</span>
          </div>

          <div class="detail-grid">
            <div class="detail-item">
              <div class="detail-label">Google Places Place ID</div>
              <div class="detail-val" style="font-family:var(--font-mono);">${d.place_id || 'N/A'}</div>
            </div>
            <div class="detail-item">
              <div class="detail-label">Business Status</div>
              <div class="detail-val">${d.business_status || 'OPERATIONAL'}</div>
            </div>
            <div class="detail-item">
              <div class="detail-label">Phone</div>
              <div class="detail-val">${d.phone || 'N/A'}</div>
            </div>
            <div class="detail-item">
              <div class="detail-label">Google Maps URI</div>
              <div class="detail-val">
                ${d.maps_uri ? `<a href="${d.maps_uri}" target="_blank" rel="noopener noreferrer">View on Google Maps</a>` : 'N/A'}
              </div>
            </div>
            <div class="detail-item">
              <div class="detail-label">Discovery Query</div>
              <div class="detail-val">${escapeHtml(d.discovery_query || 'N/A')}</div>
            </div>
            <div class="detail-item">
              <div class="detail-label">Discovery Category & City</div>
              <div class="detail-val">${d.discovery_category || 'N/A'} • ${d.discovery_city || 'N/A'}</div>
            </div>
          </div>

          <div style="margin-top:12px;">
            <div class="detail-label">Formatted Address</div>
            <div style="font-size:13px; color:var(--text-main);">${escapeHtml(d.formatted_address || 'N/A')}</div>
          </div>

          <div style="margin-top:12px;">
            <div class="detail-label">Place Types</div>
            <div style="font-size:12px; color:var(--text-muted);">${typesStr}</div>
          </div>
        `;
        provContainer.appendChild(card);
      });
    } else {
      provContainer.innerHTML = `
        <div style="text-align:center; padding:40px; color:var(--text-muted);">
          No Google Places discovery provenance recorded for this company.
        </div>
      `;
    }

    // Tab 3: Contacts Table
    const contactsBody = document.getElementById('drawer-contacts-body');
    contactsBody.innerHTML = '';
    if (c.contacts && c.contacts.length > 0) {
      c.contacts.forEach((ct) => {
        const row = document.createElement('tr');
        row.innerHTML = `
          <td><strong>${ct.contact_type.toUpperCase()}</strong></td>
          <td style="font-family:var(--font-mono); color:var(--text-cyan);">${escapeHtml(ct.contact_value)}</td>
          <td>${ct.sub_type || 'generic'}</td>
          <td>${(ct.confidence || 1.0).toFixed(2)}</td>
          <td style="color:var(--text-muted); font-size:12px;">${ct.verified_at ? ct.verified_at.slice(0, 10) : '--'}</td>
        `;
        contactsBody.appendChild(row);
      });
    } else {
      contactsBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:24px; color:var(--text-muted);">No contacts extracted yet.</td></tr>`;
    }

    // Tab 4: Products
    const prodsContainer = document.getElementById('drawer-products-list');
    prodsContainer.innerHTML = '';
    if (c.products && c.products.length > 0) {
      c.products.forEach((p) => {
        const item = document.createElement('div');
        item.className = 'detail-item';
        const isDetected = p.status === 'detected';
        item.innerHTML = `
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
            <div style="font-weight:600; color:var(--text-main); font-size:14px;">
              ${p.product_name} (<span style="font-family:var(--font-mono); color:var(--cyan-bright);">${p.product_code}</span>)
            </div>
            <span class="badge ${isDetected ? 'badge-verified' : 'badge-review'}">
              ${p.status.toUpperCase()} (${(p.confidence || 0).toFixed(2)})
            </span>
          </div>
          ${p.evidence_urls && p.evidence_urls.length > 0 ? `
            <div style="font-size:12px; color:var(--text-muted); margin-top:4px;">
              Evidence URLs: ${p.evidence_urls.map((u) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u}</a>`).join(', ')}
            </div>
          ` : ''}
        `;
        prodsContainer.appendChild(item);
      });
    } else {
      prodsContainer.innerHTML = `<div style="color:var(--text-muted); padding:20px; text-align:center;">No product capability records yet.</div>`;
    }

    // Tab 5: Classifications
    const clsContainer = document.getElementById('drawer-classifications-list');
    clsContainer.innerHTML = '';
    if (c.classifications && c.classifications.length > 0) {
      c.classifications.forEach((cl) => {
        const item = document.createElement('div');
        item.className = 'detail-item';
        const isTrue = cl.value === true;
        item.innerHTML = `
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <span style="font-weight:600; font-size:14px;">${cl.classification.toUpperCase()}</span>
            <span class="badge ${isTrue ? 'badge-verified' : 'badge-review'}">
              ${isTrue ? 'TRUE' : 'FALSE'} (conf: ${(cl.confidence || 0).toFixed(2)})
            </span>
          </div>
          ${cl.evidence && cl.evidence.length > 0 ? `
            <div style="font-size:12px; color:var(--text-muted); background:rgba(0,0,0,0.2); padding:8px; border-radius:4px; margin-top:6px;">
              ${escapeHtml(JSON.stringify(cl.evidence))}
            </div>
          ` : ''}
        `;
        clsContainer.appendChild(item);
      });
    } else {
      clsContainer.innerHTML = `<div style="color:var(--text-muted); padding:20px; text-align:center;">No classification records yet.</div>`;
    }

    // Tab 6: Evidence Audit
    const evContainer = document.getElementById('drawer-evidence-list');
    evContainer.innerHTML = '';
    if (c.evidence && c.evidence.length > 0) {
      c.evidence.forEach((ev) => {
        const item = document.createElement('div');
        item.className = 'detail-item';
        item.innerHTML = `
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <span class="badge badge-prov">${escapeHtml(ev.entity_type)}</span>
            <span style="font-size:11px; color:var(--text-muted);">${ev.created_at ? ev.created_at.slice(0, 19).replace('T', ' ') : ''}</span>
          </div>
          <div style="font-size:12px; margin-bottom:6px;">
            <a href="${ev.source_url}" target="_blank" rel="noopener noreferrer">${ev.source_url}</a>
          </div>
          <div style="font-size:12px; font-family:var(--font-mono); color:var(--text-secondary); background:rgba(0,0,0,0.3); padding:8px; border-radius:4px; max-height:120px; overflow-y:auto;">
            ${escapeHtml(ev.excerpt)}
          </div>
        `;
        evContainer.appendChild(item);
      });
    } else {
      evContainer.innerHTML = `<div style="color:var(--text-muted); padding:20px; text-align:center;">No crawled text evidence stored.</div>`;
    }

    // Tab 7: Duplicates & Aliases
    const aliasesContainer = document.getElementById('drawer-aliases-list');
    aliasesContainer.innerHTML = '';
    if (c.aliases && c.aliases.length > 0) {
      c.aliases.forEach((a) => {
        const chip = document.createElement('div');
        chip.className = 'chip';
        chip.textContent = a.alias;
        aliasesContainer.appendChild(chip);
      });
    } else {
      aliasesContainer.innerHTML = '<span style="color:var(--text-muted); font-size:13px;">No alternative aliases</span>';
    }

    const matchesContainer = document.getElementById('drawer-matches-list');
    matchesContainer.innerHTML = '';
    if (c.duplicate_matches && c.duplicate_matches.length > 0) {
      c.duplicate_matches.forEach((m) => {
        const div = document.createElement('div');
        div.className = 'detail-item';
        div.style.marginBottom = '8px';
        div.innerHTML = `
          <div style="font-weight:600; font-size:13px;">Matched Company: ${escapeHtml(m.other_company_name)} (ID: ${m.other_company_id})</div>
          <div style="font-size:12px; color:var(--amber-warning); margin-top:2px;">Score: ${(m.match_score || 0).toFixed(2)} • State: ${m.match_state}</div>
          <div style="font-size:11px; color:var(--text-muted); margin-top:4px;">${(m.match_reasons || []).join(', ')}</div>
        `;
        matchesContainer.appendChild(div);
      });
    } else {
      matchesContainer.innerHTML = '<span style="color:var(--text-muted); font-size:13px;">No duplicate match flags detected</span>';
    }
  } catch (err) {
    console.error('Error fetching company details:', err);
  }
}

function closeCompanyDrawer() {
  const backdrop = document.getElementById('company-drawer-backdrop');
  backdrop.classList.remove('open');
  state.currentCompanyId = null;
}

// ============================================================================
// 6. Review Decision Modal
// ============================================================================
function initReviewModal() {
  const overlay = document.getElementById('review-modal-overlay');
  const btnCancel = document.getElementById('btn-modal-cancel');
  const btnSubmit = document.getElementById('btn-modal-submit');

  btnCancel.addEventListener('click', () => {
    overlay.classList.remove('open');
  });

  btnSubmit.addEventListener('click', async () => {
    if (!state.currentCompanyId) return;

    const action = document.getElementById('modal-review-action').value;
    const note = document.getElementById('modal-review-note').value.trim();
    const needsReview = action === 'flag';

    btnSubmit.disabled = true;
    btnSubmit.innerHTML = '<div class="spinner"></div> Saving...';

    try {
      const res = await fetch(`/api/companies/${state.currentCompanyId}/review`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          needs_review: needsReview,
          resolution_note: note || undefined,
        }),
      });

      if (!res.ok) throw new Error('Failed to update review status');

      overlay.classList.remove('open');
      btnSubmit.disabled = false;
      btnSubmit.textContent = 'Save Decision';

      // Refresh data
      loadDashboardStats();
      loadCompanies();
      if (state.activeTab === 'review-queue') {
        loadReviewQueue(state.reviewQueueReasonFilter);
      }
      if (document.getElementById('company-drawer-backdrop').classList.contains('open')) {
        openCompanyDrawer(state.currentCompanyId);
      }
    } catch (err) {
      alert(`Error saving decision: ${err.message}`);
      btnSubmit.disabled = false;
      btnSubmit.textContent = 'Save Decision';
    }
  });
}

function openReviewModal(companyId, companyName) {
  state.currentCompanyId = companyId;
  document.getElementById('modal-company-title').textContent = `Review Decision: ${companyName}`;
  document.getElementById('modal-review-note').value = '';
  document.getElementById('modal-review-action').value = 'verify';

  document.getElementById('review-modal-overlay').classList.add('open');
}

// ============================================================================
// 7. Excel Export
// ============================================================================
function initExcelExport() {
  const btnQuickExport = document.getElementById('btn-quick-export');
  const btnExportFull = document.getElementById('btn-export-full');
  const btnExportCustom = document.getElementById('btn-export-custom');

  const triggerExport = async (url, btn) => {
    const originalText = btn.innerHTML;
    btn.innerHTML = '<div class="spinner"></div> Exporting .xlsx...';
    btn.disabled = true;

    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`Export request failed (${res.status})`);

      // Extract filename from Content-Disposition header if available
      let filename = 'water_intel_complete.xlsx';
      const disposition = res.headers.get('Content-Disposition');
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
        if (match && match[1]) {
          filename = match[1].replace(/['"]/g, '').trim();
        }
      }

      const blob = await res.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch (err) {
      console.error('Export download error, falling back to direct navigation:', err);
      window.location.href = url;
    } finally {
      setTimeout(() => {
        btn.innerHTML = originalText;
        btn.disabled = false;
      }, 1200);
    }
  };

  btnQuickExport.addEventListener('click', () => {
    triggerExport('/api/export/excel', btnQuickExport);
  });

  btnExportFull.addEventListener('click', () => {
    triggerExport('/api/export/excel', btnExportFull);
  });

  btnExportCustom.addEventListener('click', () => {
    const cat = document.getElementById('export-filter-cat').value;
    const city = document.getElementById('export-filter-city').value;
    const review = document.getElementById('export-filter-review').value;

    const params = new URLSearchParams();
    if (cat) params.append('category', cat);
    if (city) params.append('city', city);
    if (review !== '') params.append('needs_review', review);

    triggerExport(`/api/export/excel?${params.toString()}`, btnExportCustom);
  });
}

// ============================================================================
// Utilities
// ============================================================================
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}
