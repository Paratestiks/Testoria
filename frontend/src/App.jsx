
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';

import { AuthProvider, useAuth } from './context/AuthContext';

import { Layout } from './components/layout/Layout';
import { ProtectedRoute } from './components/ProtectedRoute';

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

const ProfileRouter = () => {
  const { role } = useAuth();

  return role === 'psychologist'
    ? <PsychologistProfilePage />
    : <ProfilePage />;
};

const AppRoutes = () => {
  return (
    <Routes>
      {/* Публичные страницы */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/auth" element={<AuthPage />} />

      {/* Страницы для авторизованных пользователей */}
      <Route element={<ProtectedRoute />}>
        
        {/* Клиентские страницы */}
        <Route element={<ProtectedRoute allowedRoles={['client']} />}>
          <Route path="/test/:id" element={<TestPassingPage />} />
        </Route>

        {/* Общая часть приложения */}
        <Route element={<Layout />}>
          <Route path="/app" element={<Navigate to="/profile" replace />} />
          <Route path="/profile" element={<ProfileRouter />} />
          <Route path="/catalog" element={<CatalogPage />} />

          {/* Разделы клиента */}
          <Route element={<ProtectedRoute allowedRoles={['client']} />}>
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/recommended" element={<RecommendedPage />} />
            <Route path="/psychologists" element={<PsychologistsPage />} />
          </Route>

          {/* Разделы психолога */}
          <Route element={<ProtectedRoute allowedRoles={['psychologist']} />}>
            <Route
              path="/report/:clientId/:testId"
              element={<ReportPage />}
            />

            <Route path="/clients/:id" element={<ClientDetailPage />} />
            <Route path="/my-tests" element={<MyTestsPage />} />
            <Route path="/constructor" element={<ConstructorPage />} />
          </Route>
        </Route>
      </Route>

      {/* Страница 404 */}
      <Route
        path="*"
        element={
          <div style={{
            padding: '40px',
            textAlign: 'center',
          }}>
            <h1>404</h1>
            <p>Страница не найдена</p>
          </div>
        }
      />
    </Routes>
  );
};

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
