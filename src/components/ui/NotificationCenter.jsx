import {
  Bell,
  Check,
  CheckCheck,
  RefreshCw,
  AlertTriangle,
  GitCompareArrows,
  FileText,
  ScanText,
  Loader2,
  X,
} from 'lucide-react';
import { formatDateTime } from '../../utils/noticeHelpers';

function getTriggerMeta(triggerType, severity) {
  if (triggerType === 'important_change' || severity === 'urgent') {
    return {
      label: triggerType === 'important_change' ? 'Important Change' : 'Urgent',
      badgeCls: 'border-[#F97316]/40 bg-[#F97316]/15 text-[#F97316]',
      Icon: AlertTriangle,
    };
  }
  if (triggerType === 'ocr_low_confidence' || severity === 'warning') {
    return {
      label: 'OCR Review',
      badgeCls: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
      Icon: ScanText,
    };
  }
  if (triggerType === 'notice_revised') {
    return {
      label: 'Revision',
      badgeCls: 'border-[#8B5CF6]/40 bg-[#8B5CF6]/15 text-violet-300',
      Icon: GitCompareArrows,
    };
  }
  return {
    label: 'New Notice',
    badgeCls: 'border-[#27272A] bg-zinc-800 text-zinc-300',
    Icon: FileText,
  };
}

export default function NotificationCenter({
  isOpen,
  onClose,
  notifications,
  unreadCount,
  isLoading,
  error,
  noticeUnavailableMessage,
  onRefresh,
  onMarkRead,
  onMarkAllRead,
  onSelectNotification,
}) {
  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-label="Notification centre"
      className="animate-fade-in absolute right-0 top-12 z-50 w-[min(92vw,24rem)] overflow-hidden rounded-2xl border border-[#27272A] bg-[#18181B] shadow-2xl"
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#27272A] px-4 py-3">
        <div className="flex items-center gap-2">
          <Bell className="h-4 w-4 text-[#8B5CF6]" />
          <h2 className="text-sm font-semibold text-white">Notifications</h2>
          {unreadCount > 0 && (
            <span className="rounded-full bg-[#F97316]/20 px-2 py-0.5 font-mono text-[11px] font-medium text-[#F97316]">
              {unreadCount} unread
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={onRefresh}
            disabled={isLoading}
            className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-[#09090B] hover:text-white disabled:opacity-50"
            aria-label="Refresh notifications"
            title="Refresh"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          </button>

          {unreadCount > 0 && (
            <button
              type="button"
              onClick={onMarkAllRead}
              className="inline-flex items-center gap-1 rounded-lg border border-[#27272A] bg-[#09090B] px-2 py-1 text-[11px] font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-white"
            >
              <CheckCheck className="h-3 w-3 text-[#8B5CF6]" />
              <span>Mark all read</span>
            </button>
          )}

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-zinc-400 transition hover:bg-[#09090B] hover:text-white"
            aria-label="Close notifications"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Unavailable Notice Feedback */}
      {noticeUnavailableMessage && (
        <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          {noticeUnavailableMessage}
        </div>
      )}

      {/* Body */}
      <div className="max-h-[26rem] overflow-y-auto divide-y divide-[#27272A]">
        {isLoading && notifications.length === 0 ? (
          <div className="flex items-center justify-center gap-2 py-10 text-xs text-zinc-400">
            <Loader2 className="h-4 w-4 animate-spin text-[#8B5CF6]" />
            <span>Loading notifications...</span>
          </div>
        ) : error ? (
          <div className="p-4 text-xs text-red-300">
            <p className="font-medium text-red-200">Unable to load notifications</p>
            <p className="mt-1 text-red-300/80">{error}</p>
          </div>
        ) : notifications.length === 0 ? (
          <div className="px-4 py-10 text-center">
            <p className="text-sm font-medium text-zinc-300">All caught up</p>
            <p className="mt-1 text-xs text-zinc-500">
              No student notifications match your current preferences yet.
            </p>
          </div>
        ) : (
          notifications.map((notif) => {
            const meta = getTriggerMeta(notif.triggerType, notif.severity);
            const Icon = meta.Icon;

            return (
              <div
                key={notif.id}
                onClick={() => onSelectNotification(notif)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onSelectNotification(notif);
                  }
                }}
                role="button"
                tabIndex={0}
                className={`group flex cursor-pointer items-start gap-3 px-4 py-3 text-left transition ${
                  notif.isRead
                    ? 'bg-[#18181B] opacity-75 hover:bg-[#1E1E24] hover:opacity-100'
                    : 'bg-[#1F1F26] hover:bg-[#25252E]'
                }`}
              >
                <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#27272A] bg-[#09090B]">
                  <Icon className="h-3.5 w-3.5 text-[#8B5CF6]" />
                </div>

                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span
                      className={`inline-flex items-center rounded border px-1.5 py-0.2 text-[10px] font-medium ${meta.badgeCls}`}
                    >
                      {meta.label}
                    </span>

                    <span className="font-mono text-[10px] text-zinc-500">
                      {formatDateTime(notif.createdAt)}
                    </span>
                  </div>

                  <p className="mt-1.5 flex items-center gap-1.5 text-xs font-semibold text-white">
                    {!notif.isRead && (
                      <span
                        className="h-1.5 w-1.5 shrink-0 rounded-full bg-[#F97316]"
                        aria-label="Unread"
                      />
                    )}
                    <span className="truncate">{notif.title}</span>
                  </p>

                  <p className="mt-1 line-clamp-2 text-[11px] leading-relaxed text-zinc-400">
                    {notif.message}
                  </p>

                  <div className="mt-2 flex items-center justify-between text-[10px] text-zinc-500">
                    <span className="font-mono">
                      {notif.noticeId} · v{notif.noticeVersion}
                    </span>

                    {!notif.isRead && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onMarkRead(notif.id);
                        }}
                        className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-medium text-zinc-300 transition hover:bg-[#09090B] hover:text-white"
                      >
                        <Check className="h-3 w-3 text-[#8B5CF6]" />
                        Mark read
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
