import React from 'react';
import { Provider } from 'react-redux';
import { NavigationContainer } from '@react-navigation/native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { configureStore } from './store';
import { AppNavigator } from './navigation/AppNavigator';
import { useAuth } from './hooks/useAuth';
import { useSync } from './hooks/useSync';
import { useLocationTracking } from './hooks/useLocationTracking';
import { Providers } from './providers';

const store = configureStore();

export default function App() {
  return (
    <Provider store={store}>
      <SafeAreaProvider>
        <GestureHandlerRootView style={{ flex: 1 }}>
          <NavigationContainer>
            <Providers>
              <AppContent />
            </Providers>
          </NavigationContainer>
          <StatusBar style="light" backgroundColor="#16734A" />
        </GestureHandlerRootView>
      </SafeAreaProvider>
    </Provider>
  );
}

function AppContent() {
  const { isAuthenticated, user } = useAuth();
  const { syncPending } = useSync();
  const { startTracking } = useLocationTracking();

  React.useEffect(() => {
    if (isAuthenticated) {
      startTracking();
      syncPending();
    }
  }, [isAuthenticated]);

  return (
    <AppNavigator />
  );
}