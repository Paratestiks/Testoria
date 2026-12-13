import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import styles from './RecommendedPage.module.css';

export const RecommendedPage = () => {
  return (
    <div>
      <h1 className={styles.title}>Рекомендованные тесты</h1>
      
      <Card>
        <div className={styles.list}>
          {/* Тест 1 */}
          <div className={styles.item}>
            <div>
              <p className={styles.testName}>Шкала тревожности</p>
              <p className={styles.testAuthor}>Рекомендовал: Петров И. О.</p>
            </div>
            <div className={styles.actions}>
              <Badge>Ожидает прохождения</Badge>
              <Button variant="primary" className={styles.smallBtn}>Пройти</Button>
            </div>
          </div>

          {/* Тест 2 */}
          <div className={styles.item}>
            <div>
              <p className={styles.testName}>Профиль выгорания</p>
              <p className={styles.testAuthor}>Рекомендовал: Смирнова Е.</p>
            </div>
            <div className={styles.actions}>
              <Badge>Ожидает прохождения</Badge>
              <Button variant="primary" className={styles.smallBtn}>Пройти</Button>
            </div>
          </div>
        </div>
      </Card>
    </div>
  );
};