
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../../api/axios';
import styles from './ConstructorPage.module.css';

const types = [
  ['single_choice', 'Один вариант'],
  ['multiple_choice', 'Несколько'],
  ['free_text', 'Текст'],
  ['scale', 'Шкала'],
];

const newQuestion = (id, type = 'single_choice') => ({
  id,
  type,
  prompt: '',
  options: [
    { text: '', points: 0 },
    { text: '', points: 1 },
  ],
  scaleMin: 1,
  scaleMax: 10,
  image: null,
  preview: '',
});

export const ConstructorPage = () => {
  const navigate = useNavigate();

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('Отвечайте, не раздумывая долго.');
  const [visibility, setVisibility] = useState('public');
  const [questions, setQuestions] = useState([newQuestion(1)]);
  const [active, setActive] = useState(1);
  const [interpretations, setInterpretations] = useState([
    { min: 0, max: 10, title: 'Низкий уровень', description: '' },
    { min: 11, max: 20, title: 'Умеренный уровень', description: '' },
  ]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const current = questions.find(q => q.id === active);

  const update = changes =>
    setQuestions(items =>
      items.map(q => q.id === active ? { ...q, ...changes } : q)
    );

  const addQuestion = () => {
    const id = Math.max(0, ...questions.map(q => q.id)) + 1;
    setQuestions(items => [...items, newQuestion(id)]);
    setActive(id);
  };

  const removeQuestion = () => {
    if (!current) return;
    if (current.preview) URL.revokeObjectURL(current.preview);

    const rest = questions.filter(q => q.id !== active);
    setQuestions(rest);
    setActive(rest[0]?.id ?? null);
  };

  const changeType = type => update({
    type,
    options: current.options.length ? current.options : [
      { text: '', points: 0 },
      { text: '', points: 1 },
    ],
  });

  const updateOption = (index, field, value) => {
    update({
      options: current.options.map((o, i) =>
        i === index ? { ...o, [field]: value } : o
      ),
    });
  };

  const addOption = () => update({
    options: [...current.options, { text: '', points: 0 }],
  });

  const removeOption = index => update({
    options: current.options.filter((_, i) => i !== index),
  });

  const addInterpretation = () => setInterpretations(items => [
    ...items,
    { min: 0, max: 0, title: '', description: '' },
  ]);

  const updateInterpretation = (index, field, value) => {
    setInterpretations(items => items.map((item, i) =>
      i === index ? { ...item, [field]: value } : item
    ));
  };

  const removeInterpretation = index =>
    setInterpretations(items => items.filter((_, i) => i !== index));

  const setImage = event => {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/') || file.size > 10 * 1024 * 1024) {
      setError('Выберите изображение размером не более 10 МБ.');
      event.target.value = '';
      return;
    }

    if (current.preview) URL.revokeObjectURL(current.preview);

    update({
      image: file,
      preview: URL.createObjectURL(file),
    });
    setError('');
    event.target.value = '';
  };

  const save = async () => {
    if (!title.trim()) return setError('Введите название теста.');
    if (!questions.length) return setError('Добавьте хотя бы один вопрос.');

    for (let i = 0; i < questions.length; i++) {
      const q = questions[i];

      if (!q.prompt.trim()) {
        return setError(`Заполните вопрос №${i + 1}.`);
      }

      if (['single_choice', 'multiple_choice'].includes(q.type)) {
        if (q.options.length < 2 || q.options.some(o => !o.text.trim())) {
          return setError(`Проверьте варианты ответа в вопросе №${i + 1}.`);
        }
      }

      if (q.type === 'scale' && Number(q.scaleMin) >= Number(q.scaleMax)) {
        return setError(`Проверьте границы шкалы в вопросе №${i + 1}.`);
      }
    }

    setLoading(true);
    setError('');

    try {
      const { data: test } = await api.post('/tests', {
        title: title.trim(),
        description: description.trim(),
      });

      for (let i = 0; i < questions.length; i++) {
        const q = questions[i];

        const payload = {
          test_id: test.id,
          position: i + 1,
          question_type: q.type,
          prompt: q.prompt.trim(),
          options: ['single_choice', 'multiple_choice'].includes(q.type)
            ? q.options.map((o, index) => ({
                text: o.text.trim(),
                points: Number(o.points) || 0,
                position: index + 1,
              }))
            : [],
        };

        if (q.type === 'scale') {
          payload.scale_min = Number(q.scaleMin);
          payload.scale_max = Number(q.scaleMax);
        }

        const { data: created } = await api.post(
          `/tests/${test.id}/questions`,
          payload
        );

        if (q.image) {
          const form = new FormData();
          form.append('file', q.image);

          await api.post(
            `/tests/questions/${created.id}/image`,
            form,
            {
              headers: {
                'Content-Type': 'multipart/form-data',
              },
            }
          );
        }
      }

      for (const item of interpretations) {
        if (!item.title.trim()) continue;

        await api.post(`/tests/${test.id}/interpretations`, {
          min_score: Number(item.min),
          max_score: Number(item.max),
          title: item.title.trim(),
          description: item.description.trim() || item.title.trim(),
        });
      }

      questions.forEach(q => {
        if (q.preview) URL.revokeObjectURL(q.preview);
      });

      navigate('/catalog');
    } catch (e) {
      console.error('Ошибка сохранения теста:', e);
      setError(e.response?.data?.detail || 'Не удалось сохранить тест.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <h1>Новый тест</h1>
        <div>
          <button
            className={styles.outlineButton}
            onClick={() => navigate(-1)}
            type="button"
          >
            Назад
          </button>
          <button
            className={styles.darkButton}
            onClick={save}
            disabled={loading}
            type="button"
          >
            {loading ? 'Сохранение…' : 'Сохранить'}
          </button>
        </div>
      </header>

      {error && <div className={styles.error}>{error}</div>}

      <div className={styles.layout}>
        <aside className={styles.sidebar}>
          <label className={styles.label}>Название</label>
          <input
            className={styles.input}
            value={title}
            onChange={e => setTitle(e.target.value)}
            placeholder="Название теста"
          />

          <label className={styles.label}>Инструкция</label>
          <textarea
            className={styles.textarea}
            value={description}
            onChange={e => setDescription(e.target.value)}
          />

          <label className={styles.label}>Видимость</label>
          <div className={styles.visibility}>
            {['public', 'private'].map(value => (
              <button
                key={value}
                className={visibility === value ? styles.selected : ''}
                onClick={() => setVisibility(value)}
                type="button"
              >
                {value === 'public' ? 'Публичный' : 'Приватный'}
              </button>
            ))}
          </div>

          <h2 className={styles.sideTitle}>Вопросы</h2>
          <div className={styles.questionList}>
            {questions.map((q, i) => (
              <button
                key={q.id}
                className={active === q.id ? styles.activeQuestion : ''}
                onClick={() => setActive(q.id)}
                type="button"
              >
                {i + 1}. {q.prompt || types.find(t => t[0] === q.type)?.[1]}
              </button>
            ))}
          </div>

          <button
            className={styles.addQuestion}
            onClick={addQuestion}
            type="button"
          >
            + Добавить вопрос
          </button>
        </aside>

        {current ? (
          <section className={styles.editor}>
            <div className={styles.editorTop}>
              <h2>Вопрос {questions.findIndex(q => q.id === active) + 1}</h2>
              <button
                className={styles.deleteButton}
                onClick={removeQuestion}
                type="button"
              >
                Удалить вопрос
              </button>
            </div>

            <div className={styles.types}>
              {types.map(([value, label]) => (
                <button
                  key={value}
                  className={current.type === value ? styles.typeActive : ''}
                  onClick={() => changeType(value)}
                  type="button"
                >
                  {label}
                </button>
              ))}
            </div>

            <label className={styles.label}>Текст вопроса</label>
            <textarea
              className={styles.questionInput}
              value={current.prompt}
              onChange={e => update({ prompt: e.target.value })}
              placeholder="Введите текст вопроса"
            />

            {['single_choice', 'multiple_choice'].includes(current.type) && (
              <div className={styles.options}>
                {current.options.map((option, i) => (
                  <div className={styles.option} key={i}>
                    <input
                      className={styles.input}
                      value={option.text}
                      onChange={e => updateOption(i, 'text', e.target.value)}
                      placeholder="Вариант ответа"
                    />
                    <input
                      className={styles.points}
                      type="number"
                      value={option.points}
                      onChange={e => updateOption(i, 'points', e.target.value)}
                      aria-label="Баллы"
                    />
                    <button
                      className={styles.removeOption}
                      onClick={() => removeOption(i)}
                      disabled={current.options.length <= 2}
                      type="button"
                    >
                      ×
                    </button>
                  </div>
                ))}

                <button
                  className={styles.addOption}
                  onClick={addOption}
                  type="button"
                >
                  + Добавить вариант
                </button>
              </div>
            )}

            {current.type === 'scale' && (
              <div className={styles.scale}>
                <label>
                  От
                  <input
                    className={styles.input}
                    type="number"
                    value={current.scaleMin}
                    onChange={e => update({ scaleMin: e.target.value })}
                  />
                </label>
                <label>
                  До
                  <input
                    className={styles.input}
                    type="number"
                    value={current.scaleMax}
                    onChange={e => update({ scaleMax: e.target.value })}
                  />
                </label>
              </div>
            )}

            <div className={styles.imageBlock}>
              <label className={styles.label}>Изображение к вопросу</label>

              {current.preview ? (
                <div className={styles.previewWrap}>
                  <img src={current.preview} alt="К вопросу" />
                  <button
                    className={styles.deleteButton}
                    onClick={() => {
                      URL.revokeObjectURL(current.preview);
                      update({ image: null, preview: '' });
                    }}
                    type="button"
                  >
                    Удалить изображение
                  </button>
                </div>
              ) : (
                <label className={styles.upload}>
                  + Добавить изображение
                  <input
                    type="file"
                    accept="image/*"
                    onChange={setImage}
                  />
                </label>
              )}
            </div>

            <div className={styles.interpretations}>
              <h2>Интерпретация баллов</h2>

              {interpretations.map((item, i) => (
                <div className={styles.interpretation} key={i}>
                  <input
                    className={styles.range}
                    type="number"
                    value={item.min}
                    onChange={e => updateInterpretation(i, 'min', e.target.value)}
                    aria-label="От баллов"
                  />
                  <span>—</span>
                  <input
                    className={styles.range}
                    type="number"
                    value={item.max}
                    onChange={e => updateInterpretation(i, 'max', e.target.value)}
                    aria-label="До баллов"
                  />
                  <input
                    className={styles.input}
                    value={item.title}
                    onChange={e => updateInterpretation(i, 'title', e.target.value)}
                    placeholder="Название уровня"
                  />
                  <button
                    className={styles.removeOption}
                    onClick={() => removeInterpretation(i)}
                    type="button"
                  >
                    ×
                  </button>
                </div>
              ))}

              <button
                className={styles.addOption}
                onClick={addInterpretation}
                type="button"
              >
                + Добавить интерпретацию
              </button>
            </div>
          </section>
        ) : (
          <section className={styles.editor}>
            <div className={styles.empty}>
              <h2>Вопросов пока нет</h2>
              <button
                className={styles.darkButton}
                onClick={addQuestion}
                type="button"
              >
                Добавить вопрос
              </button>
            </div>
          </section>
        )}
      </div>
    </main>
  );
};

