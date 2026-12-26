import { apiFetch } from './apiClient.js';

export function fetchNotifications({ unreadOnly = false, limit = 50 } = {}) {
  const params = new URLSearchParams({
    unread_only: String(unreadOnly),
    limit: String(limit),
  });
  return apiFetch(`/api/notifications?${params.toString()}`);
}

export function markNotificationAsRead(notificationId) {
  return apiFetch(
    `/api/notifications/${encodeURIComponent(notificationId)}/read`,
    { method: 'PATCH' }
  );
}

export function markAllNotificationsAsRead() {
  return apiFetch('/api/notifications/mark-all-read', {
    method: 'POST',
  });
}

export function fetchPreferences() {
  return apiFetch('/api/preferences');
}

export function updatePreferences(preferences) {
  return apiFetch('/api/preferences', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(preferences),
  });
}
