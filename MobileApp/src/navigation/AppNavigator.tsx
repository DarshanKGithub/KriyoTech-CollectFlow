import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { useAuth } from '../hooks/useAuth';
import { useTheme } from '../providers/ThemeProvider';
import { Ionicons } from '@expo/vector-icons';

// Screens
import { DashboardScreen } from '../screens/DashboardScreen';
import { TripsScreen } from '../screens/TripsScreen';
import { TripDetailScreen } from '../screens/TripDetailScreen';
import { VehiclesScreen } from '../screens/VehiclesScreen';
import { VehicleDetailScreen } from '../screens/VehicleDetailScreen';
import { DriversScreen } from '../screens/DriversScreen';
import { DriverDetailScreen } from '../screens/DriverDetailScreen';
import { ExpensesScreen } from '../screens/ExpensesScreen';
import { ExpenseDetailScreen } from '../screens/ExpenseDetailScreen';
import { IncidentsScreen } from '../screens/IncidentsScreen';
import { IncidentDetailScreen } from '../screens/IncidentDetailScreen';
import { WorkshopScreen } from '../screens/WorkshopScreen';
import { ScorecardScreen } from '../screens/ScorecardScreen';
import { SettingsScreen } from '../screens/SettingsScreen';
import { LoginScreen } from '../screens/LoginScreen';
import { ProfileScreen } from '../screens/ProfileScreen';
import { CopilotScreen } from '../screens/CopilotScreen';
import { NotificationsScreen } from '../screens/NotificationsScreen';

const Stack = createNativeStackNavigator();
const Tab = createBottomTabNavigator();

function AuthStack() {
  return (
    <Stack.Navigator screenOptions={{ headerShown: false }}>
      <Stack.Screen name="Login" component={LoginScreen} />
    </Stack.Navigator>
  );
}

function MainTabNavigator() {
  const { theme } = useTheme();
  const tabBarActiveColor = theme === 'dark' ? '#fff' : '#16734A';
  const tabBarInactiveColor = theme === 'dark' ? '#888' : '#666';

  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        tabBarIcon: ({ focused, color, size }) => {
          let iconName: string;
          if (route.name === 'Dashboard') iconName = focused ? 'home' : 'home-outline';
          else if (route.name === 'Trips') iconName = focused ? 'car' : 'car-outline';
          else if (route.name === 'Vehicles') iconName = focused ? 'truck' : 'truck-outline';
          else if (route.name === 'Drivers') iconName = focused ? 'people' : 'people-outline';
          else if (route.name === 'Expenses') iconName = focused ? 'card' : 'card-outline';
          else if (route.name === 'Incidents') iconName = focused ? 'alert' : 'alert-outline';
          else if (route.name === 'Workshop') iconName = focused ? 'construct' : 'construct-outline';
          else if (route.name === 'Scorecard') iconName = focused ? 'trophy' : 'trophy-outline';
          else if (route.name === 'Copilot') iconName = focused ? 'sparkles' : 'sparkles-outline';
          else if (route.name === 'Notifications') iconName = focused ? 'notifications' : 'notifications-outline';
          else if (route.name === 'Settings') iconName = focused ? 'settings' : 'settings-outline';
          else if (route.name === 'Profile') iconName = focused ? 'person' : 'person-outline';
          else iconName = 'help';

          return <Ionicons name={iconName} size={size} color={color} />;
        },
        tabBarActiveTintColor: tabBarActiveColor,
        tabBarInactiveTintColor: tabBarInactiveColor,
        tabBarStyle: {
          backgroundColor: theme === 'dark' ? '#1a1a1a' : '#fff',
          borderTopWidth: 0,
          elevation: 8,
          shadowColor: '#000',
          shadowOffset: { width: 0, height: -2 },
          shadowOpacity: 0.1,
          shadowRadius: 4,
        },
        headerShown: false,
      })}
    >
      <Tab.Screen name="Dashboard" component={DashboardScreen} />
      <Tab.Screen name="Trips" component={TripsScreen} />
      <Tab.Screen name="Vehicles" component={VehiclesScreen} />
      <Tab.Screen name="Drivers" component={DriversScreen} />
      <Tab.Screen name="Expenses" component={ExpensesScreen} />
      <Tab.Screen name="Incidents" component={IncidentsScreen} />
      <Tab.Screen name="Workshop" component={WorkshopScreen} />
      <Tab.Screen name="Scorecard" component={ScorecardScreen} />
      <Tab.Screen name="Copilot" component={CopilotScreen} />
      <Tab.Screen name="Notifications" component={NotificationsScreen} />
      <Tab.Screen name="Settings" component={SettingsScreen} />
    </Tab.Navigator>
  );
}

function MainStack() {
  return (
    <Stack.Navigator
      screenOptions={{
        headerStyle: { backgroundColor: '#16734A' },
        headerTintColor: '#fff',
        headerTitleStyle: { fontWeight: '600' },
      }}
    >
      <Stack.Screen name="MainTabs" component={MainTabNavigator} />
      <Stack.Screen name="TripDetail" component={TripDetailScreen} />
      <Stack.Screen name="VehicleDetail" component={VehicleDetailScreen} />
      <Stack.Screen name="DriverDetail" component={DriverDetailScreen} />
      <Stack.Screen name="ExpenseDetail" component={ExpenseDetailScreen} />
      <Stack.Screen name="IncidentDetail" component={IncidentDetailScreen} />
      <Stack.Screen name="Copilot" component={CopilotScreen} />
      <Stack.Screen name="Profile" component={ProfileScreen} />
      <Stack.Screen name="Settings" component={SettingsScreen} />
    </Stack.Navigator>
  );
}

export function AppNavigator() {
  const { isAuthenticated } = useAuth();

  return (
    <Stack.Navigator screenOptions={{ headerShown: false }}>
      {isAuthenticated ? <MainStack /> : <AuthStack />}
    </Stack.Navigator>
  );
}