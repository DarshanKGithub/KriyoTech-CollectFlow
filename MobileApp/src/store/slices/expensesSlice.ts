import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface Expense {
  id: string;
  tripId: string;
  category: string;
  description: string;
  amount: number;
  quantityLitres?: number;
  odometerKm?: number;
  incurredAt: string;
  payee?: string;
  status: string;
  paymentReference?: string;
  mediaId?: string;
  metadata?: Record<string, any>;
  createdAt: string;
}

interface ExpensesState {
  expenses: Expense[];
  isLoading: boolean;
  error: string | null;
  filters: {
    tripId?: string;
    category?: string;
    status?: string;
  };
}

const initialState: ExpensesState = {
  expenses: [],
  isLoading: false,
  error: null,
  filters: {},
};

const expensesSlice = createSlice({
  name: 'expenses',
  initialState,
  reducers: {
    setExpenses: (state, action: PayloadAction<Expense[]>) => {
      state.expenses = action.payload;
    },
    addExpense: (state, action: PayloadAction<Expense>) => {
      state.expenses.unshift(action.payload);
    },
    updateExpense: (state, action: PayloadAction<Partial<Expense> & { id: string }>) => {
      const index = state.expenses.findIndex(e => e.id === action.payload.id);
      if (index !== -1) {
        state.expenses[index] = { ...state.expenses[index], ...action.payload };
      }
    },
    removeExpense: (state, action: PayloadAction<string>) => {
      state.expenses = state.expenses.filter(e => e.id !== action.payload);
    },
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
    },
    setFilters: (state, action: PayloadAction<Partial<{ tripId?: string; category?: string; status?: string }>>) => {
      state.filters = { ...state.filters, ...action.payload };
    },
  },
});

export const {
  setExpenses,
  addExpense,
  updateExpense,
  removeExpense,
  setLoading,
  setError,
  setFilters,
} = expensesSlice.actions;

export default expensesSlice.reducer;