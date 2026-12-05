"use client";

import { useState, useCallback, useEffect } from "react";
import { usePWA } from "@/components/PWAProvider";

interface QueuedRequest {
  id: string;
  url: string;
  method: string;
  headers: Record<string, string>;
  body?: string;
  timestamp: number;
  retries: number;
  resolve: (value: Response) => void;
  reject: (reason: Error) => void;
}

const MAX_RETRIES = 3;
const RETRY_DELAY = 1000;
const DB_NAME = "kriyopay-offline";
const STORE_NAME = "requests";

class OfflineQueue {
  private db: IDBDatabase | null = null;
  public queue: QueuedRequest[] = [];
  private processing = false;

  async init() {
    return new Promise<void>((resolve, reject) => {
      const request = indexedDB.open(DB_NAME, 1);
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        this.db = request.result;
        this.loadQueue();
        resolve();
      };
      request.onupgradeneeded = (event) => {
        const db = (event.target as IDBOpenDBRequest).result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          db.createObjectStore(STORE_NAME, { keyPath: "id" });
        }
      };
    });
  }

  private async loadQueue() {
    if (!this.db) return;
    const transaction = this.db.transaction(STORE_NAME, "readonly");
    const store = transaction.objectStore(STORE_NAME);
    const request = store.getAll();
    request.onsuccess = () => {
      this.queue = request.result || [];
      this.processQueue();
    };
  }

  async enqueue(request: Omit<QueuedRequest, "id" | "timestamp" | "retries">) {
    const id = crypto.randomUUID();
    const queuedRequest: QueuedRequest = {
      ...request,
      id,
      timestamp: Date.now(),
      retries: 0,
    };

    if (!this.db) await this.init();

    return new Promise<void>((resolve, reject) => {
      const transaction = this.db!.transaction(STORE_NAME, "readwrite");
      const store = transaction.objectStore(STORE_NAME);
      const request = store.add(queuedRequest);
      request.onsuccess = () => {
        this.queue.push(queuedRequest);
        this.processQueue();
        resolve();
      };
      request.onerror = () => reject(request.error);
    });
  }

  private async removeFromQueue(id: string) {
    if (!this.db) return;
    return new Promise<void>((resolve) => {
      const transaction = this.db!.transaction(STORE_NAME, "readwrite");
      const store = transaction.objectStore(STORE_NAME);
      const request = store.delete(id);
      request.onsuccess = () => {
        this.queue = this.queue.filter((r) => r.id !== id);
        resolve();
      };
    });
  }

  private async updateRetryCount(id: string, retries: number) {
    if (!this.db) return;
    const request = this.queue.find((r) => r.id === id);
    if (!request) return;
    request.retries = retries;

    return new Promise<void>((resolve) => {
      const transaction = this.db!.transaction(STORE_NAME, "readwrite");
      const store = transaction.objectStore(STORE_NAME);
      const putRequest = store.put(request);
      putRequest.onsuccess = () => resolve();
    });
  }

  public async processQueue() {
    if (this.processing || this.queue.length === 0 || !navigator.onLine) return;

    this.processing = true;

    while (this.queue.length > 0 && navigator.onLine) {
      const request = this.queue[0];

      try {
        const response = await fetch(request.url, {
          method: request.method,
          headers: request.headers,
          body: request.body,
        });

        if (response.ok || response.status < 500) {
          request.resolve(response);
          await this.removeFromQueue(request.id);
        } else {
          // Retry on 5xx errors
          if (request.retries < MAX_RETRIES) {
            await this.updateRetryCount(request.id, request.retries + 1);
            await new Promise((r) =>
              setTimeout(r, RETRY_DELAY * (request.retries + 1)),
            );
          } else {
            request.reject(
              new Error(`Max retries exceeded: ${response.status}`),
            );
            await this.removeFromQueue(request.id);
          }
        }
      } catch (error) {
        // Network error, retry
        if (request.retries < MAX_RETRIES) {
          await this.updateRetryCount(request.id, request.retries + 1);
          await new Promise((r) =>
            setTimeout(r, RETRY_DELAY * (request.retries + 1)),
          );
        } else {
          request.reject(error as Error);
          await this.removeFromQueue(request.id);
        }
      }
    }

    this.processing = false;
  }
}

const offlineQueue = new OfflineQueue();

export function useOfflineQueue() {
  const { isOnline } = usePWA();
  const [pendingCount, setPendingCount] = useState(0);

  useEffect(() => {
    offlineQueue.init().then(() => {
      setPendingCount(offlineQueue.queue.length);
    });
  }, []);

  useEffect(() => {
    if (isOnline) {
      offlineQueue.processQueue();
    }
    const interval = setInterval(() => {
      setPendingCount(offlineQueue.queue.length);
    }, 5000);
    return () => clearInterval(interval);
  }, [isOnline]);

  const queueRequest = useCallback(
    async (url: string, options: RequestInit = {}): Promise<Response> => {
      if (isOnline) {
        try {
          return await fetch(url, options);
        } catch (error) {
          // Fall through to queue
        }
      }

      return new Promise((resolve, reject) => {
        offlineQueue.enqueue({
          url,
          method: options.method || "GET",
          headers: (options.headers as Record<string, string>) || {},
          body: options.body as string,
          resolve,
          reject,
        });
      });
    },
    [isOnline],
  );

  return { queueRequest, pendingCount, isOnline };
}
