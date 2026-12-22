import { useEffect, useState } from 'react';
import { Button } from '../ui/Button';
import api from '../../api/axios';
import styles from './TelemetryPlayer.module.css';

const applyEvent = (text, event) => {
  if (event.event_type === 'insert')
    return text.slice(0, event.pos) + (event.value || '') + text.slice(event.pos);

  if (event.event_type === 'delete')
    return text.slice(0, event.pos) + text.slice(event.pos + event.count);

  if (event.event_type === 'replace')
    return text.slice(0, event.pos) + (event.value || '') + text.slice(event.pos + event.count);

  return text;
};

export const TelemetryPlayer = ({ questionId, clientId }) => {
  const [events, setEvents] = useState([]);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setPlaying(false);
    setIndex(0);
    setError('');

    api.get(`/telemetry/questions/${questionId}/clients/${clientId}/events`)
      .then(({ data }) => {
        if (active) setEvents([...data].sort((a, b) => a.t_ms - b.t_ms || a.id - b.id));
      })
      .catch(err => {
        if (active) setError(err.response?.data?.detail || 'Не удалось загрузить историю ввода.');
      })
      .finally(() => { if (active) setLoading(false); });

    return () => { active = false; };
  }, [questionId, clientId]);

  useEffect(() => {
    if (!playing || index >= events.length) {
      if (index >= events.length) setPlaying(false);
      return;
    }

    const previousTime = index ? events[index - 1].t_ms : 0;
    const delay = Math.max(80, (events[index].t_ms - previousTime) / speed);
    const timer = setTimeout(() => setIndex(i => i + 1), delay);
    return () => clearTimeout(timer);
  }, [playing, index, events, speed]);

  const text = events.slice(0, index).reduce(applyEvent, '');
  const currentEvent = events[index - 1];

  if (loading) return <div className={styles.player}>Загружаем историю ввода...</div>;
  if (error) return <div className={styles.playerError}>{error}</div>;

  if (!events.length) return (
    <div className={styles.player}>
      <h3>История ввода</h3>
      <p>Для этого вопроса история действий не сохранилась.</p>
    </div>
  );

  return (
    <div className={styles.player}>
      <div className={styles.header}>
        <h3>История ввода</h3>
        <div className={styles.speeds}>
          {[1, 2, 4].map(value => (
            <button key={value} className={speed === value ? styles.activeSpeed : ''}
              onClick={() => setSpeed(value)}>{value}x</button>
          ))}
        </div>
      </div>

      <div className={styles.textDisplay}>
        {text || <span className={styles.placeholder}>Клиент ещё ничего не ввёл...</span>}
        {playing && <span className={styles.cursor} />}
      </div>

      <div className={styles.eventInfo}>
        {currentEvent
          ? `${currentEvent.event_type} · ${(currentEvent.t_ms / 1000).toFixed(1)} сек.`
          : 'Начало прохождения'}
      </div>

      <input className={styles.timeline} type="range" min="0" max={events.length}
        value={index} onChange={e => { setPlaying(false); setIndex(Number(e.target.value)); }} />

      <div className={styles.controls}>
        <Button variant="secondary" onClick={() => { setPlaying(false); setIndex(0); }}>В начало</Button>
        <Button onClick={() => {
          if (index >= events.length) setIndex(0);
          setPlaying(!playing);
        }}>{playing ? 'Пауза' : 'Воспроизвести'}</Button>
        <Button variant="secondary" onClick={() => {
          setPlaying(false); setIndex(events.length);
        }}>В конец</Button>
      </div>

      <div className={styles.eventCount}>{index} / {events.length} событий</div>
    </div>
  );
};

