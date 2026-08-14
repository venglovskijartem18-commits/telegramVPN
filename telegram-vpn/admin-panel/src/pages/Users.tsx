import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { admin } from '../api';

interface User {
  id: number;
  telegram_id: number | null;
  username: string | null;
  email: string | null;
  is_active: boolean;
  is_blocked: boolean;
  created_at: string;
}

export default function UsersPage() {
  const { t } = useTranslation();
  const [users, setUsers] = useState<User[]>([]);

  const load = () => admin.users().then(setUsers).catch(console.error);
  useEffect(() => { load(); }, []);

  const toggleBlock = async (user: User) => {
    if (user.is_blocked) await admin.unblockUser(user.id);
    else await admin.blockUser(user.id);
    load();
  };

  return (
    <div>
      <h1 className="page-title">{t('users')}</h1>
      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Telegram</th>
              <th>Email</th>
              <th>{t('status')}</th>
              <th>{t('actions')}</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>{u.id}</td>
                <td>{u.username || u.telegram_id || '—'}</td>
                <td>{u.email || '—'}</td>
                <td>
                  {u.is_blocked ? (
                    <span className="badge badge-danger">Blocked</span>
                  ) : (
                    <span className="badge badge-success">Active</span>
                  )}
                </td>
                <td>
                  <button className="btn btn-outline" onClick={() => toggleBlock(u)}>
                    {u.is_blocked ? t('unblock') : t('block')}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
