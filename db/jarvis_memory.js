/**
 * JARVIS Conversation Memory - IndexedDB Manager
 * 
 * Manages persistent storage of conversations with context memory
 * Features:
 * - Store complete conversation history
 * - Retrieve conversations by session
 * - Context-aware memory across sessions
 * - Efficient querying and retrieval
 */

class JARVISMemory {
    constructor() {
        this.dbName = 'JARVISConversations';
        this.version = 1;
        this.db = null;
        this.currentSessionId = this.generateSessionId();
    }

    /**
     * Initialize the database
     */
    async init() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(this.dbName, this.version);

            request.onerror = () => {
                console.error('IndexedDB error:', request.error);
                reject(request.error);
            };

            request.onsuccess = () => {
                this.db = request.result;
                console.log('✓ JARVIS Memory initialized');
                resolve(this.db);
            };

            request.onupgradeneeded = (event) => {
                const db = event.target.result;

                // Conversations store
                if (!db.objectStoreNames.contains('conversations')) {
                    const conversationStore = db.createObjectStore('conversations', {
                        keyPath: 'id',
                        autoIncrement: true
                    });

                    // Indexes for efficient querying
                    conversationStore.createIndex('sessionId', 'sessionId', { unique: false });
                    conversationStore.createIndex('timestamp', 'timestamp', { unique: false });
                    conversationStore.createIndex('language', 'language', { unique: false });
                }

                // Sessions store
                if (!db.objectStoreNames.contains('sessions')) {
                    const sessionStore = db.createObjectStore('sessions', {
                        keyPath: 'sessionId'
                    });

                    sessionStore.createIndex('createdAt', 'createdAt', { unique: false });
                    sessionStore.createIndex('lastActivity', 'lastActivity', { unique: false });
                }

                console.log('✓ Database schema created');
            };
        });
    }

    /**
     * Generate unique session ID
     */
    generateSessionId() {
        return `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    }

    /**
     * Start a new conversation session
     */
    async startNewSession() {
        this.currentSessionId = this.generateSessionId();

        const session = {
            sessionId: this.currentSessionId,
            createdAt: new Date().toISOString(),
            lastActivity: new Date().toISOString(),
            messageCount: 0,
            languages: []
        };

        await this.saveSession(session);
        return this.currentSessionId;
    }

    /**
     * Save session metadata
     */
    async saveSession(session) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['sessions'], 'readwrite');
            const store = transaction.objectStore('sessions');
            const request = store.put(session);

            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Update session activity
     */
    async updateSessionActivity(sessionId) {
        const session = await this.getSession(sessionId);
        if (session) {
            session.lastActivity = new Date().toISOString();
            session.messageCount = (session.messageCount || 0) + 1;
            await this.saveSession(session);
        }
    }

    /**
     * Get session by ID
     */
    async getSession(sessionId) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['sessions'], 'readonly');
            const store = transaction.objectStore('sessions');
            const request = store.get(sessionId);

            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Save a conversation message
     */
    async saveMessage(message) {
        const conversationEntry = {
            sessionId: this.currentSessionId,
            timestamp: new Date().toISOString(),
            userMessage: message.userMessage,
            aiResponse: message.aiResponse,
            language: message.language,
            transcriptionConfidence: message.transcriptionConfidence,
            detectedLanguage: message.detectedLanguage,
            timings: message.timings,
            metadata: {
                sttEngine: message.sttEngine,
                ttsEngine: message.ttsEngine,
                llmModel: message.llmModel || 'llama-3.3-70b-versatile'
            }
        };

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['conversations'], 'readwrite');
            const store = transaction.objectStore('conversations');
            const request = store.add(conversationEntry);

            request.onsuccess = async () => {
                await this.updateSessionActivity(this.currentSessionId);
                resolve(request.result);
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Get all messages for current session
     */
    async getCurrentSessionMessages() {
        return this.getSessionMessages(this.currentSessionId);
    }

    /**
     * Get all messages for a specific session
     */
    async getSessionMessages(sessionId) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['conversations'], 'readonly');
            const store = transaction.objectStore('conversations');
            const index = store.index('sessionId');
            const request = index.getAll(sessionId);

            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Get conversation history for context (last N messages)
     */
    async getContextHistory(limit = 10) {
        const messages = await this.getCurrentSessionMessages();

        // Return last N messages formatted for LLM
        return messages.slice(-limit).map(msg => [
            { role: 'user', content: msg.userMessage },
            { role: 'assistant', content: msg.aiResponse }
        ]).flat();
    }

    /**
     * Get all sessions (for history browser)
     */
    async getAllSessions() {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['sessions'], 'readonly');
            const store = transaction.objectStore('sessions');
            const index = store.index('lastActivity');
            const request = index.openCursor(null, 'prev'); // Descending order

            const sessions = [];
            request.onsuccess = (event) => {
                const cursor = event.target.result;
                if (cursor) {
                    sessions.push(cursor.value);
                    cursor.continue();
                } else {
                    resolve(sessions);
                }
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Search conversations by text
     */
    async searchConversations(searchText) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['conversations'], 'readonly');
            const store = transaction.objectStore('conversations');
            const request = store.getAll();

            request.onsuccess = () => {
                const allMessages = request.result;
                const searchLower = searchText.toLowerCase();

                const results = allMessages.filter(msg =>
                    msg.userMessage.toLowerCase().includes(searchLower) ||
                    msg.aiResponse.toLowerCase().includes(searchLower)
                );

                resolve(results);
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Delete a session and its messages
     */
    async deleteSession(sessionId) {
        // Delete all messages in session
        const messages = await this.getSessionMessages(sessionId);

        const deletePromises = messages.map(msg => {
            return new Promise((resolve, reject) => {
                const transaction = this.db.transaction(['conversations'], 'readwrite');
                const store = transaction.objectStore('conversations');
                const request = store.delete(msg.id);

                request.onsuccess = () => resolve();
                request.onerror = () => reject(request.error);
            });
        });

        await Promise.all(deletePromises);

        // Delete session metadata
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['sessions'], 'readwrite');
            const store = transaction.objectStore('sessions');
            const request = store.delete(sessionId);

            request.onsuccess = () => resolve();
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Clear all data
     */
    async clearAllData() {
        const promises = [
            new Promise((resolve, reject) => {
                const transaction = this.db.transaction(['conversations'], 'readwrite');
                const store = transaction.objectStore('conversations');
                const request = store.clear();

                request.onsuccess = () => resolve();
                request.onerror = () => reject(request.error);
            }),
            new Promise((resolve, reject) => {
                const transaction = this.db.transaction(['sessions'], 'readwrite');
                const store = transaction.objectStore('sessions');
                const request = store.clear();

                request.onsuccess = () => resolve();
                request.onerror = () => reject(request.error);
            })
        ];

        await Promise.all(promises);
        this.currentSessionId = this.generateSessionId();
    }

    /**
     * Get statistics
     */
    async getStatistics() {
        const sessions = await this.getAllSessions();
        const currentMessages = await this.getCurrentSessionMessages();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['conversations'], 'readonly');
            const store = transaction.objectStore('conversations');
            const request = store.count();

            request.onsuccess = () => {
                resolve({
                    totalSessions: sessions.length,
                    totalMessages: request.result,
                    currentSessionMessages: currentMessages.length,
                    storageSize: this.estimateStorageSize(sessions, currentMessages)
                });
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Estimate storage size (rough calculation)
     */
    estimateStorageSize(sessions, messages) {
        const sessionSize = JSON.stringify(sessions).length;
        const messageSize = JSON.stringify(messages).length;
        const totalBytes = sessionSize + messageSize;

        if (totalBytes < 1024) return `${totalBytes} B`;
        if (totalBytes < 1024 * 1024) return `${(totalBytes / 1024).toFixed(2)} KB`;
        return `${(totalBytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    /**
     * Export all data as JSON
     */
    async exportData() {
        const sessions = await this.getAllSessions();
        const allMessages = await new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['conversations'], 'readonly');
            const store = transaction.objectStore('conversations');
            const request = store.getAll();

            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });

        return {
            exportDate: new Date().toISOString(),
            version: this.version,
            sessions: sessions,
            conversations: allMessages
        };
    }

    /**
     * Import data from JSON
     */
    async importData(data) {
        // Clear existing data
        await this.clearAllData();

        // Import sessions
        for (const session of data.sessions) {
            await this.saveSession(session);
        }

        // Import conversations
        for (const message of data.conversations) {
            await new Promise((resolve, reject) => {
                const transaction = this.db.transaction(['conversations'], 'readwrite');
                const store = transaction.objectStore('conversations');
                const request = store.add(message);

                request.onsuccess = () => resolve();
                request.onerror = () => reject(request.error);
            });
        }
    }
}

// Export for use
if (typeof module !== 'undefined' && module.exports) {
    module.exports = JARVISMemory;
}
