import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '../../components/ui/Button';
import styles from './TestPassingPage.module.css';

// Фейковые данные для одного вопроса
const mockQuestion = {
  title: 'Шкала тревожности',
  current: 3,
  total: 12,
  text: 'Как часто за последнюю неделю вы чувствовали напряжение?',
  options: ['Никогда', 'Иногда', 'Часто', 'Почти всегда']
};

export const TestPassingPage = () => {
  // Храним выбранный ответ
  const [selectedOption, setSelectedOption] = useState(null);
  const navigate = useNavigate();

  // Переход к следующему вопросу (пока просто перекидываем в профиль)
  const handleNext = () => {
    if (!selectedOption) {
      alert('Пожалуйста, выберите вариант ответа.');
      return;
    }
    // В будущем здесь будет логика перехода к следующему вопросу, а пока — в профиль
    navigate('/profile'); 
  };

  // Вычисляем процент прогресса (например, 3 из 12 = 25%)
  const progressPercent = (mockQuestion.current / mockQuestion.total) * 100;

  return (
    <div className={styles.container}>
      
      {/* Шапка с названием и прогрессом */}
      <div className={styles.header}>
        <h2 className={styles.title}>{mockQuestion.title}</h2>
        <span className={styles.counter}>Вопрос {mockQuestion.current} из {mockQuestion.total}</span>
      </div>
      
      {/* Полоска прогресса */}
      <div className={styles.progressBarBg}>
        <div className={styles.progressBarFill} style={{ width: `${progressPercent}%` }}></div>
      </div>

      {/* Белая карточка с вопросом */}
      <div className={styles.card}>
        <h3 className={styles.questionText}>{mockQuestion.text}</h3>
        
        <div className={styles.optionsList}>
          {mockQuestion.options.map((option, index) => (
            <button
              key={index}
              type="button"
              // Если этот вариант выбран, добавляем класс 'selected'
              className={`${styles.optionBtn} ${selectedOption === option ? styles.selected : ''}`}
              onClick={() => setSelectedOption(option)}
            >
              {option}
            </button>
          ))}
        </div>

        {/* Кнопки навигации */}
        <div className={styles.footer}>
          <Button variant="secondary" onClick={() => navigate(-1)}>Назад</Button>
          <Button variant="primary" onClick={handleNext}>Далее</Button>
        </div>
      </div>

      <p className={styles.hint}>На последнем вопросе кнопка «Далее» меняется на «Завершить тест»</p>
    </div>
  );
};