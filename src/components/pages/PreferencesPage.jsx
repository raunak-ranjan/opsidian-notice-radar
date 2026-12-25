import { useEffect, useState } from 'react';
import {
  CheckCircle2,
  AlertCircle,
  Loader2,
  SlidersHorizontal,
  Save,
} from 'lucide-react';
import { NOTICE_CATEGORIES } from '../../data/mockNotices';
import { fetchPreferences, updatePreferences } from '../../api/notificationsApi';

const ALL_CATEGORIES = NOTICE_CATEGORIES.filter((c) => c !== 'All');

function parseKeywordList(raw) {
  return raw
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function PreferencesPage() {
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [saveError, setSaveError] = useState('');
  const [saveSuccess, setSaveSuccess] = useState(false);

  const [categories, setCategories] = useState(ALL_CATEGORIES);
  const [departmentsInput, setDepartmentsInput] = useState('');
  const [coursesInput, setCoursesInput] = useState('');
  const [semestersInput, setSemestersInput] = useState('');
  const [importantOnly, setImportantOnly] = useState(false);
  const [inAppEnabled, setInAppEnabled] = useState(true);

  useEffect(() => {
    let cancelled = false;
    fetchPreferences()
      .then((prefs) => {
        if (cancelled) return;
        setCategories(prefs.categories || ALL_CATEGORIES);
        setDepartmentsInput((prefs.departments || []).join(', '));
        setCoursesInput((prefs.courseKeywords || []).join(', '));
        setSemestersInput((prefs.semesterKeywords || []).join(', '));
        setImportantOnly(Boolean(prefs.importantOnly));
        setInAppEnabled(prefs.inAppEnabled !== false);
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(err?.message || 'Failed to load preferences.');
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const toggleCategory = (cat) => {
    setSaveSuccess(false);
    setCategories((prev) =>
      prev.includes(cat) ? prev.filter((item) => item !== cat) : [...prev, cat]
    );
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (isSaving) return;

    setSaveError('');
    setSaveSuccess(false);
    setIsSaving(true);

    try {
      const saved = await updatePreferences({
        categories,
        departments: parseKeywordList(departmentsInput),
        courseKeywords: parseKeywordList(coursesInput),
        semesterKeywords: parseKeywordList(semestersInput),
        importantOnly,
        inAppEnabled,
      });

      setCategories(saved.categories || ALL_CATEGORIES);
      setDepartmentsInput((saved.departments || []).join(', '));
      setCoursesInput((saved.courseKeywords || []).join(', '));
      setSemestersInput((saved.semesterKeywords || []).join(', '));
      setImportantOnly(Boolean(saved.importantOnly));
      setInAppEnabled(saved.inAppEnabled !== false);
      setSaveSuccess(true);
    } catch (err) {
      // Retain unsaved user input on failure
      setSaveError(err?.message || 'Failed to save preferences.');
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 rounded-2xl border border-[#27272A] bg-[#18181B] py-16 text-sm text-zinc-400">
        <Loader2 className="h-4 w-4 animate-spin text-[#8B5CF6]" />
        <span>Loading notification preferences...</span>
      </div>
    );
  }

  return (
    <div className="animate-fade-in mx-auto max-w-3xl space-y-6">
      <div className="rounded-2xl border border-[#27272A] bg-[#18181B] p-4 text-xs text-zinc-300">
        <div className="flex items-start gap-3">
          <SlidersHorizontal className="mt-0.5 h-4 w-4 shrink-0 text-[#8B5CF6]" />
          <div>
            <p className="font-semibold text-white">
              Student Notification Preferences (Local Profile)
            </p>
            <p className="mt-1 text-zinc-400">
              Choose which categories, departments, courses, and semesters trigger
              in-app notifications when notices are uploaded or revised.
            </p>
          </div>
        </div>
      </div>

      {loadError && (
        <div
          className="flex items-center gap-2 rounded-xl border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-300"
          role="alert"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-400" />
          <span>{loadError}</span>
        </div>
      )}

      {saveSuccess && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>Preferences saved successfully.</span>
        </div>
      )}

      {saveError && (
        <div
          className="flex items-center gap-2 rounded-xl border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-300"
          role="alert"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-400" />
          <span>{saveError}</span>
        </div>
      )}

      <form
        onSubmit={handleSave}
        className="space-y-6 rounded-2xl border border-[#27272A] bg-[#18181B] p-6"
      >
        {/* Categories */}
        <div>
          <label className="block text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Subscribed Categories
          </label>
          <p className="mt-1 text-xs text-zinc-500">
            Select the notice categories you want to receive alerts for.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {ALL_CATEGORIES.map((cat) => {
              const active = categories.includes(cat);
              return (
                <button
                  key={cat}
                  type="button"
                  onClick={() => toggleCategory(cat)}
                  aria-pressed={active}
                  className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
                    active
                      ? 'border-[#8B5CF6] bg-[#8B5CF6]/20 text-white'
                      : 'border-[#27272A] bg-[#09090B] text-zinc-400 hover:border-zinc-600 hover:text-zinc-200'
                  }`}
                >
                  {cat}
                </button>
              );
            })}
          </div>
        </div>

        {/* Keyword Filters */}
        <div className="grid grid-cols-1 gap-4 border-t border-[#27272A] pt-5">
          <div>
            <label
              htmlFor="pref-departments"
              className="block text-xs font-medium text-zinc-300"
            >
              Department Keywords (comma-separated, leave blank for all)
            </label>
            <input
              id="pref-departments"
              type="text"
              value={departmentsInput}
              onChange={(e) => {
                setSaveSuccess(false);
                setDepartmentsInput(e.target.value);
              }}
              placeholder="e.g., Controller of Examinations, Training & Placement Cell"
              className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="pref-courses"
                className="block text-xs font-medium text-zinc-300"
              >
                Course Keywords (comma-separated)
              </label>
              <input
                id="pref-courses"
                type="text"
                value={coursesInput}
                onChange={(e) => {
                  setSaveSuccess(false);
                  setCoursesInput(e.target.value);
                }}
                placeholder="e.g., B.Tech, CSE"
                className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="pref-semesters"
                className="block text-xs font-medium text-zinc-300"
              >
                Semester Keywords (comma-separated)
              </label>
              <input
                id="pref-semesters"
                type="text"
                value={semestersInput}
                onChange={(e) => {
                  setSaveSuccess(false);
                  setSemestersInput(e.target.value);
                }}
                placeholder="e.g., 5th Semester, Spring 2027"
                className="mt-1.5 w-full rounded-xl border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none"
              />
            </div>
          </div>
        </div>

        {/* Toggles */}
        <div className="space-y-3 border-t border-[#27272A] pt-5">
          <label className="flex cursor-pointer items-center justify-between rounded-xl border border-[#27272A] bg-[#09090B] px-4 py-3">
            <div>
              <p className="text-xs font-medium text-white">
                Enable In-App Notifications
              </p>
              <p className="text-[11px] text-zinc-400">
                Show alerts in the header notification centre when matching notices arrive.
              </p>
            </div>
            <input
              type="checkbox"
              checked={inAppEnabled}
              onChange={(e) => {
                setSaveSuccess(false);
                setInAppEnabled(e.target.checked);
              }}
              className="h-4 w-4 accent-[#8B5CF6]"
            />
          </label>

          <label className="flex cursor-pointer items-center justify-between rounded-xl border border-[#27272A] bg-[#09090B] px-4 py-3">
            <div>
              <p className="text-xs font-medium text-white">
                Important Notices Only
              </p>
              <p className="text-[11px] text-zinc-400">
                Only notify for high-urgency deadlines, important schedule/date changes, and OCR review alerts.
              </p>
            </div>
            <input
              type="checkbox"
              checked={importantOnly}
              onChange={(e) => {
                setSaveSuccess(false);
                setImportantOnly(e.target.checked);
              }}
              className="h-4 w-4 accent-[#8B5CF6]"
            />
          </label>
        </div>

        <div className="flex justify-end border-t border-[#27272A] pt-4">
          <button
            type="submit"
            disabled={isSaving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#8B5CF6] px-5 py-2 text-xs font-semibold text-white transition hover:bg-[#7C3AED] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/50 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSaving ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Save className="h-3.5 w-3.5" />
            )}
            <span>{isSaving ? 'Saving...' : 'Save Preferences'}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
