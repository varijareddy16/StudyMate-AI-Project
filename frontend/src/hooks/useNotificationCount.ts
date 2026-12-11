import { useState, useEffect } from 'react';
import { notificationsApi } from '../services/api';
import { useAuth } from '../store/authStore';

export function useNotificationCount() {
  const { isAuthenticated } = useAuth();
  const [count, setCount] = useState(0);

  useEffect(() => {
    if (!isAuthenticated) return;

    // Guard — don't poll if no token in storage
    if (!localStorage.getItem('access_token')) return;

    const fetchCount = async () => {
      try {
        const res = await notificationsApi.list(true);
        setCount(res.data.unread_count ?? 0);
      } catch (err: any) {
        // 401 is handled globally by the axios interceptor (token refresh or redirect)
        // Any other error we just skip silently — notification count is non-critical
        if (err?.response?.status !== 401) {
          console.debug('Notification count fetch failed:', err?.message);
        }
      }
    };

    fetchCount();
    const interval = setInterval(fetchCount, 60_000); // poll every 60s (was 30s)
    return () => clearInterval(interval);
  }, [isAuthenticated]);

  return count;
}
