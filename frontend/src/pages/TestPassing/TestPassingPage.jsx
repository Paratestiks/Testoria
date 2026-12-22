import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '../../components/ui/Button';
import api from '../../api/axios';
import styles from './TestPassingPage.module.css';

const getImageUrl = (url) => {
  if (!url) return '';
  if (/^https?:\/\//i.test(url)) return url;

  try {
    return new URL(url, api.defaults.baseURL).href;
  } catch {
    return url;
  }
};

export const TestPassingPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();

  const [test, setTest] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [accessDenied, setAccessDenied] = useState(false);
  const [imageError, setImageError] = useState(false);

  const answersRef = useRef({});
  const startedAt = useRef(Date.now());

  // Телеметрия текстовых изменений
  const eventsRef = useRef([]);
  const eventTimer = useRef(null);
  const eventPromise = useRef(null);

  // Отложенное сохранение ответов
  const draftTimer = useRef(null);
  const draftsRef = useRef({});

  const changesRef = useRef({});
  const historyRef = useRef({});

  // Время и возвраты по каждому вопросу
  const questionStartedAtRef = useRef(null);
  const questionTimeMsRef = useRef({});
  const backReturnsRef = useRef({});

  useEffect(() => {
    let mounted = true;

    const load = async () => {
      try {
        const { data: recommendations } = await api.get('/recommendations');

        const recommendation = recommendations.find(
          item => String(item.test_id) === String(id)
        );

        if (!recommendation || recommendation.status !== 'pending') {
          if (mounted) setAccessDenied(true);
          return;
        }

        const { data } = await api.get(`/tests/${id}`);

        if (mounted) {
          const loadedQuestions = data.questions || [];

          setTest(data);
          setQuestions(loadedQuestions);

          startedAt.current = Date.now();
          questionStartedAtRef.current = Date.now();

          questionTimeMsRef.current = {};
          backReturnsRef.current = {};
          changesRef.current = {};
          historyRef.current = {};
          answersRef.current = {};
        }
      } catch (err) {
        if (mounted) {
          setError(
            err.response?.data?.detail || 'Не удалось загрузить тест.'
          );
        }
      } finally {
        if (mounted) setIsLoading(false);
      }
    };

    load();

    return () => {
      mounted = false;
      clearTimeout(eventTimer.current);
      clearTimeout(draftTimer.current);
    };
  }, [id]);

  const current = questions[currentQuestionIndex];
  const type = current?.question_type || current?.type;
  const answer = current ? answers[current.id] : undefined;

  useEffect(() => {
    setImageError(false);
  }, [current?.id]);

  // --------------------------------
  // Формирование данных ответа
  // --------------------------------

  const buildAnswerDraft = (questionId, overrides = {}) => {
    const question = questions.find(
      item => String(item.id) === String(questionId)
    );

    if (!question) return null;

    const qType = question.question_type || question.type;
    const value = Object.prototype.hasOwnProperty.call(overrides, 'value')
      ? overrides.value
      : answersRef.current[questionId];

    const timeMs = questionTimeMsRef.current[questionId] || 0;

    return {
      question_id: questionId,

      selected_option_ids_json:
        qType === 'single_choice'
          ? value !== undefined && value !== null
            ? JSON.stringify([value])
            : null
          : qType === 'multiple_choice'
            ? JSON.stringify(Array.isArray(value) ? value : [])
            : null,

      scale_value:
        qType === 'scale' && value !== undefined && value !== null
          ? Number(value)
          : null,

      text_value:
        qType === 'free_text'
          ? value ?? ''
          : null,

      time_spent_sec: Math.floor(timeMs / 1000),

      back_returns_count:
        backReturnsRef.current[questionId] || 0,

      answer_changes_count:
        changesRef.current[questionId] || 0,

      answer_history_json:
        qType === 'free_text'
          ? JSON.stringify(historyRef.current[questionId] || [])
          : null,
    };
  };

  const queueAnswerDraft = (questionId, overrides = {}) => {
    const draft = buildAnswerDraft(questionId, overrides);

    if (!draft) return;

    draftsRef.current[questionId] = draft;
    scheduleDrafts();
  };

  // --------------------------------
  // Учёт времени на вопросах
  // --------------------------------

  const finishCurrentQuestionTime = () => {
    if (!current) return;

    if (questionStartedAtRef.current === null) return;

    const elapsed = Date.now() - questionStartedAtRef.current;

    questionTimeMsRef.current[current.id] =
      (questionTimeMsRef.current[current.id] || 0) + elapsed;

    questionStartedAtRef.current = null;
  };

  const startQuestionTime = () => {
    questionStartedAtRef.current = Date.now();
  };

  // --------------------------------
  // События редактирования текста
  // --------------------------------

  const addEvent = (
    questionId,
    eventType,
    pos,
    value = null,
    count = 0
  ) => {
    eventsRef.current.push({
      question_id: questionId,
      t_ms: Date.now() - startedAt.current,
      event_type: eventType,
      pos: Math.max(0, pos),
      value,
      count,
    });

    clearTimeout(eventTimer.current);

    eventTimer.current = setTimeout(() => {
      flushEvents().catch(console.error);
    }, 500);
  };

  const flushEvents = async () => {
    clearTimeout(eventTimer.current);

    if (eventPromise.current) {
      await eventPromise.current;
    }

    if (!eventsRef.current.length) return;

    const batch = eventsRef.current.splice(0, 500);

    eventPromise.current = api
      .post('/telemetry/events/batch', {
        events: batch,
      })
      .catch(err => {
        eventsRef.current.unshift(...batch);
        throw err;
      })
      .finally(() => {
        eventPromise.current = null;
      });

    await eventPromise.current;

    if (eventsRef.current.length) {
      await flushEvents();
    }
  };

  // --------------------------------
  // Сохранение ответов
  // --------------------------------

  const flushDrafts = async () => {
    clearTimeout(draftTimer.current);

    const drafts = Object.values(draftsRef.current);
    draftsRef.current = {};

    if (!drafts.length) return;

    try {
      await Promise.all(
        drafts.map(draft =>
          api.put('/telemetry/answers', draft)
        )
      );
    } catch (err) {
      drafts.forEach(draft => {
        draftsRef.current[draft.question_id] = draft;
      });

      throw err;
    }
  };

  const scheduleDrafts = () => {
    clearTimeout(draftTimer.current);

    draftTimer.current = setTimeout(() => {
      flushDrafts().catch(console.error);
    }, 700);
  };

  // --------------------------------
  // Изменение ответа
  // --------------------------------

  const updateAnswer = value => {
    if (!current) return;

    answersRef.current = {
      ...answersRef.current,
      [current.id]: value,
    };

    setAnswers(answersRef.current);
  };

  const recordTextChange = (questionId, nextText) => {
    const previous = answersRef.current[questionId] || '';

    if (previous === nextText) return;

    let start = 0;

    while (
      start < previous.length &&
      start < nextText.length &&
      previous[start] === nextText[start]
    ) {
      start++;
    }

    let end = 0;

    while (
      end < previous.length - start &&
      end < nextText.length - start &&
      previous[previous.length - 1 - end] ===
        nextText[nextText.length - 1 - end]
    ) {
      end++;
    }

    const removed = previous.slice(0, previous.length - end).slice(start);
    const inserted = nextText.slice(start, nextText.length - end);

    if (removed && inserted.length <= 255) {
      addEvent(questionId, 'replace', start, inserted, removed.length);
    } else {
      if (removed) {
        addEvent(questionId, 'delete', start, null, removed.length);
      }

      for (let i = 0; i < inserted.length; i += 255) {
        addEvent(
          questionId,
          'insert',
          start + i,
          inserted.slice(i, i + 255)
        );
      }
    }

    changesRef.current[questionId] =
      (changesRef.current[questionId] || 0) + 1;

    historyRef.current[questionId] = [
      ...(historyRef.current[questionId] || []),
      {
        t_ms: Date.now() - startedAt.current,
        value: nextText,
      },
    ];

    queueAnswerDraft(questionId, {
      value: nextText,
    });
  };

  // --------------------------------
  // Проверка заполненности
  // --------------------------------

  const isAnswered = () => {
    if (answer === undefined || answer === null) return false;

    if (type === 'free_text') {
      return typeof answer === 'string' && !!answer.trim();
    }

    if (type === 'multiple_choice') {
      return Array.isArray(answer) && answer.length > 0;
    }

    return true;
  };

  // --------------------------------
  // Выбор варианта
  // --------------------------------

  const handleOption = optionId => {
    if (type === 'multiple_choice') {
      const selected = Array.isArray(answer) ? answer : [];

      updateAnswer(
        selected.includes(optionId)
          ? selected.filter(item => item !== optionId)
          : [...selected, optionId]
      );
    } else {
      updateAnswer(optionId);
    }
  };

  // --------------------------------
  // Переходы между вопросами
  // --------------------------------

  const goToQuestion = nextIndex => {
    if (nextIndex < 0 || nextIndex >= questions.length) return;

    const targetQuestion = questions[nextIndex];

    finishCurrentQuestionTime();

    if (targetQuestion) {
      queueAnswerDraft(current.id);
    }

    if (nextIndex < currentQuestionIndex) {
      backReturnsRef.current[targetQuestion.id] =
        (backReturnsRef.current[targetQuestion.id] || 0) + 1;
    }

    setCurrentQuestionIndex(nextIndex);
    startQuestionTime();
  };

  const handleBack = () => {
    if (currentQuestionIndex > 0) {
      goToQuestion(currentQuestionIndex - 1);
    } else {
      navigate(-1);
    }
  };

  // --------------------------------
  // Завершение теста
  // --------------------------------

  const handleSubmit = async () => {
    if (!isAnswered()) {
      alert('Пожалуйста, ответьте на вопрос.');
      return;
    }

    try {
      setIsSubmitting(true);
      setError('');

      // Учитываем время последнего вопроса
      finishCurrentQuestionTime();

      // Формируем и ставим в очередь актуальные данные всех вопросов
      questions.forEach(question => {
        queueAnswerDraft(question.id);
      });

      // Сначала сохраняем телеметрию
      await flushEvents();
      await flushDrafts();

      // Затем отправляем итоговые ответы теста
      const formattedAnswers = questions.map(question => {
        const value = answersRef.current[question.id];
        const qType = question.question_type || question.type;

        return {
          question_id: question.id,

          selected_option_ids_json:
            qType === 'single_choice'
              ? value !== undefined && value !== null
                ? JSON.stringify([value])
                : null
              : qType === 'multiple_choice'
                ? JSON.stringify(Array.isArray(value) ? value : [])
                : null,

          text_value:
            qType === 'free_text' ? value ?? '' : null,

          scale_value:
            qType === 'scale' && value !== undefined && value !== null
              ? Number(value)
              : null,

          time_spent_sec: Math.floor(
            (questionTimeMsRef.current[question.id] || 0) / 1000
          ),

          back_returns_count:
            backReturnsRef.current[question.id] || 0,

          answer_changes_count:
            changesRef.current[question.id] || 0,

          answer_history_json:
            qType === 'free_text'
              ? JSON.stringify(historyRef.current[question.id] || [])
              : null,
        };
      });

      await api.post(`/tests/${id}/submit`, {
        answers: formattedAnswers,
      });

      alert('Тест успешно завершён! Ваши ответы сохранены.');
      navigate('/history');
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          'Не удалось сохранить данные. Попробуйте ещё раз.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  // --------------------------------
  // Отображение
  // --------------------------------

  if (isLoading) {
    return <div className={styles.message}>Загрузка теста...</div>;
  }

  if (accessDenied) {
    return (
      <div className={styles.message}>
        <h2>Тест недоступен</h2>
        <p>Пройти тест можно только после назначения психологом.</p>
        <Button onClick={() => navigate('/catalog')}>
          В каталог
        </Button>
      </div>
    );
  }

  if (error && !test) {
    return (
      <div className={styles.message}>
        <p>{error}</p>
        <Button onClick={() => navigate('/catalog')}>
          В каталог
        </Button>
      </div>
    );
  }

  if (!questions.length) {
    return (
      <div className={styles.message}>
        В этом тесте пока нет вопросов.
      </div>
    );
  }

  const last = currentQuestionIndex === questions.length - 1;

  return (
    <div className={styles.container}>
      <div className={styles.header}>
        <h2 className={styles.title}>
          {test?.title || 'Прохождение теста'}
        </h2>

        <span className={styles.counter}>
          Вопрос {currentQuestionIndex + 1} из {questions.length}
        </span>
      </div>

      <div className={styles.progressBarBg}>
        <div
          className={styles.progressBarFill}
          style={{
            width: `${
              ((currentQuestionIndex + 1) / questions.length) * 100
            }%`,
          }}
        />
      </div>

      <div className={styles.card}>
        <h3 className={styles.questionText}>
          {current.prompt}
        </h3>

        {current.image_url && (
          <div className={styles.imageWrapper}>
            {!imageError ? (
              <img
                className={styles.questionImage}
                src={getImageUrl(current.image_url)}
                alt="Иллюстрация к вопросу"
                onError={() => setImageError(true)}
              />
            ) : (
              <p className={styles.imageError}>
                Не удалось загрузить изображение.
              </p>
            )}
          </div>
        )}

        {type === 'free_text' && (
          <textarea
            className={styles.textarea}
            value={answer ?? ''}
            placeholder="Введите ваш ответ здесь..."
            onChange={e => {
              recordTextChange(current.id, e.target.value);
              updateAnswer(e.target.value);
            }}
            onFocus={e =>
              addEvent(
                current.id,
                'focus',
                e.target.selectionStart
              )
            }
            onBlur={e => {
              addEvent(
                current.id,
                'blur',
                e.target.selectionStart
              );

              flushEvents().catch(console.error);
              flushDrafts().catch(console.error);
            }}
          />
        )}

        {['single_choice', 'multiple_choice'].includes(type) && (
          <div className={styles.optionsList}>
            {current.options?.map(option => {
              const selected =
                type === 'multiple_choice'
                  ? (answer || []).includes(option.id)
                  : answer === option.id;

              return (
                <button
                  key={option.id}
                  type="button"
                  className={`${styles.optionBtn} ${
                    selected ? styles.selected : ''
                  }`}
                  onClick={() => handleOption(option.id)}
                >
                  {option.text}
                </button>
              );
            })}
          </div>
        )}

        {type === 'scale' && (
          <div className={styles.scale}>
            <input
              type="range"
              min={current.scale_min ?? 1}
              max={current.scale_max ?? 10}
              value={answer ?? current.scale_min ?? 1}
              onChange={e => updateAnswer(Number(e.target.value))}
            />

            <div className={styles.scaleLabels}>
              <span>{current.scale_min ?? 1}</span>

              <strong>
                Выбрано: {answer ?? current.scale_min ?? 1}
              </strong>

              <span>{current.scale_max ?? 10}</span>
            </div>
          </div>
        )}

        {error && <p className={styles.error}>{error}</p>}

        <div className={styles.footer}>
          <Button
            variant="secondary"
            onClick={handleBack}
            disabled={isSubmitting}
          >
            Назад
          </Button>

          {last ? (
            <Button
              onClick={handleSubmit}
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Сохранение...' : 'Завершить тест'}
            </Button>
          ) : (
            <Button
              onClick={() => {
                if (isAnswered()) {
                  goToQuestion(currentQuestionIndex + 1);
                } else {
                  alert('Пожалуйста, ответьте на вопрос.');
                }
              }}
              disabled={isSubmitting}
            >
              Далее
            </Button>
          )}
        </div>
      </div>
    </div>
  );
};

