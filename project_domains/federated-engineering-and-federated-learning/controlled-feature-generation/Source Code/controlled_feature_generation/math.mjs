export function seededRandom(seed) {
  let state = (Number(seed) >>> 0) || 1;
  return () => {
    state = (1664525 * state + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

export function shuffle(values, random) {
  const output = [...values];
  for (let i = output.length - 1; i > 0; i -= 1) {
    const j = Math.floor(random() * (i + 1));
    [output[i], output[j]] = [output[j], output[i]];
  }
  return output;
}

function solve(matrix, vector) {
  const n = vector.length;
  const a = matrix.map((row, index) => [...row, vector[index]]);
  for (let col = 0; col < n; col += 1) {
    let pivot = col;
    for (let row = col + 1; row < n; row += 1) if (Math.abs(a[row][col]) > Math.abs(a[pivot][col])) pivot = row;
    [a[col], a[pivot]] = [a[pivot], a[col]];
    if (Math.abs(a[col][col]) < 1e-10) a[col][col] += 1e-7;
    const divisor = a[col][col];
    for (let j = col; j <= n; j += 1) a[col][j] /= divisor;
    for (let row = 0; row < n; row += 1) {
      if (row === col) continue;
      const factor = a[row][col];
      for (let j = col; j <= n; j += 1) a[row][j] -= factor * a[col][j];
    }
  }
  return a.map(row => row[n]);
}

export function ridgePredict(trainRows, trainValues, predictRows, lambda = 0.05) {
  if (!trainRows.length) throw new Error('Cannot fit nuisance regression without training rows.');
  const width = trainRows[0].length;
  const columns = width + 1;
  const gram = Array.from({length: columns}, () => Array(columns).fill(0));
  const cross = Array(columns).fill(0);
  for (let i = 0; i < trainRows.length; i += 1) {
    const row = [1, ...trainRows[i]];
    for (let a = 0; a < columns; a += 1) {
      cross[a] += row[a] * trainValues[i];
      for (let b = 0; b < columns; b += 1) gram[a][b] += row[a] * row[b];
    }
  }
  for (let j = 1; j < columns; j += 1) gram[j][j] += lambda * trainRows.length;
  const beta = solve(gram, cross);
  return predictRows.map(row => beta[0] + row.reduce((sum, value, index) => sum + beta[index + 1] * value, 0));
}

export function median(values) {
  if (!values.length) return 0;
  const sorted = [...values].sort((a,b) => a-b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

export function mad(values) {
  const center = median(values);
  return 1.4826 * median(values.map(value => Math.abs(value - center)));
}

export function standardStatistic(left, right) {
  const n = left.length;
  if (n < 2) return 0;
  const products = left.map((value,index) => value * right[index]);
  const mean = products.reduce((sum,value) => sum + value, 0) / n;
  const variance = products.reduce((sum,value) => sum + (value - mean) ** 2, 0) / (n - 1);
  const standardError = Math.sqrt(Math.max(variance, 1e-16) / n);
  return mean / Math.max(standardError, 1e-8);
}
