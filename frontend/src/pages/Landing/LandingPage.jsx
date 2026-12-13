import { Link } from 'react-router-dom';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';

export const LandingPage = () => {
  return (
    <div style={{ padding: '40px', maxWidth: '1200px', margin: '0 auto' }}>
      
      {/* Шапка */}
      <header style={{ 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center', 
        marginBottom: '40px' 
      }}>
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '24px', fontWeight: 400 }}>
          Testoria
        </h2>
        <div style={{ display: 'flex', gap: '16px' }}>
          <Link to="/auth">
            <Button variant="secondary">Войти</Button>
          </Link>
          <Link to="/auth">
            <Button variant="primary">Регистрация</Button>
          </Link>
        </div>
      </header>

      {/* Основной контент (две колонки) */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px' }}>
        
        {/* Левая колонка */}
        <Card>
          <h1 style={{ 
            fontSize: '42px', 
            marginBottom: '24px', 
            lineHeight: '1.2',
            fontFamily: 'var(--font-heading)'
          }}>
            Психологические тесты с вниманием к деталям
          </h1>
          <p style={{ 
            marginBottom: '32px', 
            lineHeight: '1.5', 
            color: 'var(--text-muted)',
            fontSize: '16px'
          }}>
            Проходите тесты, которые рекомендует ваш психолог, и храните результаты в одном месте. Психологи создают тесты и видят не только ответы, но и ход размышлений.
          </p>
          <div style={{ display: 'flex', gap: '16px' }}>
            <Button variant="primary">Начать</Button>
            <Button variant="secondary">Каталог тестов</Button>
          </div>
        </Card>

        {/* Правая колонка (голубая) */}
        <Card variant="blue">
          <p style={{ marginBottom: '8px', fontSize: '14px' }}>Вопрос 3 из 12</p>
          
          {/* Полоска прогресса */}
          <div style={{ 
            height: '6px', 
            background: 'rgba(255,255,255,0.4)', 
            borderRadius: '3px', 
            marginBottom: '24px' 
          }}>
            <div style={{ 
              height: '100%', 
              width: '25%', 
              background: 'var(--bg-accent-green)', 
              borderRadius: '3px' 
            }}></div>
          </div>
          
          <h3 style={{ 
            fontSize: '24px', 
            marginBottom: '24px',
            fontFamily: 'var(--font-heading)'
          }}>
            Как часто за последнюю неделю вы чувствовали усталость?
          </h3>
          
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <div style={{ 
              background: '#fff', 
              padding: '16px', 
              borderRadius: '12px', 
              cursor: 'pointer' 
            }}>
              Почти никогда
            </div>
            <div style={{ 
              background: 'transparent', 
              border: '1px solid var(--text-main)', 
              padding: '16px', 
              borderRadius: '12px', 
              cursor: 'pointer' 
            }}>
              Иногда
            </div>
            <div style={{ 
              background: '#fff', 
              padding: '16px', 
              borderRadius: '12px', 
              cursor: 'pointer' 
            }}>
              Часто
            </div>
          </div>
        </Card>

      </div>
    </div>
  );
};