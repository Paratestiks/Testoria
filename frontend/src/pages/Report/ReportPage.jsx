import { Card } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { TelemetryPlayer } from '../../components/telemetry/TelemetryPlayer'; // <--- Импорт плеера
import styles from './ReportPage.module.css';

export const ReportPage = () => {
  return (
    <div>
      {/* Шапка страницы */}
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>Отчёт: Самооценка</h1>
        <Badge>Иванова А. С. · 4 декабря</Badge>
      </div>

      {/* Верхние три карточки с метриками */}
      <div className={styles.metricsGrid}>
        <Card variant="blue" className={styles.metricCard}>
          <p className={styles.metricLabel}>Итоговый балл</p>
          <p className={styles.metricValue}>42</p>
          <p className={styles.metricDesc}>Умеренно высокий уровень</p>
        </Card>

        <Card className={styles.metricCard}>
          <p className={styles.metricLabel}>Общее время</p>
          <p className={styles.metricValue}>6:40</p>
        </Card>

        <Card variant="green" className={styles.metricCard}>
          <p className={styles.metricLabel}>Возвратов назад</p>
          <p className={styles.metricValue}>3</p>
        </Card>
      </div>

      {/* Таблица с поведенческими метриками и Плеер */}
      <Card>
        <h3 className={styles.tableTitle}>Поведенческие метрики по вопросам</h3>
        
        <div className={styles.tableWrapper}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Вопрос</th>
                <th>Время</th>
                <th>Возврат</th>
                <th>Смена</th>
                <th>Ответ</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>1. Довольны ли вы собой?</td>
                <td>12 с</td>
                <td>Нет</td>
                <td>Нет</td>
                <td>Часто</td>
              </tr>
              <tr>
                <td>2. Оцените уверенность</td>
                <td>48 с</td>
                <td>Да, 2 раза</td>
                <td>Да</td>
                <td>3 → 4</td>
              </tr>
              <tr>
                <td>3. Что помогает восстановиться?</td>
                <td>1 мин 35 с</td>
                <td>Да, 1 раз</td>
                <td>Да</td>
                <td>Текст переписан</td>
              </tr>
            </tbody>
          </table>
        </div>

        {/* --- ВСТАВЛЕННЫЙ ПРОИГРЫВАТЕЛЬ --- */}
        <TelemetryPlayer />
        
        <p style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '12px', textAlign: 'center' }}>
          * В будущем здесь будет проигрываться история ввода именно для выбранного вопроса.
        </p>
        {/* --------------------------------- */}

      </Card>
    </div>
  );
};