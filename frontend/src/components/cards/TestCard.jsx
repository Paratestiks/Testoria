import { useNavigate } from 'react-router-dom';

import { Card } from '../ui/Card';
import { Button } from '../ui/Button';

import styles from './TestCard.module.css';

export const TestCard = ({
  title,
  description,
  questions,
  id,
  recommendationStatus,
  isOwnTest = false,
}) => {
  const navigate = useNavigate();

  const isAssigned = recommendationStatus === 'pending';
  const isCompleted = recommendationStatus === 'completed';

  return (
    <Card className={styles.testCard}>
      <div className={styles.header}>
        <span className={styles.questions}>
          {typeof questions === 'number'
            ? `${questions} вопросов`
            : 'Количество вопросов неизвестно'}
        </span>
      </div>

      <h3 className={styles.title}>{title}</h3>

      <p className={styles.description}>{description}</p>

      {isOwnTest ? (
        <Button
          variant="primary"
          className={styles.button}
          onClick={() => navigate('/my-tests')}
        >
          Перейти к моим тестам
        </Button>
      ) : isAssigned ? (
        <Button
          variant="primary"
          className={styles.button}
          onClick={() => navigate(`/test/${id}`)}
        >
          Пройти
        </Button>
      ) : (
        <Button
          variant="primary"
          className={styles.button}
          disabled
        >
          {isCompleted
            ? 'Уже пройден'
            : 'Доступен по рекомендации психолога'}
        </Button>
      )}
    </Card>
  );
};

