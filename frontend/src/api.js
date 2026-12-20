const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

const TOKEN_KEY = 'waggu_auth_token';

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };
  const token = getToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `요청 실패 (${res.status})`;
    try {
      const data = await res.json();
      if (data.error) message = data.error;
    } catch {
      // ignore json parse error
    }
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  getDashboard: (nickname) =>
    request(`/api/dashboard${nickname ? `?nickname=${encodeURIComponent(nickname)}` : ''}`),
  getStatistics: (nickname) =>
    request(`/api/statistics${nickname ? `?nickname=${encodeURIComponent(nickname)}` : ''}`),
  getScreenshot: (nickname) =>
    request(`/api/live/screenshot${nickname ? `?nickname=${encodeURIComponent(nickname)}` : ''}`),
  searchMatches: (nickname, startDate, endDate) => {
    const params = new URLSearchParams();
    if (nickname) params.set('nickname', nickname);
    if (startDate) params.set('startDate', startDate);
    if (endDate) params.set('endDate', endDate);
    return request(`/api/search?${params.toString()}`);
  },
  sendCommand: (nickname, commandType) =>
    request('/api/commands', {
      method: 'POST',
      body: JSON.stringify({ nickname, commandType }),
    }),
  getRecentCommands: (nickname) =>
    request(`/api/commands?nickname=${encodeURIComponent(nickname)}`),
  login: (username, password) =>
    request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  register: (username, password, passwordConfirm, nickname) =>
    request('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, password, passwordConfirm, nickname }),
    }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  me: () => request('/api/auth/me'),
  adminUsers: () => request('/api/admin/users'),
  rotateUserKey: (id) => request(`/api/admin/users/${id}/rotate-key`, { method: 'POST' }),
  resetUserPassword: (id, newPassword) =>
    request(`/api/admin/users/${id}/reset-password`, {
      method: 'POST',
      body: JSON.stringify(newPassword ? { newPassword } : {}),
    }),
  updateUserApproval: (id, status) =>
    request(`/api/admin/users/${id}/approval`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  updateUserRole: (id, role) =>
    request(`/api/admin/users/${id}/role`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    }),
};

export function formatKoreanDateTime(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('ko-KR', {
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatShortTime(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleTimeString('ko-KR', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

export function formatDateDot(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}.${m}.${day}`;
}

export function todayIsoDate() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function formatNumber(n) {
  if (n === null || n === undefined) return '-';
  return Number(n).toLocaleString('ko-KR');
}
