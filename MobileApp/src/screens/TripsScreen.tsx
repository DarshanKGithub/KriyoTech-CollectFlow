import React, { useEffect, useState } from 'react';
import { View, Text, FlatList, TouchableOpacity, TextInput, RefreshControl, StyleSheet, ActivityIndicator } from 'react-native';
import { useTheme } from '../../providers/ThemeProvider';
import { useTrips } from '../../hooks/useTrips';
import { Ionicons } from '@expo/vector-icons';

export function TripsScreen() {
  const { theme } = useTheme();
  const { trips, loadTrips, isLoading, filters, setFilters } = useTrips();
  const [refreshing, setRefreshing] = useState(false);
  const [search, setSearch] = useState('');

  useEffect(() => {
    loadTrips({ status: filters.status });
  }, [filters.status]);

  const onRefresh = async () => {
    setRefreshing(true);
    await loadTrips({ status: filters.status });
    setRefreshing(false);
  };

  const filteredTrips = trips.filter(trip =>
    trip.tripNumber.toLowerCase().includes(search.toLowerCase()) ||
    trip.origin.toLowerCase().includes(search.toLowerCase()) ||
    trip.destination.toLowerCase().includes(search.toLowerCase()) ||
    (trip.vehicleReg || '').toLowerCase().includes(search.toLowerCase())
  );

  const statusColors: Record<string, string> = {
    DRAFT: '#95a5a6',
    ASSIGNED: '#3498db',
    LOADING: '#f39c12',
    IN_TRANSIT: '#16734A',
    PARTIALLY_DELIVERED: '#9b59b6',
    DELIVERED: '#27ae60',
    CANCELLED: '#e74c3c',
  };

  return (
    <View style={[styles.container, { backgroundColor: theme === 'dark' ? '#1a1a1a' : '#f8f9fa' }]}>
      {/* Header */}
      <View style={[styles.header, { backgroundColor: theme === 'dark' ? '#1a1a1a' : '#fff' }]}>
        <Text style={[styles.headerTitle, { color: theme === 'dark' ? '#fff' : '#16734A' }]}>Trips</Text>
      </View>

      {/* Search & Filters */}
      <View style={[styles.searchBar, { backgroundColor: theme === 'dark' ? '#222' : '#f8f9fa' }]}>
        <View style={styles.searchInputContainer}>
          <Ionicons name="search" size={20} color="#999" style={styles.searchIcon} />
          <TextInput
            style={[styles.searchInput, { color: theme === 'dark' ? '#fff' : '#000' }]}
            placeholder="Search trips..."
            placeholderTextColor={theme === 'dark' ? '#666' : '#999'}
            value={search}
            onChangeText={setSearch}
          />
        </View>
        <TouchableOpacity style={styles.filterButton} onPress={() => setShowFilters(!showFilters)}>
          <Ionicons name="funnel" size={22} color="#16734A" />
        </TouchableOpacity>
      </View>

      {showFilters && (
        <View style={[styles.filterChips, { backgroundColor: theme === 'dark' ? '#222' : '#f8f9fa' }]}>
          {['ALL', 'DRAFT', 'ASSIGNED', 'IN_TRANSIT', 'DELIVERED', 'CANCELLED'].map(status => (
            <TouchableOpacity
              key={status}
              style={[
                styles.filterChip,
                filters.status === status ? { backgroundColor: '#16734A', borderColor: '#16734A' } : { borderColor: '#ddd' }
              ]}
              onPress={() => setFilters({ status: status === 'ALL' ? '' : status })}
            >
              <Text style={[
                styles.filterChipText,
                filters.status === status ? { color: '#fff' } : { color: theme === 'dark' ? '#aaa' : '#666' }
              ]}>
                {status === 'ALL' ? 'All' : status.replace('_', ' ')}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      )}

      {/* Trip List */}
      <FlatList
        data={filteredTrips}
        renderItem={({ item }) => (
          <TouchableOpacity
            style={[styles.tripCard, { borderColor: theme === 'dark' ? '#333' : '#e0e0e0' }]}
            onPress={() => navigation.navigate('TripDetail', { tripId: item.id })}
          >
            <View style={styles.tripHeader}>
              <Text style={[styles.tripNumber, { color: theme === 'dark' ? '#fff' : '#000' }]}>{item.tripNumber}</Text>
              <View style={[styles.statusBadge, { backgroundColor: statusColors[item.status] + '20' }]}>
                <Text style={[styles.statusText, { color: statusColors[item.status] }]}>
                  {statusColors[item.status] ? statusColors[item.status] : item.status.replace('_', ' ')}
                </Text>
              </View>
            </View>
            <View style={styles.tripRoute}>
              <View style={styles.routeItem}>
                <Ionicons name="location" size={14} color="#16734A" />
                <Text style={[styles.routeText, { color: theme === 'dark' ? '#aaa' : '#666' }]}>{item.origin}</Text>
              </View>
              <Ionicons name="arrow-forward" size={14} color="#999" />
              <View style={styles.routeItem}>
                <Ionicons name="flag" size={14} color="#e74c3c" />
                <Text style={[styles.routeText, { color: theme === 'dark' ? '#aaa' : '#666' }]}>{item.destination}</Text>
              </View>
            </View>
            <View style={styles.tripMeta}>
              <Text style={[styles.metaText, { color: theme === 'dark' ? '#aaa' : '#666' }]}>
                <Ionicons name="truck" size={14} color="#999" style={{ marginRight: 4 }} />
                {item.vehicleReg || 'Unassigned'}
              </Text>
              <Text style={[styles.metaText, { color: theme === 'dark' ? '#aaa' : '#666' }]}>
                <Ionicons name="person" size={14} color="#999" style={{ marginRight: 4 }} />
                {item.driverName || 'Unassigned'}
              </Text>
              <Text style={[styles.metaText, { color: theme === 'dark' ? '#aaa' : '#666' }]}>
                <Ionicons name="calendar" size={14} color="#999" style={{ marginRight: 4 }} />
                {item.startsAt ? new Date(item.startsAt).toLocaleDateString() : 'Not started'}
              </Text>
            </View>
          </TouchableOpacity>
        )}
        keyExtractor={item => item.id}
        ListEmptyComponent={
          <View style={styles.emptyState}>
            <Ionicons name="car-outline" size={64} color={theme === 'dark' ? '#555' : '#ccc'} />
            <Text style={{ color: theme === 'dark' ? '#888' : '#999', marginTop: 16 }}>No trips found</Text>
            <Text style={{ color: theme === 'dark' ? '#666' : '#999', marginTop: 4 }}>Try adjusting your filters</Text>
          </View>
        }
        ListFooterComponent={
          isLoading && (
            <View style={styles.loadingFooter}>
              <ActivityIndicator color="#16734A" />
              <Text style={{ color: '#999', marginTop: 8 }}>Loading more...</Text>
            </View>
          )
        }
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            colors={['#16734A']}
          />
        }
      />
    </View>
  );
}

import React, { useEffect, useState } from 'react';
import { useNavigation } from '@react-navigation/native';

const statusColors: Record<string, string> = {
  DRAFT: '#95a5a6',
  ASSIGNED: '#3498db',
  LOADING: '#f39c12',
  IN_TRANSIT: '#16734A',
  PARTIALLY_DELIVERED: '#9b59b6',
  DELIVERED: '#27ae60',
  CANCELLED: '#e74c3c',
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  header: {
    padding: 16,
    borderBottomWidth: 1,
    borderColor: '#eee',
  },
  headerTitle: {
    fontSize: 24,
    fontWeight: '700',
  },
  searchBar: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 16,
  },
  searchInputContainer: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#f5f5f5',
    borderRadius: 12,
    paddingHorizontal: 16,
    paddingVertical: 12,
    marginRight: 12,
  },
  searchIcon: {
    marginRight: 10,
  },
  searchInput: {
    flex: 1,
    fontSize: 16,
  },
  filterButton: {
    padding: 8,
  },
  filterChips: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    paddingHorizontal: 16,
    paddingBottom: 12,
  },
  filterChip: {
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
    borderWidth: 1,
  },
  filterChipText: {
    fontSize: 13,
    fontWeight: '500',
  },
  tripCard: {
    backgroundColor: '#fff',
    borderRadius: 16,
    padding: 16,
    margin: 16,
    marginTop: 0,
    borderWidth: 1,
    borderColor: '#e0e0e0',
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
  statusBadge: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
  },
  statusText: {
    fontSize: 11,
    fontWeight: '600',
  },
  tripRoute: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
  },
  routeItem: {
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
  metaText: {
    fontSize: 12,
    flexDirection: 'row',
    alignItems: 'center',
  },
});

export default TripsScreen;