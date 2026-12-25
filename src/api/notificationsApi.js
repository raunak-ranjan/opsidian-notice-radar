export async function fetchNotifications({ unreadOnly = false, limit = 50 } = {}) {
  const params = new URLSearchParams({
    unread_only: String(unreadOnly),
    limit: String(limit),
  });
  const response = await fetch(`/api/notifications?${params.toString()}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      payload.detail || `Failed to load notifications (${response.status})`
    );
  }
  return payload;
}

export async function markNotificationAsRead(notificationId) {
  const response = await fetch(
    `/api/notifications/${encodeURIComponent(notificationId)}/read`,
    { method: 'PATCH' }
  );
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      payload.detail || `Failed to mark notification as read (${response.status})`
    );
  }
  return payload;
}

export async function markAllNotificationsAsRead() {
  const response = await fetch('/api/notifications/mark-all-read', {
    method: 'POST',
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      payload.detail || `Failed to mark all notifications as read (${response.status})`
    );
  }
  return payload;
}

export async function fetchPreferences() {
  const response = await fetch('/api/preferences');
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      payload.detail || `Failed to load preferences (${response.status})`
    );
  }
  return payload;
}

export async function updatePreferences(preferences) {
  const response = await fetch('/api/preferences', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(preferences),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      payload.detail || `Failed to save preferences (${response.status})`
    );
  }
  return payload;
}
