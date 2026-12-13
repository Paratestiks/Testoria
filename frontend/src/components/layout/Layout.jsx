import { Outlet } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import styles from './Layout.module.css';

export const Layout = () => {
  return (
    <div className={styles.appWrapper}>
      <Sidebar />
      <main className={styles.mainContent}>
        {/* Сюда будут подставляться разные страницы (Profile, Catalog и т.д.) */}
        <Outlet /> 
      </main>
    </div>
  );
};