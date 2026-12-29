import { LEVELS } from '../utils/html.js';

const TYPES = { 'AI/ML': 'AI and machine learning', SWE: 'Software engineering', Quantum: 'Quantum', 'Data Science': 'Data' };

const boxes = (name, options) => Object.entries(options)
  .map(([value, label]) => `<label class="checkbox-label"><input type="checkbox" name="${name}" value="${value}" checked> ${label}</label>`)
  .join('');

/** Draws the filters, calls onChange with the chosen ones, and returns the first choice. */
export function renderFilters(container, onChange) {
  container.innerHTML = `
    <details>
    <summary>Filters</summary>
    <form>
      <div class="filter-group">
        <label class="filter-title" for="filter-search">Search</label>
        <input type="search" class="search-input" id="filter-search" name="search" placeholder="Title, company or text">
      </div>
      <fieldset class="filter-group"><legend class="filter-title">Field</legend><div class="checkbox-group">${boxes('type', TYPES)}</div></fieldset>
      <fieldset class="filter-group"><legend class="filter-title">Level</legend><div class="checkbox-group">${boxes('level', LEVELS)}</div></fieldset>
      <div class="filter-group">
        <label class="checkbox-label"><input type="checkbox" name="known"> Well-known companies only</label>
      </div>
      <div class="filter-group">
        <label class="filter-title" for="filter-age">Posted</label>
        <select class="filter-select" id="filter-age" name="age">
          <option value="3">In the last 3 days</option>
          <option value="7">In the last 7 days</option>
          <option value="30" selected>In the last 30 days</option>
          <option value="3650">At any time</option>
        </select>
      </div>
      <div class="filter-group">
        <label class="filter-title" for="filter-sort">Order</label>
        <select class="filter-select" id="filter-sort" name="sort">
          <option value="earliest_release">Newest posting first</option>
          <option value="highest_match">Best match first</option>
          <option value="date_scraped">Newest here first</option>
          <option value="company">Company, A to Z</option>
        </select>
      </div>
      <div class="filter-group">
        <label class="filter-title" for="filter-score">Match</label>
        <select class="filter-select" id="filter-score" name="score">
          <option value="">Any</option>
          <option value="80">80 or more</option>
          <option value="60">60 or more</option>
          <option value="30">30 or more</option>
        </select>
      </div>
    </form>
    </details>`;
  // Open beside the jobs, folded away above them on a narrow screen.
  container.querySelector('details').open = !window.matchMedia('(max-width: 900px)').matches;

  const form = container.querySelector('form');
  // No box ticked means nothing is wanted, not everything.
  const chosen = (data, name) => data.getAll(name).join(',') || 'none';
  const read = () => {
    const data = new FormData(form);
    return {
      search: data.get('search').trim(),
      job_types: chosen(data, 'type'),
      experience_levels: chosen(data, 'level'),
      known_only: data.has('known'),
      max_days_old: data.get('age'),
      sort_by: data.get('sort'),
      min_score: data.get('score'),
    };
  };
  let timer;
  form.oninput = (event) => {
    clearTimeout(timer);
    timer = setTimeout(() => onChange(read()), event.target.type === 'search' ? 300 : 0);
  };
  form.onsubmit = (event) => event.preventDefault();
  return read();
}
