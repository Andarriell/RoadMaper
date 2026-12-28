import { toast } from './dom.js';

export async function call(url, method = 'GET', payload) {
  const options = { method, headers: {} };
  if (payload instanceof FormData) options.body = payload;
  else if (method === 'POST') {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(payload ?? {});
  }
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error('Le dashboard ne répond plus. Relance demarrer.bat.');
  }
  const data = await response.json().catch(() => ({}));
  if (data.login) location.href = '/connexion';
  if (!response.ok) throw new Error(data.error || 'Erreur inattendue.');
  return data;
}

// Pour les actions d'un clic : l'erreur s'affiche au lieu de se perdre.
export async function attempt(action, success) {
  try {
    const result = await action();
    if (success) toast(success);
    return result;
  } catch (e) {
    toast(e.message, 'error');
    return null;
  }
}
