const ADMIN_ONLY_PAGES = new Set(['upload']);
const STUDENT_ONLY_PAGES = new Set(['preferences']);
const ALL_PROTECTED_PAGES = new Set(['dashboard', 'notices', 'upload', 'preferences']);

export function canAccessPage(user, pageId) {
  if (!user || !ALL_PROTECTED_PAGES.has(pageId)) {
    return false;
  }
  if (ADMIN_ONLY_PAGES.has(pageId)) {
    return user.role === 'admin';
  }
  if (STUDENT_ONLY_PAGES.has(pageId)) {
    return user.role === 'student';
  }
  return true;
}

export function resolveAuthorizedPage(user, intendedPage) {
  if (!user) return 'login';
  if (canAccessPage(user, intendedPage)) {
    return intendedPage;
  }
  return 'dashboard';
}

export function validateRegistrationInput({
  fullName,
  email,
  password,
  confirmPassword,
}) {
  const cleanName = (fullName || '').trim();
  if (cleanName.length < 2) {
    return 'Full name must be at least 2 characters.';
  }

  const cleanEmail = (email || '').trim().toLowerCase();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleanEmail)) {
    return 'Please enter a valid email address.';
  }

  if (!password || password.length < 8) {
    return 'Password must be at least 8 characters long.';
  }
  if (password.length > 128) {
    return 'Password must not exceed 128 characters.';
  }
  if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
    return 'Password must contain at least one letter and one number.';
  }

  if (password !== confirmPassword) {
    return 'Passwords do not match.';
  }

  return null;
}
