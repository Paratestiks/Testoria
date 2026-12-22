
import { useEffect, useState } from 'react';

import { Card } from '../../components/ui/Card';
import api from '../../api/axios';

import styles from './HistoryPage.module.css';

const formatDate = (date) => {
  if (!date) return 'Дата неизвестна';

  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) {
    return 'Дата неизвестна';
  }

  return parsedDate.toLocaleDateString('ru-RU', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });
};

const formatAnswer = (answer) => {
  if (!answer) return 'Ответ не найден';

  if (
    typeof answer.text_value === 'string' &&
    answer.text_value.trim()
  ) {
    return answer.text_value;
  }

  if (
    answer.scale_value !== null &&
    answer.scale_value !== undefined
  ) {
    return String(answer.scale_value);
  }

  if (
    Array.isArray(answer.selected_option_texts) &&
    answer.selected_option_texts.length > 0
  ) {
    return answer.selected_option_texts.join(', ');
  }

  return 'Ответ не найден';
};

const getImageUrl = (imageUrl) => {
  if (!imageUrl) return '';

  try {
    if (/^https?:\/\//i.test(imageUrl)) {
      return imageUrl;
    }

    const baseURL = api.defaults.baseURL || '/api/v1';
    const base = new URL(baseURL, window.location.origin);

    return new URL(
      imageUrl,
      imageUrl.startsWith('/')
        ? window.location.origin
        : `${base.href.replace(/\/?$/, '/')}`
    ).href;
  } catch (error) {
    console.error('Ошибка формирования адреса изображения:', error);
    return imageUrl;
  }
};

export const HistoryPage = () => {
  const [history, setHistory] = useState([]);
  const [openedTest, setOpenedTest] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let isMounted = true;

    const fetchHistory = async () => {
      try {
        setIsLoading(true);
        setError('');

        const recommendationsResponse = await api.get(
          '/recommendations',
          {
            params: { status: 'completed' },
          }
        );

        if (!Array.isArray(recommendationsResponse.data)) {
          throw new Error(
            'Сервер вернул историю в неожиданном формате.'
          );
        }

        const completedRecommendations =
          recommendationsResponse.data;

        const historyItems = await Promise.all(
          completedRecommendations.map(async (recommendation) => {
            try {
              const [answersResponse, testResponse] = await Promise.all([
                api.get(
                  `/telemetry/tests/${recommendation.test_id}/my-answers`
                ),
                api.get(`/tests/${recommendation.test_id}`),
              ]);

              const responseData = answersResponse.data;

              const answers = Array.isArray(responseData?.answers)
                ? responseData.answers
                : [];

              const questions = Array.isArray(testResponse.data?.questions)
                ? testResponse.data.questions
                : [];

              const formattedAnswers = answers
                .sort(
                  (a, b) =>
                    (a.position ?? 0) - (b.position ?? 0)
                )
                .map((answer, index) => {
                  const question = questions.find(
                    (item) =>
                      String(item.id) === String(answer.question_id)
                  );

                  return {
                    id: answer.question_id ?? index,
                    question:
                      answer.prompt ||
                      question?.prompt ||
                      `Вопрос ${index + 1}`,
                    imageUrl: getImageUrl(
                      answer.image_url || question?.image_url
                    ),
                    answer: formatAnswer(answer),
                  };
                });

              return {
                id: recommendation.id,
                testName:
                  responseData?.test_title ||
                  testResponse.data?.title ||
                  `Тест №${recommendation.test_id}`,
                date: recommendation.completed_at,
                answers: formattedAnswers,
                loadError: false,
              };
            } catch (itemError) {
              console.error(
                `Ошибка загрузки ответов теста ${recommendation.test_id}:`,
                itemError.response?.data || itemError.message
              );

              return {
                id: recommendation.id,
                testName: `Тест №${recommendation.test_id}`,
                date: recommendation.completed_at,
                answers: [],
                loadError: true,
              };
            }
          })
        );

        if (isMounted) {
          setHistory(
            historyItems.sort(
              (a, b) =>
                new Date(b.date || 0) - new Date(a.date || 0)
            )
          );
        }
      } catch (err) {
        console.error(
          'Ошибка загрузки истории:',
          err.response?.data || err.message
        );

        if (isMounted) {
          setError(
            err.response?.data?.detail ||
              err.message ||
              'Не удалось загрузить историю прохождений.'
          );
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchHistory();

    return () => {
      isMounted = false;
    };
  }, []);

  const toggleTest = (testId) => {
    setOpenedTest((current) =>
      current === testId ? null : testId
    );
  };

  return (
    <div className={styles.page}>
      <h1 className={styles.title}>
        История прохождений
      </h1>

      <p className={styles.subtitle}>
        Здесь хранятся завершённые вами тесты и ваши ответы.
      </p>

      {isLoading && (
        <p className={styles.message}>
          Загрузка истории...
        </p>
      )}

      {error && (
        <p className={styles.error}>
          {error}
        </p>
      )}

      {!isLoading && !error && (
        <div className={styles.list}>
          {history.length === 0 ? (
            <Card className={styles.emptyCard}>
              <p>Пока нет завершённых тестов.</p>
            </Card>
          ) : (
            history.map((test) => {
              const isOpen = openedTest === test.id;

              return (
                <Card
                  key={test.id}
                  className={`${styles.card} ${
                    isOpen ? styles.cardOpen : ''
                  }`}
                >
                  <button
                    type="button"
                    className={styles.cardHeader}
                    onClick={() => toggleTest(test.id)}
                    aria-expanded={isOpen}
                  >
                    <div className={styles.testInfo}>
                      <h2 className={styles.testName}>
                        {test.testName}
                      </h2>

                      <span className={styles.date}>
                        Пройден {formatDate(test.date)}
                      </span>
                    </div>

                    <span
                      className={`${styles.arrow} ${
                        isOpen ? styles.arrowOpen : ''
                      }`}
                    >
                      <svg
                        viewBox="0 0 24 24"
                        fill="none"
                        aria-hidden="true"
                      >
                        <path
                          d="M6 9L12 15L18 9"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                  </button>

                  {isOpen && (
                    <div className={styles.answers}>
                      {test.loadError ? (
                        <p className={styles.message}>
                          Не удалось загрузить ответы этого теста.
                        </p>
                      ) : test.answers.length === 0 ? (
                        <p className={styles.message}>
                          Ответы для этого прохождения не найдены.
                        </p>
                      ) : (
                        <>
                          <div className={styles.answersTitle}>
                            Ваши ответы
                          </div>

                          {test.answers.map((item, index) => (
                            <div
                              key={`${test.id}-${item.id}-${index}`}
                              className={styles.answerRow}
                            >
                              <p className={styles.question}>
                                {index + 1}. {item.question}
                              </p>

                              {item.imageUrl && (
                                <img
                                  src={item.imageUrl}
                                  alt={`Изображение к вопросу ${index + 1}`}
                                  style={{
                                    display: 'block',
                                    maxWidth: '100%',
                                    maxHeight: '350px',
                                    width: 'auto',
                                    height: 'auto',
                                    objectFit: 'contain',
                                    borderRadius: '12px',
                                    marginBottom: '16px',
                                  }}
                                  onError={(e) => {
                                    e.currentTarget.style.display = 'none';
                                  }}
                                />
                              )}

                              <div className={styles.answer}>
                                {item.answer}
                              </div>
                            </div>
                          ))}
                        </>
                      )}
                    </div>
                  )}
                </Card>
              );
            })
          )}
        </div>
      )}
    </div>
  );
};

