import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { admin } from '../api';

interface Ticket {
  id: number;
  subject: string;
  message: string;
  status: string;
  admin_reply: string | null;
  created_at: string;
}

export default function SupportPage() {
  const { t } = useTranslation();
  const [tickets, setTickets] = useState<Ticket[]>([]);

  useEffect(() => {
    admin.support().then(setTickets).catch(console.error);
  }, []);

  return (
    <div>
      <h1 className="page-title">{t('support')}</h1>
      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Subject</th>
              <th>Message</th>
              <th>{t('status')}</th>
              <th>Date</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((tk) => (
              <tr key={tk.id}>
                <td>{tk.id}</td>
                <td>{tk.subject}</td>
                <td style={{ maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis' }}>{tk.message}</td>
                <td>
                  <span className={`badge ${tk.status === 'open' ? 'badge-warning' : 'badge-success'}`}>
                    {tk.status}
                  </span>
                </td>
                <td>{new Date(tk.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
