import { useState, useEffect, useRef } from 'react';
import { Button } from '../ui/Button';
import styles from './TelemetryPlayer.module.css';

// Фейковые события из вашего документа (TextInputEventBase)
const MOCK_EVENTS = [
  { id: 1, t_ms: 0, event_type: 'focus', pos: 0, value: '', count: 0 },
  { id: 2, t_ms: 2000, event_type: 'insert', pos: 0, value: 'П', count: 1 },
  { id: 3, t_ms: 2500, event_type: 'insert', pos: 1, value: 'р', count: 1 },
  { id: 4, t_ms: 3000, event_type: 'insert', pos: 2, value: 'о', count: 1 },
  { id: 5, t_ms: 3500, event_type: 'insert', pos: 3, value: 'г', count: 1 },
  { id: 6, t_ms: 4000, event_type: 'insert', pos: 4, value: 'у', count: 1 },
  { id: 7, t_ms: 4500, event_type: 'insert', pos: 5, value: 'л', count: 1 },
  { id: 8, t_ms: 5000, event_type: 'insert', pos: 6, value: 'к', count: 1 },
  { id: 9, t_ms: 5500, event_type: 'insert', pos: 7, value: 'и', count: 1 },
  { id: 10, t_ms: 8000, event_type: 'blur', pos: 8, value: '', count: 0 },
  // Клиент подумал, вернулся и стер всё
  { id: 11, t_ms: 12000, event_type: 'focus', pos: 8, value: '', count: 0 },
  { id: 12, t_ms: 12500, event_type: 'delete', pos: 0, value: '', count: 8 }, 
  // Написал заново
  { id: 13, t_ms: 14000, event_type: 'insert', pos: 0, value: 'Гулять', count: 6 },
  { id: 14, t_ms: 16000, event_type: 'blur', pos: 6, value: '', count: 0 }
];

export const TelemetryPlayer = () => {
  const [currentText, setCurrentText] = useState('');
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [eventIndex, setEventIndex] = useState(0);
  const timerRef = useRef(null);

  // Применение одного события к тексту
  const applyEvent = (text, event) => {
    switch (event.event_type) {
      case 'insert':
        return text.slice(0, event.pos) + event.value + text.slice(event.pos);
      case 'delete':
        return text.slice(0, event.pos) + text.slice(event.pos + event.count);
      case 'replace':
        return text.slice(0, event.pos) + event.value + text.slice(event.pos + event.count);
      default:
        return text; // focus/blur не меняют текст
    }
  };

  // Логика воспроизведения
  useEffect(() => {
    if (isPlaying && eventIndex < MOCK_EVENTS.length) {
      const currentEvent = MOCK_EVENTS[eventIndex];
      const nextEvent = MOCK_EVENTS[eventIndex + 1];
      
      // Применяем текущее событие
      setCurrentText(prev => applyEvent(prev, currentEvent));

      // Вычисляем задержку до следующего события (с учетом скорости)
      const delay = nextEvent ? (nextEvent.t_ms - currentEvent.t_ms) / speed : 1000;

      timerRef.current = setTimeout(() => {
        if (eventIndex + 1 < MOCK_EVENTS.length) {
          setEventIndex(prev => prev + 1);
        } else {
          setIsPlaying(false);
          setEventIndex(MOCK_EVENTS.length); // Дошли до конца
        }
      }, delay);
    }

    return () => clearTimeout(timerRef.current);
  }, [isPlaying, eventIndex, speed]);

  // Сброс плеера
  const handleReset = () => {
    setIsPlaying(false);
    setEventIndex(0);
    setCurrentText('');
  };

  // Пропуск до конца
  const handleSkipToEnd = () => {
    setIsPlaying(false);
    setEventIndex(MOCK_EVENTS.length);
    // Применяем все события разом
    let finalText = '';
    MOCK_EVENTS.forEach(e => { finalText = applyEvent(finalText, e); });
    setCurrentText(finalText);
  };

  return (
    <div className={styles.playerContainer}>
      <div className={styles.header}>
        <h4 className={styles.title}>История ввода (Проигрыватель)</h4>
        <div className={styles.speedControls}>
          {[1, 2, 4].map(s => (
            <button 
              key={s} 
              className={`${styles.speedBtn} ${speed === s ? styles.activeSpeed : ''}`}
              onClick={() => setSpeed(s)}
            >
              {s}x
            </button>
          ))}
        </div>
      </div>

      {/* Поле, где "печатается" текст */}
      <div className={styles.textDisplay}>
        {currentText || <span className={styles.placeholder}>Клиент еще ничего не ввел...</span>}
        <span className={styles.cursor}></span>
      </div>

      {/* Таймлайн и управление */}
      <div className={styles.controls}>
        <Button variant="secondary" onClick={handleReset} style={{ padding: '8px 16px' }}>
          Сброс
        </Button>
        
        <Button 
          variant="primary" 
          onClick={() => setIsPlaying(!isPlaying)}
          style={{ padding: '8px 24px', width: '120px' }}
        >
          {isPlaying ? 'Пауза' : 'Play'}
        </Button>

        <Button variant="secondary" onClick={handleSkipToEnd} style={{ padding: '8px 16px' }}>
          В конец
        </Button>
      </div>

      {/* Прогресс-бар (визуальный) */}
      <div className={styles.progressBarBg}>
        <div 
          className={styles.progressBarFill} 
          style={{ width: `${(eventIndex / MOCK_EVENTS.length) * 100}%` }}
        ></div>
      </div>
    </div>
  );
};