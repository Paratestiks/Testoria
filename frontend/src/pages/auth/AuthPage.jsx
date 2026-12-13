import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { ButtonGroup } from '../../components/ui/ButtonGroup';

export const AuthPage = () => {
  const [authMode, setAuthMode] = useState('register'); 
  const [role, setRole] = useState('client'); 
  
  const navigate = useNavigate(); 

  const handleSubmit = (e) => {
    e.preventDefault(); 
    
    // 1. Сохраняем роль в память браузера (localStorage)
    // Если пользователь на вкладке "Вход", мы берем ту роль, которая выбрана в переключателе
    localStorage.setItem('userRole', role); 
    
    // 2. Переходим на страницу профиля. 
    // Роутер сам поймет, какую страницу показать (клиента или психолога) 
    // благодаря компоненту ProfileRouter, который мы сделали в App.jsx.
    navigate('/profile'); 
  };

  return (
    <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh', padding: '20px' }}>
      
      <Card style={{ width: '100%', maxWidth: '500px', padding: '40px' }}>
        
        <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: '28px', marginBottom: '32px' }}>Testoria</h2>

        <ButtonGroup 
          options={[
            { value: 'register', label: 'Регистрация' },
            { value: 'login', label: 'Вход' }
          ]}
          activeValue={authMode}
          onChange={setAuthMode}
        />

        {authMode === 'register' && (
          <>
            <p style={{ marginBottom: '12px', fontSize: '14px', color: 'var(--text-muted)' }}>Я регистрируюсь как</p>
            
            <ButtonGroup 
              options={[
                { value: 'client', label: 'Клиент' },
                { value: 'psychologist', label: 'Психолог' }
              ]}
              activeValue={role}
              onChange={setRole}
            />

            <form onSubmit={handleSubmit}>
              <Input label="ФИО" id="name" placeholder="Иванова Анна Сергеевна" />
              <Input label="E-mail" id="email" type="email" placeholder="anna@example.com" />
              <Input label="Пароль" id="password" type="password" placeholder="••••••••" />
              
              <Button type="submit" variant="primary" style={{ width: '100%', marginTop: '16px', marginBottom: '12px' }}>
                Создать аккаунт
              </Button>
              
              <Button type="button" variant="secondary" style={{ width: '100%' }}>
                Продолжить через Google
              </Button>
            </form>
          </>
        )}

        {authMode === 'login' && (
          <>
            {/* Для входа тоже полезно выбрать роль, чтобы знать, куда перекидывать */}
            <p style={{ marginBottom: '12px', fontSize: '14px', color: 'var(--text-muted)' }}>Я вхожу как</p>
            <ButtonGroup 
              options={[
                { value: 'client', label: 'Клиент' },
                { value: 'psychologist', label: 'Психолог' }
              ]}
              activeValue={role}
              onChange={setRole}
            />
            <form onSubmit={handleSubmit}>
              <Input label="E-mail" id="login-email" type="email" placeholder="anna@example.com" />
              <Input label="Пароль" id="login-password" type="password" placeholder="••••••••" />
              <Button type="submit" variant="primary" style={{ width: '100%', marginTop: '16px' }}>
                Войти
              </Button>
            </form>
          </>
        )}

      </Card>
    </div>
  );
};