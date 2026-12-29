import { API } from '../utils/api.js';
import { esc } from '../utils/html.js';

const tile = (label, value) => `<div class="number-tile"><dt>${label}</dt><dd>${value}</dd></div>`;

function bars(title, rows) {
  const most = Math.max(...rows.map(([, count]) => count), 1);
  return `
    <section class="bars">
      <h2 class="detail-title">${title}</h2>
      ${rows.length ? `<table>${rows.map(([label, count]) => `
        <tr><th scope="row">${esc(label)}</th><td><span class="bar" style="width:${(count / most) * 100}%"></span></td><td>${count.toLocaleString()}</td></tr>`).join('')}</table>`
        : '<p class="page-note">Nothing to count yet.</p>'}
    </section>`;
}

export async function renderNumbers(container) {
  const stats = await API.numbers();
  const scores = stats.score_distribution;
  container.innerHTML = `
    <h1 class="page-title">Numbers</h1>
    <dl class="number-tiles">
      ${tile('Open jobs', stats.total_jobs.toLocaleString())}
      ${tile('Compared with your profile', stats.total_scored.toLocaleString())}
      ${tile('Average match', stats.total_scored ? stats.average_score : 'none yet')}
      ${tile('Applications', stats.total_applications)}
    </dl>
    <div class="bars-grid">
      ${bars('Skills most often found in postings', stats.top_skills.slice(0, 12))}
      ${bars('Match scores', stats.total_scored ? [['81 to 100', scores.excellent ?? 0], ['61 to 80', scores.strong ?? 0], ['31 to 60', scores.moderate ?? 0], ['0 to 30', scores.reach ?? 0]] : [])}
      ${bars('Jobs by field', Object.entries(stats.jobs_by_type))}
    </div>`;
}
