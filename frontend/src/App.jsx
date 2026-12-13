import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';

import { Layout } from './components/layout/Layout';
import { LandingPage } from './pages/Landing/LandingPage';
import { AuthPage } from './pages/auth/AuthPage';
import { TestPassingPage } from './pages/TestPassing/TestPassingPage';

import { ProfilePage } from './pages/Profile/ProfilePage';
import { PsychologistProfilePage } from './pages/PsychologistProfile/PsychologistProfilePage';
import { CatalogPage } from './pages/Catalog/CatalogPage';
import { HistoryPage } from './pages/History/HistoryPage';
import { ReportPage } from './pages/Report/ReportPage';
import { ConstructorPage } from './pages/Constructor/ConstructorPage';
import { PsychologistsPage } from './pages/Psychologists/PsychologistsPage';
import { ClientDetailPage } from './pages/ClientDetail/ClientDetailPage';
import { MyTestsPage } from './pages/MyTests/MyTestsPage';
import { RecommendedPage } from './pages/Recommended/RecommendedPage';

// 1. Компонент, который решает, какой профиль показать по пути /profile
const ProfileRouter = () => {
  const role = localStorage.getItem('userRole');
  return role === 'psychologist' ? <PsychologistProfilePage /> : <ProfilePage />;
};

// 2. Защищенный роут для отчета (только для психолога)
const PsychologistRoute = ({ children }) => {
  const role = localStorage.getItem('userRole');
  // Если роль не психолог, перекидываем в каталог
  return role === 'psychologist' ? children : <Navigate to="/catalog" replace />;
};

function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* --- СТРАНИЦЫ БЕЗ МЕНЮ --- */}
        <Route path="/" element={<LandingPage />} />
        <Route path="/auth" element={<AuthPage />} />
        <Route path="/test/:id" element={<TestPassingPage />} />

        {/* --- СТРАНИЦЫ С МЕНЮ --- */}
        <Route element={<Layout />}>
          
          <Route path="/app" element={<Navigate to="/profile" replace />} />
          
          {/* Профиль (умный) */}
          <Route path="/profile" element={<ProfileRouter />} />
          
          {/* Общие страницы */}
          <Route path="/catalog" element={<CatalogPage />} />

          
          {/* Отчет доступен ТОЛЬКО психологу */}
          <Route 
            path="/report" 
            element={
              <PsychologistRoute>
                <ReportPage />
              </PsychologistRoute>
            } 
          />

          {/* История доступна только клиенту (психолога перекинет, если он введет вручную) */}
          <Route 
            path="/history" 
            element={
              localStorage.getItem('userRole') === 'psychologist' 
                ? <Navigate to="/profile" replace /> 
                : <HistoryPage />
            } 
          />
          
          {/* Заглушки для остальных меню */}
          <Route path="/recommended" element={<RecommendedPage />} />
          <Route path="/psychologists" element={<PsychologistsPage />} />
          <Route path="/clients/:id" element={<ClientDetailPage />} />
          <Route path="/my-tests" element={<MyTestsPage />} />
          <Route path="/constructor" element={<ConstructorPage />} />
        </Route>

        <Route path="*" element={<div style={{ padding: '40px', textAlign: 'center' }}><h1>404</h1><p>Страница не найдена</p></div>} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;