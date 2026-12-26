import { apiFetch } from './apiClient.js';

export async function fetchNotices() {
  const data = await apiFetch('/api/notices');
  return data?.notices || [];
}

export function fetchNoticeVersions(noticeId) {
  return apiFetch(`/api/notices/${encodeURIComponent(noticeId)}/versions`);
}

export function uploadNoticePdf({
  file,
  title,
  department,
  category,
  targetNoticeId,
  matchAction = 'auto',
}) {
  const formData = new FormData();
  formData.append('file', file);
  if (title && title.trim()) {
    formData.append('title', title.trim());
  }
  if (department && department.trim()) {
    formData.append('department', department.trim());
  }
  if (category) {
    formData.append('category', category);
  }
  if (targetNoticeId && targetNoticeId.trim()) {
    formData.append('target_notice_id', targetNoticeId.trim());
  }
  if (matchAction) {
    formData.append('match_action', matchAction);
  }

  return apiFetch('/api/notices/upload', {
    method: 'POST',
    body: formData,
  });
}

export function confirmNoticeMatch({
  pendingId,
  action,
  targetNoticeId,
}) {
  return apiFetch('/api/notices/confirm-match', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      pendingId,
      action,
      targetNoticeId: targetNoticeId || null,
    }),
  });
}

export function deleteNotice(noticeId) {
  return apiFetch(`/api/notices/${encodeURIComponent(noticeId)}`, {
    method: 'DELETE',
  });
}
