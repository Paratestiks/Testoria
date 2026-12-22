import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import api from '../../api/axios';
import styles from './ClientDetailPage.module.css';

export const ClientDetailPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const clientId = Number(id);

  const [tests, setTests] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const load = async () => {
      try {
        const [links, recommendations, testList] = await Promise.all([
          api.get('/links', { params: { status: 'active' } }),
          api.get('/recommendations', { params: { client_id: clientId } }),
          api.get('/tests'),
        ]);

        if (!links.data.some(link => Number(link.client_id) === clientId)) {
          setError('Этот клиент не привязан к вашему профилю.');
          return;
        }

        setAssignments(recommendations.data.sort(
          (a, b) => new Date(b.created_at) - new Date(a.created_at)
        ));
        setTests(testList.data);
      } catch (err) {
        setError(err.response?.data?.detail || 'Не удалось загрузить информацию о клиенте.');
      } finally {
        setIsLoading(false);
      }
    };

    if (Number.isFinite(clientId)) load();
    else {
      setError('Некорректный идентификатор клиента.');
      setIsLoading(false);
    }
  }, [clientId]);

  const getTest = id => tests.find(test => Number(test.id) === Number(id));
  const formatDate = date => date
    ? new Date(date).toLocaleDateString('ru-RU', {
        day: 'numeric', month: 'long', year: 'numeric',
      })
    : '—';

  if (isLoading) return <div className={styles.loading}>Загружаем информацию о клиенте...</div>;

  if (error) return (
    <div className={styles.page}>
      <div className={styles.errorPage}>
        <h2>Не удалось открыть профиль</h2>
        <p>{error}</p>
      </div>
    </div>
  );

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.breadcrumb}>Мои клиенты</p>
          <h1 className={styles.pageTitle}>Профиль клиента</h1>
          <p className={styles.pageSubtitle}>Информация о прохождении назначенных тестов</p>
        </div>
        <div className={styles.clientIdBadge}>ID клиента: {clientId}</div>
      </div>

      <Card className={styles.clientCard}>
        <div className={styles.clientHeader}>
          <div className={styles.avatar}>{String(clientId).slice(-2)}</div>
          <div className={styles.clientInfo}>
            <h2>Клиент №{clientId}</h2>
            <p>Клиент привязан к вашему профилю</p>
          </div>
          <Badge variant="success">Активная связь</Badge>
        </div>
      </Card>

      <section className={styles.assignmentsSection}>
        <div className={styles.sectionHeader}>
          <div>
            <h2 className={styles.sectionTitle}>Назначенные тесты</h2>
            <p className={styles.sectionSubtitle}>История назначений и результаты прохождения</p>
          </div>
          <span className={styles.testsCount}>{assignments.length} тестов</span>
        </div>

        {!assignments.length ? (
          <Card className={styles.emptyCard}>
            <div className={styles.emptyIcon}>📝</div>
            <h3>Пока нет назначенных тестов</h3>
            <p>Когда вы назначите клиенту тест, он появится здесь.</p>
          </Card>
        ) : (
          <div className={styles.assignmentsList}>
            {assignments.map((assignment, index) => {
              const completed = assignment.status === 'completed';
              const test = getTest(assignment.test_id);

              return (
                <Card key={assignment.id} className={styles.assignmentCard}>
                  <div className={styles.assignmentTop}>
                    <div className={styles.testIcon}>
                      {String(index + 1).padStart(2, '0')}
                    </div>
                    <div className={styles.assignmentMain}>
                      <div className={styles.testTitleRow}>
                        <h3 className={styles.testTitle}>
                          {test?.title || `Тест №${assignment.test_id}`}
                        </h3>
                        <Badge variant={completed ? 'success' : 'warning'}>
                          {completed ? 'Завершён' : 'Ожидает прохождения'}
                        </Badge>
                      </div>

                      {test?.description && (
                        <p className={styles.testDescription}>{test.description}</p>
                      )}

                      <div className={styles.testDates}>
                        <span>Назначен: {formatDate(assignment.created_at)}</span>
                        {assignment.completed_at && (
                          <span>Завершён: {formatDate(assignment.completed_at)}</span>
                        )}
                      </div>
                    </div>
                  </div>

                  {completed && (
                    <div className={styles.reportAction}>
                      <Button
                        variant="secondary"
                        onClick={() => navigate(`/report/${clientId}/${assignment.test_id}`)}
                      >
                        Посмотреть результаты
                      </Button>
                    </div>
                  )}
                </Card>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
};

