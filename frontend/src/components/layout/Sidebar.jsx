import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import styles from './Sidebar.module.css';

export const Sidebar = () => {
  const navigate = useNavigate();
  const { user, role, logout } = useAuth();

  const isPsychologist = role === 'psychologist';

  const clientMenu = [
    { path: '/profile', label: 'Профиль' },
    { path: '/catalog', label: 'Каталог тестов' },
    { path: '/recommended', label: 'Рекомендованные' },
    { path: '/history', label: 'История' },
  ];

  const psychMenu = [
    { path: '/profile', label: 'Профиль' },
    { path: '/my-tests', label: 'Мои тесты' },
    { path: '/constructor', label: 'Конструктор' },
    { path: '/catalog', label: 'Каталог тестов' },
  ];

  const menuItems = isPsychologist ? psychMenu : clientMenu;

  const handleLogout = () => {
    logout();
    navigate('/auth', { replace: true });
  };

  return (
    <aside className={styles.sidebar}>
      <div className={styles.brand}>
        <div className={styles.logoMark}>T</div>
        <h1 className={styles.logo}>Testoria</h1>
      </div>

      <p className={styles.menuCaption}>МЕНЮ</p>

      <nav className={styles.nav}>
        {menuItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              isActive
                ? `${styles.navLink} ${styles.active}`
                : styles.navLink
            }
          >
            <span className={styles.navIndicator} />
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className={styles.bottomSection}>
        <div className={styles.userCard}>
          <div className={styles.avatar}>
            {user?.full_name?.charAt(0)?.toUpperCase() || 'U'}
          </div>

          <div className={styles.userInfo}>
            <p className={styles.userName}>
              {user ? user.full_name : 'Загрузка...'}
            </p>
            <p className={styles.userRole}>
              {isPsychologist ? 'Психолог' : 'Клиент'}
            </p>
          </div>
        </div>

        <button
          onClick={handleLogout}
          className={styles.logoutBtn}
        >
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
            <polyline points="16 17 21 12 16 7" />
            <line x1="21" y1="12" x2="9" y2="12" />
          </svg>
          Выйти из аккаунта
        </button>
      </div>
    </aside>
  );
};

