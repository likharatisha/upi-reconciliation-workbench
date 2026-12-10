(() => {
  const byId = id => document.getElementById(id);
  const tbody = byId('results');
  const rows = [...tbody.querySelectorAll('tr[data-status]')];
  const empty = byId('empty');
  const status = byId('status');
  const query = byId('query');
  const sort = byId('sort');
  const pageSize = 25;
  let page = 0;
  let filtered = [];
  function refresh() {
    const key = query.value.trim().toUpperCase();
    filtered = rows.filter(row => {
      const type = row.dataset.status;
      return row.cells[0].textContent.includes(key) &&
        (status.value === 'all' || status.value === type ||
         (status.value === 'review' && type !== 'MATCHED'));
    });
    filtered.sort((a, b) => {
      const diff = sort.value === 'delta'
        ? Math.abs(Number(b.dataset.delta)) - Math.abs(Number(a.dataset.delta)) : 0;
      return diff || a.cells[0].textContent.localeCompare(b.cells[0].textContent);
    });
    page = Math.min(page, Math.max(0, Math.ceil(filtered.length / pageSize) - 1));
    const start = page * pageSize;
    const visible = filtered.slice(start, start + pageSize);
    for (const row of rows) row.hidden = true;
    for (const row of visible) {
      row.hidden = false;
      tbody.insertBefore(row, empty);
    }
    empty.hidden = filtered.length !== 0;
    byId('row-count').textContent = filtered.length
      ? (start + 1) + '–' + (start + visible.length) + ' of ' + filtered.length
      : '0 orders';
    byId('prev').disabled = page === 0;
    byId('next').disabled = start + pageSize >= filtered.length;
    byId('export').disabled = filtered.length === 0;
  }
  byId('filters').addEventListener('submit', e => e.preventDefault());
  for (const field of [status, query, sort]) field.addEventListener('input', () => { page = 0; refresh(); });
  byId('prev').addEventListener('click', () => { page--; refresh(); });
  byId('next').addEventListener('click', () => { page++; refresh(); });
  byId('export').addEventListener('click', () => {
    const header = ['Order', 'Status', 'Expected (INR)', 'Valid successful payments (INR)', 'Difference (INR)'];
    const data = filtered.map(row => [...row.cells].map((cell, i) => i < 2
      ? cell.textContent : cell.textContent.replace(/,/g, '')));
    const csv = [header, ...data].map(record =>
      record.map(v => '"' + v.replace(/"/g, '""') + '"').join(',')).join('\r\n');
    const url = URL.createObjectURL(new Blob(['\uFEFF', csv], {type: 'text/csv;charset=utf-8'}));
    const a = document.createElement('a');
    a.href = url; a.download = 'filtered_orders.csv';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  refresh();
})();
