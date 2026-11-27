import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import {
  loginStart,
  loginSuccess,
  loginFailure,
  logout,
  updateUser,
  setToken,
} from '../store/slices/authSlice';
import { apiFetch } from '../services/api';

export function useAuth() {
  const dispatch = useDispatch<AppDispatch>();
  const { user, isAuthenticated, isLoading, error } = useSelector(
    (state: RootState) => state.auth
  );

  const login = async (email: string, password: string) => {
    dispatch(loginStart());
    try {
      const response = await apiFetch('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });

      if (response.ok) {
        const data = await response.json();
        dispatch(loginSuccess(data));
        return { success: true };
      } else {
        const errorData = await response.json();
        dispatch(loginFailure(errorData.detail || 'Login failed'));
        return { success: false, error: errorData.detail };
      }
    } catch (err) {
      dispatch(loginFailure('Network error. Please check your connection.'));
      return { success: false, error: 'Network error' };
    }
  };

  const logoutUser = () => {
    dispatch(logout());
  };

  const refreshUser = async () => {
    try {
      const response = await apiFetch('/auth/me');
      if (response.ok) {
        const data = await response.json();
        dispatch(updateUser(data));
      }
    } catch (err) {
      console.error('Failed to refresh user:', err);
    }
  };

  const refreshTokens = async (accessToken: string, refreshToken: string) => {
    dispatch(setToken({ token: accessToken, refreshToken }));
  };

  return {
    user,
    isAuthenticated,
    isLoading,
    error,
    login,
    logout: logoutUser,
    refreshUser,
    refreshTokens,
  };
}