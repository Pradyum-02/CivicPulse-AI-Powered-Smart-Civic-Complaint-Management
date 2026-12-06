import { preparePhotoUpload } from './uploads';

export const sessionChangedEvent = 'civicpulse:session-changed';
const API_BASE_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

export function apiUrl(path) {
  return `${API_BASE_URL}/api${path}`;
}

export async function api(path, options = {}) {
  const { body, actor, headers, ...config } = options;
  const json = body !== undefined && !(body instanceof FormData);
  const response = await fetch(apiUrl(path), {
    ...config,
    body: json ? JSON.stringify(body) : await preparePhotoUpload(body),
    headers: {
      ...headers,
      ...(json ? { 'Content-Type': 'application/json' } : {}),
      ...(actor ? { 'X-CivicPulse-Actor': actor } : {}),
    },
    credentials: 'include',
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (actor && (response.status === 401 || response.headers.get('X-CivicPulse-Session-Changed') === '1')) {
      window.dispatchEvent(new window.Event(sessionChangedEvent));
    }
    const detail = data?.detail;
    const message = Array.isArray(detail) ? detail.map((item) => item.message).join(' ') : detail?.message || detail;
    const error = new Error(message || 'CivicPulse could not complete the request. Try again.');
    error.status = response.status;
    error.suggestedCategory = detail?.suggested_category;
    throw error;
  }
  return data;
}

export const post = (path, body, options) => api(path, { ...options, method: 'POST', body });

export const statuses = {
  submitted: 'Submitted', assigned: 'Assigned', in_progress: 'In progress',
  pending_approval: 'Pending approval', pending_confirmation: 'Pending citizen confirmation',
  resolved: 'Resolved', reopened: 'Reopened', rejected: 'Rejected', cancelled: 'Cancelled',
};

export const date = (value) => value ? new Date(value).toLocaleString(undefined, {
  dateStyle: 'medium', timeStyle: 'short',
}) : '—';

export const readable = (value) => value?.replaceAll('_', ' ');
