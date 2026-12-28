import { call } from './api.js';
import { route } from './route.js';

document.getElementById('route').append(
  route(['story', 'story', 'boss', 'story', 'story', 'boss', 'story', 'ending'], 3, { label: '' }));

const form = document.getElementById('form');
const error = document.getElementById('error');

form?.addEventListener('submit', async event => {
  event.preventDefault();
  error.textContent = '';
  const setup = Boolean(form.dataset.setup);
  try {
    await call(setup ? '/installation' : '/connexion', 'POST', { password: form.password.value });
    location.href = setup ? '/#bienvenue' : '/';
  } catch (e) {
    error.textContent = e.message;
    form.password.select();
  }
});
