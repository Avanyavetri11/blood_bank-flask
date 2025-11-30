(function(){
  const ctx = document.getElementById('stockChart');
  if(!ctx || !window.Chart || !window.stockData) return;

  const colors = [
    '#dc3545','#b02a37','#ff6b6b','#c92a2a',
    '#ef233c','#ff4d6d','#e03131','#a4161a'
  ];

  new Chart(ctx, {
    type: 'bar',
    data: {
      labels: stockData.labels,
      datasets: [{
        label: 'Units',
        data: stockData.values,
        backgroundColor: colors.map((c,i)=> colors[i%colors.length]),
        borderColor: colors.map((c,i)=> colors[i%colors.length]),
        borderWidth: 1
      }]
    },
    options: {
      scales: {
        y: { beginAtZero: true, ticks: { precision:0 } }
      },
      plugins: {
        legend: { labels: { color: '#e7e7e7' } },
        tooltip: { backgroundColor: '#111' }
      }
    }
  });
})();