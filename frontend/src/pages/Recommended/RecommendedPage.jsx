
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';

import api from '../../api/axios';
import styles from './RecommendedPage.module.css';

export const RecommendedPage = () => {
  const navigate = useNavigate();

  const [recommendations, setRecommendations] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let isMounted = true;

    const loadRecommendations = async () => {
      try {
        setIsLoading(true);
        setError('');

        const response = await api.get('/recommendations');

        const items = Array.isArray(response.data)
          ? response.data
          : [];

        const enrichedRecommendations = await Promise.all(
          items.map(async (recommendation) => {
            const [testResult, psychologistResult] = await Promise.allSettled([
              api.get(`/tests/${recommendation.test_id}`),
              api.get(`/users/${recommendation.psychologist_id}`),
            ]);

            return {
              ...recommendation,
              test:
                testResult.status === 'fulfilled'
                  ? testResult.value.data
                  : null,
              psychologist:
                psychologistResult.status === 'fulfilled'
                  ? psychologistResult.value.data
                  : null,
            };
          })
        );

        if (isMounted) {
          setRecommendations(enrichedRecommendations);
        }
      } catch (err) {
        console.error('Ошибка загрузки рекомендаций:', err);

        if (isMounted) {
          setError(
            err.response?.data?.detail ||
            'Не удалось загрузить рекомендованные тесты.'
          );
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    loadRecommendations();

    return () => {
      isMounted = false;
    };
  }, []);

  if (isLoading) {
    return <p>Загрузка рекомендаций...</p>;
  }

  return (
    <div>
      <h1 className={styles.title}>Рекомендованные тесты</h1>

      {error && (
        <p style={{ color: 'var(--text-muted)' }}>
          {error}
        </p>
      )}

      {!error && (
        <Card>
          <div className={styles.list}>
            {recommendations.length === 0 ? (
              <p style={{ color: 'var(--text-muted)' }}>
                Пока нет рекомендованных тестов.
              </p>
            ) : (
              recommendations.map((recommendation) => {
                const isCompleted =
                  recommendation.status === 'completed';

                const testName =
                  recommendation.test?.title ||
                  `Тест #${recommendation.test_id}`;

                const psychologistName =
                  recommendation.psychologist?.full_name ||
                  `Психолог #${recommendation.psychologist_id}`;

                return (
                  <div
                    key={recommendation.id}
                    className={styles.item}
                  >
                    <div>
                      <p className={styles.testName}>
                        {testName}
                      </p>

                      <p className={styles.testAuthor}>
                        Рекомендовал: {psychologistName}
                      </p>
                    </div>

                    <div className={styles.actions}>
                      <Badge>
                        {isCompleted
                          ? 'Пройден'
                          : 'Ожидает прохождения'}
                      </Badge>

                      {!isCompleted && (
                        <Button
                          variant="primary"
                          className={styles.smallBtn}
                          onClick={() =>
                            navigate(`/test/${recommendation.test_id}`)
                          }
                        >
                          Пройти
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </Card>
      )}
    </div>
  );
};
