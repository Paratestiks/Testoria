
import axios from 'axios';

import {
  getAccessToken,
  getRefreshToken,
  setTokens,
  clearAuth,
} from './authStorage';

// Основной экземпляр API
const api = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Отдельный экземпляр для обновления токенов.
// Он не использует основные interceptors.
const refreshApi = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Общий Promise предотвращает одновременное
// выполнение нескольких запросов обновления токена.
let refreshPromise = null;

// Проверка, является ли запрос авторизационным
const isAuthRequest = (url = '') => {
  return (
    url.includes('/auth/login') ||
    url.includes('/auth/refresh')
  );
};

// Перенаправление на авторизацию
const redirectToAuth = () => {
  clearAuth();

  if (window.location.pathname !== '/auth') {
    window.location.href = '/auth';
  }
};

// Добавление access token к запросам
api.interceptors.request.use(
  (config) => {
    const token = getAccessToken();

    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    return config;
  },
  (error) => Promise.reject(error)
);

// Обработка ответов сервера
api.interceptors.response.use(
  (response) => response,

  async (error) => {
    const originalRequest = error.config;

    // Если ошибка не связана с авторизацией,
    // просто передаём её вызывающему компоненту.
    if (error.response?.status !== 401) {
      return Promise.reject(error);
    }

    // Не пытаемся обновлять токен при входе
    // или при самом обновлении.
    if (
      !originalRequest ||
      isAuthRequest(originalRequest.url)
    ) {
      return Promise.reject(error);
    }

    // Не допускаем бесконечный цикл повторных запросов.
    if (originalRequest._retry) {
      return Promise.reject(error);
    }

    const refreshToken = getRefreshToken();
    const accessToken = getAccessToken();

    // Если токенов нет, обновлять нечего.
    if (!refreshToken || !accessToken) {
      redirectToAuth();
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      // Если обновление уже запущено,
      // остальные запросы ожидают его завершения.
      if (!refreshPromise) {
        refreshPromise = refreshApi
          .post('/auth/refresh', {
            refresh_token: refreshToken,
          })
          .then((response) => {
            const tokens = response.data;

            setTokens({
              access_token: tokens.access_token,
              refresh_token: tokens.refresh_token,
            });

            return tokens.access_token;
          })
          .finally(() => {
            refreshPromise = null;
          });
      }

      const newAccessToken = await refreshPromise;

      // Повторяем первоначальный запрос
      // уже с новым access token.
      originalRequest.headers =
        originalRequest.headers || {};

      originalRequest.headers.Authorization =
        `Bearer ${newAccessToken}`;

      return api(originalRequest);

    } catch (refreshError) {
      redirectToAuth();

      return Promise.reject(refreshError);
    }
  }
);

export default api;
