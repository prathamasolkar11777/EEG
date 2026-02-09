
// services/socket.js

class EEGWebSocket {
    constructor(url) {
        this.url = url;
        this.socket = null;
        this.listeners = new Set();
        this.statusListeners = new Set();
        this.isConnected = false;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.shouldReconnect = true;
    }

    connect() {
        if (this.socket && (this.socket.readyState === WebSocket.OPEN || this.socket.readyState === WebSocket.CONNECTING)) {
            console.log("Socket already connected or connecting");
            return;
        }

        // Debounce connection to handle React StrictMode or rapid re-mounts
        if (this.connectionTimeout) {
            clearTimeout(this.connectionTimeout);
        }

        this.connectionTimeout = setTimeout(() => {
            this.shouldReconnect = true;
            this.socket = new WebSocket(this.url);

            this.socket.onopen = () => {
                console.log('WebSocket Connected');
                this.isConnected = true;
                this.reconnectAttempts = 0;
                this.notifyStatus(true);
            };

            this.socket.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.notify(data);
                } catch (e) {
                    console.error('Error parsing WebSocket message:', e);
                }
            };

            this.socket.onclose = () => {
                console.log('WebSocket Disconnected');
                this.isConnected = false;
                this.notifyStatus(false);
                if (this.shouldReconnect) {
                    this.retryConnection();
                }
            };

            this.socket.onerror = (error) => {
                console.error('WebSocket Error:', error);
                // Verify if socket is open before closing
                if (this.socket && this.socket.readyState === WebSocket.OPEN) {
                    this.socket.close();
                }
            };
        }, 100); // 100ms delay
    }

    retryConnection() {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            const timeout = Math.min(1000 * (2 ** this.reconnectAttempts), 5000); // Exponential backoff max 5s
            console.log(`Retrying connection in ${timeout}ms... Attempt ${this.reconnectAttempts + 1}`);

            setTimeout(() => {
                this.reconnectAttempts++;
                this.connect();
            }, timeout);
        } else {
            console.log("Max reconnect attempts reached.");
        }
    }

    subscribe(callback) {
        this.listeners.add(callback);
        return () => this.listeners.delete(callback);
    }

    onStatusChange(callback) {
        this.statusListeners.add(callback);
        // Immediately notify current status
        callback(this.isConnected);
        return () => this.statusListeners.delete(callback);
    }

    notify(data) {
        for (const listener of this.listeners) {
            listener(data);
        }
    }

    notifyStatus(status) {
        for (const listener of this.statusListeners) {
            listener(status);
        }
    }

    disconnect() {
        // Clear any pending connection attempt
        if (this.connectionTimeout) {
            clearTimeout(this.connectionTimeout);
            this.connectionTimeout = null;
        }

        this.shouldReconnect = false;
        this.isConnected = false; // Reset state
        this.notifyStatus(false); // Ensure UI knows we are disconnected

        if (this.socket) {
            // Prevent triggers during intentional disconnect
            this.socket.onmessage = null;
            this.socket.onclose = null;
            this.socket.onerror = null;

            if (this.socket.readyState === WebSocket.OPEN) {
                try {
                    this.socket.close();
                } catch (e) {
                    console.warn("Socket close error:", e);
                }
            } else if (this.socket.readyState === WebSocket.CONNECTING) {
                // If connecting, we can't close immediately without error in some browsers.
                // We assign a special onopen handler to close it as soon as it opens.
                this.socket.onopen = () => {
                    try {
                        this.socket.close();
                    } catch (e) {
                        console.warn("Socket close error (delayed):", e);
                    }
                };
            }
            this.socket = null;
        }
    }
}

const getWebSocketUrl = () => {
    // If VITE_WS_URL is set, use it
    if (import.meta.env.VITE_WS_URL) {
        return import.meta.env.VITE_WS_URL;
    }
    // Otherwise, construct based on current location (assuming same host)
    // If running in dev with proxy, this works if we point to current host.
    // If accessing via IP, this works.
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    // If in dev mode (Vite typically 5173), we might want to default to localhost:8000
    // But if we use proxy in vite.config.js, we can just use /ws/data on current host?
    // Vite proxy handles WS upgrade.
    // Let's try to be smart: if localhost, use 8000. If not, use relative.
    
    // For now, let's stick to the robust hardcoded default if env is missing, but allow override.
    // And allow dynamic hostname replacement.
    
    const host = window.location.hostname;
    return `${protocol}//${host}:8000/ws/data`;
};

export const eegSocket = new EEGWebSocket(getWebSocketUrl());
