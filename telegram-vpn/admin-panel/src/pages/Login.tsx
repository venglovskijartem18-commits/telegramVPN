import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { auth } from '../api';

export default function Login({ onLogin }: { onLogin: (token: string) => void }) {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const data = await auth.login(email, password);
      onLogin(data.access_token);
    } catch {
      setError('Invalid credentials');
    }
  };

  return (
    <div className="login-page">
      <div className="card login-card">
        <h1>TelegramVPN</h1>
        <p>Admin Panel</p>
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label>{t('email')}</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="form-group">
            <label>{t('password')}</label>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>
          {error && <p style={{ color: 'var(--danger)', marginBottom: 12 }}>{error}</p>}
          <button type="submit" className="btn">{t('login')}</button>
        </form>
      </div>
    </div>
  );
}
