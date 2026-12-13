import { useRef, useState } from 'react';
import {
  UploadCloud,
  FileText,
  AlertCircle,
  CheckCircle2,
  X,
  Info,
} from 'lucide-react';
import { NOTICE_CATEGORIES } from '../../data/mockNotices';
import { isValidDate } from '../../utils/noticeHelpers';

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB
const ALLOWED_EXTENSIONS = ['pdf', 'png', 'jpg', 'jpeg', 'txt'];
const ALLOWED_MIME_TYPES = [
  'application/pdf',
  'image/png',
  'image/jpeg',
  'text/plain',
];

function validateFile(file) {
  if (!file) return 'Please select a notice file to stage.';

  const ext = file.name.split('.').pop()?.toLowerCase() || '';
  const hasValidExt = ALLOWED_EXTENSIONS.includes(ext);
  const hasValidMime =
    file.type === '' ? hasValidExt : ALLOWED_MIME_TYPES.includes(file.type);

  if (!hasValidExt || !hasValidMime) {
    return `Unsupported file type "${file.name}". Allowed formats: PDF, PNG, JPG, and TXT.`;
  }

  if (file.size === 0) {
    return 'The selected file is empty (0 bytes). Please choose a valid file.';
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
    return `File size (${sizeMb} MB) exceeds the 5 MB limit.`;
  }

  return null;
}

export default function UploadNoticePage({ onAddNotice, onNavigate }) {
  const fileInputRef = useRef(null);

  const [selectedFile, setSelectedFile] = useState(null);
  const [fileError, setFileError] = useState('');
  const [isDragging, setIsDragging] = useState(false);

  const [title, setTitle] = useState('');
  const [department, setDepartment] = useState('');
  const [category, setCategory] = useState('Academics');
  const [deadline, setDeadline] = useState('');
  const [summary, setSummary] = useState('');

  const [formError, setFormError] = useState('');
  const [submittedNoticeId, setSubmittedNoticeId] = useState('');

  const handleFileSelection = (file) => {
    const error = validateFile(file);
    if (error) {
      setSelectedFile(null);
      setFileError(error);
      return;
    }
    setFileError('');
    setSelectedFile(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const droppedFile = e.dataTransfer.files?.[0];
    if (droppedFile) {
      handleFileSelection(droppedFile);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    setFormError('');
    setSubmittedNoticeId('');

    if (!selectedFile) {
      setFileError('Please attach a PDF, PNG, JPG, or TXT notice file.');
      return;
    }

    const trimmedTitle = title.trim();
    const trimmedDept = department.trim();

    if (!trimmedTitle) {
      setFormError('Notice title is required.');
      return;
    }
    if (!trimmedDept) {
      setFormError('Issuing department is required.');
      return;
    }
    if (deadline && !isValidDate(deadline)) {
      setFormError('Please provide a valid deadline date.');
      return;
    }

    const newId = `NR-2026-${Math.floor(105 + Math.random() * 890)}`;
    const newNotice = {
      id: newId,
      title: trimmedTitle,
      category,
      department: trimmedDept,
      publishedAt: new Date().toISOString(),
      deadline: deadline ? new Date(`${deadline}T17:00:00`).toISOString() : null,
      urgency: 'medium',
      version: 1,
      changeDetected: false,
      changeSummary: null,
      changes: [],
      summary:
        summary.trim() ||
        `Locally staged circular from ${selectedFile.name} (${(
          selectedFile.size / 1024
        ).toFixed(1)} KB).`,
      keyPoints: [
        `Source document: ${selectedFile.name}`,
        'Added via Local Demo Mode (browser memory only)',
      ],
      sourceFile: selectedFile.name,
    };

    onAddNotice(newNotice);
    setSubmittedNoticeId(newId);

    // Reset form
    setSelectedFile(null);
    setTitle('');
    setDepartment('');
    setCategory('Academics');
    setDeadline('');
    setSummary('');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  return (
    <div className="animate-fade-in mx-auto max-w-3xl space-y-6">
      {/* Local Demo Mode Notice */}
      <div className="rounded-2xl border border-[#8B5CF6]/30 bg-[#8B5CF6]/10 p-4 text-xs leading-relaxed text-zinc-200">
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#8B5CF6]" />
          <div>
            <p className="font-semibold text-white">
              Local Demo Mode (Frontend State Only)
            </p>
            <p className="mt-1 text-zinc-300">
              Submitting this form validates your file locally and adds the notice to
              shared React state so it appears immediately in Dashboard and All Notices.
              Backend AWS S3, Lambda, API Gateway, and DynamoDB integration is not
              connected yet.
            </p>
          </div>
        </div>
      </div>

      {/* Success Banner */}
      {submittedNoticeId && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-500/35 bg-emerald-500/10 p-4 text-xs text-emerald-200">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>
              Notice <strong className="font-mono">{submittedNoticeId}</strong> added to
              local state!
            </span>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('notices')}
            className="rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1 font-medium text-emerald-200 transition hover:bg-emerald-500/25"
          >
            View in All Notices
          </button>
        </div>
      )}

      {/* Upload Form */}
      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-2xl border border-[#27272A] bg-[#18181B] p-6"
      >
        {/* Dropzone */}
        <div>
          <label className="block text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Notice Document (PDF, PNG, JPG, TXT · Max 5 MB)
          </label>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`mt-2 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-8 text-center transition ${
              isDragging
                ? 'border-[#8B5CF6] bg-[#8B5CF6]/10'
                : 'border-[#27272A] bg-[#09090B] hover:border-zinc-600'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.txt"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) handleFileSelection(file);
              }}
              className="hidden"
            />

            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#8B5CF6]/15 text-[#8B5CF6]">
              <UploadCloud className="h-6 w-6" />
            </div>

            <p className="mt-3 text-sm font-medium text-white">
              Click to browse or drag & drop a notice file
            </p>
            <p className="mt-1 text-xs text-zinc-400">
              Accepted: PDF, PNG, JPG, TXT up to 5 MB
            </p>
          </div>

          {selectedFile && (
            <div className="mt-3 flex items-center justify-between rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-xs">
              <div className="flex items-center gap-2.5 truncate">
                <FileText className="h-4 w-4 shrink-0 text-[#8B5CF6]" />
                <span className="truncate font-medium text-zinc-200">
                  {selectedFile.name}
                </span>
                <span className="font-mono text-zinc-500">
                  {(selectedFile.size / 1024).toFixed(1)} KB
                </span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setSelectedFile(null);
                  if (fileInputRef.current) fileInputRef.current.value = '';
                }}
                className="rounded-md p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white"
                aria-label="Remove selected file"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {fileError && (
            <p className="mt-2 flex items-center gap-1.5 text-xs text-red-400" role="alert">
              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
              <span>{fileError}</span>
            </p>
          )}
        </div>

        {/* Metadata Inputs */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label
              htmlFor="notice-title"
              className="block text-xs font-medium text-zinc-300"
            >
              Notice Title *
            </label>
            <input
              id="notice-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Mid-Semester Practical Schedule"
              className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="notice-department"
              className="block text-xs font-medium text-zinc-300"
            >
              Issuing Department *
            </label>
            <input
              id="notice-department"
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="e.g., School of Computer Engineering"
              className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="notice-category"
              className="block text-xs font-medium text-zinc-300"
            >
              Category
            </label>
            <select
              id="notice-category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white focus:border-[#8B5CF6] focus:outline-none"
            >
              {NOTICE_CATEGORIES.filter((c) => c !== 'All').map((cat) => (
                <option key={cat} value={cat} className="bg-[#18181B]">
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="notice-deadline"
              className="block text-xs font-medium text-zinc-300"
            >
              Deadline (Optional)
            </label>
            <input
              id="notice-deadline"
              type="date"
              value={deadline}
              onChange={(e) => setDeadline(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white focus:border-[#8B5CF6] focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="notice-summary"
              className="block text-xs font-medium text-zinc-300"
            >
              Summary / Notes (Optional)
            </label>
            <textarea
              id="notice-summary"
              rows={3}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Brief description or key instructions..."
              className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none"
            />
          </div>
        </div>

        {formError && (
          <p className="flex items-center gap-1.5 text-xs text-red-400" role="alert">
            <AlertCircle className="h-3.5 w-3.5 shrink-0" />
            <span>{formError}</span>
          </p>
        )}

        <div className="flex items-center justify-end gap-3 border-t border-[#27272A] pt-4">
          <button
            type="button"
            onClick={() => onNavigate('notices')}
            className="rounded-xl border border-[#27272A] bg-[#09090B] px-4 py-2 text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-white"
          >
            Cancel
          </button>
          <button
            type="submit"
            className="rounded-xl bg-[#8B5CF6] px-5 py-2 text-xs font-semibold text-white transition hover:bg-[#7C3AED] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/50"
          >
            Add Notice (Local Demo)
          </button>
        </div>
      </form>
    </div>
  );
}
