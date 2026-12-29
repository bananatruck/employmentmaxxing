import { API } from '../utils/api.js';
import { esc, link, toast } from '../utils/html.js';

const STAGES = { interested: 'Interested', applied: 'Applied', screening: 'Screening', interview: 'Interview', offer: 'Offer', rejected: 'Rejected' };

const card = (app) => `
  <article class="kanban-card" draggable="true" data-id="${app.id}">
    <div class="job-company">${esc(app.company)}</div>
    <h3 class="job-title">${esc(app.title)}</h3>
    <div class="job-location">${esc(app.location || 'Place not given')}</div>
    <div class="card-actions">
      <select class="filter-select" aria-label="Stage of ${esc(app.title)} at ${esc(app.company)}">
        ${Object.entries(STAGES).map(([id, label]) => `<option value="${id}" ${id === app.status ? 'selected' : ''}>${label}</option>`).join('')}
      </select>
      <a href="${link(app.apply_url)}" target="_blank" rel="noopener noreferrer" class="btn-sm btn-secondary">Posting</a>
      <button type="button" class="btn-sm btn-secondary" aria-label="Remove ${esc(app.title)} at ${esc(app.company)}">Remove</button>
    </div>
  </article>`;

export async function renderTracker(container) {
  const apps = await API.applications();
  container.innerHTML = `
    <h1 class="page-title">Applications</h1>
    <p class="page-note">${apps.length ? 'Drag a card to another column, or choose its stage.' : 'Nothing here yet. Choose Track on a job to add it.'}</p>
    <div class="kanban-board">
      ${Object.entries(STAGES).map(([id, label]) => {
        const here = apps.filter((app) => app.status === id);
        return `<section class="kanban-column" data-stage="${id}">
          <h2 class="column-header"><span>${label}</span><span class="column-count">${here.length}</span></h2>
          <div class="kanban-cards">${here.map(card).join('')}</div>
        </section>`;
      }).join('')}
    </div>`;

  const change = async (action) => {
    try {
      await action;
    } catch (error) {
      toast(error.message);
    }
    renderTracker(container);
  };
  container.querySelectorAll('.kanban-card').forEach((item) => {
    const { id } = item.dataset;
    item.ondragstart = (event) => event.dataTransfer.setData('text/plain', id);
    item.querySelector('select').onchange = (event) => change(API.move(id, event.target.value));
    item.querySelector('button').onclick = () => change(API.untrack(id));
  });
  container.querySelectorAll('.kanban-column').forEach((column) => {
    column.ondragover = (event) => { event.preventDefault(); column.classList.add('drop-here'); };
    column.ondragleave = () => column.classList.remove('drop-here');
    column.ondrop = (event) => { event.preventDefault(); change(API.move(event.dataTransfer.getData('text/plain'), column.dataset.stage)); };
  });
}
