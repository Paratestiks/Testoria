import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useAuth } from '../../context/AuthContext';

import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';

import {
  getMyLinks,
  getReferralToken,
  deleteLink,
} from '../../api/links';
import { getUserById } from '../../api/users';

import styles from './PsychologistProfilePage.module.css';

export const PsychologistProfilePage = () => {
  const { user, isLoading } = useAuth();
  const navigate = useNavigate();

  const [referralLink, setReferralLink] = useState('');
  const [clients, setClients] = useState([]);

  const [isLoadingData, setIsLoadingData] = useState(true);
  const [isCopied, setIsCopied] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState('');

  const loadProfileData = useCallback(async () => {
    try {
      setIsLoadingData(true);
      setError('');

      const [referralResponse, linksResponse] = await Promise.all([
        getReferralToken(false),
        getMyLinks('active'),
      ]);

      const token = referralResponse.data.referral_token;

      if (token) {
        const url = new URL('/auth', window.location.origin);
        url.searchParams.set('invite_token', token);
        setReferralLink(url.toString());
      }

      const links = Array.isArray(linksResponse.data)
        ? linksResponse.data
        : [];

      const clientResults = await Promise.all(
        links.map(async (link) => {
          try {
            const response = await getUserById(link.client_id);

            return {
              ...link,
              client: response.data,
              profileError: false,
            };
          } catch (clientError) {
            console.error(
              `Не удалось загрузить клиента ${link.client_id}:`,
              clientError
            );

            return {
              ...link,
              client: null,
              profileError: true,
            };
          }
        })
      );

      setClients(clientResults);
    } catch (loadError) {
      console.error(
        'Ошибка загрузки профиля психолога:',
        loadError
      );

      setError(
        loadError.response?.data?.detail ||
        'Не удалось загрузить данные профиля.'
      );
    } finally {
      setIsLoadingData(false);
    }
  }, []);

  useEffect(() => {
    if (user) {
      loadProfileData();
    }
  }, [user, loadProfileData]);

  const handleCopy = async () => {
    if (!referralLink) return;

    try {
      await navigator.clipboard.writeText(referralLink);
      setIsCopied(true);

      setTimeout(() => {
        setIsCopied(false);
      }, 2000);
    } catch (copyError) {
      console.error(
        'Не удалось скопировать ссылку:',
        copyError
      );

      alert(
        'Не удалось скопировать ссылку. Попробуйте выделить её вручную.'
      );
    }
  };

  const handleUnlink = async (linkId) => {
    const confirmed = window.confirm(
      'Вы действительно хотите отвязать этого клиента?'
    );

    if (!confirmed) return;

    try {
      setDeletingId(linkId);

      await deleteLink(linkId);

      setClients((prev) =>
        prev.filter((link) => link.id !== linkId)
      );
    } catch (unlinkError) {
      console.error(
        'Ошибка отвязки клиента:',
        unlinkError
      );

      alert(
        unlinkError.response?.data?.detail ||
        'Не удалось отвязать клиента.'
      );
    } finally {
      setDeletingId(null);
    }
  };

  if (isLoading || isLoadingData) {
    return (
      <div className={styles.loading}>
        Загрузка профиля...
      </div>
    );
  }

  const fullName = user?.full_name || 'Психолог';
  const firstName = fullName.split(' ')[1] || fullName;

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>
          Добро пожаловать, {firstName}!
        </h1>
      </div>

      <Card
        variant="blue"
        className={styles.referralCard}
      >
        <h2 className={styles.cardTitle}>
          Реферальная ссылка
        </h2>

        <div className={styles.linkWrapper}>
          <input
            type="text"
            value={referralLink}
            readOnly
            placeholder="Ссылка пока недоступна"
            className={styles.linkInput}
            aria-label="Реферальная ссылка"
          />

          <Button
            variant="primary"
            onClick={handleCopy}
            className={styles.copyBtn}
            disabled={!referralLink}
          >
            {isCopied ? 'Скопировано!' : 'Копировать'}
          </Button>
        </div>

        <p className={styles.hint}>
          Клиент может зарегистрироваться по этой ссылке
          или войти в существующий аккаунт и привязаться к вам
          через свой профиль.
        </p>
      </Card>

      <Card className={styles.clientsCard}>
        <div className={styles.clientsHeader}>
          <div>
            <h2 className={styles.cardTitle}>
              Привязанные клиенты
            </h2>

            <p className={styles.clientsSubtitle}>
              Список клиентов, связанных с вашим профилем
            </p>
          </div>

          <span className={styles.clientsCount}>
            {clients.length}
          </span>
        </div>

        {error ? (
          <div className={styles.emptyState}>
            <p className={styles.errorText}>
              {error}
            </p>

            <Button
              variant="secondary"
              onClick={loadProfileData}
            >
              Повторить загрузку
            </Button>
          </div>
        ) : clients.length === 0 ? (
          <div className={styles.emptyState}>
            <p className={styles.emptyTitle}>
              Пока нет привязанных клиентов
            </p>

            <p className={styles.emptyText}>
              Отправьте клиенту реферальную ссылку,
              чтобы он смог привязаться к вашему профилю.
            </p>
          </div>
        ) : (
          <div className={styles.clientsList}>
            {clients.map((link) => (
              <div
                key={link.id}
                className={styles.clientItem}
              >
                <div className={styles.clientInfo}>
                  <div className={styles.clientAvatar}>
                    {(link.client?.full_name || 'К')
                      .trim()
                      .charAt(0)
                      .toUpperCase()}
                  </div>

                  <div className={styles.clientDetails}>
                    <h3 className={styles.clientName}>
                      {link.client?.full_name ||
                        (link.profileError
                          ? `Клиент №${link.client_id}`
                          : `Клиент №${link.client_id}`)}
                    </h3>

                    {link.client?.email && (
                      <p className={styles.clientEmail}>
                        {link.client.email}
                      </p>
                    )}

                    <p className={styles.clientMeta}>
                      Последний тест: пока нет данных
                    </p>
                  </div>
                </div>

                <div className={styles.clientActions}>
                  <Button
                    variant="secondary"
                    className={styles.openBtn}
                    onClick={() =>
                      navigate(`/clients/${link.client_id}`)
                    }
                  >
                    Открыть профиль
                  </Button>

                  <Button
                    variant="secondary"
                    className={styles.unlinkBtn}
                    disabled={deletingId === link.id}
                    onClick={() => handleUnlink(link.id)}
                  >
                    {deletingId === link.id
                      ? 'Отвязка...'
                      : 'Отвязать'}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};




