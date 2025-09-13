/**
 * Session Manager - Handles session timeout and keep-alive functionality
 */

const SessionManager = {
    // Configuration
    keepAliveInterval: 5 * 60 * 1000, // 5 minutes in milliseconds
    keepAliveUrl: '/keep-alive',
    inactivityTimeout: 25 * 60 * 1000, // 25 minutes in milliseconds (slightly less than server timeout)
    warningTime: 5 * 60 * 1000, // Show warning 5 minutes before timeout
    countdownInterval: 1000, // Update countdown every second
    
    // State variables
    timer: null,
    lastActivity: Date.now(),
    countdownTimer: null,
    timeRemaining: 0,
    
    /**
     * Initialize the session manager
     */
    init: function() {
        // Only initialize if user is logged in
        if (!this.isLoggedIn()) {
            return;
        }
        
        // Set up activity listeners
        this.setupActivityListeners();
        
        // Create timeout warning dialog
        this.createTimeoutDialog();
        
        // Start the keep-alive timer
        this.startKeepAliveTimer();
        
        // Start the inactivity timer
        this.resetInactivityTimer();
        
        console.log('Session manager initialized');
    },
    
    /**
     * Create the timeout warning dialog
     */
    createTimeoutDialog: function() {
        // Create overlay
        const overlay = document.createElement('div');
        overlay.className = 'session-timeout-overlay';
        
        // Create dialog
        const dialog = document.createElement('div');
        dialog.className = 'session-timeout-dialog';
        
        // Dialog content
        dialog.innerHTML = `
            <h3>Session Timeout Warning</h3>
            <p>Your session will expire in <span class="session-timer">5:00</span> minutes due to inactivity.</p>
            <div class="session-timeout-actions">
                <button class="btn-continue">Continue Session</button>
                <button class="btn-logout">Logout Now</button>
            </div>
        `;
        
        // Add dialog to overlay
        overlay.appendChild(dialog);
        
        // Add overlay to body
        document.body.appendChild(overlay);
        
        // Add event listeners
        const continueBtn = dialog.querySelector('.btn-continue');
        const logoutBtn = dialog.querySelector('.btn-logout');
        
        continueBtn.addEventListener('click', () => {
            this.continueSession();
        });
        
        logoutBtn.addEventListener('click', () => {
            window.location.href = '/logout';
        });
        
        // Add stylesheet
        if (!document.querySelector('link[href*="session-timeout-dialog.css"]')) {
            const link = document.createElement('link');
            link.rel = 'stylesheet';
            link.href = '/static/session-timeout-dialog.css';
            document.head.appendChild(link);
        }
    },
    
    /**
     * Check if user is logged in
     */
    isLoggedIn: function() {
        // Simple check for login status - adjust based on your application
        return document.body.classList.contains('logged-in') || 
               window.location.pathname.includes('/dashboard');
    },
    
    /**
     * Set up event listeners to detect user activity
     */
    setupActivityListeners: function() {
        const events = ['mousedown', 'mousemove', 'keypress', 'scroll', 'touchstart'];
        const self = this;
        
        events.forEach(function(event) {
            document.addEventListener(event, function() {
                self.userActivity();
            }, { passive: true });
        });
    },
    
    /**
     * Handle user activity
     */
    userActivity: function() {
        this.lastActivity = Date.now();
        this.resetInactivityTimer();
    },
    
    /**
     * Start the keep-alive timer
     */
    startKeepAliveTimer: function() {
        const self = this;
        
        // Clear any existing timer
        if (this.keepAliveTimer) {
            clearInterval(this.keepAliveTimer);
        }
        
        // Set up new timer
        this.keepAliveTimer = setInterval(function() {
            // Only send keep-alive if there was activity since last keep-alive
            if (Date.now() - self.lastActivity < self.keepAliveInterval) {
                self.sendKeepAlive();
            }
        }, this.keepAliveInterval);
    },
    
    /**
     * Send keep-alive request to server
     */
    sendKeepAlive: function() {
        fetch(this.keepAliveUrl, {
            method: 'GET',
            headers: {
                'X-Requested-With': 'XMLHttpRequest'
            },
            credentials: 'same-origin'
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                console.log('Session refreshed');
            }
        })
        .catch(error => {
            console.error('Error refreshing session:', error);
        });
    },
    
    /**
     * Reset the inactivity timer
     */
    resetInactivityTimer: function() {
        const self = this;
        
        // Clear any existing timer
        if (this.inactivityTimer) {
            clearTimeout(this.inactivityTimer);
        }
        
        // Set up warning timer
        const warningDelay = this.inactivityTimeout - this.warningTime;
        this.inactivityTimer = setTimeout(function() {
            self.showTimeoutWarning();
        }, warningDelay);
    },
    
    /**
     * Show the session timeout warning dialog
     */
    showTimeoutWarning: function() {
        const overlay = document.querySelector('.session-timeout-overlay');
        if (overlay) {
            overlay.style.display = 'flex';
            
            // Set initial time remaining
            this.timeRemaining = this.warningTime;
            this.updateCountdown();
            
            // Start countdown timer
            this.countdownTimer = setInterval(() => {
                this.timeRemaining -= this.countdownInterval;
                this.updateCountdown();
                
                // If time is up, handle timeout
                if (this.timeRemaining <= 0) {
                    clearInterval(this.countdownTimer);
                    this.handleSessionTimeout();
                }
            }, this.countdownInterval);
        }
    },
    
    /**
     * Update the countdown timer in the warning dialog
     */
    updateCountdown: function() {
        const timerElement = document.querySelector('.session-timer');
        if (timerElement) {
            const minutes = Math.floor(this.timeRemaining / 60000);
            const seconds = Math.floor((this.timeRemaining % 60000) / 1000);
            timerElement.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
        }
    },
    
    /**
     * Continue the session when user clicks the continue button
     */
    continueSession: function() {
        // Hide the warning dialog
        const overlay = document.querySelector('.session-timeout-overlay');
        if (overlay) {
            overlay.style.display = 'none';
        }
        
        // Clear the countdown timer
        if (this.countdownTimer) {
            clearInterval(this.countdownTimer);
        }
        
        // Send keep-alive request
        this.sendKeepAlive();
        
        // Reset the inactivity timer
        this.userActivity();
    },
    
    /**
     * Handle session timeout due to inactivity
     */
    handleSessionTimeout: function() {
        // Hide the warning dialog if it's showing
        const overlay = document.querySelector('.session-timeout-overlay');
        if (overlay) {
            overlay.style.display = 'none';
        }
        
        // Clear the countdown timer
        if (this.countdownTimer) {
            clearInterval(this.countdownTimer);
        }
        
        // Redirect to logout
        window.location.href = '/logout';
    }
};

// Initialize session manager when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    SessionManager.init();
});