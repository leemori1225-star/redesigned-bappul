import { useCallback, useEffect, useState } from 'react';
import { api, formatKoreanDateTime, getToken, setToken } from './api';
import { supabase } from './supabaseClient';
import DashboardTab from './components/DashboardTab';
import StatisticsTab from './components/StatisticsTab';
import SearchTab from './components/SearchTab';

const TABS = [
  { id: 'dashboard', label: '대시보드' },
  { id: 'stats', label: '통계 · 주간기록' },
  { id: 'search', label: '전적 검색' },
];

const APPROVAL_LABEL = {
  PENDING: '승인 대기',
  APPROVED: '승인됨',
  REJECTED: '거절됨',
};

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);

  const [nickname, setNickname] = useState('');
  const [dashboard, setDashboard] = useState(null);
  const [statistics, setStatistics] = useState(null);
  const [error, setError] = useState('');

  const [authMode, setAuthMode] = useState('login');
  const [authForm, setAuthForm] = useState({
    username: '',
    password: '',
    passwordConfirm: '',
    nickname: '',
  });
  const [authError, setAuthError] = useState('');
  const [authSuccess, setAuthSuccess] = useState('');
  const [authBusy, setAuthBusy] = useState(false);

  const [showAdminModal, setShowAdminModal] = useState(false);
  const [adminUsers, setAdminUsers] = useState([]);
  const [adminError, setAdminError] = useState('');
  const [resetResult, setResetResult] = useState(null);
  const [copiedTempPw, setCopiedTempPw] = useState(false);

  const [showMyKeyModal, setShowMyKeyModal] = useState(false);
  const [copiedKey, setCopiedKey] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  // Restore existing session on initial mount
  useEffect(() => {
    const token = getToken();
    if (!token) {
      setAuthChecking(false);
      return;
    }
    api
      .me()
      .then((me) => {
        setUser(me);
        setNickname(me.nickname);
      })
      .catch(() => {
        setToken('');
        setUser(null);
      })
      .finally(() => setAuthChecking(false));
  }, []);

  const loadDashboard = useCallback(async (targetNick) => {
    if (!targetNick) return;
    try {
      const dash = await api.getDashboard(targetNick);
      setDashboard(dash);
      setError('');
    } catch (e) {
      if (e.status === 401 || e.status === 403) {
        setToken('');
        setUser(null);
        setDashboard(null);
        setStatistics(null);
        setAuthError(e.message);
        return;
      }
      setError(`서버 연결 실패: ${e.message}`);
    }
  }, []);

  const loadStatistics = useCallback(async (targetNick) => {
    if (!targetNick) return;
    try {
      const stats = await api.getStatistics(targetNick);
      setStatistics(stats);
      setError('');
    } catch (e) {
      if (e.status === 401 || e.status === 403) {
        setToken('');
        setUser(null);
        setDashboard(null);
        setStatistics(null);
        setAuthError(e.message);
        return;
      }
      setError(`서버 연결 실패: ${e.message}`);
    }
  }, []);

  const loadActiveTab = useCallback(
    async (targetNick) => {
      setRefreshing(true);
      try {
        if (activeTab === 'dashboard') {
          await loadDashboard(targetNick);
        } else if (activeTab === 'stats') {
          await loadStatistics(targetNick);
        }
      } finally {
        setRefreshing(false);
      }
    },
    [activeTab, loadDashboard, loadStatistics]
  );

  // Fetch once on tab/nickname change; subscribe ONLY to match_records (INSERT/UPDATE) on dashboard tab
  useEffect(() => {
    if (!user || !nickname) return;
    if (activeTab === 'dashboard') {
      loadDashboard(nickname);

      const handleVisibilityChange = () => {
        if (document.visibilityState === 'visible') {
          loadDashboard(nickname);
        }
      };
      document.addEventListener('visibilitychange', handleVisibilityChange);

      let debounceTimer = null;
      let channel = null;

      if (supabase) {
        const triggerRefresh = () => {
          if (debounceTimer) clearTimeout(debounceTimer);
          debounceTimer = setTimeout(() => {
            loadDashboard(nickname);
          }, 500);
        };

        channel = supabase
          .channel(`match-records-${nickname}`)
          .on(
            'postgres_changes',
            {
              event: 'INSERT',
              schema: 'public',
              table: 'match_records',
              filter: `nickname=eq.${nickname}`,
              select: ['id', 'nickname'],
            },
            triggerRefresh
          )
          .on(
            'postgres_changes',
            {
              event: 'UPDATE',
              schema: 'public',
              table: 'match_records',
              filter: `nickname=eq.${nickname}`,
              select: ['id', 'nickname'],
            },
            triggerRefresh
          )
          .subscribe();
      }

      return () => {
        document.removeEventListener('visibilitychange', handleVisibilityChange);
        if (debounceTimer) clearTimeout(debounceTimer);
        if (channel && supabase) {
          supabase.removeChannel(channel);
        }
      };
    }
    if (activeTab === 'stats') {
      loadStatistics(nickname);
    }
  }, [user, nickname, activeTab, loadDashboard, loadStatistics]);

  async function handleAuthSubmit(e) {
    e.preventDefault();
    setAuthError('');
    setAuthSuccess('');

    if (authMode === 'register') {
      if (!authForm.username.trim() || !authForm.password || !authForm.passwordConfirm || !authForm.nickname.trim()) {
        setAuthError('아이디, 패스워드, 패스워드 확인, 닉네임을 모두 입력해주세요.');
        return;
      }
      if (authForm.password !== authForm.passwordConfirm) {
        setAuthError('패스워드와 패스워드 확인이 일치하지 않습니다.');
        return;
      }
      if (authForm.password.length < 4) {
        setAuthError('패스워드는 4자 이상 입력해주세요.');
        return;
      }
    }

    setAuthBusy(true);
    try {
      if (authMode === 'login') {
        const res = await api.login(authForm.username.trim(), authForm.password);
        setToken(res.token);
        setUser(res.user);
        setNickname(res.user.nickname);
        setActiveTab('dashboard');
        setAuthForm({ username: '', password: '', passwordConfirm: '', nickname: '' });
      } else {
        const res = await api.register(
          authForm.username.trim(),
          authForm.password,
          authForm.passwordConfirm,
          authForm.nickname.trim()
        );
        setAuthSuccess(res.message || '회원가입 신청이 완료되었습니다. 관리자 승인 후 로그인할 수 있습니다.');
        setAuthMode('login');
        setAuthForm({ username: authForm.username.trim(), password: '', passwordConfirm: '', nickname: '' });
      }
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setAuthBusy(false);
    }
  }

  async function handleLogout() {
    try {
      if (getToken()) await api.logout();
    } catch {
      // ignore
    }
    setToken('');
    setUser(null);
    setNickname('');
    setDashboard(null);
    setStatistics(null);
    setAuthMode('login');
    setAuthError('');
    setAuthSuccess('');
  }

  async function loadAdminUsers() {
    setAdminError('');
    try {
      const list = await api.adminUsers();
      setAdminUsers(list);
    } catch (err) {
      setAdminError(err.message);
    }
  }

  async function openAdmin() {
    setResetResult(null);
    setCopiedTempPw(false);
    setShowAdminModal(true);
    await loadAdminUsers();
  }

  async function handleResetPassword(targetUser) {
    const ok = window.confirm(
      `'${targetUser.nickname}' (${targetUser.username}) 계정의 비밀번호를 임시 비밀번호로 초기화할까요?\n기존 로그인 세션도 함께 만료됩니다.`
    );
    if (!ok) return;
    setAdminError('');
    setCopiedTempPw(false);
    try {
      const res = await api.resetUserPassword(targetUser.id);
      setResetResult(res);
    } catch (err) {
      setAdminError(err.message);
    }
  }

  function copyTempPassword() {
    if (!resetResult?.temporaryPassword) return;
    navigator.clipboard?.writeText(resetResult.temporaryPassword).then(() => {
      setCopiedTempPw(true);
      setTimeout(() => setCopiedTempPw(false), 1800);
    });
  }

  async function handleApproval(id, status) {
    try {
      await api.updateUserApproval(id, status);
      await loadAdminUsers();
    } catch (err) {
      setAdminError(err.message);
    }
  }

  async function rotateKey(id) {
    try {
      await api.rotateUserKey(id);
      await loadAdminUsers();
    } catch (err) {
      setAdminError(err.message);
    }
  }

  function copyApiKey() {
    if (!user?.apiKey) return;
    navigator.clipboard?.writeText(user.apiKey).then(() => {
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 1800);
    });
  }

  if (authChecking) {
    return (
      <div className="auth-shell">
        <div className="auth-card">
          <div className="brand-logo" style={{ justifyContent: 'center', fontSize: 28 }}>
            <span className="w-accent">W</span>
            <span className="rest">AGGU</span>
          </div>
          <div className="card-subtitle" style={{ textAlign: 'center' }}>로그인 상태를 확인하는 중...</div>
        </div>
      </div>
    );
  }

  // Unauthenticated gate: only registered & admin-approved users can enter
  if (!user) {
    return (
      <div className="auth-shell">
        <form className="auth-card" onSubmit={handleAuthSubmit}>
          <div className="brand-logo" style={{ justifyContent: 'center', fontSize: 30, marginBottom: 4 }}>
            <span className="w-accent">W</span>
            <span className="rest">AGGU</span>
          </div>
          <p className="card-subtitle" style={{ textAlign: 'center' }}>
            회원가입 후 관리자 승인을 받은 사용자만 이용할 수 있습니다.
          </p>

          <div className="tabs-bar" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <button
              type="button"
              className={`tab-btn ${authMode === 'login' ? 'active' : ''}`}
              onClick={() => {
                setAuthMode('login');
                setAuthError('');
                setAuthSuccess('');
              }}
            >
              로그인
            </button>
            <button
              type="button"
              className={`tab-btn ${authMode === 'register' ? 'active' : ''}`}
              onClick={() => {
                setAuthMode('register');
                setAuthError('');
                setAuthSuccess('');
              }}
            >
              회원가입
            </button>
          </div>

          <div className="field">
            <label htmlFor="auth-username">아이디</label>
            <input
              id="auth-username"
              className="modal-input"
              placeholder="아이디 입력"
              value={authForm.username}
              onChange={(e) => setAuthForm({ ...authForm, username: e.target.value })}
              autoComplete="username"
              required
            />
          </div>

          <div className="field">
            <label htmlFor="auth-password">패스워드</label>
            <input
              id="auth-password"
              className="modal-input"
              type="password"
              placeholder="패스워드 입력"
              value={authForm.password}
              onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
              autoComplete={authMode === 'login' ? 'current-password' : 'new-password'}
              required
            />
          </div>

          {authMode === 'register' && (
            <>
              <div className="field">
                <label htmlFor="auth-password-confirm">패스워드 확인</label>
                <input
                  id="auth-password-confirm"
                  className="modal-input"
                  type="password"
                  placeholder="패스워드 다시 입력"
                  value={authForm.passwordConfirm}
                  onChange={(e) => setAuthForm({ ...authForm, passwordConfirm: e.target.value })}
                  autoComplete="new-password"
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="auth-nickname">닉네임</label>
                <input
                  id="auth-nickname"
                  className="modal-input"
                  placeholder="게임 닉네임 (매크로 NICKNAME과 동일)"
                  value={authForm.nickname}
                  onChange={(e) => setAuthForm({ ...authForm, nickname: e.target.value })}
                  required
                />
              </div>
            </>
          )}

          {authError && <div className="error-box">{authError}</div>}
          {authSuccess && <div className="toast">{authSuccess}</div>}

          <button type="submit" className="btn-sage" disabled={authBusy} style={{ width: '100%' }}>
            {authBusy
              ? '처리 중...'
              : authMode === 'login'
              ? '로그인'
              : '회원가입 신청'}
          </button>

          {authMode === 'register' && (
            <div className="card-subtitle" style={{ textAlign: 'center' }}>
              가입 신청 후 관리자가 승인해야 로그인 및 매크로 연동이 가능합니다.
            </div>
          )}
        </form>
      </div>
    );
  }

  const nickSet = new Set(dashboard?.availableNicknames || []);
  nickSet.add(user.nickname);
  if (nickname) nickSet.add(nickname);
  const availableNicknames = Array.from(nickSet).sort();
  const lastUpdated = dashboard?.lastUpdated || statistics?.lastUpdated;
  const isAdmin = String(user.role || '').toUpperCase() === 'ADMIN';

  return (
    <div className="app-shell">
      {/* Brand Header */}
      <header className="brand-bar">
        <div className="brand-logo">
          <span className="w-accent">W</span>
          <span className="rest">AGGU</span>
        </div>
        <div className="brand-status-chip">
          <span className={dashboard?.live?.online ? 'dot-online' : 'dot-offline'} />
          <span>{dashboard?.live?.online ? '매크로 연결됨' : '대기 중'}</span>
        </div>
      </header>

      {/* Player Header */}
      <section className="user-bar">
        <div className="user-title-wrap">
          <div className="user-title">
            <span className="accent-bar" />
            <span>{nickname} 님 전적</span>
          </div>
          <div className="user-updated">
            마지막 갱신: {formatKoreanDateTime(lastUpdated)}
          </div>
        </div>
        <div className="user-controls">
          <select
            className="nick-select"
            aria-label="유저 선택"
            value={nickname}
            onChange={(e) => setNickname(e.target.value)}
          >
            {availableNicknames.map((n) => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
          <button
            type="button"
            className="btn-tiny"
            style={{ padding: '6px 12px', fontSize: 11 }}
            onClick={() => setShowMyKeyModal(true)}
          >
            내 API Key
          </button>
          <button
            type="button"
            className="btn-tiny"
            style={{ padding: '6px 12px', fontSize: 11 }}
            onClick={() => loadActiveTab(nickname)}
          >
            새로고침
          </button>
        </div>
      </section>

      {/* 3 Segmented Tabs */}
      <nav className="tabs-bar" aria-label="메인 탭">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {error && <div className="error-box">{error}</div>}

      {/* Active Tab Content */}
      {activeTab === 'dashboard' && <DashboardTab data={dashboard} />}
      {activeTab === 'stats' && (
        <StatisticsTab
          data={statistics}
          onInspectNickname={(nick) => {
            setNickname(nick);
            setActiveTab('dashboard');
          }}
        />
      )}
      {activeTab === 'search' && (
        <SearchTab
          currentNickname={nickname}
          hasScreenshot={dashboard?.live?.hasScreenshot}
          liveScreenshotAt={dashboard?.live?.lastScreenshotAt}
        />
      )}

      {/* Footer Actions */}
      <footer style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 4 }}>
        <div className="footer-actions" style={isAdmin ? undefined : { gridTemplateColumns: '1fr' }}>
          {isAdmin && (
            <button type="button" className="footer-btn" onClick={openAdmin}>
              관리자 페이지
            </button>
          )}
          <button type="button" className="footer-btn" onClick={handleLogout}>
            로그아웃 ({user.nickname})
          </button>
        </div>
        <div className="footer-credit">WAGGU Dashboard</div>
      </footer>

      {/* My API Key Modal */}
      {showMyKeyModal && (
        <div className="modal-backdrop" onClick={() => setShowMyKeyModal(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <strong>{user.nickname} 매크로 연동 정보</strong>
              <button type="button" className="modal-close" onClick={() => setShowMyKeyModal(false)}>
                닫기
              </button>
            </div>
            <div className="card-subtitle">
              매크로의 <code>fco_settings.json</code>에 아래 값을 넣어주세요.
            </div>
            <div className="field">
              <label>NICKNAME</label>
              <input className="modal-input" readOnly value={user.nickname} />
            </div>
            <div className="field">
              <label>API_KEY</label>
              <input
                className="modal-input"
                readOnly
                style={{ fontFamily: 'monospace', fontSize: 12 }}
                value={user.apiKey || ''}
              />
            </div>
            <button type="button" className="btn-sage" onClick={copyApiKey}>
              {copiedKey ? '복사 완료!' : 'API Key 복사'}
            </button>
          </div>
        </div>
      )}

      {/* Admin Modal */}
      {showAdminModal && (
        <div className="modal-backdrop" onClick={() => setShowAdminModal(false)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <strong>관리자 페이지 · 가입 승인 및 API Key 관리</strong>
              <button type="button" className="modal-close" onClick={() => setShowAdminModal(false)}>
                닫기
              </button>
            </div>
            {adminError && <div className="error-box">{adminError}</div>}
            {resetResult && (
              <div className="toast" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap' }}>
                <div>
                  <strong>{resetResult.nickname} ({resetResult.username})</strong> 임시 비밀번호:{' '}
                  <code style={{ fontWeight: 900, fontSize: 13 }}>{resetResult.temporaryPassword}</code>
                  <div className="card-subtitle">이 창을 닫으면 다시 확인할 수 없으니 바로 복사해 전달하세요.</div>
                </div>
                <button type="button" className="btn-tiny approve" onClick={copyTempPassword}>
                  {copiedTempPw ? '복사됨!' : '비밀번호 복사'}
                </button>
              </div>
            )}
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>아이디</th>
                    <th>닉네임</th>
                    <th>권한</th>
                    <th>승인 상태</th>
                    <th>연결</th>
                    <th className="left">API Key</th>
                    <th>관리</th>
                  </tr>
                </thead>
                <tbody>
                  {adminUsers.map((u) => (
                    <tr key={u.id}>
                      <td>{u.id}</td>
                      <td>{u.username}</td>
                      <td>{u.nickname}</td>
                      <td>{u.role}</td>
                      <td>
                        <span className={`approval-chip ${u.approvalStatus || 'APPROVED'}`}>
                          {APPROVAL_LABEL[u.approvalStatus] || u.approvalStatus}
                        </span>
                      </td>
                      <td>
                        <span className={u.online ? 'dot-online' : 'dot-offline'} />{' '}
                        {u.running ? '가동중' : '대기'}
                      </td>
                      <td className="left" style={{ fontFamily: 'monospace', fontSize: 11 }}>
                        {u.apiKey}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: 4, justifyContent: 'center' }}>
                          {u.approvalStatus !== 'APPROVED' && (
                            <button
                              type="button"
                              className="btn-tiny approve"
                              onClick={() => handleApproval(u.id, 'APPROVED')}
                            >
                              승인
                            </button>
                          )}
                          {u.role !== 'ADMIN' && u.approvalStatus !== 'REJECTED' && (
                            <button
                              type="button"
                              className="btn-tiny reject"
                              onClick={() => handleApproval(u.id, 'REJECTED')}
                            >
                              거절
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn-tiny"
                            onClick={() => rotateKey(u.id)}
                          >
                            키 재발급
                          </button>
                          <button
                            type="button"
                            className="btn-tiny reject"
                            onClick={() => handleResetPassword(u)}
                          >
                            비번 초기화
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {adminUsers.length === 0 && !adminError && (
                    <tr>
                      <td colSpan={8} className="empty-state">등록된 사용자가 없습니다.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Floating Refresh Button (Matches mobile reference UI) */}
      {(activeTab === 'dashboard' || activeTab === 'stats') && (
        <button
          type="button"
          className={`fab-refresh ${refreshing ? 'spinning' : ''}`}
          onClick={() => loadActiveTab(nickname)}
          disabled={refreshing}
          aria-label="새로고침"
        >
          <span className="fab-refresh-icon" aria-hidden="true">↻</span>
          <span>새로고침</span>
        </button>
      )}
    </div>
  );
}
