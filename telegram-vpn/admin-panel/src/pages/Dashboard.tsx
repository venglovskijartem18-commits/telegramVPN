import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { admin } from '../api';

interface Stats {
  total_users: number;
  active_subscriptions: number;
  total_revenue: number;
  online_servers: number;
  total_devices: number;
  new_users_today: number;
}

export default function Dashboard() {
  const { t } = useTranslation();
  const [stats, setStats] = useState<Stats | null>(null);

  useEffect(() => {
    admin.stats().then(setStats).catch(console.error);
  }, []);

  const cards = stats ? [
    { label: t('totalUsers'), value: stats.total_users },
    { label: t('activeSubs'), value: stats.active_subscriptions },
    { label: t('revenue'), value: `${(stats.total_revenue / 100).toFixed(0)} ₴` },
    { label: t('onlineServers'), value: stats.online_servers },
    { label: t('devices'), value: stats.total_devices },
    { label: t('newToday'), value: stats.new_users_today },
  ] : [];

  return (
    <div>
      <h1 className="page-title">{t('dashboard')}</h1>
      <div className="stats-grid">
        {cards.map((c) => (
          <div key={c.label} className="stat-card">
            <div className="stat-value">{c.value}</div>
            <div className="stat-label">{c.label}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
