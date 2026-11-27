import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView, RefreshControl, TouchableOpacity, StyleSheet } from 'react-native';
import { useTheme } from '../../providers/ThemeProvider';
import { useTrips } from '../../hooks/useTrips';
import { useVehicles } from '../../hooks/useVehicles';
import { useDrivers } from '../../hooks/useDrivers';
import { useExpenses } from '../../hooks/useExpenses';
import { Ionicons } from '@expo/vector-icons';

export function DashboardScreen() {
  const { theme } = useTheme();
  const { trips, loadTrips, isLoading: tripsLoading } = useTrips();
  const { vehicles, loadVehicles, isLoading: vehiclesLoading } = useVehicles();
  const { drivers, loadDrivers, isLoading: driversLoading } = useDrivers();
  const { expenses, loadExpenses, isLoading: expensesLoading } = useExpenses();

  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    loadTrips({ status: 'IN_PROGRESS' });
    loadVehicles({ status: 'ACTIVE' });
    loadDrivers();
    loadExpenses({ period: 'month' });
  }, []);

  const onRefresh = async () => {
    setRefreshing(true);
    await Promise.all([
      loadTrips({ status: 'IN_PROGRESS' }),
      loadVehicles({ status: 'ACTIVE' }),
      loadDrivers(),
      loadExpenses({ period: 'month' }),
    ]);
    setRefreshing(false);
  };

  const activeTrips = trips.filter(t => t.status === 'IN_PROGRESS');
  const activeVehicles = vehicles.filter(v => v.status === 'ACTIVE');
  const activeDrivers = drivers.filter(d => d.status === 'ACTIVE');

  // Calculate this month's expenses
  const thisMonthExpenses = expenses
    .filter(e => new Date(e.incurredAt).getMonth() === new Date().getMonth())
    .reduce((sum, e) => sum + e.amount, 0);

  return (
    <ScrollView
      refreshControl={
        <RefreshControl refreshing={refreshing} onRefresh={onRefresh} colors={['#16734A']} />
      }
      style={styles.container}
      contentContainerStyle={styles.content}
    >
      <View style={styles.header}>
        <View style={styles.greeting}>
          <Text style={[styles.greetingText, { color: theme === 'dark' ? '#fff' : '#16734A' }]}>Good morning!</Text>
          <Text style={[styles.subtitle, { color: theme === 'dark' ? '#aaa' : '#666' }]}>Here's your fleet overview</Text>
        </View>
      </View>

      {/* Stats Grid */}
      <View style={styles.statsGrid}>
        <StatCard
          title="Active Trips"
          value={activeTrips.length}
          icon="car"
          color="#16734A"
          theme={theme}
        />
        <StatCard
          title="Active Vehicles"
          value={activeVehicles.length}
          icon="truck"
          color="#3498db"
          theme={theme}
        />
        <StatCard
          title="Active Drivers"
          value={activeDrivers.length}
          icon="people"
          color="#9b59b6"
          theme={theme}
        />
        <StatCard
          title="Month Expenses"
          value={`₹${(thisMonthExpenses / 100000).toFixed(1)}L`}
          icon="card"
          color="#e67e22"
          theme={theme}
        />
      </View>

      {/* Quick Actions */}
      <View style={styles.section}>
        <Text style={[styles.sectionTitle, { color: theme === 'dark' ? '#fff' : '#16734A' }]}>Quick Actions</Text>
        <View style={styles.actionGrid}>
          <ActionButton title="Start Trip" icon="play" color="#16734A" onPress={() => {}} />
          <ActionButton title="Log Expense" icon="card" color="#3498db" onPress={() => {}} />
          <ActionButton title="Report Incident" icon="alert" color="#e74c3c" onPress={() => {}} />
          <ActionButton title="Scan Document" icon="scan" color="#9b59b6" onPress={() => {}} />
        </View>
      </View>

      {/* Active Trips */}
      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <Text style={[styles.sectionTitle, { color: theme === 'dark' ? '#fff' : '#16734A' }]}>Active Trips</Text>
        </View>
        {activeTrips.length === 0 ? (
          <View style={styles.emptyState}>
            <Ionicons name="car-outline" size={48} color={theme === 'dark' ? '#555' : '#ccc'} />
            <Text style={{ color: theme === 'dark' ? '#888' : '#999', marginTop: 8 }}>No active trips</Text>
          </View>
        ) : (
          activeTrips.slice(0, 5).map(trip => (
            <TripCard key={trip.id} trip={trip} theme={theme} />
          ))
        )}
      </View>

      {/* Vehicle Alerts */}
      <View style={styles.section}>
        <Text style={[styles.sectionTitle, { color: theme === 'dark' ? '#fff' : '#16734A' }]}>Vehicle Alerts</Text>
        <View style={styles.emptyState}>
          <Ionicons name="shield-checkmark" size={48} color="#27ae60" />
          <Text style={{ color: theme === 'dark' ? '#888' : '#999', marginTop: 8 }}>All vehicles operating normally</Text>
        </View>
      </View>
    </ScrollView>
  );
}

function StatCard({ title, value, icon, color, theme }: { title: string; value: string | number; icon: string; color: string; theme: string }) {
  return (
    <View style={[styles.statCard, { borderColor: theme === 'dark' ? '#333' : '#e0e0e0' }]}>
      <View style={[styles.statIcon, { backgroundColor: color + '20' }]}>
        <Ionicons name={icon} size={24} color={color} />
      </View>
      <Text style={[styles.statValue, { color: theme === 'dark' ? '#fff' : '#000' }]}>{value}</Text>
      <Text style={[styles.statTitle, { color: theme === 'dark' ? '#aaa' : '#666' }]}>{title}</Text>
    </View>
  );
}

function ActionButton({ title, icon, color, onPress }: { title: string; icon: string; color: string; onPress: () => void }) {
  return (
    <TouchableOpacity style={[styles.actionButton, { borderColor: color }]} onPress={onPress}>
      <Ionicons name={icon} size={24} color={color} />
      <Text style={[styles.actionTitle, { color }]}>{title}</Text>
    </TouchableOpacity>
  );
}

function TripCard({ trip, theme }: { trip: any; theme: string }) {
  return (
    <View style={[styles.tripCard, { borderColor: theme === 'dark' ? '#333' : '#e0e0e0' }]}>
      <View style={styles.tripHeader}>
        <Text style={[styles.tripNumber, { color: theme === 'dark' ? '#fff' : '#000' }]}>{trip.trip_number}</Text>
        <Text style={[styles.tripStatus, { color: '#16734A' }]}>IN PROGRESS</Text>
      </View>
      <View style={styles.tripRoute}>
        <View style={styles.routePoint}>
          <Ionicons name="location" size={16} color="#16734A" />
          <Text style={[styles.routeText, { color: theme === 'dark' ? '#fff' : '#333' }]}>{trip.origin}</Text>
        </View>
        <Ionicons name="arrow-forward" size={16} color="#999" />
        <View style={styles.routePoint}>
          <Ionicons name="flag" size={16} color="#e74c3c" />
          <Text style={[styles.routeText, { color: theme === 'dark' ? '#fff' : '#333' }]}>{trip.destination}</Text>
        </View>
      </View>
      <View style={styles.tripMeta}>
        <Text style={[styles.metaItem, { color: theme === 'dark' ? '#aaa' : '#666' }]}>
          <Ionicons name="truck" size={14} color="#999" style={{ marginRight: 4 }} />
          {trip.vehicleReg || 'Unassigned'}
        </Text>
        <Text style={[styles.metaItem, { color: theme === 'dark' ? '#aaa' : '#666' }]}>
          <Ionicons name="person" size={14} color="#999" style={{ marginRight: 4 }} />
          {trip.driverName || 'Unassigned'}
        </Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8f9fa',
  },
  content: {
    padding: 16,
    paddingBottom: 100,
  },
  header: {
    marginBottom: 16,
  },
  greeting: {
    marginBottom: 8,
  },
  greetingText: {
    fontSize: 24,
    fontWeight: '700',
  },
  subtitle: {
    fontSize: 14,
  },
  statsGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    marginBottom: 24,
  },
  statCard: {
    width: '48%',
    backgroundColor: '#fff',
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    marginBottom: 12,
    elevation: 2,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.05,
    shadowRadius: 4,
  },
  statIcon: {
    width: 44,
    height: 44,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
  },
  statValue: {
    fontSize: 24,
    fontWeight: '700',
    marginBottom: 4,
  },
  statTitle: {
    fontSize: 12,
    fontWeight: '500',
  },
  section: {
    marginBottom: 24,
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '700',
  },
  actionGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
  },
  actionButton: {
    width: '48%',
    flexDirection: 'column',
    alignItems: 'center',
    padding: 16,
    borderRadius: 12,
    borderWidth: 1,
    marginBottom: 12,
    backgroundColor: '#fff',
  },
  actionTitle: {
    fontSize: 13,
    fontWeight: '600',
    marginTop: 8,
    textAlign: 'center',
  },
  emptyState: {
    alignItems: 'center',
    padding: 32,
    backgroundColor: '#f8f9fa',
    borderRadius: 12,
  },
  tripCard: {
    backgroundColor: '#fff',
    borderRadius: 16,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    elevation: 1,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 2,
  },
  tripHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  tripNumber: {
    fontSize: 16,
    fontWeight: '700',
  },
  tripStatus: {
    fontSize: 11,
    fontWeight: '600',
    backgroundColor: '#16734A20',
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 8,
  },
  tripRoute: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
  },
  routePoint: {
    flexDirection: 'row',
    alignItems: 'center',
    flex: 1,
  },
  routeText: {
    fontSize: 13,
    marginLeft: 6,
    flex: 1,
  },
  tripMeta: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingTop: 12,
    borderTopWidth: 1,
    borderTopColor: '#f0f0f0',
  },
  metaItem: {
    fontSize: 12,
    flexDirection: 'row',
    alignItems: 'center',
  },
});

export default DashboardScreen;