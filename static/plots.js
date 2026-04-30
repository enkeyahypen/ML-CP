/**
 * Plotly Chart Rendering
 */

// ================================
// CUMULATIVE RETURNS CHART
// ================================
function plotCumulativeReturns(data) {
    if (!data || data.length === 0) return;

    const dates = data.map(d => d.date);
    const values = data.map(d => d.value);

    const trace = {
        x: dates,
        y: values,
        type: 'scatter',
        mode: 'lines',
        name: 'Strategy',
        line: { color: '#1f77b4', width: 2 }
    };

    const layout = {
        title: 'Cumulative Returns',
        xaxis: { title: 'Date' },
        yaxis: { title: 'Value' },
        hovermode: 'x unified',
        margin: { l: 60, r: 40, t: 40, b: 40 },
        height: 350
    };

    Plotly.newPlot('chart-cumulative', [trace], layout, { responsive: true });
}

// ================================
// DAILY RETURNS HEATMAP
// ================================
function plotDailyReturns(data) {
    if (!data || data.length === 0) return;

    // Convert to heatmap format (year, week, day)
    const dataMap = {};

    data.forEach(d => {
        const date = new Date(d.date);
        const year = date.getFullYear();
        const month = date.getMonth();
        const key = `${year}-${month}`;

        if (!dataMap[key]) {
            dataMap[key] = [];
        }
        dataMap[key].push({
            date: d.date,
            return: d.return
        });
    });

    // Create scatter plot for daily returns
    const dates = data.map(d => d.date);
    const returns = data.map(d => d.return);

    // Color by return (red for negative, green for positive)
    const colors = returns.map(r => r >= 0 ? '#2ca02c' : '#d62728');

    const trace = {
        x: dates,
        y: returns,
        type: 'bar',
        marker: { color: colors },
        name: 'Daily Return'
    };

    const layout = {
        title: 'Daily Returns (Green = Profit, Red = Loss)',
        xaxis: { title: 'Date' },
        yaxis: { title: 'Daily Return' },
        hovermode: 'x unified',
        margin: { l: 60, r: 40, t: 40, b: 40 },
        height: 350,
        showlegend: false
    };

    Plotly.newPlot('chart-daily-returns', [trace], layout, { responsive: true });
}

// ================================
// STOCK RANKINGS TIMELINE
// ================================
function plotRankingsTimeline(data) {
    // This is a simplified version - shows rolling volatility/performance over time
    if (!data || data.length === 0) return;

    const dates = data.map(d => d.date);
    const returns = data.map(d => d.return);

    // Calculate rolling 20-day volatility
    const rolling = [];
    for (let i = 0; i < returns.length; i++) {
        const window = returns.slice(Math.max(0, i - 20), i + 1);
        const std = standardDeviation(window);
        rolling.push({
            date: dates[i],
            volatility: std
        });
    }

    const trace = {
        x: rolling.map(d => d.date),
        y: rolling.map(d => d.volatility),
        type: 'scatter',
        mode: 'lines',
        fill: 'tozeroy',
        name: '20D Volatility',
        line: { color: '#ff7f0e' }
    };

    const layout = {
        title: 'Rolling 20-Day Volatility (Ranking Stability)',
        xaxis: { title: 'Date' },
        yaxis: { title: 'Volatility' },
        hovermode: 'x unified',
        margin: { l: 60, r: 40, t: 40, b: 40 },
        height: 350
    };

    Plotly.newPlot('chart-rankings', [trace], layout, { responsive: true });
}

// ================================
// STOCK SIGNALS DETAILED CHART
// ================================
function plotStockSignals(symbol, data) {
    if (!data || data.length === 0) return;

    const dates = data.map(d => d.Date);
    const prices = data.map(d => d.Close);
    const probs = data.map(d => d.Prob);

    // Create subplots
    const trace1 = {
        x: dates,
        y: prices,
        type: 'scatter',
        mode: 'lines',
        name: 'Close Price',
        yaxis: 'y',
        line: { color: '#1f77b4' }
    };

    const trace2 = {
        x: dates,
        y: probs,
        type: 'scatter',
        mode: 'lines',
        name: 'Probability',
        yaxis: 'y2',
        line: { color: '#ff7f0e' }
    };

    const layout = {
        title: `${symbol} - Price & Prediction Probability`,
        xaxis: { title: 'Date' },
        yaxis: { title: 'Price', side: 'left' },
        yaxis2: {
            title: 'Probability',
            overlaying: 'y',
            side: 'right',
            range: [0, 1]
        },
        hovermode: 'x unified',
        margin: { l: 60, r: 60, t: 40, b: 40 },
        height: 350
    };

    Plotly.newPlot('signals-chart', [trace1, trace2], layout, { responsive: true });
}

// ================================
// UTILITY FUNCTIONS
// ================================
function standardDeviation(arr) {
    if (arr.length === 0) return 0;

    const mean = arr.reduce((a, b) => a + b) / arr.length;
    const squareDiffs = arr.map(x => Math.pow(x - mean, 2));
    const avgSquareDiff = squareDiffs.reduce((a, b) => a + b) / arr.length;

    return Math.sqrt(avgSquareDiff);
}

function mean(arr) {
    if (arr.length === 0) return 0;
    return arr.reduce((a, b) => a + b) / arr.length;
}

function formatDate(d) {
    const date = new Date(d);
    return date.toISOString().split('T')[0];
}
