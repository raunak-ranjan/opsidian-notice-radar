export function getCategoryStyles(category) {
  const styles = {
    Examinations: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
    Placements: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Academics: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
    Scholarships: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    Events: 'bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/30',
    Administration: 'bg-zinc-500/15 text-zinc-300 border-zinc-500/30',
  };
  return styles[category] || 'bg-zinc-500/15 text-zinc-300 border-zinc-500/30';
}

export function isValidDate(value) {
  if (!value) return false;
  const parsed = new Date(value);
  return !Number.isNaN(parsed.getTime());
}

export function getUrgencyMeta(deadlineIso) {
  if (!deadlineIso) {
    return { label: 'No deadline', tone: 'neutral', daysLeft: null };
  }

  const target = new Date(deadlineIso);
  if (Number.isNaN(target.getTime())) {
    return { label: 'Invalid deadline', tone: 'invalid', daysLeft: null };
  }

  const now = new Date();
  const diffMs = target.getTime() - now.getTime();
  const daysLeft = Math.ceil(diffMs / (1000 * 60 * 60 * 24));

  if (daysLeft < 0) {
    return { label: 'Expired', tone: 'expired', daysLeft };
  }
  if (daysLeft === 0) {
    return { label: 'Due today', tone: 'urgent', daysLeft };
  }
  if (daysLeft <= 3) {
    return { label: `Due in ${daysLeft}d`, tone: 'urgent', daysLeft };
  }
  if (daysLeft <= 7) {
    return { label: `Due in ${daysLeft}d`, tone: 'soon', daysLeft };
  }
  return { label: `Due in ${daysLeft}d`, tone: 'normal', daysLeft };
}

export function formatDate(isoString) {
  if (!isValidDate(isoString)) return 'Not specified';
  return new Date(isoString).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function formatDateTime(isoString) {
  if (!isValidDate(isoString)) return 'Not specified';
  return new Date(isoString).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}
