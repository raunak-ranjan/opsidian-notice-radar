export async function fetchNotices() {
  const response = await fetch('/api/notices');
  if (!response.ok) {
    throw new Error(`Failed to load notices (${response.status})`);
  }
  const data = await response.json();
  return data.notices || [];
}

export async function fetchNoticeVersions(noticeId) {
  const response = await fetch(
    `/api/notices/${encodeURIComponent(noticeId)}/versions`
  );
  if (!response.ok) {
    throw new Error(`Failed to load version history (${response.status})`);
  }
  return response.json();
}

export async function uploadNoticePdf({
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

  const response = await fetch('/api/notices/upload', {
    method: 'POST',
    body: formData,
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      payload.detail || `Upload failed with status ${response.status}`
    );
  }

  return payload;
}

export async function confirmNoticeMatch({
  pendingId,
  action,
  targetNoticeId,
}) {
  const response = await fetch('/api/notices/confirm-match', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      pendingId,
      action,
      targetNoticeId: targetNoticeId || null,
    }),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(
      payload.detail || `Confirmation failed with status ${response.status}`
    );
  }

  return payload;
}

export async function deleteNotice(noticeId) {
  const response = await fetch(`/api/notices/${encodeURIComponent(noticeId)}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || 'Failed to delete notice');
  }
  return response.json();
}
