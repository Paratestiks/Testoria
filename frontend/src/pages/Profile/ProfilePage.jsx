import { useNavigate } from 'react-router-dom'; // <-- Добавили хук
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';

export const ProfilePage = () => {
  const navigate = useNavigate(); // <-- Инициализировали навигацию

  return (
    <div>
      {/* Заголовок страницы */}
      <h1 style={{ fontSize: '36px', marginBottom: '32px' }}>Здравствуйте, Анна</h1>

      {/* Сетка для верхних двух карточек */}
      <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: '24px', marginBottom: '24px' }}>
        
        {/* Карточка: Мои психологи */}
        <Card>
          <h3 style={{ fontSize: '22px', marginBottom: '24px', fontFamily: 'var(--font-heading)' }}>Мои психологи</h3>
          
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border-color)', paddingBottom: '16px' }}>
              <div>
                <p style={{ fontSize: '16px', marginBottom: '4px' }}>Петров Игорь Олегович</p>
                <p style={{ fontSize: '14px', color: 'var(--text-muted)' }}>Привязан с 12 сентября</p>
              </div>
              <Button variant="secondary" style={{ padding: '8px 16px', fontSize: '14px' }}>Отвязаться</Button>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <p style={{ fontSize: '16px', marginBottom: '4px' }}>Смирнова Елена</p>
                <p style={{ fontSize: '14px', color: 'var(--text-muted)' }}>Привязана с 3 ноября</p>
              </div>
              <Button variant="secondary" style={{ padding: '8px 16px', fontSize: '14px' }}>Отвязаться</Button>
            </div>
          </div>
        </Card>

        {/* Карточка: Рекомендованные тесты */}
        <Card variant="blue">
          <h3 style={{ fontSize: '22px', marginBottom: '24px', fontFamily: 'var(--font-heading)' }}>Рекомендованные тесты</h3>
          
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid rgba(0,0,0,0.1)', paddingBottom: '16px' }}>
              <div>
                <p style={{ fontSize: '16px', marginBottom: '4px' }}>Шкала тревожности</p>
                <p style={{ fontSize: '14px', color: 'var(--text-main)', opacity: 0.7 }}>от Петрова И. О.</p>
              </div>
              <span style={{ fontSize: '14px' }}>Ожидает прохождения</span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <p style={{ fontSize: '16px', marginBottom: '4px' }}>Профиль выгорания</p>
                <p style={{ fontSize: '14px', color: 'var(--text-main)', opacity: 0.7 }}>от Смирновой Е.</p>
              </div>
              <span style={{ fontSize: '14px' }}>Ожидает прохождения</span>
            </div>
          </div>
        </Card>
      </div>

      {/* Нижняя карточка: История тестов */}
      <Card>
        <h3 style={{ fontSize: '22px', marginBottom: '24px', fontFamily: 'var(--font-heading)' }}>История тестов</h3>
        
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          
          {/* Тест 1 */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border-color)', paddingBottom: '16px' }}>
            <div>
              <p style={{ fontSize: '16px', marginBottom: '4px' }}>Самооценка</p>
              <p style={{ fontSize: '14px', color: 'var(--text-muted)' }}>4 декабря</p>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
              <Badge variant="success">Пройден</Badge>
              {/* Кнопка "Посмотреть" */}
              <Button 
                variant="secondary" 
                style={{ padding: '6px 16px', fontSize: '14px' }}
                onClick={() => navigate('/history')}
              >
                Посмотреть
              </Button>
            </div>
          </div>
          
          {/* Тест 2 */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <p style={{ fontSize: '16px', marginBottom: '4px' }}>Уровень стресса</p>
              <p style={{ fontSize: '14px', color: 'var(--text-muted)' }}>21 ноября</p>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
              <Badge variant="success">Пройден</Badge>
              {/* Кнопка "Посмотреть" */}
              <Button 
                variant="secondary" 
                style={{ padding: '6px 16px', fontSize: '14px' }}
                onClick={() => navigate('/history')}
              >
                Посмотреть
              </Button>
            </div>
          </div>

        </div>
      </Card>
    </div>
  );
};