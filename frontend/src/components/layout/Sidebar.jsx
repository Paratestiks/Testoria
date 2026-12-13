import { NavLink, useNavigate } from 'react-router-dom';
import styles from './Sidebar.module.css';

export const Sidebar = () => {
  const navigate = useNavigate();
  
  // Получаем роль из памяти браузера (по умолчанию - клиент)
  const role = localStorage.getItem('userRole') || 'client';
  const isPsychologist = role === 'psychologist';

  // Меню для КЛИЕНТА (с Рекомендованными, без Отчетов)
  const clientMenu = [
    { path: '/profile', label: 'Профиль' },
    { path: '/catalog', label: 'Каталог тестов' },
    { path: '/recommended', label: 'Рекомендованные' },
    { path: '/history', label: 'История' },
    { path: '/psychologists', label: 'Мои психологи' },
  ];

  // Меню для ПСИХОЛОГА (без Клиентов, так как они в профиле)
  const psychMenu = [
    { path: '/profile', label: 'Профиль' },
    { path: '/my-tests', label: 'Мои тесты' },
    { path: '/constructor', label: 'Конструктор' },
    { path: '/catalog', label: 'Каталог тестов' },
  ];

  // Выбираем нужное меню в зависимости от роли
  const menuItems = isPsychologist ? psychMenu : clientMenu;

  // Функция выхода
  const handleLogout = () => {
    localStorage.removeItem('userRole'); // Очищаем роль
    navigate('/auth'); // Перекидываем на страницу входа
  };

  return (
    <aside className={styles.sidebar}>
      <h1 className={styles.logo}>Testoria</h1>
      
      {/* Навигация */}
      <nav className={styles.nav}>
        {menuItems.map((item) => (
          <NavLink 
            key={item.path} 
            to={item.path}
            className={({ isActive }) => 
              isActive ? `${styles.navLink} ${styles.active}` : styles.navLink
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      {/* Нижний блок: Карточка пользователя и кнопка выхода */}
      <div className={styles.bottomSection}>
        
        {/* Карточка пользователя */}
        <div className={styles.userCard}>
          {isPsychologist ? (
            <>
              <p className={styles.userName}>Петров И. О.</p>
              <p className={styles.userRole}>Психолог</p>
            </>
          ) : (
            <>
              <p className={styles.userName}>Иванова А. С.</p>
              <p className={styles.userRole}>Клиент</p>
            </>
          )}
        </div>
        
        {/* Кнопка выхода с иконкой */}
        <button onClick={handleLogout} className={styles.logoutBtn}>
          <svg 
            width="18" 
            height="18" 
            viewBox="0 0 24 24" 
            fill="none" 
            stroke="currentColor" 
            strokeWidth="2" 
            strokeLinecap="round" 
            strokeLinejoin="round" 
            style={{ marginRight: '8px' }}
          >
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path>
            <polyline points="16 17 21 12 16 7"></polyline>
            <line x1="21" y1="12" x2="9" y2="12"></line>
          </svg>
          Выйти
        </button>

      </div>
    </aside>
  );
};