
import api from './axios';

export const getCurrentUser = () => {
  return api.get('/users/me');
};

export const getUserById = (userId) => {
  return api.get(`/users/${userId}`);
};

export const updateUser = (userId, data) => {
  return api.patch(`/users/${userId}`, data);
};
