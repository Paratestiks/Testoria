import { useNavigate } from 'react-router-dom';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import styles from './MyTestsPage.module.css';

// Фейковые данные тестов, созданных психологом
const myMockTests = [
  { id: 1, title: 'Шкала тревожности', description: 'Оценка уровня тревоги за последний месяц.', questions: 12, isPublic: true },
  { id: 2, title: 'Профиль выгорания', description: 'Три шкалы: истощение, цинизм, эффективность.', questions: 15, isPublic: false },
  { id: 3, title: 'Тест на рефлексию', description: 'Специально для клиентов с тревожностью.', questions: 8, isPublic: true },
];

export const MyTestsPage = () => {
  const navigate = useNavigate();

  return (
    <div>
      {/* Шапка страницы */}
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>Мои тесты</h1>
        <Button variant="primary" onClick={() => navigate('/constructor')}>
          + Создать новый тест
        </Button>
      </div>

      {/* Сетка с тестами */}
      <div className={styles.grid}>
        {myMockTests.map((test) => (
          <Card key={test.id} className={styles.testCard}>
            <div className={styles.cardHeader}>
              {/* Плашка: Публичный или Приватный */}
              <Badge variant={test.isPublic ? 'default' : 'success'} style={{ backgroundColor: test.isPublic ? 'var(--bg-accent-blue)' : '#e0e0e0' }}>
                {test.isPublic ? 'Публичный' : 'Приватный'}
              </Badge>
              <span className={styles.questions}>{test.questions} вопросов</span>
            </div>
            
            <h3 className={styles.cardTitle}>{test.title}</h3>
            <p className={styles.cardDesc}>{test.description}</p>
            
            {/* Кнопки действий */}
            <div className={styles.actions}>
              <Button variant="secondary" className={styles.actionBtn} onClick={() => navigate('/constructor')}>
                Редактировать
              </Button>
              <Button variant="primary" className={styles.actionBtn}>
                Статистика
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
};