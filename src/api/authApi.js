import { apiFetch } from './apiClient.js';

export function fetchCurrentUser() {
  return apiFetch('/api/auth/me', {
    method: 'GET',
    skipAuthHandler: true,
  });
}

export function loginUser({ email, password }) {
  return apiFetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
    skipAuthHandler: true,
  });
}

export function registerStudent({ full_name, email, password }) {
  return apiFetch('/api/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ full_name, email, password }),
    skipAuthHandler: true,
  });
}

export function logoutUser() {
  return apiFetch('/api/auth/logout', {
    method: 'POST',
    skipAuthHandler: true,
  });
}
