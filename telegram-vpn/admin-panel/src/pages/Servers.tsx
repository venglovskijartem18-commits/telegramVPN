import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { admin } from '../api';

interface Server {
  id: number;
  name: string;
  country: string;
  city: string;
  status: string;
  current_clients: number;
  max_clients: number;
  latency_ms: number;
}

export default function ServersPage() {
  const { t } = useTranslation();
  const [servers, setServers] = useState<Server[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: '', country: 'UA', city: '', hostname: '', ip_address: '', wg_public_key: '' });

  const load = () => admin.servers().then(setServers).catch(console.error);
  useEffect(() => { load(); }, []);

  const handleCreate = async () => {
    await admin.createServer(form);
    setShowForm(false);
    load();
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <h1 className="page-title" style={{ marginBottom: 0 }}>{t('servers')}</h1>
        <button className="btn" onClick={() => setShowForm(!showForm)}>{t('addServer')}</button>
      </div>

      {showForm && (
        <div className="card" style={{ marginBottom: 24 }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {(['name', 'country', 'city', 'hostname', 'ip_address', 'wg_public_key'] as const).map((field) => (
              <div key={field} className="form-group">
                <label>{t(field as 'name') || field}</label>
                <input value={form[field]} onChange={(e) => setForm({ ...form, [field]: e.target.value })} />
              </div>
            ))}
          </div>
          <div style={{ marginTop: 16, display: 'flex', gap: 8 }}>
            <button className="btn" onClick={handleCreate}>{t('save')}</button>
            <button className="btn btn-outline" onClick={() => setShowForm(false)}>{t('cancel')}</button>
          </div>
        </div>
      )}

      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>{t('name')}</th>
              <th>{t('country')}</th>
              <th>{t('city')}</th>
              <th>{t('status')}</th>
              <th>Clients</th>
              <th>Ping</th>
            </tr>
          </thead>
          <tbody>
            {servers.map((s) => (
              <tr key={s.id}>
                <td>{s.name}</td>
                <td>{s.country}</td>
                <td>{s.city}</td>
                <td>
                  <span className={`badge ${s.status === 'online' ? 'badge-success' : 'badge-danger'}`}>
                    {s.status}
                  </span>
                </td>
                <td>{s.current_clients}/{s.max_clients}</td>
                <td>{s.latency_ms.toFixed(0)} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
