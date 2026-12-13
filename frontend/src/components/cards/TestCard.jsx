import { useNavigate } from 'react-router-dom'; // <--- Импортируем хук
import { Card } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import styles from './TestCard.module.css';

export const TestCard = ({ title, description, questions, isPublic, id }) => {
  const navigate = useNavigate(); // <--- Создаем функцию навигации

  return (
    <Card className={styles.testCard}>
      <div className={styles.header}>
        {isPublic && <Badge>Публичный</Badge>}
        <span className={styles.questions}>{questions} вопросов</span>
      </div>
      
      <h3 className={styles.title}>{title}</h3>
      <p className={styles.description}>{description}</p>
      
      {/* Теперь клик по кнопке вызывает переход */}
      <Button 
        variant="primary" 
        className={styles.button}
        onClick={() => navigate(`/test/${id}`)}
      >
        Пройти
      </Button>
    </Card>
  );
};