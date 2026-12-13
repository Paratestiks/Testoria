import { useState } from 'react';
import { useNavigate } from 'react-router-dom'; // <-- Добавили хук
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import styles from './PsychologistProfilePage.module.css';

const REFERRAL_LINK = 'https://evkalipt.app/r/pt-8f3k2a';

// Вынесли клиентов в массив для удобства
const mockClients = [
  { id: 1, name: 'Иванова Анна Сергеевна', lastTest: 'Самооценка' },
  { id: 2, name: 'Козлов Дмитрий', lastTest: 'Шкала тревожности' },
  { id: 3, name: 'Орлова Мария', lastTest: 'Тестов пока нет' },
];

export const PsychologistProfilePage = () => {
  const [isCopied, setIsCopied] = useState(false);
  const navigate = useNavigate(); // <-- Инициализировали навигацию

  const handleCopy = () => {
    navigator.clipboard.writeText(REFERRAL_LINK);
    setIsCopied(true);
    setTimeout(() => setIsCopied(false), 2000);
  };

  return (
    <div>
      <h1 className={styles.title}>Добро пожаловать!</h1>

      {/* Блок с реферальной ссылкой */}
      <Card variant="blue" className={styles.referralCard}>
        <h3 className={styles.cardTitle}>Реферальная ссылка</h3>
        
        <div className={styles.linkWrapper}>
          <input 
            type="text" 
            value={REFERRAL_LINK} 
            readOnly 
            className={styles.linkInput} 
          />
          <Button 
            variant="primary" 
            onClick={handleCopy}
            className={styles.copyBtn}
          >
            {isCopied ? 'Скопировано!' : 'Копировать'}
          </Button>
        </div>
        
        <p className={styles.hint}>
          Клиент, перешедший по ссылке, автоматически привязывается к вам.
        </p>
      </Card>

      {/* Блок с клиентами (теперь через map) */}
      <Card>
        <h3 className={styles.cardTitle}>Привязанные клиенты</h3>
        
        <div className={styles.clientsList}>
          {mockClients.map((client) => (
            <div key={client.id} className={styles.clientItem}>
              <div>
                <p className={styles.clientName}>{client.name}</p>
                <p className={styles.lastTest}>Последний тест: {client.lastTest}</p>
              </div>
              
              {/* Вот здесь добавляем onClick с переходом на карточку */}
              <Button 
                variant="secondary" 
                className={styles.openBtn}
                onClick={() => navigate(`/clients/${client.id}`)}
              >
                Открыть
              </Button>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};