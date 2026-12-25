import { useRef, useState } from 'react';
import {
  UploadCloud,
  FileText,
  AlertCircle,
  CheckCircle2,
  X,
  Info,
  Loader2,
  GitCompareArrows,
} from 'lucide-react';
import { NOTICE_CATEGORIES } from '../../data/mockNotices';
import { confirmNoticeMatch, uploadNoticePdf } from '../../api/noticesApi';

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB

function validatePdfFile(file) {
  if (!file) return 'Please select a PDF notice file.';

  const ext = file.name.split('.').pop()?.toLowerCase() || '';
  const hasValidMime =
    file.type === '' ||
    file.type === 'application/pdf' ||
    file.type === 'application/x-pdf';

  if (ext !== 'pdf' || !hasValidMime) {
    return `Unsupported file "${file.name}". Only PDF files (.pdf) are supported in this version.`;
  }

  if (file.size === 0) {
    return 'The selected PDF file is empty (0 bytes). Please choose a valid PDF.';
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
    return `File size (${sizeMb} MB) exceeds the 5 MB limit.`;
  }

  return null;
}

export default function UploadNoticePage({
  existingNotices = [],
  onAddNotice,
  onNavigate,
}) {
  const fileInputRef = useRef(null);

  const [selectedFile, setSelectedFile] = useState(null);
  const [fileError, setFileError] = useState('');
  const [isDragging, setIsDragging] = useState(false);

  const [title, setTitle] = useState('');
  const [department, setDepartment] = useState('');
  const [category, setCategory] = useState('');
  const [revisionMode, setRevisionMode] = useState('auto');

  const [isUploading, setIsUploading] = useState(false);
  const [submitError, setSubmitError] = useState('');
  const [uploadedNotice, setUploadedNotice] = useState(null);
  const [pendingMatch, setPendingMatch] = useState(null);

  const handleFileSelection = (file) => {
    setSubmitError('');
    setUploadedNotice(null);
    setPendingMatch(null);
    const error = validatePdfFile(file);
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

  const resetForm = () => {
    setSelectedFile(null);
    setTitle('');
    setDepartment('');
    setCategory('');
    setRevisionMode('auto');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError('');
    setUploadedNotice(null);
    setPendingMatch(null);

    if (!selectedFile) {
      setFileError('Please attach a PDF notice file (.pdf) to analyze.');
      return;
    }

    setIsUploading(true);
    try {
      const targetNoticeId =
        revisionMode !== 'auto' && revisionMode !== 'new' ? revisionMode : null;
      const matchAction = revisionMode === 'new' ? 'new' : 'auto';

      const result = await uploadNoticePdf({
        file: selectedFile,
        title,
        department,
        category,
        targetNoticeId,
        matchAction,
      });

      if (result.status === 'confirmation_required') {
        setPendingMatch(result);
        return;
      }

      onAddNotice(result);
      setUploadedNotice(result);
      resetForm();
    } catch (err) {
      const message =
        err?.message === 'Failed to fetch'
          ? 'Could not reach the local Python backend on port 8000. Start Uvicorn and try again.'
          : err?.message || 'Failed to process PDF notice.';
      setSubmitError(message);
    } finally {
      setIsUploading(false);
    }
  };

  const handleConfirmMatch = async (action, targetNoticeId) => {
    if (!pendingMatch) return;
    setIsUploading(true);
    setSubmitError('');
    try {
      const saved = await confirmNoticeMatch({
        pendingId: pendingMatch.pendingId,
        action,
        targetNoticeId,
      });
      setPendingMatch(null);
      onAddNotice(saved);
      setUploadedNotice(saved);
      resetForm();
    } catch (err) {
      setSubmitError(err?.message || 'Failed to confirm match.');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="animate-fade-in mx-auto max-w-3xl space-y-6">
      {/* Backend Intelligence Engine Banner */}
      <div className="rounded-2xl border border-[#8B5CF6]/30 bg-[#8B5CF6]/10 p-4 text-xs leading-relaxed text-zinc-200">
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#8B5CF6]" />
          <div>
            <p className="font-semibold text-white">
              Real PDF &amp; Scanned OCR Intelligence Engine
            </p>
            <p className="mt-1 text-zinc-300">
              Upload a text-based or scanned PDF (max 5 MB). The FastAPI backend
              uses PyMuPDF text extraction first, automatically falls back to
              local Tesseract OCR for scanned/image-only PDFs, checks for
              revisions, and persists versions in SQLite.
            </p>
          </div>
        </div>
      </div>

      {/* Uncertain Match Confirmation Prompt */}
      {pendingMatch && (
        <div className="space-y-4 rounded-2xl border border-[#F97316]/40 bg-[#F97316]/10 p-5 text-xs">
          <div className="flex items-start gap-3">
            <GitCompareArrows className="mt-0.5 h-5 w-5 shrink-0 text-[#F97316]" />
            <div>
              <p className="text-sm font-semibold text-white">
                Possible Revision Match Detected
              </p>
              <p className="mt-1 text-zinc-300">{pendingMatch.message}</p>
            </div>
          </div>

          <div className="space-y-2.5">
            {pendingMatch.candidates.map((cand) => (
              <div
                key={cand.noticeId}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#27272A] bg-[#09090B] p-3.5"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-white">
                    {cand.title}{' '}
                    <span className="font-mono text-zinc-400">
                      ({cand.noticeId} · v{cand.version})
                    </span>
                  </p>
                  <p className="mt-1 text-[11px] text-zinc-400">
                    Match confidence: {Math.round(cand.score * 100)}% —{' '}
                    {cand.reasons.join(' · ')}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={isUploading}
                  onClick={() => handleConfirmMatch('merge', cand.noticeId)}
                  className="rounded-lg bg-[#F97316] px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-orange-500 disabled:opacity-60"
                >
                  Merge as v{cand.version + 1}
                </button>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-end border-t border-[#F97316]/25 pt-3">
            <button
              type="button"
              disabled={isUploading}
              onClick={() => handleConfirmMatch('create_new', null)}
              className="rounded-lg border border-[#27272A] bg-[#18181B] px-3.5 py-1.5 text-xs font-medium text-zinc-200 transition hover:border-zinc-500 hover:text-white disabled:opacity-60"
            >
              No, Save as Separate New Notice
            </button>
          </div>
        </div>
      )}

      {/* Success Banner */}
      {uploadedNotice && (
        <div className="space-y-3 rounded-2xl border border-emerald-500/35 bg-emerald-500/10 p-4 text-xs text-emerald-200">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                Saved <strong className="font-mono">{uploadedNotice.id}</strong> (v
                {uploadedNotice.version}):{' '}
                <strong className="text-white">{uploadedNotice.title}</strong>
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
          {uploadedNotice.changeDetected && uploadedNotice.changeSummary && (
            <p className="rounded-lg bg-black/30 px-3 py-2 text-orange-200">
              <strong className="text-[#F97316]">Change Summary: </strong>
              {uploadedNotice.changeSummary}
            </p>
          )}
          {uploadedNotice.lowConfidenceWarning && (
            <p className="rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-2 text-amber-200">
              <strong>
                Low OCR Confidence ({uploadedNotice.ocrConfidence ?? '—'}%):{' '}
              </strong>
              The scanned PDF quality was below 60%. Please verify extracted dates,
              department, and instructions carefully.
            </p>
          )}
          <div className="flex flex-wrap gap-2 text-[11px] text-emerald-300/90">
            <span className="rounded-md bg-black/30 px-2 py-0.5">
              Extraction:{' '}
              {uploadedNotice.extractionMethod === 'ocr'
                ? `OCR (${uploadedNotice.ocrConfidence ?? '—'}%)`
                : 'PDF Text'}
            </span>
            <span className="rounded-md bg-black/30 px-2 py-0.5">
              Category: {uploadedNotice.category} ({uploadedNotice.provenance?.category})
            </span>
            <span className="rounded-md bg-black/30 px-2 py-0.5">
              Deadline Status: {uploadedNotice.deadlineStatus}
            </span>
            <span className="rounded-md bg-black/30 px-2 py-0.5">
              Version: v{uploadedNotice.version}
            </span>
          </div>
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
            PDF Notice Document (.pdf · Max 5 MB)
          </label>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => !isUploading && fileInputRef.current?.click()}
            className={`mt-2 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-8 text-center transition ${
              isDragging
                ? 'border-[#8B5CF6] bg-[#8B5CF6]/10'
                : 'border-[#27272A] bg-[#09090B] hover:border-zinc-600'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              disabled={isUploading}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) handleFileSelection(file);
              }}
              className="hidden"
            />

            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#8B5CF6]/15 text-[#8B5CF6]">
              {isUploading ? (
                <Loader2 className="h-6 w-6 animate-spin" />
              ) : (
                <UploadCloud className="h-6 w-6" />
              )}
            </div>

            <p className="mt-3 text-sm font-medium text-white">
              {isUploading
                ? 'Extracting text (running Tesseract OCR if scanned)...'
                : 'Click to browse or drag & drop a PDF notice'}
            </p>
            <p className="mt-1 text-xs text-zinc-400">
              Text-based or scanned PDFs up to 5 MB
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
                disabled={isUploading}
                onClick={() => {
                  setSelectedFile(null);
                  if (fileInputRef.current) fileInputRef.current.value = '';
                }}
                className="rounded-md p-1 text-zinc-400 hover:bg-zinc-800 hover:text-white disabled:opacity-50"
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

        {/* Versioning & Optional Overrides */}
        <div className="space-y-4 border-t border-[#27272A] pt-4">
          <div>
            <label
              htmlFor="revision-mode"
              className="block text-xs font-medium text-zinc-300"
            >
              Revision Matching Mode
            </label>
            <select
              id="revision-mode"
              disabled={isUploading}
              value={revisionMode}
              onChange={(e) => setRevisionMode(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white focus:border-[#8B5CF6] focus:outline-none disabled:opacity-60"
            >
              <option value="auto" className="bg-[#18181B]">
                Auto-detect revision match (asks if uncertain)
              </option>
              <option value="new" className="bg-[#18181B]">
                Always save as a new standalone notice
              </option>
              {existingNotices.map((n) => (
                <option key={n.id} value={n.id} className="bg-[#18181B]">
                  Revise: {n.id} — {n.title} (v{n.version})
                </option>
              ))}
            </select>
          </div>

          <p className="text-xs text-zinc-400">
            Optional Overrides — leave blank to let the PDF analyzer extract or infer them automatically.
          </p>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label
                htmlFor="notice-title"
                className="block text-xs font-medium text-zinc-300"
              >
                Title Override (Optional)
              </label>
              <input
                id="notice-title"
                type="text"
                disabled={isUploading}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Auto-extracted from PDF if left blank"
                className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none disabled:opacity-60"
              />
            </div>

            <div>
              <label
                htmlFor="notice-department"
                className="block text-xs font-medium text-zinc-300"
              >
                Department Override (Optional)
              </label>
              <input
                id="notice-department"
                type="text"
                disabled={isUploading}
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="Auto-detected if identifiable"
                className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none disabled:opacity-60"
              />
            </div>

            <div>
              <label
                htmlFor="notice-category"
                className="block text-xs font-medium text-zinc-300"
              >
                Category Override (Optional)
              </label>
              <select
                id="notice-category"
                disabled={isUploading}
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white focus:border-[#8B5CF6] focus:outline-none disabled:opacity-60"
              >
                <option value="" className="bg-[#18181B]">
                  Auto-categorize from PDF
                </option>
                {NOTICE_CATEGORIES.filter((c) => c !== 'All').map((cat) => (
                  <option key={cat} value={cat} className="bg-[#18181B]">
                    {cat}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {submitError && (
          <div
            className="flex items-start gap-2 rounded-xl border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-300"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
            <span>{submitError}</span>
          </div>
        )}

        <div className="flex items-center justify-end gap-3 border-t border-[#27272A] pt-4">
          <button
            type="button"
            disabled={isUploading}
            onClick={() => onNavigate('notices')}
            className="rounded-xl border border-[#27272A] bg-[#09090B] px-4 py-2 text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-white disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={isUploading}
            className="inline-flex items-center gap-2 rounded-xl bg-[#8B5CF6] px-5 py-2 text-xs font-semibold text-white transition hover:bg-[#7C3AED] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isUploading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>{isUploading ? 'Analyzing PDF...' : 'Upload & Analyze PDF'}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
