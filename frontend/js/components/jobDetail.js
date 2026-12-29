import { LEVELS, day, esc, link } from '../utils/html.js';
import { badge } from './jobCard.js';

const SOURCES = {
  github_community: 'A list on GitHub', hackernews: 'Hacker News', greenhouse_official_ats: 'Company board (Greenhouse)',
  lever_official_ats: 'Company board (Lever)', ashby_official_ats: 'Company board (Ashby)',
  workday_official_ats: 'Company board (Workday)', bamboohr_official_ats: 'Company board (BambooHR)',
};
const FACTORS = {
  skill_match_pct: 'Skills found in the posting', education_fit: 'Degree', experience_fit: 'Level and years',
  preferred_skill_pct: 'Nice-to-have skills', competition_estimate: 'How sought after the company is (a guess)',
  location_fit: 'Place', ai_assessment: 'Gemini’s view',
};

const list = (title, items) => (items.length ? `
  <h3 class="detail-title">${title}</h3>
  <div class="job-tags">${items.map((item) => `<span class="tag tag-type">${esc(item)}</span>`).join('')}</div>` : '');

const factors = (job) => (job.overall_score == null
  ? `<p class="detail-note">${esc(job.honest_take || 'Add your skills under Profile to compare this job with them.')}</p>`
  : `<h3 class="detail-title">Why ${job.overall_score}</h3>
     <p class="detail-note">${esc(job.honest_take)}</p>
     <dl class="factors">${Object.entries(FACTORS).map(([key, label]) => `
       <dt>${label}</dt>
       <dd>${job[key] == null ? 'not known, left out' : `<meter min="0" max="100" value="${job[key]}"></meter> ${Math.round(job[key])}`}</dd>`).join('')}
     </dl>`);

export function openJobDetail(job, onTrack) {
  const dialog = document.getElementById('job-detail');
  dialog.innerHTML = `
    <div class="modal-header">
      <div>
        <div class="job-company">${esc(job.company)}</div>
        <h2 class="job-title">${esc(job.title)}</h2>
        <div class="job-location">${esc(job.location || 'Place not given')}</div>
      </div>
      ${badge(job)}
    </div>
    <div class="modal-body">
      <dl class="facts">
        <div><dt>Posted</dt><dd>${day(job.date_posted)}</dd></div>
        <div><dt>Added here</dt><dd>${day(job.date_scraped)}</dd></div>
        <div><dt>Level</dt><dd>${esc(LEVELS[job.experience_level] ?? job.experience_level)}</dd></div>
        <div><dt>Found on</dt><dd>${job.all_sources.map((source) => esc(SOURCES[source] ?? source)).join(', ')}</dd></div>
      </dl>
      ${factors(job)}
      ${list('Skills found in the posting', job.required_skills)}
      ${list('Nice to have', job.preferred_skills)}
      ${list('Watch out for', job.red_flags)}
      <h3 class="detail-title">Posting text</h3>
      <div class="posting-text">${esc(job.description || 'The list this job came from gives no text. Open the posting to read it.')}</div>
    </div>
    <div class="modal-footer">
      <button type="button" class="btn-sm btn-secondary" data-do="close">Close</button>
      <button type="button" class="btn-sm btn-secondary" data-do="track">Track</button>
      <a href="${link(job.apply_url)}" target="_blank" rel="noopener noreferrer" class="btn-sm btn-primary">Open posting</a>
    </div>`;
  dialog.querySelector('[data-do=close]').onclick = () => dialog.close();
  dialog.querySelector('[data-do=track]').onclick = () => {
    dialog.close();
    onTrack(job.id);
  };
  dialog.onclick = (event) => { if (event.target === dialog) dialog.close(); };
  dialog.showModal();
}
