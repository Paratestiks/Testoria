
import api from './axios';

export const getMyLinks = (status) => {
  return api.get('/links', {
    params: status ? { status } : {},
  });
};

export const getReferralToken = (rotate = false) => {
  return api.post('/links/referral', null, {
    params: { rotate },
  });
};

export const joinByReferral = (referralToken) => {
  return api.post('/links/join', {
    referral_token: referralToken,
  });
};

export const createClientLink = (clientId) => {
  return api.post('/links', {
    client_id: clientId,
  });
};

export const updateLinkStatus = (linkId, status) => {
  return api.patch(`/links/${linkId}`, {
    status,
  });
};

export const deleteLink = (linkId) => {
  return api.delete(`/links/${linkId}`);
};
