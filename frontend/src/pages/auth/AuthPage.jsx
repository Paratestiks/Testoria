
import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { ButtonGroup } from '../../components/ui/ButtonGroup';

import api from '../../api/axios';
import { useAuth } from '../../context/AuthContext';
import { setTokens, clearAuth } from '../../api/authStorage';
import { joinByReferral } from '../../api/links';

export const AuthPage = () => {
  const [authMode, setAuthMode] = useState('register');
  const [role, setRole] = useState('client');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  const [searchParams] = useSearchParams();
  const inviteToken = searchParams.get('invite_token') || '';

  const navigate = useNavigate();
  const { setUser } = useAuth();

  const handleSubmit = async (e) => {
    e.preventDefault();

    try {
      // Регистрация нового пользователя
      if (authMode === 'register') {
        await api.post('/users', {
          email,
          full_name: name,
          role: inviteToken ? 'client' : role,
          password,
        });
      }

      // Авторизация
      const response = await api.post('/auth/login', {
        email,
        password,
      });

      setTokens({
        access_token: response.data.access_token,
        refresh_token: response.data.refresh_token,
      });

      let referralError = '';

      // Создаём связь с психологом после авторизации
      if (inviteToken) {
        try {
          await joinByReferral(inviteToken);
        } catch (error) {
          console.error('Ошибка привязки к психологу:', error);

          const detail = error.response?.data?.detail;

          referralError = Array.isArray(detail)
            ? detail.map((item) => item.msg).join('\n')
            : detail || 'Не удалось привязаться к психологу.';
        }
      }

      // Получаем профиль авторизованного пользователя
      try {
        const me = await api.get('/users/me');

        setUser(me.data);
        navigate('/profile', { replace: true });

        if (referralError) {
          alert(
            `Вы вошли в аккаунт, но привязка к психологу не выполнена.\n\n${referralError}`
          );
        }
      } catch (error) {
        clearAuth();
        throw error;
      }
    } catch (error) {
      console.error('Детали ошибки:', error);

      let errMsg = 'Ошибка соединения.';

      if (error.response?.data?.detail) {
        if (Array.isArray(error.response.data.detail)) {
          errMsg = error.response.data.detail
            .map((err) => `${err.loc.join('.')}: ${err.msg}`)
            .join('\n');
        } else {
          errMsg = error.response.data.detail;
        }
      }

      alert(errMsg);
    }
  };

  return (
    <div style={{
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      minHeight: '100vh',
      padding: '20px',
    }}>
      <Card style={{
        width: '100%',
        maxWidth: '500px',
        padding: '40px',
      }}>
        <h2 style={{
          fontFamily: 'var(--font-heading)',
          fontSize: '28px',
          marginBottom: '32px',
        }}>
          Testoria
        </h2>

        <ButtonGroup
          options={[
            { value: 'register', label: 'Регистрация' },
            { value: 'login', label: 'Вход' },
          ]}
          activeValue={authMode}
          onChange={setAuthMode}
        />

        {inviteToken && authMode === 'register' && (
          <p style={{
            marginTop: '16px',
            marginBottom: '12px',
            fontSize: '14px',
            color: 'var(--text-muted)',
          }}>
            Вы регистрируетесь по приглашению психолога.
          </p>
        )}

        {authMode === 'register' && !inviteToken && (
          <>
            <p style={{
              marginBottom: '12px',
              fontSize: '14px',
              color: 'var(--text-muted)',
            }}>
              Я регистрируюсь как
            </p>

            <ButtonGroup
              options={[
                { value: 'client', label: 'Клиент' },
                { value: 'psychologist', label: 'Психолог' },
              ]}
              activeValue={role}
              onChange={setRole}
            />
          </>
        )}

        <form onSubmit={handleSubmit}>
          {authMode === 'register' && (
            <Input
              label="ФИО"
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          )}

          <Input
            label="E-mail"
            id="email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />

          <Input
            label="Пароль"
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />

          <Button
            type="submit"
            variant="primary"
            style={{
              width: '100%',
              marginTop: '16px',
              marginBottom: '12px',
            }}
          >
            {authMode === 'register' ? 'Создать аккаунт' : 'Войти'}
          </Button>

          {authMode === 'register' && (
            <Button
              type="button"
              variant="secondary"
              style={{ width: '100%' }}
              onClick={() => alert('Вход через Google пока в разработке')}
            >
              Продолжить через Google
            </Button>
          )}
        </form>
      </Card>
    </div>
  );
};
