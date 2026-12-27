function clamp(value, bound = 8) { return Math.max(-bound, Math.min(bound, value)); }

function rawValue(kind, row, parents) {
  const a = row[parents[0]];
  const b = parents.length > 1 ? row[parents[1]] : 0;
  if (kind === 'raw') return a;
  if (kind === 'square') return a * a;
  if (kind === 'signed-log') return Math.sign(a) * Math.log1p(Math.abs(a));
  if (kind === 'product') return a * b;
  if (kind === 'sum') return (a + b) / Math.SQRT2;
  if (kind === 'ratio') return a / (0.25 + Math.abs(b));
  return 0;
}

export function generateCandidates(dataset, generationIndices) {
  const p = dataset.featureNames.length;
  const means = Array(p).fill(0);
  const scales = Array(p).fill(0);
  generationIndices.forEach(index => dataset.x[index].forEach((value,j) => { means[j] += value; }));
  means.forEach((_,j) => { means[j] /= generationIndices.length; });
  generationIndices.forEach(index => dataset.x[index].forEach((value,j) => { scales[j] += (value - means[j]) ** 2; }));
  scales.forEach((_,j) => { scales[j] = Math.sqrt(scales[j] / Math.max(1, generationIndices.length - 1)) || 1; });
  const z = dataset.x.map(row => row.map((value,j) => clamp((value - means[j]) / scales[j])));
  const definitions = [];
  for (let i = 0; i < p; i += 1) {
    definitions.push({kind:'raw', parents:[i], name:dataset.featureNames[i], formula:dataset.featureNames[i]});
    definitions.push({kind:'square', parents:[i], name:`${dataset.featureNames[i]}^2`, formula:`${dataset.featureNames[i]} * ${dataset.featureNames[i]}`});
    definitions.push({kind:'signed-log', parents:[i], name:`signed_log(${dataset.featureNames[i]})`, formula:`sign(x) * log(1 + abs(${dataset.featureNames[i]}))`});
  }
  for (let i = 0; i < p; i += 1) for (let j = i + 1; j < p; j += 1) {
    const left = dataset.featureNames[i];
    const right = dataset.featureNames[j];
    definitions.push({kind:'product', parents:[i,j], name:`${left} * ${right}`, formula:`${left} * ${right}`});
    definitions.push({kind:'sum', parents:[i,j], name:`(${left} + ${right}) / sqrt(2)`, formula:`(${left} + ${right}) / sqrt(2)`});
    definitions.push({kind:'ratio', parents:[i,j], name:`${left} / (0.25 + abs(${right}))`, formula:`${left} / (0.25 + abs(${right}))`});
  }
  const candidates = definitions.map(definition => {
    const values = z.map(row => clamp(rawValue(definition.kind, row, definition.parents)));
    const center = generationIndices.reduce((sum,index) => sum + values[index], 0) / generationIndices.length;
    const scale = Math.sqrt(generationIndices.reduce((sum,index) => sum + (values[index] - center) ** 2, 0) / Math.max(1,generationIndices.length - 1)) || 1;
    return {
      ...definition,
      parentNames: definition.parents.map(index => dataset.featureNames[index]),
      values: values.map(value => clamp((value - center) / scale)),
      featureCenter: center,
      featureScale: scale,
    };
  });
  return {candidates, z, means, scales};
}

export function evaluateCandidate(candidate, zRow) {
  const value = rawValue(candidate.kind, zRow, candidate.parents);
  return clamp((clamp(value) - candidate.featureCenter) / candidate.featureScale);
}
