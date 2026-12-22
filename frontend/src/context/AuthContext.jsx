
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from 'react';

import api from '../api/axios';

import {
  getAccessToken,
  getStoredUser,
  setStoredUser,
  setUserRole,
  clearAuth,
} from '../api/authStorage';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUserState] = useState(() => getStoredUser());
  const [isLoading, setIsLoading] = useState(true);

  // Обновление пользователя в React и localStorage
  const setUser = useCallback((nextUser) => {
    setUserState(nextUser);

    if (nextUser) {
      setStoredUser(nextUser);
      setUserRole(nextUser.role);
    } else {
      setStoredUser(null);
    }
  }, []);

  // Получение актуального профиля с сервера
  const refreshUser = useCallback(async () => {
    if (!getAccessToken()) {
      setUserState(null);
      setStoredUser(null);
      return null;
    }

    const response = await api.get('/users/me');

    setUser(response.data);

    return response.data;
  }, [setUser]);

  // Выход из аккаунта
  const logout = useCallback(() => {
    clearAuth();
    setUserState(null);
  }, []);

  // Первоначальная проверка авторизации
  useEffect(() => {
    let isMounted = true;

    const initializeAuth = async () => {
      if (!getAccessToken()) {
        if (isMounted) {
          setUserState(null);
          setIsLoading(false);
        }
        return;
      }

      try {
        const response = await api.get('/users/me');

        if (isMounted) {
          setUser(response.data);
        }
      } catch (error) {
        console.error(
          'Не удалось восстановить сессию:',
          error
        );

        if (isMounted) {
          setUserState(null);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    initializeAuth();

    return () => {
      isMounted = false;
    };
  }, [setUser]);

  const value = {
    user,
    role: user?.role || null,
    isAuthenticated: Boolean(user),
    isLoading,
    setUser,
    refreshUser,
    logout,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};

// Хук для доступа к авторизации из компонентов
export const useAuth = () => {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      'useAuth должен использоваться внутри AuthProvider'
    );
  }

  return context;
};
