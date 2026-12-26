export function createSessionTransitionGuard() {
  let authenticated = false;

  return {
    markAuthenticated() {
      authenticated = true;
    },
    markUnauthenticated() {
      authenticated = false;
    },
    consumeUnauthorizedTransition() {
      if (!authenticated) {
        return false;
      }
      authenticated = false;
      return true;
    },
    isAuthenticated() {
      return authenticated;
    },
  };
}

export function shouldClearAppDataOnAuthLoss(
  wasAuthenticated,
  authStatus,
  isAuthenticated
) {
  return Boolean(wasAuthenticated) && authStatus === 'unauthenticated' && !isAuthenticated;
}

export function createCleanUserAppState(demoNotices = []) {
  return {
    notices: demoNotices,
    selectedNotice: null,
    notifications: [],
    unreadCount: 0,
    notificationsLoading: false,
    notificationsError: '',
    noticeUnavailableMessage: '',
    activePage: 'dashboard',
    authView: 'login',
  };
}
