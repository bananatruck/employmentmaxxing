import { API } from '../utils/api.js';
import { esc, toast } from '../utils/html.js';

const field = (id, label, value, type = 'text', hint = '') => `
  <div class="form-group">
    <label class="form-label" for="${id}">${label}</label>
    <input class="form-input" type="${type}" id="${id}" name="${id}" value="${esc(value)}">
    ${hint ? `<p class="page-note">${hint}</p>` : ''}
  </div>`;

export async function renderProfile(container) {
  const [profile, known, status] = await Promise.all([API.profile(), API.skills(), API.status()]);
  let skills = [...profile.skills];

  container.innerHTML = `
    <h1 class="page-title">Profile</h1>
    <p class="page-note">Jobs are compared with what you write here. It is saved in a file on this computer.
      ${status.uses_gemini
        ? 'You have added a Gemini key, so your skills, degree, graduation year and notes are sent to Google with some of the jobs. Your name and university are not.'
        : 'No Gemini key is set, so it is not sent anywhere.'}</p>
    <form class="profile-form">
      <div class="form-group">
        <label class="form-label" for="skill">Skills</label>
        <div class="skill-add">
          <input class="form-input" id="skill" list="known-skills" autocomplete="off" placeholder="Python">
          <button type="button" class="btn-sm btn-secondary" id="add-skill">Add</button>
        </div>
        <datalist id="known-skills">${known.map((skill) => `<option value="${esc(skill)}">`).join('')}</datalist>
        <div class="chip-matrix" id="skills"></div>
      </div>
      <div class="profile-grid">
        ${field('name', 'Name', profile.name)}
        ${field('university', 'University', profile.university)}
        ${field('degree', 'Degree', profile.degree)}
        ${field('graduation_year', 'Graduation year', profile.graduation_year, 'number')}
      </div>
      ${field('places', 'Places you would work', profile.preferred_locations.join('; '), 'text', 'Separate them with semicolons, for example Austin, TX; Seattle.')}
      <label class="checkbox-label"><input type="checkbox" name="open_to_remote" ${profile.open_to_remote ? 'checked' : ''}> Remote is fine</label>
      <div class="form-group">
        <label class="form-label" for="additional_context">Notes</label>
        <textarea class="form-textarea" id="additional_context" name="additional_context" rows="3">${esc(profile.additional_context)}</textarea>
      </div>
      <button type="submit" class="btn-sm btn-primary">Save and compare again</button>
    </form>`;

  const input = container.querySelector('#skill');
  const draw = () => {
    const box = container.querySelector('#skills');
    box.innerHTML = skills.map((skill) => `
      <span class="skill-chip">${esc(skill)} <button type="button" class="remove-btn" data-skill="${esc(skill)}" aria-label="Remove ${esc(skill)}">×</button></span>`).join('');
    box.querySelectorAll('button').forEach((button) => {
      button.onclick = () => {
        skills = skills.filter((skill) => skill !== button.dataset.skill);
        draw();
      };
    });
  };
  const add = () => {
    for (const skill of input.value.split(',').map((part) => part.trim()).filter(Boolean)) {
      if (!skills.some((have) => have.toLowerCase() === skill.toLowerCase())) skills.push(skill);
    }
    input.value = '';
    draw();
  };
  draw();
  container.querySelector('#add-skill').onclick = add;
  input.onkeydown = (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      add();
    }
  };
  container.querySelector('form').onsubmit = async (event) => {
    event.preventDefault();
    add();
    const data = new FormData(event.target);
    try {
      await API.saveProfile({
        ...profile,
        skills,
        name: data.get('name').trim(),
        university: data.get('university').trim(),
        degree: data.get('degree').trim(),
        graduation_year: Number(data.get('graduation_year')) || profile.graduation_year,
        preferred_locations: data.get('places').split(';').map((place) => place.trim()).filter(Boolean),
        open_to_remote: data.has('open_to_remote'),
        additional_context: data.get('additional_context').trim(),
      });
      toast(skills.length ? 'Saved. The jobs are being compared again, which takes about a minute.' : 'Saved. Add a skill to get match scores.');
    } catch (error) {
      toast(error.message);
    }
  };
}
