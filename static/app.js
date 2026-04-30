/**
 * Trading Dashboard - Frontend Logic
 */

// Global state
let lastBacktestResult = null;
let currentTab = 'backtest';

// ================================
// TAB SWITCHING
// ================================
function switchTab(tab) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.tab-button').forEach(el => el.classList.remove('active'));

    // Show selected tab
    document.getElementById(tab + '-tab').classList.add('active');
    event.target.classList.add('active');

    currentTab = tab;
}

// ================================
// PARAMETER CONTROLS
// ================================

// Portfolio size
document.getElementById('portfolio-size').addEventListener('input', function () {
    document.getElementById('portfolio-size-value').textContent = this.value;
});

// Buy threshold
document.getElementById('buy-threshold').addEventListener('input', function () {
    document.getElementById('buy-threshold-value').textContent = this.value;
});

// Stock universe filter
document.getElementById('universe-filter').addEventListener('change', function () {
    if (this.value === 'custom') {
        document.getElementById('custom-stocks-div').style.display = 'block';
    } else {
        document.getElementById('custom-stocks-div').style.display = 'none';
    }
});

// ================================
// STATUS MESSAGING
// ================================
function showStatus(message, type = 'info') {
    const status = document.getElementById('status');
    status.textContent = message;
    status.className = 'status ' + type;
    status.style.display = 'block';
}

function clearStatus() {
    document.getElementById('status').style.display = 'none';
}

// ================================
// BACKTEST EXECUTION
// ================================
async function runBacktest() {
    try {
        clearStatus();
        showStatus('Running backtest...', 'loading');
        document.getElementById('run-backtest').disabled = true;

        // Get parameters
        const portfolioSize = parseInt(document.getElementById('portfolio-size').value);
        const buyThreshold = parseFloat(document.getElementById('buy-threshold').value);
        const startDate = document.getElementById('start-date').value;
        const endDate = document.getElementById('end-date').value;

        // Get windows
        const windows = {
            return_5: parseInt(document.getElementById('window-return-5').value),
            return_20: parseInt(document.getElementById('window-return-20').value),
            ma_short: parseInt(document.getElementById('window-ma-short').value),
            ma_long: parseInt(document.getElementById('window-ma-long').value),
            volatility: parseInt(document.getElementById('window-volatility').value)
        };

        // Get stock symbols
        let symbols = [];
        const universeFilter = document.getElementById('universe-filter').value;
        if (universeFilter === 'custom') {
            const customText = document.getElementById('custom-stocks').value;
            symbols = customText.split(',').map(s => s.trim().toUpperCase()).filter(s => s.length > 0);
        }
        // top20 and all will use empty array

        // Build request
        const payload = {
            portfolio_size: portfolioSize,
            buy_threshold: buyThreshold,
            start_date: startDate,
            end_date: endDate,
            symbols: symbols,
            windows: windows
        };

        // Make API call
        const response = await fetch('/api/backtest', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || 'Backtest failed');
        }

        const data = await response.json();
        lastBacktestResult = data;

        // Display results
        displayBacktestResults(data);
        showStatus('Backtest complete!', 'success');

    } catch (error) {
        showStatus('Error: ' + error.message, 'error');
        console.error('Backtest error:', error);
    } finally {
        document.getElementById('run-backtest').disabled = false;
    }
}

function displayBacktestResults(data) {
    // Show metrics
    const metricsContainer = document.getElementById('metrics-container');
    metricsContainer.style.display = 'grid';

    document.getElementById('metric-total-return').textContent =
        (data.metrics.total_return).toFixed(2) + '%';
    document.getElementById('metric-annualized-return').textContent =
        (data.metrics.annualized_return).toFixed(2) + '%';
    document.getElementById('metric-volatility').textContent =
        (data.metrics.volatility).toFixed(2) + '%';
    document.getElementById('metric-sharpe').textContent =
        (data.metrics.sharpe_ratio).toFixed(2);
    document.getElementById('metric-max-dd').textContent =
        (data.metrics.max_drawdown).toFixed(2) + '%';
    document.getElementById('metric-days').textContent =
        data.metrics.days;
    
    // Alpha metric
    const alpha = data.metrics.alpha || 0;
    const alphaEl = document.getElementById('metric-alpha');
    alphaEl.textContent = (alpha).toFixed(2) + '%';
    alphaEl.style.color = alpha >= 0 ? '#155724' : '#721c24';

    // Plot cumulative returns
    plotCumulativeReturns(data.cumulative_returns);

    // Plot daily returns
    plotDailyReturns(data.daily_returns);

    // Plot rankings
    plotRankingsTimeline(data.daily_returns);
}

// ================================
// REAL-TIME PREDICTION
// ================================
async function predictStock() {
    try {
        const symbol = document.getElementById('realtime-symbol').value.trim().toUpperCase();

        if (!symbol) {
            alert('Please enter a stock symbol');
            return;
        }

        showStatus('Fetching prediction...', 'loading');

        const response = await fetch(`/api/predict/${symbol}`);

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || 'Prediction failed');
        }

        const data = await response.json();

        // Display result
        const resultDiv = document.getElementById('realtime-result');
        const contentDiv = document.getElementById('realtime-content');

        if (data.error) {
            contentDiv.innerHTML = `<p style="color: red;">Error: ${data.error}</p>`;
        } else {
            let html = `<h3>${symbol}</h3>
                       <p><strong>Probability of Going Up:</strong> ${(data.probability * 100).toFixed(2)}%</p>
                       <p><strong>Signal:</strong> ${data.signal}</p>
                       <h4>Features:</h4>
                       <ul style="list-style: none; padding: 0; font-size: 12px;">`;

            for (const [key, value] of Object.entries(data.features)) {
                html += `<li>${key}: ${value !== null ? value.toFixed(4) : 'N/A'}</li>`;
            }
            html += `</ul>`;

            contentDiv.innerHTML = html;
        }

        resultDiv.style.display = 'block';
        showStatus('Prediction ready', 'success');

    } catch (error) {
        showStatus('Error: ' + error.message, 'error');
        console.error('Prediction error:', error);
    }
}

// ================================
// STOCK SIGNALS DEEP DIVE
// ================================
async function getStockSignals() {
    try {
        const symbol = document.getElementById('signals-symbol').value.trim().toUpperCase();

        if (!symbol) {
            alert('Please enter a stock symbol');
            return;
        }

        showStatus('Loading stock signals...', 'loading');

        const response = await fetch(`/api/stock-signals/${symbol}`);

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || 'Failed to load signals');
        }

        const data = await response.json();

        if (data.error) {
            document.getElementById('signals-chart').innerHTML =
                `<p style="color: red;">Error: ${data.error}</p>`;
        } else {
            plotStockSignals(symbol, data.data);
        }

        document.getElementById('signals-result').style.display = 'block';
        showStatus('Stock signals loaded', 'success');

    } catch (error) {
        showStatus('Error: ' + error.message, 'error');
        console.error('Signals error:', error);
    }
}

// ================================
// INITIALIZATION
// ================================
window.addEventListener('load', async function () {
    // Check health
    try {
        const response = await fetch('/api/health');
        const health = await response.json();
        document.getElementById('health-status').textContent =
            `Data: ${health.data_records} records | Symbols: ${health.symbols} | Engine: ${health.engine}`;
    } catch (error) {
        console.error('Health check failed:', error);
    }
});
