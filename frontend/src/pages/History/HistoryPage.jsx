import { Card } from '../../components/ui/Card';
import styles from './HistoryPage.module.css';

// Фейковые данные истории прохождений
const mockHistory = [
  {
    id: 1,
    testName: 'Самооценка',
    date: '4 декабря',
    answers: [
      { question: 'Как часто вы довольны собой?', answer: 'Часто' },
      { question: 'Оцените уверенность', answer: '4 из 5' },
      { question: 'Что помогает вам восстановиться?', answer: 'Прогулки и разговоры с близкими' },
    ],
  },
  {
    id: 2,
    testName: 'Уровень стресса',
    date: '21 ноября',
    answers: [
      { question: 'Как часто вы чувствуете напряжение?', answer: 'Иногда' },
      { question: 'Трудно ли вам расслабиться после работы?', answer: 'Да, часто' },
    ],
  },
];

export const HistoryPage = () => {
  return (
    <div>
      <h1 className={styles.title}>История прохождений</h1>

      <div className={styles.list}>
        {mockHistory.map((test) => (
          <Card key={test.id} className={styles.card}>
            {/* Шапка карточки: Название теста и дата */}
            <div className={styles.cardHeader}>
              <h2 className={styles.testName}>{test.testName}</h2>
              <span className={styles.date}>Пройден {test.date}</span>
            </div>

            {/* Список вопросов и ответов */}
            <div className={styles.answers}>
              {test.answers.map((item, index) => (
                <div key={index} className={styles.answerRow}>
                  <p className={styles.question}>{item.question}</p>
                  <p className={styles.answer}>{item.answer}</p>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
};