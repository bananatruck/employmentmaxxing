import { API } from './utils/api.js';
import { toast } from './utils/html.js';
import { renderJobCard } from './components/jobCard.js';
import { renderFilters } from './components/filters.js';
import { openJobDetail } from './components/jobDetail.js';
import { renderTracker } from './components/tracker.js';
import { renderProfile } from './components/profile.js';
import { renderNumbers } from './components/analytics.js';

const $ = (id) => document.getElementById(id);
const PAGE_SIZE = 24;
let filters = {};
let page = 1;
let latest = 0;

const TABS = { feed: () => loadFeed(), tracker: renderTracker, profile: renderProfile, analytics: renderNumbers };

function openTab(name) {
  document.querySelectorAll('.nav-item').forEach((item) => {
    const active = item.dataset.tab === name;
    item.classList.toggle('active', active);
    if (active) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  });
  document.querySelectorAll('.tab-content').forEach((tab) => tab.classList.toggle('active', tab.id === `tab-${name}`));
  Promise.resolve(TABS[name]($(`tab-${name}`))).catch((error) => toast(error.message));
}

async function track(id) {
  try {
    await API.track(id);
    toast('Added to Applications.');
  } catch (error) {
    toast(error.message);
  }
}

async function loadFeed() {
  const request = ++latest;
  const cards = $('job-cards');
  try {
    const { total, jobs } = await API.jobs({ ...filters, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE });
    if (request !== latest) return; // a newer filter was chosen meanwhile
    $('feed-count').textContent = total === 1 ? '1 open job' : `${total.toLocaleString()} open jobs`;
    cards.replaceChildren(...jobs.map((job) => renderJobCard(job, async () => openJobDetail(await API.job(job.id), track), () => track(job.id))));
    if (!jobs.length) {
      cards.innerHTML = '<p class="empty">No jobs match. Change the filters, or choose Update now if this is your first start. The first update takes several minutes.</p>';
    }
    pages(Math.max(1, Math.ceil(total / PAGE_SIZE)));
  } catch (error) {
    $('feed-count').textContent = 'The jobs could not be loaded';
    cards.innerHTML = '';
    toast(error.message);
  }
}

function pages(last) {
  for (const box of [$('pages-top'), $('pages-bottom')]) {
    box.className = 'hud-pagination-bar';
    box.innerHTML = `
      <button type="button" class="hud-page-btn" data-to="${page - 1}" ${page <= 1 ? 'disabled' : ''}>Previous</button>
      <span class="hud-page-info">Page ${page} of ${last}</span>
      <button type="button" class="hud-page-btn" data-to="${page + 1}" ${page >= last ? 'disabled' : ''}>Next</button>`;
    box.querySelectorAll('button').forEach((button) => {
      button.onclick = () => {
        page = Number(button.dataset.to);
        loadFeed();
        window.scrollTo({ top: 0 });
      };
    });
  }
}

let wasRunning = false;
async function showStatus() {
  try {
    const { is_running: running, boards_summary: boards, last_complete_coverage_time: last, interval_hours: hours } = await API.status();
    $('btn-update').disabled = running;
    $('btn-update').textContent = running ? 'Updating' : 'Update now';
    const when = last ? `Last update ${new Date(last).toLocaleString()}. ` : 'No update has run yet. ';
    $('status').textContent = running
      ? 'Updating now. This takes several minutes, and you can keep using the page.'
      : `${when}${boards.total ? `${boards.total} company boards. ` : ''}Runs every ${hours} hours while this server is on.`;
    if (wasRunning && !running && $('tab-feed').classList.contains('active')) loadFeed();
    wasRunning = running;
  } catch {
    $('status').textContent = 'The server on this computer is not answering. Is it still running?';
  }
}

$('btn-update').onclick = async () => {
  try {
    await API.update();
  } catch (error) {
    toast(error.message);
  }
  setTimeout(showStatus, 500);
};
document.querySelectorAll('.nav-item').forEach((item) => { item.onclick = () => openTab(item.dataset.tab); });

filters = renderFilters($('filters'), (chosen) => {
  filters = chosen;
  page = 1;
  loadFeed();
});
loadFeed();
showStatus();
setInterval(showStatus, 15000);
