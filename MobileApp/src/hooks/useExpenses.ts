import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import { useCallback } from 'react';
import { apiFetch } from '../services/api';
import {
  setExpenses,
  addExpense,
  updateExpense,
  removeExpense,
  setLoading,
  setError,
  setFilters,
} from '../store/slices/expensesSlice';

export function useExpenses() {
  const dispatch = useDispatch<AppDispatch>();
  const { expenses, isLoading, error, filters } = useSelector(
    (state: RootState) => state.expenses
  );

  const loadExpenses = useCallback(async (params?: Record<string, string>) => {
    dispatch(setLoading(true));
    try {
      const query = new URLSearchParams(params).toString();
      const response = await apiFetch(`/fleet/expenses?${query}`);
      if (response.ok) {
        const data = await response.json();
        dispatch(setExpenses(data.results || []));
      } else {
        dispatch(setError('Failed to load expenses'));
      }
    } catch (err) {
      dispatch(setError('Network error'));
    } finally {
      dispatch(setLoading(false));
    }
  }, [dispatch]);

  const createExpense = useCallback(async (expenseData: any) => {
    try {
      const response = await apiFetch('/fleet/expenses', {
        method: 'POST',
        body: JSON.stringify(expenseData),
      });
      if (response.ok) {
        const expense = await response.json();
        dispatch(addExpense(expense));
        return { success: true, expense };
      } else {
        const error = await response.json();
        return { success: false, error: error.detail };
      }
    } catch (err) {
      return { success: false, error: 'Network error' };
    }
  }, [dispatch]);

  const uploadReceipt = useCallback(async (expenseId: string, file: any) => {
    try {
      const formData = new FormData();
      formData.append('file', {
        uri: file.uri,
        type: file.type || 'image/jpeg',
        name: file.name || 'receipt.jpg',
      } as any);

      const response = await apiFetch(`/fleet/expenses/${expenseId}/receipt`, {
        method: 'POST',
        body: formData,
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      if (response.ok) {
        const expense = await response.json();
        return { success: true, expense };
      }
    } catch (err) {
      return { success: false, error: 'Upload failed' };
    }
  }, []);

  const updateExpense = useCallback(async (expenseId: string, data: any) => {
    try {
      const response = await apiFetch(`/fleet/expenses/${expenseId}`, {
        method: 'PATCH',
        body: JSON.stringify(data),
      });
      if (response.ok) {
        const expense = await response.json();
        return { success: true, expense };
      }
    } catch (err) {
      return { success: false, error: 'Failed to update' };
    }
  }, []);

  const deleteExpense = useCallback(async (expenseId: string) => {
    try {
      const response = await apiFetch(`/fleet/expenses/${expenseId}`, {
        method: 'DELETE',
      });
      if (response.ok) {
        return { success: true };
      }
    } catch (err) {
      return { success: false, error: 'Failed to delete' };
    }
  }, []);

  const setFiltersData = useCallback((filters: any) => {
    // Would dispatch setFilters if needed
  }, []);

  return {
    expenses,
    isLoading,
    error,
    filters,
    loadExpenses,
    createExpense,
    uploadReceipt,
    updateExpense,
    deleteExpense,
  };
}