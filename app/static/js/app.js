/**
 * KinderCare Media Sync - Frontend Application
 */

class KinderCareSync {
    constructor() {
        this.sessionId = null;
        this.eventSource = null;
        this.isValidated = false;

        this.initializeElements();
        this.initializeEventListeners();
        this.checkFfmpeg();
    }

    initializeElements() {
        // Inputs
        this.cookieInput = document.getElementById('cookie-input');
        this.childIdInput = document.getElementById('child-id-input');
        this.addCaptionCheckbox = document.getElementById('add-caption');
        this.maxItemsSelect = document.getElementById('max-items');

        // Buttons
        this.validateBtn = document.getElementById('validate-btn');
        this.startBtn = document.getElementById('start-btn');
        this.cancelBtn = document.getElementById('cancel-btn');
        this.retryBtn = document.getElementById('retry-btn');
        this.newDownloadBtn = document.getElementById('new-download-btn');
        this.downloadLink = document.getElementById('download-link');

        // Sections
        this.cookieSection = document.getElementById('cookie-section');
        this.childIdSection = document.getElementById('childid-section');
        this.optionsSection = document.getElementById('options-section');
        this.progressSection = document.getElementById('progress-section');
        this.completeSection = document.getElementById('complete-section');
        this.errorSection = document.getElementById('error-section');

        // Status elements
        this.validationStatus = document.getElementById('validation-status');
        this.progressFill = document.querySelector('.progress-fill');
        this.progressPercent = document.querySelector('.progress-percent');
        this.progressDetails = document.querySelector('.progress-details');
        this.progressMessage = document.getElementById('progress-message');
        this.completeMessage = document.getElementById('complete-message');
        this.errorMessage = document.getElementById('error-message');
    }

    initializeEventListeners() {
        this.validateBtn.addEventListener('click', () => this.validateCredentials());
        this.startBtn.addEventListener('click', () => this.startSync());
        this.cancelBtn.addEventListener('click', () => this.cancelSync());
        this.retryBtn.addEventListener('click', () => this.resetUI());
        this.newDownloadBtn.addEventListener('click', () => this.resetUI());

        // Enable start button after validation
        this.cookieInput.addEventListener('input', () => this.onInputChange());
        this.childIdInput.addEventListener('input', () => this.onInputChange());
    }

    onInputChange() {
        // Reset validation when inputs change
        this.isValidated = false;
        this.startBtn.disabled = true;
        this.validationStatus.classList.add('hidden');
    }

    async checkFfmpeg() {
        try {
            const response = await fetch('/api/check-ffmpeg');
            const data = await response.json();
            if (!data.available) {
                this.showStatus('warning', 'Note: ffmpeg is not installed. Videos will not be downloaded. Install ffmpeg for full functionality.');
            }
        } catch (error) {
            // Silently fail - not critical
        }
    }

    async validateCredentials() {
        const cookie = this.cookieInput.value.trim();
        const childId = this.childIdInput.value.trim();

        if (!cookie) {
            this.showStatus('error', 'Please enter your session cookie.');
            return;
        }

        if (!childId) {
            this.showStatus('error', 'Please enter your child ID.');
            return;
        }

        this.validateBtn.disabled = true;
        this.validateBtn.textContent = 'Validating...';

        try {
            const response = await fetch('/api/validate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ cookie, child_id: childId })
            });

            const data = await response.json();

            if (data.valid) {
                this.isValidated = true;
                this.startBtn.disabled = false;
                this.showStatus('success', data.message);
            } else {
                this.isValidated = false;
                this.startBtn.disabled = true;
                this.showStatus('error', data.message);
            }
        } catch (error) {
            this.showStatus('error', 'Failed to validate credentials. Please check your internet connection.');
        } finally {
            this.validateBtn.disabled = false;
            this.validateBtn.textContent = 'Validate Credentials';
        }
    }

    async startSync() {
        if (!this.isValidated) {
            this.showStatus('error', 'Please validate your credentials first.');
            return;
        }

        const config = {
            cookie: this.cookieInput.value.trim(),
            child_id: this.childIdInput.value.trim(),
            add_caption: this.addCaptionCheckbox.checked,
            max_items: parseInt(this.maxItemsSelect.value, 10)
        };

        this.showProgressSection();

        try {
            const response = await fetch('/api/start-sync', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            const data = await response.json();

            if (data.error) {
                this.showError(data.error);
                return;
            }

            this.sessionId = data.session_id;
            this.connectToProgressStream();
        } catch (error) {
            this.showError('Failed to start download. Please try again.');
        }
    }

    connectToProgressStream() {
        if (this.eventSource) {
            this.eventSource.close();
        }

        this.eventSource = new EventSource(`/api/progress/${this.sessionId}`);

        this.eventSource.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleProgressUpdate(data);
        };

        this.eventSource.onerror = () => {
            // Connection error - check if download completed
            setTimeout(() => this.checkStatus(), 1000);
        };
    }

    handleProgressUpdate(data) {
        switch (data.status) {
            case 'scanning':
                this.updateProgress(0, 0, 'Scanning for media...');
                break;

            case 'downloading':
            case 'processing':
                this.updateProgress(data.percent, data.total,
                    `${data.current} of ${data.total} - ${data.filename || 'Processing...'}`);
                break;

            case 'packaging':
                this.updateProgress(100, data.total, 'Creating ZIP file...');
                break;

            case 'complete':
                this.handleComplete(data);
                break;

            case 'error':
                this.showError(data.error || data.message);
                break;

            case 'cancelled':
                this.showError('Download was cancelled.');
                break;
        }

        if (data.message) {
            this.progressMessage.textContent = data.message;
        }
    }

    updateProgress(percent, total, details) {
        this.progressFill.style.width = `${percent}%`;
        this.progressPercent.textContent = `${percent}%`;
        this.progressDetails.textContent = details;
    }

    handleComplete(data) {
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }

        this.progressSection.classList.add('hidden');
        this.completeSection.classList.remove('hidden');

        this.completeMessage.textContent = data.message || 'Your photos are ready for download!';

        if (data.download_url) {
            this.downloadLink.href = data.download_url;
        }
    }

    async cancelSync() {
        if (!this.sessionId) return;

        try {
            await fetch(`/api/cancel/${this.sessionId}`, { method: 'POST' });
        } catch (error) {
            // Ignore errors during cancel
        }

        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }

        this.resetUI();
    }

    async checkStatus() {
        if (!this.sessionId) return;

        try {
            const response = await fetch(`/api/status/${this.sessionId}`);
            const data = await response.json();

            if (data.status === 'complete') {
                this.handleComplete({ download_url: `/download/${this.sessionId}` });
            } else if (data.status === 'error') {
                this.showError('Download failed. Please try again.');
            }
        } catch (error) {
            // Silently fail
        }
    }

    showProgressSection() {
        // Hide form sections
        this.cookieSection.classList.add('disabled');
        this.childIdSection.classList.add('disabled');
        this.optionsSection.classList.add('disabled');
        this.validateBtn.disabled = true;
        this.startBtn.disabled = true;
        this.validationStatus.classList.add('hidden');

        // Show progress
        this.progressSection.classList.remove('hidden');
        this.completeSection.classList.add('hidden');
        this.errorSection.classList.add('hidden');

        // Reset progress bar
        this.updateProgress(0, 0, 'Starting...');
        this.progressMessage.textContent = '';
    }

    showError(message) {
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }

        this.progressSection.classList.add('hidden');
        this.completeSection.classList.add('hidden');
        this.errorSection.classList.remove('hidden');
        this.errorMessage.textContent = message;
    }

    showStatus(type, message) {
        this.validationStatus.className = `status-message status-${type}`;
        this.validationStatus.textContent = message;
        this.validationStatus.classList.remove('hidden');
    }

    resetUI() {
        this.sessionId = null;

        // Re-enable form sections
        this.cookieSection.classList.remove('disabled');
        this.childIdSection.classList.remove('disabled');
        this.optionsSection.classList.remove('disabled');
        this.validateBtn.disabled = false;
        this.startBtn.disabled = !this.isValidated;

        // Hide all result sections
        this.progressSection.classList.add('hidden');
        this.completeSection.classList.add('hidden');
        this.errorSection.classList.add('hidden');

        // Reset progress
        this.updateProgress(0, 0, '');
    }
}

// Helper function for toggling help boxes
function toggleHelp(elementId) {
    const element = document.getElementById(elementId);
    element.classList.toggle('hidden');
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    new KinderCareSync();
});
