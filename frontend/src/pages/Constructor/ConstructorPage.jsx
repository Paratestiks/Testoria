import { useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { ButtonGroup } from '../../components/ui/ButtonGroup';
import styles from './ConstructorPage.module.css';

export const ConstructorPage = () => {
  const [visibility, setVisibility] = useState('public');
  
  // 1. Создаем состояние для списка вопросов
  const [questions, setQuestions] = useState([
    {
      id: 1,
      type: 'one', // 'one', 'multiple', 'text', 'scale'
      text: 'Как часто вы чувствуете напряжение?',
      options: [
        { text: 'Никогда', score: 0 },
        { text: 'Иногда', score: 1 },
        { text: 'Часто', score: 2 }
      ]
    }
  ]);

  // 2. Состояние для активного (выбранного) вопроса
  const [activeId, setActiveId] = useState(1);
  const activeQuestion = questions.find(q => q.id === activeId);

  // 3. Добавление нового вопроса
  const addQuestion = () => {
    const newId = questions.length > 0 ? Math.max(...questions.map(q => q.id)) + 1 : 1;
    const newQuestion = {
      id: newId,
      type: 'one',
      text: 'Новый вопрос...',
      options: [{ text: 'Вариант 1', score: 0 }]
    };
    setQuestions([...questions, newQuestion]);
    setActiveId(newId);
  };

  // 4. Изменение типа вопроса
  const changeQuestionType = (newType) => {
    setQuestions(questions.map(q => {
      if (q.id === activeId) {
        // Если переключились на текст, варианты ответов не нужны
        const newOptions = newType === 'text' ? [] : q.options;
        return { ...q, type: newType, options: newOptions };
      }
      return q;
    }));
  };

  // 5. Изменение текста вопроса
  const changeQuestionText = (newText) => {
    setQuestions(questions.map(q => 
      q.id === activeId ? { ...q, text: newText } : q
    ));
  };

  // 6. Изменение варианта ответа или балла
  const updateOption = (index, field, value) => {
    setQuestions(questions.map(q => {
      if (q.id === activeId) {
        const newOptions = [...q.options];
        newOptions[index][field] = value;
        return { ...q, options: newOptions };
      }
      return q;
    }));
  };

  // 7. Добавление нового варианта ответа
  const addOption = () => {
    setQuestions(questions.map(q => {
      if (q.id === activeId) {
        return { ...q, options: [...q.options, { text: 'Новый вариант', score: 0 }] };
      }
      return q;
    }));
  };

  return (
    <div>
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>Новый тест</h1>
        <div className={styles.headerActions}>
          <Button variant="secondary">Сохранить</Button>
          <Button variant="primary">Опубликовать</Button>
        </div>
      </div>

      <div className={styles.layoutGrid}>
        
        {/* ЛЕВАЯ КОЛОНКА */}
        <div className={styles.leftColumn}>
          <Card>
            <Input label="Название" id="test-name" defaultValue="Шкала тревожности" />
            
            <div className={styles.textareaWrapper}>
              <label htmlFor="instructions" className={styles.label}>Инструкция</label>
              <textarea id="instructions" className={styles.textarea} defaultValue="Отвечайте, не раздумывая долго."></textarea>
            </div>

            <div className={styles.visibilityBlock}>
              <p className={styles.label}>Видимость</p>
              <ButtonGroup 
                options={[{ value: 'public', label: 'Публичный' }, { value: 'private', label: 'Приватный' }]}
                activeValue={visibility}
                onChange={setVisibility}
              />
            </div>

            <p className={styles.label} style={{ marginTop: '24px', marginBottom: '12px' }}>Вопросы</p>
            
            <div className={styles.questionsList}>
              {/* Рендерим список вопросов */}
              {questions.map((q, index) => (
                <div 
                  key={q.id} 
                  className={`${styles.questionItem} ${activeId === q.id ? styles.active : ''}`}
                  onClick={() => setActiveId(q.id)}
                >
                  {index + 1}. {
                    q.type === 'one' ? 'Выбор одного' : 
                    q.type === 'multiple' ? 'Несколько' : 
                    q.type === 'text' ? 'Свободный ответ' : 'Шкала оценки'
                  }
                </div>
              ))}
            </div>

            <Button variant="secondary" className={styles.addBtn} onClick={addQuestion}>
              + Добавить вопрос
            </Button>
          </Card>
        </div>

        {/* ПРАВАЯ КОЛОНКА */}
        <div className={styles.rightColumn}>
          {activeQuestion && (
            <Card>
              <h3 className={styles.cardTitle}>Вопрос {activeQuestion.id}</h3>

              {/* Выбор типа вопроса */}
              <ButtonGroup 
                options={[
                  { value: 'one', label: 'Один вариант' },
                  { value: 'multiple', label: 'Несколько' },
                  { value: 'text', label: 'Текст' },
                  { value: 'scale', label: 'Шкала' }
                ]}
                activeValue={activeQuestion.type}
                onChange={changeQuestionType}
              />

              {/* Текст вопроса */}
              <div className={styles.inputWrapper}>
                <label className={styles.label}>Текст вопроса</label>
                <input 
                  type="text" 
                  value={activeQuestion.text} 
                  onChange={(e) => changeQuestionText(e.target.value)}
                  className={styles.optionInput} 
                />
              </div>

              {/* Если выбран тип "Текст", показываем поле для ответа */}
              {activeQuestion.type === 'text' && (
                <div className={styles.textareaWrapper} style={{ marginTop: '24px' }}>
                  <label className={styles.label}>Пример ответа клиента</label>
                  <textarea className={styles.textarea} placeholder="Клиент напишет свой ответ здесь..." disabled></textarea>
                </div>
              )}

              {/* Если выбран тип с вариантами, показываем их */}
              {(activeQuestion.type === 'one' || activeQuestion.type === 'multiple' || activeQuestion.type === 'scale') && (
                <div className={styles.optionsWrapper}>
                  {activeQuestion.options.map((opt, index) => (
                    <div key={index} className={styles.optionRow}>
                      <input 
                        type="text" 
                        value={opt.text} 
                        onChange={(e) => updateOption(index, 'text', e.target.value)}
                        className={styles.optionInput} 
                      />
                      <input 
                        type="number" 
                        value={opt.score} 
                        onChange={(e) => updateOption(index, 'score', e.target.value)}
                        className={styles.scoreInput} 
                      />
                    </div>
                  ))}
                  <Button variant="secondary" onClick={addOption} style={{ marginTop: '12px' }}>
                    + Добавить вариант
                  </Button>
                </div>
              )}

              {/* Интерпретация баллов (только если есть баллы) */}
              {activeQuestion.type !== 'text' && (
                <>
                  <h4 className={styles.subTitle}>Интерпретация баллов</h4>
                  <div className={styles.interpretationWrapper}>
                    <div className={styles.optionRow}>
                      <input type="text" defaultValue="0–10" className={styles.scoreInput} style={{ flex: '0 0 80px' }} />
                      <input type="text" defaultValue="Низкий уровень" className={styles.optionInput} />
                    </div>
                    <div className={styles.optionRow}>
                      <input type="text" defaultValue="11–20" className={styles.scoreInput} style={{ flex: '0 0 80px' }} />
                      <input type="text" defaultValue="Умеренный уровень" className={styles.optionInput} />
                    </div>
                  </div>
                </>
              )}
            </Card>
          )}
        </div>

      </div>
    </div>
  );
};