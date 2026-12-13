import { useState } from 'react';
import { useNavigate } from 'react-router-dom'; // <--- 1. Добавили импорт
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { ButtonGroup } from '../../components/ui/ButtonGroup';
import styles from './ClientDetailPage.module.css';

export const ClientDetailPage = () => {
  const [tab, setTab] = useState('my');
  const navigate = useNavigate(); // <--- 2. Инициализировали навигацию

  return (
    <div>
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>Иванова Анна Сергеевна</h1>
        <Button variant="primary">Рекомендовать тест</Button>
      </div>

      <div className={styles.grid}>
        
        <div className={styles.leftCol}>
          <Card>
            <h3 className={styles.cardTitle}>Рекомендованные тесты</h3>
            <div className={styles.list}>
              <div className={styles.listItem}>
                <span>Шкала тревожности</span>
                <Badge>Ожидает прохождения</Badge>
              </div>
              <div className={styles.listItem} style={{ borderBottom: 'none' }}>
                <span>Самооценка</span>
                <Badge variant="success">Пройден</Badge>
              </div>
            </div>
          </Card>

          <Card>
            <h3 className={styles.cardTitle}>Результаты</h3>
            <div className={styles.list}>
              <div className={styles.listItem} style={{ borderBottom: 'none' }}>
                <div>
                  <p className={styles.itemTitle}>Самооценка</p>
                  <p className={styles.itemDate}>4 декабря</p>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                  <span style={{ fontWeight: 600 }}>42</span>
                  {/* 3. Добавили onClick на кнопку Отчёт */}
                  <Button 
                    variant="secondary" 
                    className={styles.smallBtn}
                    onClick={() => navigate('/report')} 
                  >
                    Отчёт
                  </Button>
                </div>
              </div>
            </div>
          </Card>
        </div>

        <div className={styles.rightCol}>
          <Card variant="blue">
            <h3 className={styles.cardTitle}>Рекомендовать тест</h3>
            
            <p className={styles.label}>Выберите тест</p>
            <select className={styles.select}>
              <option>Профиль выгорания</option>
              <option>Уровень стресса</option>
              <option>Эмоциональный интеллект</option>
            </select>

            <div style={{ marginTop: '16px' }}>
              <ButtonGroup 
                options={[
                  { value: 'my', label: 'Мои тесты' },
                  { value: 'catalog', label: 'Общий каталог' }
                ]}
                activeValue={tab}
                onChange={setTab}
              />
            </div>

            <div className={styles.selectList}>
              <div className={styles.selectItem}>Профиль выгорания · 15 вопросов</div>
              <div className={styles.selectItemActive}>Качество сна · 10 вопросов</div>
            </div>

            <Button variant="primary" style={{ width: '100%', marginTop: '16px' }}>
              Отправить клиенту
            </Button>
          </Card>
        </div>

      </div>
    </div>
  );
};