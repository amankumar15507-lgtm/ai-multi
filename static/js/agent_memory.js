/**
 * AgentMemory - IndexedDB Memory System for State Machine Agent
 * Stores learned URLs, task history, and patterns
 */

class AgentMemory {
    constructor() {
        this.dbName = 'AgentMemoryDB';
        this.dbVersion = 1;
        this.db = null;
        this.isReady = false;
    }

    /**
     * Initialize IndexedDB
     */
    async init() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(this.dbName, this.dbVersion);

            request.onerror = (event) => {
                console.error('[MEMORY] IndexedDB error:', event.target.error);
                reject(event.target.error);
            };

            request.onsuccess = (event) => {
                this.db = event.target.result;
                this.isReady = true;
                console.log('[MEMORY] IndexedDB initialized');
                resolve(this.db);
            };

            request.onupgradeneeded = (event) => {
                const db = event.target.result;

                // Store 1: Learned URLs (from searches)
                if (!db.objectStoreNames.contains('learnedUrls')) {
                    const urlStore = db.createObjectStore('learnedUrls', { keyPath: 'keyword' });
                    urlStore.createIndex('url', 'url', { unique: false });
                    urlStore.createIndex('lastUsed', 'lastUsed', { unique: false });
                    urlStore.createIndex('successCount', 'successCount', { unique: false });
                }

                // Store 2: Task History
                if (!db.objectStoreNames.contains('taskHistory')) {
                    const taskStore = db.createObjectStore('taskHistory', { keyPath: 'id', autoIncrement: true });
                    taskStore.createIndex('task', 'task', { unique: false });
                    taskStore.createIndex('timestamp', 'timestamp', { unique: false });
                    taskStore.createIndex('success', 'success', { unique: false });
                }

                // Store 3: Agent Patterns (what worked before)
                if (!db.objectStoreNames.contains('patterns')) {
                    const patternStore = db.createObjectStore('patterns', { keyPath: 'pattern' });
                    patternStore.createIndex('agent', 'agent', { unique: false });
                    patternStore.createIndex('successRate', 'successRate', { unique: false });
                }

                // Store 5: Navigation Patterns (wrong/correct paths)
                if (!db.objectStoreNames.contains('navPatterns')) {
                    const navStore = db.createObjectStore('navPatterns', { keyPath: 'url' });
                    navStore.createIndex('isWrong', 'isWrong', { unique: false });
                    navStore.createIndex('lastSeen', 'lastSeen', { unique: false });
                }

                console.log('[MEMORY] IndexedDB schema created');
            };
        });
    }

    /**
     * Store a learned URL (from search results)
     */
    async learnUrl(keyword, url, title = '') {
        if (!this.isReady) await this.init();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['learnedUrls'], 'readwrite');
            const store = transaction.objectStore('learnedUrls');

            // First check if exists
            const getRequest = store.get(keyword.toLowerCase());

            getRequest.onsuccess = () => {
                const existing = getRequest.result;
                const record = {
                    keyword: keyword.toLowerCase(),
                    url: url,
                    title: title,
                    lastUsed: new Date().toISOString(),
                    successCount: existing ? existing.successCount + 1 : 1,
                    createdAt: existing ? existing.createdAt : new Date().toISOString()
                };

                const putRequest = store.put(record);
                putRequest.onsuccess = () => {
                    console.log(`[MEMORY] Learned: "${keyword}" -> ${url}`);
                    resolve(record);
                };
                putRequest.onerror = () => reject(putRequest.error);
            };

            getRequest.onerror = () => reject(getRequest.error);
        });
    }

    /**
     * Get a previously learned URL for a keyword
     */
    async getLearnedUrl(keyword) {
        if (!this.isReady) await this.init();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['learnedUrls'], 'readonly');
            const store = transaction.objectStore('learnedUrls');
            const request = store.get(keyword.toLowerCase());

            request.onsuccess = () => {
                if (request.result) {
                    console.log(`[MEMORY] Found learned URL for "${keyword}": ${request.result.url}`);
                }
                resolve(request.result || null);
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Search for similar keywords (fuzzy match)
     */
    async findSimilarUrl(keyword) {
        if (!this.isReady) await this.init();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['learnedUrls'], 'readonly');
            const store = transaction.objectStore('learnedUrls');
            const request = store.getAll();

            request.onsuccess = () => {
                const allUrls = request.result;
                const searchTerms = keyword.toLowerCase().split(' ');

                // Find best match
                let bestMatch = null;
                let bestScore = 0;

                for (const record of allUrls) {
                    const recordTerms = record.keyword.split(' ');
                    let matchScore = 0;

                    for (const term of searchTerms) {
                        if (record.keyword.includes(term)) {
                            matchScore += 1;
                        }
                        for (const rTerm of recordTerms) {
                            if (rTerm.includes(term) || term.includes(rTerm)) {
                                matchScore += 0.5;
                            }
                        }
                    }

                    // Boost by success count
                    matchScore += record.successCount * 0.1;

                    if (matchScore > bestScore && matchScore >= 1) {
                        bestScore = matchScore;
                        bestMatch = record;
                    }
                }

                if (bestMatch) {
                    console.log(`[MEMORY] Found similar: "${keyword}" ~= "${bestMatch.keyword}" (score: ${bestScore})`);
                }
                resolve(bestMatch);
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Store task execution history
     */
    async recordTask(task, agents, success, output, toolsUsed = []) {
        if (!this.isReady) await this.init();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['taskHistory'], 'readwrite');
            const store = transaction.objectStore('taskHistory');

            const record = {
                task: task,
                agents: agents,
                success: success,
                output: output.substring(0, 500), // Truncate for storage
                toolsUsed: toolsUsed,
                timestamp: new Date().toISOString()
            };

            const request = store.add(record);
            request.onsuccess = () => {
                console.log(`[MEMORY] Recorded task: "${task.substring(0, 50)}..." (${success ? 'SUCCESS' : 'FAILED'})`);
                resolve(record);
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Get recent task history
     */
    async getTaskHistory(limit = 10) {
        if (!this.isReady) await this.init();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['taskHistory'], 'readonly');
            const store = transaction.objectStore('taskHistory');
            const request = store.getAll();

            request.onsuccess = () => {
                const tasks = request.result
                    .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
                    .slice(0, limit);
                resolve(tasks);
            };
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Store state machine execution flow
     */
    async recordStateFlow(workflowId, states, success) {
        if (!this.isReady) await this.init();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['stateHistory'], 'readwrite');
            const store = transaction.objectStore('stateHistory');

            const record = {
                workflow: workflowId,
                states: states,
                success: success,
                timestamp: new Date().toISOString()
            };

            const request = store.add(record);
            request.onsuccess = () => resolve(record);
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Get all learned URLs (for API sync)
     */
    async getAllLearnedUrls() {
        if (!this.isReady) await this.init();

        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['learnedUrls'], 'readonly');
            const store = transaction.objectStore('learnedUrls');
            const request = store.getAll();

            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Export all memory for backend sync
     */
    async exportMemory() {
        const learnedUrls = await this.getAllLearnedUrls();
        const taskHistory = await this.getTaskHistory(50);

        return {
            learnedUrls: learnedUrls,
            taskHistory: taskHistory,
            exportedAt: new Date().toISOString()
        };
    }

    /**
     * Import memory from backend
     */
    async importMemory(data) {
        if (!this.isReady) await this.init();

        // Import learned URLs
        if (data.learnedUrls) {
            for (const url of data.learnedUrls) {
                await this.learnUrl(url.keyword, url.url, url.title);
            }
        }

        console.log('[MEMORY] Imported memory from backend');
    }

    /**
     * Mark a URL as "wrong" or "correct" for learning
     */
    async markNavigation(url, isWrong, reason = '') {
        if (!this.isReady) await this.init();
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['navPatterns'], 'readwrite');
            const store = transaction.objectStore('navPatterns');
            const record = {
                url: url,
                isWrong: isWrong,
                reason: reason,
                lastSeen: new Date().toISOString(),
                hits: 1
            };
            const request = store.put(record);
            request.onsuccess = () => resolve(record);
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Check if a URL is known as "wrong"
     */
    async isWrongUrl(url) {
        if (!this.isReady) await this.init();
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction(['navPatterns'], 'readonly');
            const store = transaction.objectStore('navPatterns');
            const request = store.get(url);
            request.onsuccess = () => resolve(request.result && request.result.isWrong);
            request.onerror = () => reject(request.error);
        });
    }

    /**
     * Calculate memory usage in KB
     */
    async getMemorySize() {
        if (!this.isReady) await this.init();
        let totalSize = 0;
        const stores = ['learnedUrls', 'taskHistory', 'patterns', 'stateHistory', 'navPatterns'];

        for (const storeName of stores) {
            const transaction = this.db.transaction([storeName], 'readonly');
            const store = transaction.objectStore(storeName);
            const request = store.getAll();

            await new Promise((resolve) => {
                request.onsuccess = () => {
                    const size = new TextEncoder().encode(JSON.stringify(request.result)).length;
                    totalSize += size;
                    resolve();
                };
            });
        }
        return (totalSize / 1024).toFixed(2); // Size in KB
    }

    /**
     * Clear all memory (for testing)
     */
    async clearAll() {
        if (!this.isReady) await this.init();

        const stores = ['learnedUrls', 'taskHistory', 'patterns', 'stateHistory'];

        for (const storeName of stores) {
            const transaction = this.db.transaction([storeName], 'readwrite');
            const store = transaction.objectStore(storeName);
            store.clear();
        }

        console.log('[MEMORY] All memory cleared');
    }

    /**
     * Get memory stats
     */
    async getStats() {
        if (!this.isReady) await this.init();

        const learnedUrls = await this.getAllLearnedUrls();
        const taskHistory = await this.getTaskHistory(100);
        const memSize = await this.getMemorySize();

        const successfulTasks = taskHistory.filter(t => t.success).length;

        return {
            totalLearnedUrls: learnedUrls.length,
            totalTasks: taskHistory.length,
            successfulTasks: successfulTasks,
            successRate: taskHistory.length > 0 ? (successfulTasks / taskHistory.length * 100).toFixed(1) : 0,
            memoryUsageKB: memSize
        };
    }
}

// Global instance
const agentMemory = new AgentMemory();

// Auto-initialize
document.addEventListener('DOMContentLoaded', async () => {
    try {
        await agentMemory.init();
        console.log('[MEMORY] Agent Memory System ready');
    } catch (error) {
        console.error('[MEMORY] Failed to initialize:', error);
    }
});
