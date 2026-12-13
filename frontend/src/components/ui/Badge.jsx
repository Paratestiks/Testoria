import styles from './Badge.module.css';

export const Badge = ({ children, variant = 'default' }) => {
  return (
    <span className={`${styles.badge} ${styles[variant]}`}>
      {children}
    </span>
  );
};