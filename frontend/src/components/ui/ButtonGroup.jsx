import styles from './ButtonGroup.module.css';

export const ButtonGroup = ({ options, activeValue, onChange }) => {
  return (
    <div className={styles.group}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={`${styles.button} ${activeValue === option.value ? styles.active : ''}`}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
};