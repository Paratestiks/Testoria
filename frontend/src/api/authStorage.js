
const ACCESS_KEY = 'token';
const REFRESH_KEY = 'refreshToken';
const ROLE_KEY = 'userRole';
const USER_KEY = 'currentUser';

// Получение токенов
export const getAccessToken = () => {
  return localStorage.getItem(ACCESS_KEY);
};

export const getRefreshToken = () => {
  return localStorage.getItem(REFRESH_KEY);
};

// Получение роли
export const getUserRole = () => {
  return localStorage.getItem(ROLE_KEY);
};

// Получение сохранённого пользователя
export const getStoredUser = () => {
  const user = localStorage.getItem(USER_KEY);

  if (!user) return null;

  try {
    return JSON.parse(user);
  } catch {
    return null;
  }
};

// Сохранение пользователя
export const setStoredUser = (user) => {
  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  } else {
    localStorage.removeItem(USER_KEY);
  }
};

// Сохранение JWT
export const setTokens = ({
  access_token,
  refresh_token,
}) => {
  if (access_token) {
    localStorage.setItem(ACCESS_KEY, access_token);
  }

  if (refresh_token) {
    localStorage.setItem(REFRESH_KEY, refresh_token);
  }
};

// Сохранение роли
export const setUserRole = (role) => {
  if (role) {
    localStorage.setItem(ROLE_KEY, role);
  }
};

// Полная очистка авторизации
export const clearAuth = () => {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(ROLE_KEY);
  localStorage.removeItem(USER_KEY);
};

// Проверка авторизации
export const isAuthenticated = () => {
  return Boolean(getAccessToken());
};
