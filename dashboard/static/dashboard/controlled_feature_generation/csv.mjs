export function parseCsvText(text) {
  if (typeof text !== 'string' || !text.trim()) throw new Error('Choose a non-empty CSV file.');
  const rows = [];
  let row = [];
  let cell = '';
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') { cell += '"'; i += 1; }
      else if (char === '"') quoted = false;
      else cell += char;
    } else if (char === '"' && cell.length === 0) quoted = true;
    else if (char === ',') { row.push(cell); cell = ''; }
    else if (char === '\n' || char === '\r') {
      if (char === '\r' && text[i + 1] === '\n') i += 1;
      row.push(cell); cell = '';
      if (row.some(value => value.trim() !== '')) rows.push(row);
      row = [];
    } else cell += char;
  }
  if (quoted) throw new Error('The CSV has an unclosed quoted field.');
  row.push(cell);
  if (row.some(value => value.trim() !== '')) rows.push(row);
  if (rows.length < 2) throw new Error('CSV needs a header and data rows.');
  const headers = rows[0].map(value => value.trim());
  if (headers.some(value => !value)) throw new Error('Column names cannot be blank.');
  if (new Set(headers).size !== headers.length) throw new Error('Column names must be unique.');
  if (rows.length - 1 > 5000) throw new Error('CSV is limited to 5,000 data rows.');
  const data = rows.slice(1).map((values, index) => {
    if (values.length !== headers.length) throw new Error(`Row ${index + 2} has ${values.length} fields; expected ${headers.length}.`);
    return values.map((raw, column) => {
      const value = Number(raw.trim());
      if (!raw.trim() || !Number.isFinite(value)) throw new Error(`Row ${index + 2}, column ${headers[column]} must contain a finite number.`);
      if (Math.abs(value) > 1e9) throw new Error(`Row ${index + 2}, column ${headers[column]} exceeds the supported magnitude of 1,000,000,000.`);
      return value;
    });
  });
  if (data.length < 80) throw new Error('Use at least 80 complete numeric rows for this demonstration.');
  return {headers, data};
}

export function selectDataset(parsed, targetName, featureNames) {
  const targetIndex = parsed.headers.indexOf(targetName);
  const featureIndices = featureNames.map(name => parsed.headers.indexOf(name));
  if (targetIndex < 0) throw new Error('Choose a target column.');
  if (featureIndices.length < 2 || featureIndices.length > 6 || featureIndices.some(index => index < 0 || index === targetIndex)) {
    throw new Error('Choose 2 to 6 distinct numeric feature columns, excluding the target.');
  }
  const x = parsed.data.map(row => featureIndices.map(index => row[index]));
  const y = parsed.data.map(row => row[targetIndex]);
  if (new Set(y).size < 2) throw new Error('The target column needs at least two distinct values.');
  return {x, y, targetName, featureNames, rowCount: y.length};
}
