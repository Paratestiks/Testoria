import styles from './Button.module.css';

export const Button = ({ children, variant = 'primary', className = '', ...props }) => {
  return (
    <button 
      className={`${styles.button} ${styles[variant]} ${className}`} 
      {...props}
    >
      {children}
    </button>
  );
};