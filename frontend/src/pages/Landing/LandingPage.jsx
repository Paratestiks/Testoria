import { useNavigate } from 'react-router-dom';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import styles from './LandingPage.module.css';

export const LandingPage = () => {
  const navigate = useNavigate();

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h2 className={styles.logo}>Testoria</h2>

        <div className={styles.headerActions}>
          <Button variant="secondary" onClick={() => navigate('/auth')}>
            Войти
          </Button>
          <Button variant="primary" onClick={() => navigate('/auth')}>
            Регистрация
          </Button>
        </div>
      </header>

      <main>
        <section className={styles.hero}>
          <div className={styles.intro}>
            <span className={styles.label}>
              ПЛАТФОРМА ПСИХОЛОГИЧЕСКОГО ТЕСТИРОВАНИЯ
            </span>

            <h1>
              Познавайте себя
              <span> шаг за шагом</span>
            </h1>

            <p>
              Проходите психологические тесты, сохраняйте результаты
              и взаимодействуйте со своим психологом в одном месте.
            </p>

            <div className={styles.actions}>
              <Button variant="primary" onClick={() => navigate('/auth')}>
                Начать
              </Button>

          
            </div>
          </div>

          <Card className={styles.preview}>
            <div className={styles.previewHeader}>
              <span>Пример тестирования</span>
              <span>03 / 12</span>
            </div>

            <div className={styles.progress}>
              <div />
            </div>

            <h3>
              Как часто за последнюю неделю вы чувствовали усталость?
            </h3>

            <div className={styles.answers}>
              <div>Почти никогда</div>
              <div className={styles.selected}>Иногда <span>✓</span></div>
              <div>Часто</div>
            </div>

            <p className={styles.previewNote}>
              Пример вопроса из психологического теста
            </p>
          </Card>
        </section>

        <section className={styles.benefits}>
          <div>
            <span>✦</span>
            Тесты в одном месте
          </div>
          <div>
            <span>◷</span>
            История результатов
          </div>
          <div>
            <span>♡</span>
            Работа с психологом
          </div>
        </section>
      </main>
    </div>
  );
};

