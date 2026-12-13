import { TestCard } from '../../components/cards/TestCard';
import styles from './CatalogPage.module.css';

// Это "фейковые" данные. Позже мы будем получать их с вашего Python-бэкенда.
const mockTests = [
  { id: 1, title: 'Шкала тревожности', description: 'Оценка уровня тревоги за последний месяц.', questions: 12, isPublic: true },
  { id: 2, title: 'Самооценка', description: 'Короткий опросник по шкале от 1 до 5.', questions: 20, isPublic: true },
  { id: 3, title: 'Профиль выгорания', description: 'Три шкалы: истощение, цинизм, эффективность.', questions: 15, isPublic: true },
  { id: 4, title: 'Уровень стресса', description: 'Быстрая проверка за 5 минут.', questions: 8, isPublic: true },
  { id: 5, title: 'Эмоциональный интеллект', description: 'Вопросы с выбором и развёрнутые ответы.', questions: 24, isPublic: true },
  { id: 6, title: 'Качество сна', description: 'Шкала оценки и свободный комментарий.', questions: 10, isPublic: true },
];

export const CatalogPage = () => {
  return (
    <div>
      {/* Шапка страницы: Заголовок и Поиск */}
      <div className={styles.pageHeader}>
        <h1 style={{ fontSize: '36px' }}>Каталог тестов</h1>
        
        {/* Поле поиска (пока просто верстка) */}
        <input 
          type="text" 
          placeholder="Поиск по названию" 
          className={styles.searchInput} 
        />
      </div>

      {/* Сетка карточек */}
      <div className={styles.grid}>
        {mockTests.map((test) => (
          <TestCard 
            key={test.id} 
            id={test.id}
            // Обязательный пропс key для списков в React
            title={test.title}
            description={test.description}
            questions={test.questions}
            isPublic={test.isPublic}
          />
        ))}
      </div>
    </div>
  );
};