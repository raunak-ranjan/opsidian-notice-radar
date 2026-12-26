import { useCallback, useEffect, useState } from 'react';
import { setUnauthorizedHandler } from '../api/apiClient.js';
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerStudent,
} from '../api/authApi.js';
import { createSessionTransitionGuard } from '../utils/authState.js';
import { AuthContext } from './useAuth.js';

export function AuthProvider({ children }) {
  const [authStatus, setAuthStatus] = useState('initializing');
  const [user, setUser] = useState(null);
  const [sessionMessage, setSessionMessage] = useState('');
  const [transitionGuard] = useState(createSessionTransitionGuard);

  const handleUnauthorized = useCallback(() => {
    if (!transitionGuard.consumeUnauthorizedTransition()) {
      return;
    }
    setUser(null);
    setAuthStatus('unauthenticated');
    setSessionMessage('Your session expired or was revoked. Please sign in again.');
  }, [transitionGuard]);

  useEffect(() => {
    setUnauthorizedHandler(handleUnauthorized);
    return () => setUnauthorizedHandler(null);
  }, [handleUnauthorized]);

  useEffect(() => {
    let cancelled = false;
    fetchCurrentUser()
      .then((currentUser) => {
        if (cancelled) return;
        transitionGuard.markAuthenticated();
        setUser(currentUser);
        setAuthStatus('authenticated');
      })
      .catch(() => {
        if (cancelled) return;
        transitionGuard.markUnauthenticated();
        setUser(null);
        setAuthStatus('unauthenticated');
      });

    return () => {
      cancelled = true;
    };
  }, [transitionGuard]);

  const login = useCallback(async ({ email, password }) => {
    const loggedIn = await loginUser({ email, password });
    transitionGuard.markAuthenticated();
    setUser(loggedIn);
    setAuthStatus('authenticated');
    setSessionMessage('');
    return loggedIn;
  }, [transitionGuard]);

  const register = useCallback(async ({ full_name, email, password }) => {
    const registered = await registerStudent({ full_name, email, password });
    transitionGuard.markAuthenticated();
    setUser(registered);
    setAuthStatus('authenticated');
    setSessionMessage('');
    return registered;
  }, [transitionGuard]);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Clear local auth state even if session already expired
    } finally {
      transitionGuard.markUnauthenticated();
      setUser(null);
      setAuthStatus('unauthenticated');
      setSessionMessage('');
    }
  }, [transitionGuard]);

  const clearSessionMessage = useCallback(() => {
    setSessionMessage('');
  }, []);

  return (
    <AuthContext.Provider
      value={{
        authStatus,
        user,
        isAuthenticated: authStatus === 'authenticated' && Boolean(user),
        isAdmin: user?.role === 'admin',
        isStudent: user?.role === 'student',
        sessionMessage,
        login,
        register,
        logout,
        clearSessionMessage,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
