import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import styles from './PsychologistsPage.module.css';

export const PsychologistsPage = () => {
  return (
    <div>
      <h1 className={styles.title}>Мои психологи</h1>
      
      <Card>
        <div className={styles.list}>
          {/* Психолог 1 */}
          <div className={styles.item}>
            <div>
              <p className={styles.name}>Петров Игорь Олегович</p>
              <p className={styles.date}>Привязан с 12 сентября</p>
            </div>
            <div className={styles.actions}>
              <Button variant="secondary" className={styles.smallBtn}>Написать</Button>
              <Button variant="secondary" className={styles.smallBtn}>Отвязаться</Button>
            </div>
          </div>

          {/* Психолог 2 */}
          <div className={styles.item}>
            <div>
              <p className={styles.name}>Смирнова Елена</p>
              <p className={styles.date}>Привязана с 3 ноября</p>
            </div>
            <div className={styles.actions}>
              <Button variant="secondary" className={styles.smallBtn}>Написать</Button>
              <Button variant="secondary" className={styles.smallBtn}>Отвязаться</Button>
            </div>
          </div>
        </div>
      </Card>
    </div>
  );
};