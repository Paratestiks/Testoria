
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';

import { useAuth } from '../../context/AuthContext';
import { getMyLinks, deleteLink, joinByReferral } from '../../api/links';
import { getUserById } from '../../api/users';
import api from '../../api/axios';

export const ProfilePage = () => {
  const navigate = useNavigate();
  const { user, isLoading: isAuthLoading } = useAuth();

  const [psychologists, setPsychologists] = useState([]);
  const [isLoadingLinks, setIsLoadingLinks] = useState(true);
  const [linksError, setLinksError] = useState('');
  const [deletingId, setDeletingId] = useState(null);

  const [referralInput, setReferralInput] = useState('');
  const [isJoining, setIsJoining] = useState(false);
  const [joinMessage, setJoinMessage] = useState('');
  const [joinError, setJoinError] = useState('');

  const [recommendations, setRecommendations] = useState([]);
  const [isLoadingTests, setIsLoadingTests] = useState(true);
  const [testsError, setTestsError] = useState('');

  const loadPsychologists = useCallback(async () => {
    try {
      setIsLoadingLinks(true);
      setLinksError('');

      const response = await getMyLinks('active');
      const links = Array.isArray(response.data) ? response.data : [];

      const results = await Promise.all(
        links.map(async link => {
          try {
            const response = await getUserById(link.psychologist_id);

            return {
              ...link,
              psychologist: response.data,
            };
          } catch (error) {
            console.error('Ошибка загрузки психолога:', error);

            return {
              ...link,
              psychologist: null,
            };
          }
        })
      );

      setPsychologists(results);
    } catch (error) {
      console.error('Ошибка загрузки психологов:', error);
      setLinksError(
        error.response?.data?.detail ||
        'Не удалось загрузить список психологов.'
      );
    } finally {
      setIsLoadingLinks(false);
    }
  }, []);

  const loadRecommendations = useCallback(async () => {
    try {
      setIsLoadingTests(true);
      setTestsError('');

      const response = await api.get('/recommendations');
      const items = Array.isArray(response.data) ? response.data : [];

      const results = await Promise.all(
        items.map(async item => {
          try {
            const testResponse = await api.get(`/tests/${item.test_id}`);

            return {
              ...item,
              test: testResponse.data,
            };
          } catch (error) {
            console.error(`Ошибка загрузки теста ${item.test_id}:`, error);

            return {
              ...item,
              test: null,
            };
          }
        })
      );

      setRecommendations(results);
    } catch (error) {
      console.error('Ошибка загрузки назначений:', error);
      setTestsError(
        error.response?.data?.detail ||
        'Не удалось загрузить тесты.'
      );
    } finally {
      setIsLoadingTests(false);
    }
  }, []);

  useEffect(() => {
    if (user) {
      loadPsychologists();
      loadRecommendations();
    }
  }, [user, loadPsychologists, loadRecommendations]);

  const extractReferralToken = value => {
    const trimmed = value.trim();
    if (!trimmed) return '';

    try {
      const url = new URL(trimmed);
      return url.searchParams.get('invite_token') || trimmed;
    } catch {
      return trimmed;
    }
  };

  const handleJoinPsychologist = async e => {
    e.preventDefault();

    const token = extractReferralToken(referralInput);

    if (!token) {
      setJoinError('Введите ссылку или токен психолога.');
      return;
    }

    try {
      setIsJoining(true);
      setJoinError('');
      setJoinMessage('');

      await joinByReferral(token);

      setReferralInput('');
      setJoinMessage('Вы успешно привязались к психологу.');

      await loadPsychologists();
    } catch (error) {
      console.error('Ошибка привязки:', error);

      const detail = error.response?.data?.detail;
      setJoinError(
        Array.isArray(detail)
          ? detail.map(item => item.msg).join(', ')
          : detail || 'Не удалось привязаться к психологу.'
      );
    } finally {
      setIsJoining(false);
    }
  };

  const handleUnlink = async linkId => {
    if (!window.confirm('Вы действительно хотите отвязаться от психолога?')) {
      return;
    }

    try {
      setDeletingId(linkId);
      await deleteLink(linkId);

      setPsychologists(prev => prev.filter(link => link.id !== linkId));
    } catch (error) {
      console.error('Ошибка удаления связи:', error);
      alert(
        error.response?.data?.detail ||
        'Не удалось отвязаться от психолога.'
      );
    } finally {
      setDeletingId(null);
    }
  };

  const formatDate = date => {
    if (!date) return 'Дата неизвестна';

    return new Date(date).toLocaleDateString('ru-RU', {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    });
  };

  if (isAuthLoading) {
    return <div style={{ padding: 40 }}>Загрузка профиля...</div>;
  }

  const displayName = user?.full_name
    ? user.full_name.split(' ')[1] || user.full_name
    : 'Пользователь';

  const pendingTests = recommendations.filter(
    item => item.status === 'pending'
  );

  const completedTests = recommendations.filter(
    item => item.status === 'completed'
  );

  const testTitle = item =>
    item.test?.title || `Тест №${item.test_id}`;

  return (
    <div>
      <h1 style={{ fontSize: 36, marginBottom: 32 }}>
        Здравствуйте, {displayName}
      </h1>

      <div style={{
        display: 'grid',
        gridTemplateColumns: '1.2fr 1fr',
        gap: 24,
        marginBottom: 24,
      }}>
        <Card>
          <h3 style={{
            fontSize: 22,
            marginBottom: 24,
            fontFamily: 'var(--font-heading)',
          }}>
            Мои психологи
          </h3>

          <form
            onSubmit={handleJoinPsychologist}
            style={{
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
              marginBottom: 24,
            }}
          >
            <label htmlFor="psychologist-referral">
              Добавить психолога по реферальной ссылке или токену
            </label>

            <input
              id="psychologist-referral"
              value={referralInput}
              onChange={e => setReferralInput(e.target.value)}
              placeholder="Вставьте ссылку или токен"
              style={{
                width: '100%',
                boxSizing: 'border-box',
                padding: '12px 14px',
                border: '1px solid var(--border-color)',
                borderRadius: 8,
                fontSize: 14,
              }}
            />

            <Button
              type="submit"
              variant="primary"
              disabled={isJoining || !referralInput.trim()}
            >
              {isJoining ? 'Привязка...' : 'Привязаться'}
            </Button>

            {joinMessage && (
              <p style={{ color: 'green', margin: 0 }}>{joinMessage}</p>
            )}

            {joinError && (
              <p style={{ color: 'var(--text-muted)', margin: 0 }}>
                {joinError}
              </p>
            )}
          </form>

          <div style={{
            borderTop: '1px solid var(--border-color)',
            paddingTop: 20,
          }}>
            {isLoadingLinks ? (
              <p>Загрузка списка психологов...</p>
            ) : linksError ? (
              <p style={{ color: 'var(--text-muted)' }}>{linksError}</p>
            ) : psychologists.length === 0 ? (
              <p style={{ color: 'var(--text-muted)' }}>
                У вас пока нет привязанных психологов.
              </p>
            ) : (
              <div style={{
                display: 'flex',
                flexDirection: 'column',
                gap: 16,
              }}>
                {psychologists.map((link, index) => (
                  <div
                    key={link.id}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 12,
                      borderBottom: index !== psychologists.length - 1
                        ? '1px solid var(--border-color)'
                        : 'none',
                      paddingBottom: index !== psychologists.length - 1
                        ? 16
                        : 0,
                    }}
                  >
                    <div>
                      <p style={{ fontSize: 16, marginBottom: 4 }}>
                        {link.psychologist?.full_name ||
                          `Психолог #${link.psychologist_id}`}
                      </p>

                      {link.psychologist?.email && (
                        <p style={{
                          fontSize: 13,
                          color: 'var(--text-muted)',
                          marginBottom: 4,
                        }}>
                          {link.psychologist.email}
                        </p>
                      )}

                      <p style={{
                        fontSize: 14,
                        color: 'var(--text-muted)',
                      }}>
                        Привязан с {formatDate(link.created_at)}
                      </p>
                    </div>

                    <Button
                      variant="secondary"
                      style={{ padding: '8px 16px', fontSize: 14 }}
                      disabled={deletingId === link.id}
                      onClick={() => handleUnlink(link.id)}
                    >
                      {deletingId === link.id ? 'Отвязка...' : 'Отвязаться'}
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>

        <Card variant="blue">
          <h3 style={{
            fontSize: 22,
            marginBottom: 24,
            fontFamily: 'var(--font-heading)',
          }}>
            Рекомендованные тесты
          </h3>

          {isLoadingTests ? (
            <p>Загрузка тестов...</p>
          ) : testsError ? (
            <p style={{ color: 'var(--text-muted)' }}>{testsError}</p>
          ) : pendingTests.length === 0 ? (
            <p style={{ color: 'var(--text-main)', opacity: 0.7 }}>
              Пока нет назначенных тестов.
            </p>
          ) : (
            <div style={{
              display: 'flex',
              flexDirection: 'column',
              gap: 16,
            }}>
              {pendingTests.map(item => (
                <div
                  key={item.id}
                  style={{
                    borderBottom: '1px solid rgba(0,0,0,0.1)',
                    paddingBottom: 16,
                  }}
                >
                  <p style={{ fontSize: 16, marginBottom: 5 }}>
                    {testTitle(item)}
                  </p>
                  <p style={{
                    fontSize: 13,
                    color: 'var(--text-main)',
                    opacity: 0.7,
                    marginBottom: 10,
                  }}>
                    Назначен {formatDate(item.created_at)}
                  </p>
                  <Badge variant="warning">Ожидает прохождения</Badge>
                </div>
              ))}
            </div>
          )}

          <Button
            variant="secondary"
            style={{ marginTop: 18 }}
            onClick={() => navigate('/recommended')}
          >
            Все рекомендации
          </Button>
        </Card>
      </div>

      <Card>
        <h3 style={{
          fontSize: 22,
          marginBottom: 24,
          fontFamily: 'var(--font-heading)',
        }}>
          История тестов
        </h3>

        {isLoadingTests ? (
          <p>Загрузка истории...</p>
        ) : testsError ? (
          <p style={{ color: 'var(--text-muted)' }}>{testsError}</p>
        ) : completedTests.length === 0 ? (
          <p style={{ color: 'var(--text-muted)' }}>
            Вы пока не проходили назначенные тесты.
          </p>
        ) : (
          <div style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 16,
          }}>
            {completedTests.map(item => (
              <div
                key={item.id}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 16,
                  borderBottom: '1px solid var(--border-color)',
                  paddingBottom: 16,
                }}
              >
                <div>
                  <p style={{ fontSize: 16, marginBottom: 4 }}>
                    {testTitle(item)}
                  </p>
                  <p style={{
                    fontSize: 14,
                    color: 'var(--text-muted)',
                  }}>
                    Пройден {formatDate(item.completed_at)}
                  </p>
                </div>

                <Badge variant="success">Пройден</Badge>
              </div>
            ))}
          </div>
        )}

        <Button
          variant="secondary"
          style={{ marginTop: 18 }}
          onClick={() => navigate('/history')}
        >
          Перейти к истории
        </Button>
      </Card>
    </div>
  );
};

