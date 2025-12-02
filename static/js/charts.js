// static/js/charts.js
(function(){
  const canvas = document.getElementById('stockChart');
  if (!canvas) return;
  if (!window.Chart) {
    console.error('Chart.js not loaded');
    return;
  }
  if (!window.stockData) {
    console.error('stockData is not defined');
    return;
  }

  const colors = [
    '#dc3545','#b02a37','#ff6b6b','#c92a2a',
    '#ef233c','#ff4d6d','#e03131','#a4161a'
  ];

  new Chart(canvas, {
    type: 'bar',
    data: {
      labels: stockData.labels,
      datasets: [{
        label: 'Units',
        data: stockData.values,
        backgroundColor: stockData.labels.map((_, i) => colors[i % colors.length]),
        borderColor: stockData.labels.map((_, i) => colors[i % colors.length]),
        borderWidth: 1
      }]
    },
    options: {
      scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
      plugins: {
        legend: { labels: { color: '#e7e7e7' } },
        tooltip: { backgroundColor: '#111' }
      }
    }
  });
})();