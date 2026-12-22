
import { useEffect, useMemo, useState } from 'react';
import { TestCard } from '../../components/cards/TestCard';
import { useAuth } from '../../context/AuthContext';
import api from '../../api/axios';
import styles from './CatalogPage.module.css';

export const CatalogPage = () => {
  const { user, role } = useAuth();

  const [tests, setTests] = useState([]);
  const [search, setSearch] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let isMounted = true;

    const fetchTests = async () => {
      try {
        setIsLoading(true);
        setError('');

        const [testsResponse, recommendationsResponse] =
          await Promise.all([
            api.get('/tests'),
            api.get('/recommendations'),
          ]);

        if (!Array.isArray(testsResponse.data)) {
          throw new Error('Сервер вернул список тестов в неожиданном формате.');
        }

        if (!Array.isArray(recommendationsResponse.data)) {
          throw new Error('Не удалось получить список рекомендаций.');
        }

        const recommendations = recommendationsResponse.data;

        const testsWithDetails = await Promise.all(
          testsResponse.data.map(async (test) => {
            const matchingRecommendations = recommendations.filter(
              (recommendation) => recommendation.test_id === test.id
            );

            let recommendationStatus = null;

            if (
              matchingRecommendations.some(
                (recommendation) => recommendation.status === 'pending'
              )
            ) {
              recommendationStatus = 'pending';
            } else if (
              matchingRecommendations.some(
                (recommendation) => recommendation.status === 'completed'
              )
            ) {
              recommendationStatus = 'completed';
            }

            try {
              const detailsResponse = await api.get(`/tests/${test.id}`);

              return {
                ...test,
                questionsCount: Array.isArray(detailsResponse.data.questions)
                  ? detailsResponse.data.questions.length
                  : null,
                recommendationStatus,
              };
            } catch (detailsError) {
              console.error(
                `Не удалось загрузить подробности теста ${test.id}:`,
                detailsError
              );

              return {
                ...test,
                questionsCount: null,
                recommendationStatus,
              };
            }
          })
        );

        if (isMounted) {
          setTests(testsWithDetails);
        }
      } catch (err) {
        console.error('Ошибка загрузки каталога:', err);

        if (isMounted) {
          setError(
            err.response?.data?.detail ||
            err.message ||
            'Не удалось загрузить тесты.'
          );
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchTests();

    return () => {
      isMounted = false;
    };
  }, []);

  const filteredTests = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase();

    if (!normalizedSearch) {
      return tests;
    }

    return tests.filter((test) =>
      test.title?.toLowerCase().includes(normalizedSearch)
    );
  }, [tests, search]);

  return (
    <div>
      <div className={styles.pageHeader}>
        <h1 style={{ fontSize: '36px' }}>Каталог тестов</h1>

        <input
          type="text"
          placeholder="Поиск по названию"
          className={styles.searchInput}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {isLoading && <p>Загрузка тестов...</p>}

      {error && (
        <p style={{ color: 'red' }}>
          {error}
        </p>
      )}

      {!isLoading && !error && (
        <div className={styles.grid}>
          {filteredTests.length === 0 ? (
            <p>
              {search.trim()
                ? 'По вашему запросу ничего не найдено.'
                : 'В базе пока нет тестов.'}
            </p>
          ) : (
            filteredTests.map((test) => (
              <TestCard
                key={test.id}
                id={test.id}
                title={test.title || 'Без названия'}
                description={test.description || 'Описание отсутствует.'}
                questions={test.questionsCount}
                recommendationStatus={test.recommendationStatus}
                isOwnTest={
                  role === 'psychologist' &&
                  String(test.author_id) === String(user?.id)
                }
              />
            ))
          )}
        </div>
      )}
    </div>
  );
};

