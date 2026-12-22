
import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { TelemetryPlayer } from '../../components/telemetry/TelemetryPlayer';
import api from '../../api/axios';
import styles from './ReportPage.module.css';

export const ReportPage = () => {
  const { clientId, testId } = useParams();
  const navigate = useNavigate();
  const [report, setReport] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    api.get(`/telemetry/tests/${testId}/clients/${clientId}/report`)
      .then(({ data }) => {
        if (!active) return;
        setReport(data);
        const firstText = data.questions?.find(q => q.question_type === 'free_text');
        setSelectedId(firstText?.question_id ?? null);
      })
      .catch(err => {
        if (active) setError(err.response?.data?.detail || 'Не удалось загрузить отчёт.');
      })
      .finally(() => { if (active) setLoading(false); });

    return () => { active = false; };
  }, [clientId, testId]);

  if (loading) return <div className={styles.page}>Загружаем отчёт...</div>;

  if (error) return (
    <div className={styles.page}>
      <p className={styles.error}>{error}</p>
      <Button variant="secondary" onClick={() => navigate(-1)}>Назад</Button>
    </div>
  );

  if (!report) return null;

  const questions = report.questions || [];
  const totalTime = questions.reduce((sum, q) => sum + (q.time_spent_sec || 0), 0);
  const backCount = questions.reduce((sum, q) => sum + (q.back_returns_count || 0), 0);
  const textQuestions = questions.filter(q => q.question_type === 'free_text');
  const selected = questions.find(q => q.question_id === selectedId);

  const duration = seconds => `${Math.floor(seconds / 60)} мин. ${seconds % 60} сек.`;

  const getAnswer = q => {
    if (q.selected_option_texts?.length) return q.selected_option_texts.join(', ');
    if (q.scale_value !== null && q.scale_value !== undefined) return q.scale_value;
    return q.text_value || 'Ответ не указан';
  };

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.breadcrumb}>Профиль клиента · Клиент №{clientId}</p>
          <h1>{report.test_title}</h1>
          <p>Отчёт о прохождении тестирования</p>
        </div>
        <Button variant="secondary" onClick={() => navigate(`/clients/${clientId}`)}>К профилю</Button>
      </div>

      <div className={styles.metrics}>
        <Card>
          <span>Итоговый балл</span>
          <strong>{report.total_score}</strong>
          <p>{report.interpretation?.title || 'Результат тестирования'}</p>
        </Card>
        <Card>
          <span>Общее время</span>
          <strong>{duration(totalTime)}</strong>
        </Card>
        <Card>
          <span>Возвраты назад</span>
          <strong>{backCount}</strong>
        </Card>
      </div>

      {report.interpretation && (
        <Card className={styles.interpretation}>
          <h3>{report.interpretation.title}</h3>
          <p>{report.interpretation.description}</p>
        </Card>
      )}

      <Card>
        <h2 className={styles.sectionTitle}>Ответы клиента</h2>
        <div className={styles.questions}>
          {questions.map((q, i) => (
            <div className={styles.question} key={q.question_id}>
              <div className={styles.questionHeader}>
                <span>Вопрос {i + 1}</span>
                <Badge>Баллы: {q.score_earned}</Badge>
              </div>
              <h3>{q.prompt}</h3>
              <p className={styles.answer}>{getAnswer(q)}</p>
              <div className={styles.questionMeta}>
                <span>Время: {duration(q.time_spent_sec || 0)}</span>
                <span>Возвраты: {q.back_returns_count}</span>
                <span>Изменения: {q.answer_changes_count}</span>
              </div>
              {q.question_type === 'free_text' && (
                <Button variant="secondary" onClick={() => setSelectedId(q.question_id)}>
                  {selectedId === q.question_id ? 'Выбран для проигрывателя' : 'История ввода'}
                </Button>
              )}
            </div>
          ))}
        </div>
      </Card>

      {selected && (
        <Card className={styles.playerCard}>
          <h2 className={styles.sectionTitle}>История ввода</h2>
          <p className={styles.selectedPrompt}>{selected.prompt}</p>
          <TelemetryPlayer questionId={selected.question_id} clientId={clientId} />
        </Card>
      )}

      {!textQuestions.length && (
        <p className={styles.noTelemetry}>В этом тесте нет вопросов со свободным текстовым ответом.</p>
      )}
    </div>
  );
};

