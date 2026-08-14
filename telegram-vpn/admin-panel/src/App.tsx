import { useEffect, useState } from 'react';
import { Routes, Route, Navigate, Link, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  LayoutDashboard, Users, Server, CreditCard,
  Headphones, FileText, Tag, LogOut,
} from 'lucide-react';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import UsersPage from './pages/Users';
import ServersPage from './pages/Servers';
import AuditPage from './pages/Audit';
import SupportPage from './pages/Support';

function LangSwitch() {
  const { i18n } = useTranslation();
  return (
    <div className="lang-switch">
      <button className={i18n.language === 'uk' ? 'active' : ''} onClick={() => i18n.changeLanguage('uk')}>UA</button>
      <button className={i18n.language === 'en' ? 'active' : ''} onClick={() => i18n.changeLanguage('en')}>EN</button>
    </div>
  );
}

function Sidebar({ onLogout }: { onLogout: () => void }) {
  const { t } = useTranslation();
  const location = useLocation();

  const links = [
    { to: '/', icon: LayoutDashboard, label: t('dashboard') },
    { to: '/users', icon: Users, label: t('users') },
    { to: '/servers', icon: Server, label: t('servers') },
    { to: '/support', icon: Headphones, label: t('support') },
    { to: '/audit', icon: FileText, label: t('audit') },
  ];

  return (
    <aside className="sidebar">
      <div className="sidebar-logo">TelegramVPN</div>
      {links.map(({ to, icon: Icon, label }) => (
        <Link key={to} to={to} className={`sidebar-link ${location.pathname === to ? 'active' : ''}`}>
          <Icon size={20} />
          {label}
        </Link>
      ))}
      <button className="sidebar-link" onClick={onLogout} style={{ marginTop: 'auto', background: 'none', border: 'none' }}>
        <LogOut size={20} />
        {t('logout')}
      </button>
    </aside>
  );
}

export default function App() {
  const [token, setToken] = useState(localStorage.getItem('token'));

  const handleLogin = (accessToken: string) => {
    localStorage.setItem('token', accessToken);
    setToken(accessToken);
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    setToken(null);
  };

  if (!token) {
    return (
      <>
        <LangSwitch />
        <Login onLogin={handleLogin} />
      </>
    );
  }

  return (
    <>
      <LangSwitch />
      <div className="layout">
        <Sidebar onLogout={handleLogout} />
        <main className="main">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/users" element={<UsersPage />} />
            <Route path="/servers" element={<ServersPage />} />
            <Route path="/support" element={<SupportPage />} />
            <Route path="/audit" element={<AuditPage />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </main>
      </div>
    </>
  );
}
