import test from 'node:test';
import assert from 'node:assert/strict';

import { ApiError, apiFetch, getCookie, setUnauthorizedHandler } from '../api/apiClient.js';
import { fetchCurrentUser, loginUser, logoutUser, registerStudent } from '../api/authApi.js';
import { canAccessPage, resolveAuthorizedPage, validateRegistrationInput } from '../utils/authRoutes.js';
import {
  createCleanUserAppState,
  createSessionTransitionGuard,
  shouldClearAppDataOnAuthLoss,
} from '../utils/authState.js';

function withMockBrowser({ cookie = '', fetchImpl }) {
  const origDoc = globalThis.document;
  const origFetch = globalThis.fetch;
  globalThis.document = { cookie };
  globalThis.fetch = fetchImpl;
  return () => {
    globalThis.document = origDoc;
    globalThis.fetch = origFetch;
  };
}

test('getCookie parses nr_csrf safely', () => {
  assert.equal(getCookie('nr_csrf', 'foo=1; nr_csrf=abc%20123; bar=2'), 'abc 123');
  assert.equal(getCookie('nr_csrf', 'foo=1; bar=2'), null);
});

test('apiFetch attaches credentials=include and X-CSRF-Token only on mutating requests', async () => {
  const calls = [];
  const cleanup = withMockBrowser({
    cookie: 'nr_csrf=csrf-secret-xyz',
    fetchImpl: async (url, init) => {
      calls.push({ url, init });
      return { ok: true, status: 200, json: async () => ({ ok: true }) };
    },
  });

  try {
    await apiFetch('/api/notices');
    await apiFetch('/api/preferences', { method: 'PUT', body: '{}' });

    assert.equal(calls[0].init.credentials, 'include');
    assert.equal(calls[0].init.headers['X-CSRF-Token'], undefined);
    assert.equal(calls[0].init.headers.Cookie, undefined);
    assert.equal(calls[0].init.headers.Origin, undefined);

    assert.equal(calls[1].init.credentials, 'include');
    assert.equal(calls[1].init.headers['X-CSRF-Token'], 'csrf-secret-xyz');
  } finally {
    cleanup();
  }
});

test('apiFetch triggers unauthorizedHandler on 401 but NOT on 403', async () => {
  let unauthorizedCount = 0;
  setUnauthorizedHandler(() => {
    unauthorizedCount += 1;
  });

  const cleanup = withMockBrowser({
    cookie: 'nr_csrf=tok',
    fetchImpl: async (url) => {
      if (url === '/api/forbidden') {
        return { ok: false, status: 403, json: async () => ({ detail: 'Administrator access required.' }) };
      }
      return { ok: false, status: 401, json: async () => ({ detail: 'Not authenticated.' }) };
    },
  });

  try {
    await assert.rejects(
      () => apiFetch('/api/forbidden', { method: 'POST' }),
      (err) => err instanceof ApiError && err.status === 403
    );
    assert.equal(unauthorizedCount, 0);

    await assert.rejects(
      () => apiFetch('/api/notices'),
      (err) => err instanceof ApiError && err.status === 401
    );
    assert.equal(unauthorizedCount, 1);

    // skipAuthHandler suppresses handler (used for /api/auth/me boot & login)
    await assert.rejects(
      () => apiFetch('/api/auth/me', { skipAuthHandler: true }),
      (err) => err instanceof ApiError && err.status === 401
    );
    assert.equal(unauthorizedCount, 1);
  } finally {
    setUnauthorizedHandler(null);
    cleanup();
  }
});

test('authApi endpoints send expected methods, bodies, and CSRF headers', async () => {
  const calls = [];
  const cleanup = withMockBrowser({
    cookie: 'nr_csrf=tok123',
    fetchImpl: async (url, init) => {
      calls.push({ url, init });
      return { ok: true, status: 200, json: async () => ({ id: 'STU-1', role: 'student' }) };
    },
  });

  try {
    await fetchCurrentUser();
    await loginUser({ email: 'a@b.com', password: 'Password123' });
    await registerStudent({ full_name: 'Student', email: 'a@b.com', password: 'Password123' });
    await logoutUser();

    assert.equal(calls[0].url, '/api/auth/me');
    assert.equal(calls[0].init.method, 'GET');

    assert.equal(calls[1].url, '/api/auth/login');
    assert.equal(calls[1].init.method, 'POST');

    assert.equal(calls[2].url, '/api/auth/register');
    assert.equal(calls[2].init.method, 'POST');

    assert.equal(calls[3].url, '/api/auth/logout');
    assert.equal(calls[3].init.method, 'POST');
    assert.equal(calls[3].init.headers['X-CSRF-Token'], 'tok123');
  } finally {
    cleanup();
  }
});

test('role-based route guards enforce student and admin permissions', () => {
  const student = { id: 'STU-1', role: 'student' };
  const admin = { id: 'ADM-1', role: 'admin' };

  assert.equal(canAccessPage(null, 'dashboard'), false);
  assert.equal(resolveAuthorizedPage(null, 'preferences'), 'login');

  assert.equal(canAccessPage(student, 'dashboard'), true);
  assert.equal(canAccessPage(student, 'notices'), true);
  assert.equal(canAccessPage(student, 'preferences'), true);
  assert.equal(canAccessPage(student, 'upload'), false);
  assert.equal(resolveAuthorizedPage(student, 'preferences'), 'preferences');
  assert.equal(resolveAuthorizedPage(student, 'upload'), 'dashboard');

  assert.equal(canAccessPage(admin, 'dashboard'), true);
  assert.equal(canAccessPage(admin, 'notices'), true);
  assert.equal(canAccessPage(admin, 'upload'), true);
  assert.equal(canAccessPage(admin, 'preferences'), false);
  assert.equal(resolveAuthorizedPage(admin, 'upload'), 'upload');
  assert.equal(resolveAuthorizedPage(admin, 'preferences'), 'dashboard');
});

test('validateRegistrationInput checks required fields, password policy, and confirmation', () => {
  assert.match(
    validateRegistrationInput({ fullName: 'A', email: 'a@b.com', password: 'Password123', confirmPassword: 'Password123' }),
    /Full name/
  );
  assert.match(
    validateRegistrationInput({ fullName: 'Raunak', email: 'bad-email', password: 'Password123', confirmPassword: 'Password123' }),
    /valid email/
  );
  assert.match(
    validateRegistrationInput({ fullName: 'Raunak', email: 'a@b.com', password: 'onlyletters', confirmPassword: 'onlyletters' }),
    /letter and one number/
  );
  assert.match(
    validateRegistrationInput({ fullName: 'Raunak', email: 'a@b.com', password: 'Password123', confirmPassword: 'Different123' }),
    /do not match/
  );
  assert.equal(
    validateRegistrationInput({ fullName: 'Raunak Ranjan', email: 'r@kiit.ac.in', password: 'Password123', confirmPassword: 'Password123' }),
    null
  );
});

test('missing nr_csrf cookie omits X-CSRF-Token on mutating requests without crashing', async () => {
  const calls = [];
  const cleanup = withMockBrowser({
    cookie: 'other_cookie=value',
    fetchImpl: async (url, init) => {
      calls.push({ url, init });
      return { ok: true, status: 200, json: async () => ({ ok: true }) };
    },
  });

  try {
    await apiFetch('/api/preferences', { method: 'PUT', body: '{}' });
    assert.equal(calls[0].init.credentials, 'include');
    assert.equal(calls[0].init.headers['X-CSRF-Token'], undefined);
  } finally {
    cleanup();
  }
});

test('concurrent 401 responses trigger only one unauthorized transition and re-arm on new login', async () => {
  const guard = createSessionTransitionGuard();
  let authState = { authStatus: 'authenticated', user: { id: 'STU-1', role: 'student' }, sessionMessage: '' };
  let transitionCount = 0;

  guard.markAuthenticated();
  setUnauthorizedHandler(() => {
    if (!guard.consumeUnauthorizedTransition()) {
      return;
    }
    transitionCount += 1;
    authState = {
      authStatus: 'unauthenticated',
      user: null,
      sessionMessage: 'Your session expired or was revoked. Please sign in again.',
    };
  });

  const cleanup = withMockBrowser({
    cookie: 'nr_csrf=tok',
    fetchImpl: async () => ({
      ok: false,
      status: 401,
      json: async () => ({ detail: 'Not authenticated.' }),
    }),
  });

  try {
    await Promise.allSettled([
      apiFetch('/api/notices'),
      apiFetch('/api/notifications'),
      apiFetch('/api/preferences'),
    ]);

    assert.equal(transitionCount, 1);
    assert.equal(authState.authStatus, 'unauthenticated');
    assert.equal(authState.user, null);

    // Re-login re-arms the guard for legitimate future 401s
    guard.markAuthenticated();
    authState = { authStatus: 'authenticated', user: { id: 'ADM-1', role: 'admin' }, sessionMessage: '' };

    await assert.rejects(() => apiFetch('/api/notices'), (err) => err instanceof ApiError && err.status === 401);
    assert.equal(transitionCount, 2);
    assert.equal(authState.authStatus, 'unauthenticated');
    assert.equal(authState.user, null);
  } finally {
    setUnauthorizedHandler(null);
    cleanup();
  }
});

test('automatic 401 clears user-specific app state while ignoring initial loading', () => {
  const demoNotices = [{ id: 'DEMO-1', isDemo: true }];

  // Initial loading and initial unauthenticated state must NOT trigger cleanup
  assert.equal(shouldClearAppDataOnAuthLoss(false, 'initializing', false), false);
  assert.equal(shouldClearAppDataOnAuthLoss(false, 'unauthenticated', false), false);
  assert.equal(shouldClearAppDataOnAuthLoss(true, 'authenticated', true), false);

  // Authenticated -> unauthenticated (e.g., via 401) triggers full state cleanup
  assert.equal(shouldClearAppDataOnAuthLoss(true, 'unauthenticated', false), true);

  const cleaned = createCleanUserAppState(demoNotices);
  assert.deepEqual(cleaned, {
    notices: demoNotices,
    selectedNotice: null,
    notifications: [],
    unreadCount: 0,
    notificationsLoading: false,
    notificationsError: '',
    noticeUnavailableMessage: '',
    activePage: 'dashboard',
    authView: 'login',
  });
});

test('explicit logout and failed logout both clear auth and user-specific state for next login', async () => {
  const guard = createSessionTransitionGuard();
  const demoNotices = [{ id: 'DEMO-1', isDemo: true }];
  let appState = {
    notices: [{ id: 'NOT-99', title: 'Private Campus Notice' }, ...demoNotices],
    selectedNotice: { id: 'NOT-99' },
    notifications: [{ id: 'NTF-1', isRead: false }],
    unreadCount: 1,
    notificationsLoading: true,
    notificationsError: 'stale error',
    noticeUnavailableMessage: 'stale unavailable',
    activePage: 'preferences',
    authView: 'login',
  };

  guard.markAuthenticated();
  const cleanup = withMockBrowser({
    cookie: 'nr_csrf=tok',
    fetchImpl: async () => ({
      ok: false,
      status: 500,
      json: async () => ({ detail: 'Server error during logout' }),
    }),
  });

  try {
    let authStatus = 'authenticated';
    let user = { id: 'STU-1', role: 'student' };

    try {
      await logoutUser();
    } catch {
      // Logout must still clear local state even if backend fails or session already expired
    } finally {
      guard.markUnauthenticated();
      user = null;
      authStatus = 'unauthenticated';
      appState = createCleanUserAppState(demoNotices);
    }

    assert.equal(authStatus, 'unauthenticated');
    assert.equal(user, null);
    assert.equal(guard.isAuthenticated(), false);
    assert.deepEqual(appState.notices, demoNotices);
    assert.equal(appState.selectedNotice, null);
    assert.deepEqual(appState.notifications, []);
    assert.equal(appState.unreadCount, 0);
    assert.equal(appState.activePage, 'dashboard');
  } finally {
    cleanup();
  }
});
