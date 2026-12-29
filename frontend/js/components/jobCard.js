import { LEVELS, day, esc, link } from '../utils/html.js';

export const scoreTier = (score) => (score >= 61 ? 'green' : score >= 31 ? 'purple' : 'red');

/** The match badge. A job has no score until there is a profile to compare it with. */
export const badge = (job) => (job.overall_score == null ? '' : `
  <div class="score-pill-badge ${scoreTier(job.overall_score)}" title="${esc(job.verdict)}">
    <span>${job.overall_score}</span><span class="score-word">match</span>
  </div>`);

export function renderJobCard(job, onDetails, onTrack) {
  const card = document.createElement('article');
  card.className = 'job-card';
  card.innerHTML = `
    <div class="job-card-top">
      <div>
        <div class="job-company">${esc(job.company)}</div>
        <h2 class="job-title">${esc(job.title)}</h2>
        <div class="job-location">${esc(job.location || 'Place not given')}</div>
      </div>
      ${badge(job)}
    </div>
    <div class="job-tags">
      <span class="tag tag-type">${esc(job.job_type)}</span>
      <span class="tag">${esc(LEVELS[job.experience_level] ?? job.experience_level)}</span>
      ${job.is_remote ? '<span class="tag tag-remote">Remote</span>' : ''}
      <span class="tag">Posted ${day(job.date_posted)}</span>
    </div>
    <div class="card-actions">
      <button type="button" class="btn-sm btn-secondary" data-do="details">Details</button>
      <button type="button" class="btn-sm btn-secondary" data-do="track">Track</button>
      <a href="${link(job.apply_url)}" target="_blank" rel="noopener noreferrer" class="btn-sm btn-primary">Open posting</a>
    </div>`;
  card.querySelector('[data-do=details]').onclick = onDetails;
  card.querySelector('[data-do=track]').onclick = onTrack;
  return card;
}
