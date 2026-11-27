import React, { useState, useRef, useEffect } from 'react';
import { View, Text, ScrollView, TextInput, TouchableOpacity, StyleSheet, ActivityIndicator, KeyboardAvoidingView, Platform } from 'react-native';
import { useTheme } from '../../providers/ThemeProvider';
import { apiFetch } from '../../services/api';
import { Ionicons } from '@expo/vector-icons';

const suggestedQuestions = [
  "Which trucks in Delhi haven't moved for over 48 hours?",
  "Show total freight receivables overdue by more than 45 days",
  "Compare fuel efficiency between Tata and Ashok Leyland trucks on the Mumbai-Bengaluru route",
  "Which drivers have poor safety scores this month?",
  "What are the pending invoice approvals?",
  "Show vehicles due for maintenance",
  "What's our fuel cost per km this month?",
  "Which vehicles have low tire tread?",
  "Show pending driver bonuses",
  "Which routes have highest cost per km?",
];

const quickActions = [
  { label: 'Vehicle Status', icon: 'car', query: "Show all vehicle statuses" },
  { label: 'Driver Performance', icon: 'people', query: "Show driver performance this month" },
  { label: 'Fuel Efficiency', icon: 'fuel', query: "Show fuel efficiency by vehicle" },
  { label: 'Pending Approvals', icon: 'shield', query: "Show pending approvals" },
  { label: 'Financial Summary', icon: 'card', query: "Show financial summary for last 30 days" },
  { label: 'Incidents', icon: 'alert', query: "Show recent incidents" },
  { label: 'Inventory Alerts', icon: 'package', query: "Show inventory alerts" },
  { label: 'Fuel Anomalies', icon: 'alert', query: "Check fuel anomalies for all vehicles" },
];

type CopilotMessage = {
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  data?: any;
  suggestedActions?: string[];
};

export function CopilotScreen() {
  const { theme } = useTheme();
  const [messages, setMessages] = useState<CopilotMessage[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(true);
  const messagesEndRef = useRef<any>(null);
  const inputRef = useRef<any>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async () => {
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();
    setInput('');
    setShowSuggestions(false);

    const newUserMessage = {
      role: 'user' as const,
      content: userMessage,
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, newUserMessage]);

    setIsLoading(true);
    try {
      const res = await apiFetch('/fleet/ai/copilot', {
        method: 'POST',
        body: JSON.stringify({ question: userMessage }),
      });

      if (res.ok) {
        const response = await res.json();
        const assistantMessage = {
          role: 'assistant' as const,
          content: response.answer,
          timestamp: new Date(),
          data: response.data,
          queryType: response.queryType,
          suggestedActions: response.suggestedActions,
        };
        setMessages(prev => [...prev, assistantMessage]);
      } else {
        const errorMessage = {
          role: 'assistant' as const,
          content: 'Sorry, I couldn\'t process your request. Please try again.',
          timestamp: new Date(),
        };
        setMessages(prev => [...prev, errorMessage]);
      }
    } catch (error) {
      console.error('Copilot error:', error);
      const errorMessage = {
        role: 'assistant' as const,
        content: 'An error occurred. Please check your connection and try again.',
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: any) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const sendSuggestedQuestion = (question: string) => {
    setInput(question);
    sendMessage();
  };

  const formatTime = (date: Date) => {
    return date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
  };

  function renderData(data: any) {
    if (!data) return null;

    if (Array.isArray(data)) {
      if (data.length === 0) return <Text style={styles.noData}>No data</Text>;

      if (data[0] && typeof data[0] === 'object') {
        const keys = Object.keys(data[0]);
        return (
          <View style={styles.dataTable}>
            {data.slice(0, 10).map((row, i) => (
              <View key={i} style={styles.dataRow}>
                {Object.keys(row).map(key => (
                  <View key={key} style={styles.dataCell}>
                    <Text style={styles.dataLabel}>{key}</Text>
                    <Text style={styles.dataValue}>
                      {typeof row[key] === 'object' ? JSON.stringify(row[key]) : row[key]}
                    </Text>
                  </View>
                ))}
              </View>
            ))}
          </View>
        );
      }
      return <Text style={styles.jsonData}>{JSON.stringify(data, null, 2)}</Text>;
    }

    if (typeof data === 'object') {
      return (
        <View style={styles.dataTable}>
          {Object.entries(data).map(([key, value]) => (
            <View key={key} style={styles.dataRow}>
              <Text style={styles.dataLabel}>{key}</Text>
              <Text style={styles.dataValue}>
                {typeof value === 'object' ? JSON.stringify(value) : value}
              </Text>
            </View>
          ))}
        </View>
      );
    }

    return <Text style={styles.jsonData}>{String(data)}</Text>;
  }

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      style={styles.container}
      keyboardVerticalOffset={Platform.OS === 'ios' ? 0 : 0}
    >
      <View style={styles.header}>
        <View style={styles.headerLeft}>
          <Text style={styles.headerTitle}>Operations Copilot</Text>
          <Text style={styles.headerSubtitle}>Ask anything about your fleet operations</Text>
        </View>
      </View>

      {showSuggestions && messages.length === 0 && (
        <View style={styles.suggestionsSection}>
          <View style={styles.suggestionsHeader}>
            <Text style={styles.suggestionsTitle}>Suggested Questions</Text>
            <TouchableOpacity onPress={() => setShowSuggestions(false)}>
              <Ionicons name="close" size={20} color="#999" />
            </TouchableOpacity>
          </View>
          <View style={styles.suggestionsGrid}>
            {suggestedQuestions.map((q, i) => (
              <TouchableOpacity
                key={i}
                style={styles.suggestionCard}
                onPress={() => setInput(q) && sendMessage()}
              >
                <Text style={styles.suggestionText}>{q}</Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>
      )}

      <View style={styles.quickActions}>
        <Text style={styles.quickActionsTitle}>Quick Actions</Text>
        <View style={styles.quickActionsGrid}>
          {quickActions.map((action, i) => (
            <TouchableOpacity
              key={i}
              style={styles.quickAction}
              onPress={() => setInput(action.query) && sendMessage()}
            >
              <Ionicons name={action.icon} size={20} color="#16734A" />
              <Text style={styles.quickActionLabel}>{action.label}</Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>

      <View style={styles.messagesContainer} ref={messagesEndRef}>
        {messages.length === 0 && !showSuggestions && (
          <View style={styles.emptyState}>
            <Text style={styles.emptyText}>Start a conversation by asking a question</Text>
          </View>
        )}

        {messages.map((message, index) => (
          <View key={index} style={[
            styles.messageContainer,
            message.role === 'user' ? styles.userMessage : styles.assistantMessage
          ]}>
            <View style={styles.messageBubble}>
              {message.role === 'assistant' && (
                <View style={styles.avatar}>
                  <Ionicons name="sparkles" size={20} color="#16734A" />
                </View>
              )}
              {message.role === 'user' && (
                <View style={styles.userAvatar}>
                  <Ionicons name="person" size={20} color="#fff" />
                </View>
              )}
              <View style={styles.messageContent}>
                <Text style={[
                  styles.messageText,
                  message.role === 'user' ? styles.userText : styles.assistantText
                ]}>
                  {message.content}
                </Text>
                {message.data && (
                  <View style={styles.messageData}>
                    {renderData(message.data)}
                  </View>
                )}
                {message.suggestedActions && message.suggestedActions.length > 0 && (
                  <View style={styles.suggestedActions}>
                    {message.suggestedActions.map((action, i) => (
                      <TouchableOpacity
                        key={i}
                        style={styles.suggestedAction}
                        onPress={() => sendMessage(action)}
                      >
                        <Text style={styles.suggestedActionText}>{action}</Text>
                      </TouchableOpacity>
                    ))}
                  </View>
                )}
              </View>
            </View>
          </View>
        ))}
      </View>

      {isLoading && (
        <View style={styles.loadingIndicator}>
          <ActivityIndicator color="#16734A" size="small" />
          <Text style={styles.loadingText}>Thinking...</Text>
        </View>
      )}

      <View style={styles.inputContainer}>
        <TextInput
          ref={inputRef}
          style={styles.input}
          value={input}
          onChangeText={setInput}
          onSubmitEditing={sendMessage}
          placeholder="Ask about vehicles, drivers, trips, fuel, approvals, financials..."
          placeholderTextColor="#999"
          multiline
          maxLength={500}
          autoFocus
        />
        <TouchableOpacity
          style={[styles.sendButton, isLoading && styles.buttonDisabled]}
          onPress={sendMessage}
          disabled={isLoading || !input.trim()}
        >
          <Ionicons name="send" size={24} color="#fff" />
        </TouchableOpacity>
      </View>
    </KeyboardAvoidingView>
  );
}

import React, { useState, useRef, useEffect } from 'react';
import { KeyboardAvoidingView, Platform } from 'react-native';
import { useNavigation } from '@react-navigation/native';

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8f9fa',
  },
  header: {
    padding: 16,
    borderBottomWidth: 1,
    borderColor: '#eee',
  },
  headerTitle: {
    fontSize: 24,
    fontWeight: '700',
    color: '#16734A',
  },
  headerSubtitle: {
    fontSize: 14,
    color: '#666',
    marginTop: 2,
  },
  suggestionsSection: {
    padding: 16,
    borderBottomWidth: 1,
    borderColor: '#eee',
  },
  suggestionsHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  suggestionsTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#16734A',
  },
  suggestionsGrid: {
    gap: 8,
  },
  suggestionCard: {
    backgroundColor: '#f8f9fa',
    borderRadius: 12,
    padding: 16,
    borderWidth: 1,
    borderColor: '#e0e0e0',
  },
  suggestionText: {
    fontSize: 14,
    color: '#333',
    lineHeight: 20,
  },
  quickActions: {
    padding: 16,
    borderBottomWidth: 1,
    borderColor: '#eee',
  },
  quickActionsTitle: {
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 12,
    color: '#333',
  },
  quickActionsGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  quickAction: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 12,
    paddingVertical: 8,
    backgroundColor: '#f0f6ed',
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#16734A',
  },
  quickActionLabel: {
    marginLeft: 8,
    fontSize: 13,
    fontWeight: '500',
    color: '#16734A',
  },
  messagesContainer: {
    flex: 1,
    padding: 16,
  },
  emptyState: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 32,
  },
  emptyText: {
    textAlign: 'center',
    color: '#999',
    fontSize: 14,
    marginTop: 16,
  },
  messageContainer: {
    marginBottom: 16,
  },
  userMessage: {
    alignItems: 'flex-end',
  },
  assistantMessage: {
    alignItems: 'flex-start',
  },
  messageBubble: {
    maxWidth: '85%',
    flexDirection: 'row',
    alignItems: 'flex-start',
  },
  avatar: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#f0f6ed',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 8,
    marginTop: 2,
  },
  userAvatar: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#16734A',
    alignItems: 'center',
    justifyContent: 'center',
    marginLeft: 8,
    marginTop: 2,
  },
  messageContent: {
    flex: 1,
  },
  messageText: {
    fontSize: 14,
    lineHeight: 20,
    color: '#333',
  },
  userText: {
    color: '#fff',
  },
  assistantText: {
    color: '#333',
  },
  messageBubble: {
    padding: 12,
    borderRadius: 16,
    maxWidth: '80%',
  },
  userBubble: {
    backgroundColor: '#16734A',
    borderBottomRightRadius: 4,
  },
  assistantBubble: {
    backgroundColor: '#f8f9fa',
    borderBottomLeftRadius: 4,
  },
  messageData: {
    marginTop: 8,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: 'rgba(0,0,0,0.1)',
  },
  dataTable: {
    marginTop: 4,
  },
  dataRow: {
    flexDirection: 'row',
    paddingVertical: 4,
  },
  dataLabel: {
    fontWeight: '600',
    fontSize: 12,
    width: 100,
    color: '#666',
  },
  dataValue: {
    fontSize: 12,
    flex: 1,
  },
  dataCell: {
    padding: 4,
  },
  jsonData: {
    fontFamily: 'monospace',
    fontSize: 11,
    color: '#666',
    backgroundColor: '#f5f5f5',
    padding: 8,
    borderRadius: 8,
    marginTop: 8,
  },
  suggestedActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginTop: 8,
  },
  suggestedAction: {
    backgroundColor: '#f0f6ed',
    borderRadius: 12,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  suggestedActionText: {
    fontSize: 11,
    color: '#16734A',
    fontWeight: '500',
  },
  loadingIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 16,
    gap: 8,
  },
  loadingText: {
    fontSize: 13,
    color: '#999',
  },
  inputContainer: {
    padding: 16,
    borderTopWidth: 1,
    borderColor: '#eee',
  },
  input: {
    flex: 1,
    backgroundColor: '#f5f5f5',
    borderRadius: 24,
    paddingHorizontal: 16,
    paddingVertical: 10,
    fontSize: 15,
    color: '#333',
    marginRight: 8,
  },
  sendButton: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: '#16734A',
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonDisabled: {
    opacity: 0.5,
  },
  noData: {
    textAlign: 'center',
    color: '#999',
    padding: 16,
  },
});

export default CopilotScreen;