import { useEffect, useState } from 'react';

import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';

import { useAuth } from '../../context/AuthContext';
import api from '../../api/axios';

import styles from './MyTestsPage.module.css';

const getImageUrl = (url) => {
  if (!url) return '';

  if (/^https?:\/\//i.test(url)) {
    return url;
  }

  try {
    const base = api.defaults.baseURL || '';
    return new URL(
      url,
      `${window.location.origin}${base.endsWith('/') ? base : `${base}/`}`
    ).href;
  } catch {
    return url;
  }
};

const questionTypes = {
  single_choice: 'Один вариант ответа',
  multiple_choice: 'Несколько вариантов ответа',
  free_text: 'Свободный ответ',
  scale: 'Шкала',
};

export const MyTestsPage = () => {
  const { user, isLoading: isAuthLoading } = useAuth();

  const [tests, setTests] = useState([]);
  const [clients, setClients] = useState([]);
  const [selectedClients, setSelectedClients] = useState({});
  const [expandedTestId, setExpandedTestId] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [assigningTestId, setAssigningTestId] = useState(null);

  useEffect(() => {
    if (isAuthLoading || !user?.id) return;

    const loadData = async () => {
      setLoading(true);
      setError('');

      try {
        const [testsResponse, linksResponse] = await Promise.all([
          api.get('/tests', {
            params: { author_id: user.id },
          }),
          api.get('/links', {
            params: { status: 'active' },
          }),
        ]);

        const loadedTests = testsResponse.data || [];
        const loadedLinks = linksResponse.data || [];

        const uniqueClients = [
          ...new Map(
            loadedLinks.map((link) => [
              link.client_id,
              {
                id: link.client_id,
                label: `Клиент №${link.client_id}`,
              },
            ])
          ).values(),
        ];

        const testsWithDetails = await Promise.all(
          loadedTests.map(async (test) => {
            try {
              const response = await api.get(`/tests/${test.id}`);

              return {
                ...test,
                questions: response.data.questions || [],
                questionsCount: response.data.questions?.length ?? 0,
              };
            } catch (detailError) {
              console.error(
                `Не удалось загрузить тест ${test.id}:`,
                detailError
              );

              return {
                ...test,
                questions: [],
                questionsCount: null,
              };
            }
          })
        );

        setTests(testsWithDetails);
        setClients(uniqueClients);
      } catch (loadError) {
        console.error(
          'Ошибка загрузки тестов:',
          loadError.response?.data || loadError.message
        );

        setError(
          loadError.response?.data?.detail ||
          'Не удалось загрузить ваши тесты и список клиентов.'
        );
      } finally {
        setLoading(false);
      }
    };

    loadData();
  }, [user, isAuthLoading]);

  const handleAssign = async (testId) => {
    const clientId = selectedClients[testId];

    if (!clientId) {
      setError('Сначала выберите клиента.');
      setSuccess('');
      return;
    }

    setAssigningTestId(testId);
    setError('');
    setSuccess('');

    try {
      await api.post('/recommendations', {
        client_id: Number(clientId),
        test_id: Number(testId),
      });

      setSuccess(`Тест успешно назначен клиенту №${clientId}.`);

      setSelectedClients((prev) => ({
        ...prev,
        [testId]: '',
      }));
    } catch (assignError) {
      console.error(
        'Ошибка назначения теста:',
        assignError.response?.data || assignError.message
      );

      setError(
        assignError.response?.data?.detail ||
        'Не удалось назначить тест. Проверьте, привязан ли клиент к вашему профилю.'
      );
    } finally {
      setAssigningTestId(null);
    }
  };

  const togglePreview = (testId) => {
    setExpandedTestId((current) =>
      current === testId ? null : testId
    );
  };

  if (isAuthLoading || loading) {
    return (
      <div className={styles.loading}>
        Загрузка ваших тестов...
      </div>
    );
  }

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <div>
          <h1 className={styles.title}>Мои тесты</h1>
        </div>
      </div>

      {error && (
        <div className={styles.messageError} role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className={styles.messageSuccess} role="status">
          {success}
        </div>
      )}

      {tests.length === 0 ? (
        <Card className={styles.emptyCard}>
          <h2 className={styles.emptyTitle}>
            У вас пока нет созданных тестов
          </h2>

          <p className={styles.emptyText}>
            Созданные вами тесты появятся здесь. После этого
            вы сможете просматривать их и назначать привязанным клиентам.
          </p>
        </Card>
      ) : (
        <div className={styles.grid}>
          {tests.map((test) => {
            const isExpanded = expandedTestId === test.id;

            return (
              <Card
                key={test.id}
                className={styles.testCard}
              >
                <div className={styles.cardTop}>
                  <span className={styles.testNumber}>
                    ТЕСТ №{test.id}
                  </span>

                  <span className={styles.questions}>
                    {typeof test.questionsCount === 'number'
                      ? `${test.questionsCount} ${
                          test.questionsCount === 1
                            ? 'вопрос'
                            : test.questionsCount >= 2 &&
                                test.questionsCount <= 4
                              ? 'вопроса'
                              : 'вопросов'
                        }`
                      : 'Тест'}
                  </span>
                </div>

                <div className={styles.testContent}>
                  <h2 className={styles.cardTitle}>
                    {test.title}
                  </h2>

                  <p className={styles.cardDesc}>
                    {test.description || 'Описание отсутствует.'}
                  </p>
                </div>

                <Button
                  variant="secondary"
                  className={styles.previewBtn}
                  onClick={() => togglePreview(test.id)}
                >
                  {isExpanded ? 'Скрыть просмотр' : 'Просмотреть тест'}
                </Button>

                {isExpanded && (
                  <div className={styles.preview}>
                    <div className={styles.previewHeader}>
                      <h3 className={styles.previewTitle}>
                        Содержание теста
                      </h3>

                      <span className={styles.previewCount}>
                        {test.questions?.length || 0} вопросов
                      </span>
                    </div>

                    {!test.questions?.length ? (
                      <p className={styles.noQuestions}>
                        В этом тесте пока нет вопросов.
                      </p>
                    ) : (
                      <div className={styles.questionList}>
                        {test.questions.map((question, index) => {
                          const type =
                            question.question_type || question.type;

                          return (
                            <div
                              key={question.id || index}
                              className={styles.questionItem}
                            >
                              <div className={styles.questionTop}>
                                <span className={styles.questionNumber}>
                                  ВОПРОС {index + 1}
                                </span>

                                <span className={styles.questionType}>
                                  {questionTypes[type] || 'Вопрос'}
                                </span>
                              </div>

                              <p className={styles.questionPrompt}>
                                {question.prompt || 'Текст вопроса отсутствует.'}
                              </p>

                              {question.image_url && (
                                <div className={styles.previewImageWrapper}>
                                  <img
                                    src={getImageUrl(question.image_url)}
                                    alt={`Изображение к вопросу ${index + 1}`}
                                    className={styles.previewImage}
                                    onError={(event) => {
                                      event.currentTarget.style.display = 'none';
                                    }}
                                  />
                                </div>
                              )}

                              {['single_choice', 'multiple_choice'].includes(type) && (
                                <div className={styles.previewOptions}>
                                  {question.options?.length ? (
                                    question.options.map((option, optionIndex) => (
                                      <div
                                        key={option.id || optionIndex}
                                        className={styles.previewOption}
                                      >
                                        <span className={styles.optionMarker}>
                                          {optionIndex + 1}
                                        </span>

                                        <span>{option.text}</span>
                                      </div>
                                    ))
                                  ) : (
                                    <p className={styles.noQuestions}>
                                      Варианты ответов отсутствуют.
                                    </p>
                                  )}
                                </div>
                              )}

                              {type === 'scale' && (
                                <div className={styles.previewScale}>
                                  <span>
                                    Минимум: {question.scale_min ?? 1}
                                  </span>

                                  <div className={styles.scaleLine}>
                                    <span>
                                      {question.scale_min ?? 1}
                                    </span>
                                    <span>
                                      {question.scale_max ?? 10}
                                    </span>
                                  </div>

                                  <span>
                                    Максимум: {question.scale_max ?? 10}
                                  </span>
                                </div>
                              )}

                              {type === 'free_text' && (
                                <div className={styles.freeTextPreview}>
                                  Поле для свободного текстового ответа
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}

                <div className={styles.assignBlock}>
                  <label
                    className={styles.selectLabel}
                    htmlFor={`client-${test.id}`}
                  >
                    Назначить клиенту
                  </label>

                  <select
                    id={`client-${test.id}`}
                    className={styles.clientSelect}
                    value={selectedClients[test.id] || ''}
                    onChange={(event) => {
                      setSelectedClients((prev) => ({
                        ...prev,
                        [test.id]: event.target.value,
                      }));

                      setError('');
                      setSuccess('');
                    }}
                    disabled={
                      clients.length === 0 ||
                      assigningTestId === test.id
                    }
                  >
                    <option value="">Выберите клиента</option>

                    {clients.map((client) => (
                      <option
                        key={client.id}
                        value={client.id}
                      >
                        {client.label}
                      </option>
                    ))}
                  </select>

                  <Button
                    variant="primary"
                    className={styles.actionBtn}
                    disabled={
                      !selectedClients[test.id] ||
                      assigningTestId === test.id ||
                      clients.length === 0
                    }
                    onClick={() => handleAssign(test.id)}
                  >
                    {assigningTestId === test.id
                      ? 'Назначение...'
                      : 'Назначить тест'}
                  </Button>

                  {clients.length === 0 && (
                    <p className={styles.noClients}>
                      Чтобы назначить тест, сначала привяжите
                      клиента в профиле психолога.
                    </p>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};

