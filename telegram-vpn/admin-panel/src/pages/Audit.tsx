import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { admin } from '../api';

interface AuditEntry {
  id: number;
  user_id: number | null;
  action: string;
  details: string | null;
  ip_address: string | null;
  created_at: string;
}

export default function AuditPage() {
  const { t } = useTranslation();
  const [logs, setLogs] = useState<AuditEntry[]>([]);

  useEffect(() => {
    admin.audit().then(setLogs).catch(console.error);
  }, []);

  return (
    <div>
      <h1 className="page-title">{t('audit')}</h1>
      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Time</th>
              <th>User</th>
              <th>Action</th>
              <th>Details</th>
              <th>IP</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((l) => (
              <tr key={l.id}>
                <td>{new Date(l.created_at).toLocaleString()}</td>
                <td>{l.user_id || '—'}</td>
                <td>{l.action}</td>
                <td>{l.details || '—'}</td>
                <td>{l.ip_address || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
