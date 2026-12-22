
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export const ProtectedRoute = ({ allowedRoles }) => {
  const { isAuthenticated, isLoading, role } = useAuth();
  const location = useLocation();

  // Ждём, пока приложение восстановит сессию
  if (isLoading) {
    return (
      <div style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontFamily: 'var(--font-body)',
      }}>
        Загрузка...
      </div>
    );
  }

  // Пользователь не авторизован
  if (!isAuthenticated) {
    return (
      <Navigate
        to="/auth"
        state={{ from: location }}
        replace
      />
    );
  }

  // Проверяем разрешённую роль
  if (allowedRoles && !allowedRoles.includes(role)) {
    return (
      <Navigate
        to={role === 'psychologist' ? '/profile' : '/catalog'}
        replace
      />
    );
  }

  return <Outlet />;
};
