import {ridgePredict, seededRandom, shuffle, standardStatistic} from './math.mjs';

function nonParentIndices(width, parents) {
  const selected = new Set(parents);
  return Array.from({length:width}, (_,index)=>index).filter(index=>!selected.has(index));
}

function crossFitResidual(indices, predictors, response, random) {
  const folds = shuffle(indices, random);
  const foldA = folds.filter((_,index)=>index % 2 === 0);
  const foldB = folds.filter((_,index)=>index % 2 === 1);
  if (!foldA.length || !foldB.length) throw new Error('Each testing half needs at least two rows.');
  const residuals = new Map();
  for (const [train, predict] of [[foldA,foldB],[foldB,foldA]]) {
    const trainX = train.map(index=>predictors[index]);
    const trainY = train.map(index=>response[index]);
    const predicted = ridgePredict(trainX, trainY, predict.map(index=>predictors[index]));
    predict.forEach((index,position)=>residuals.set(index,response[index]-predicted[position]));
  }
  return indices.map(index=>residuals.get(index));
}

function mirrorThreshold(mirrors, q) {
  const thresholds = [...new Set(mirrors.filter(value=>value>0))].sort((a,b)=>a-b);
  for (const threshold of thresholds) {
    const positive = mirrors.filter(value=>value>=threshold).length;
    const negative = mirrors.filter(value=>value<=-threshold).length;
    if ((1 + negative) / Math.max(1,positive) <= q) return threshold;
  }
  return null;
}

export function runRouteD(dataset, library, q, seed) {
  const random = seededRandom(seed);
  const indices = shuffle(Array.from({length:dataset.rowCount},(_,index)=>index), random);
  const generationCount = Math.floor(dataset.rowCount * 0.30);
  const testingCount = Math.floor(dataset.rowCount * 0.55);
  const evaluation = indices.slice(generationCount,generationCount+testingCount);
  const halfA = evaluation.filter((_,index)=>index % 2 === 0);
  const halfB = evaluation.filter((_,index)=>index % 2 === 1);
  const yMean = dataset.y.reduce((sum,value)=>sum+value,0)/dataset.y.length;
  const y = dataset.y.map(value=>value-yMean);
  const statisticsA = [];
  const statisticsB = [];
  for (const candidate of library.candidates) {
    const nonParents = nonParentIndices(dataset.featureNames.length,candidate.parents);
    const predictors = library.z.map(row=>nonParents.map(index=>row[index]));
    const yA = crossFitResidual(halfA,predictors,y,random);
    const fA = crossFitResidual(halfA,predictors,candidate.values,random);
    const yB = crossFitResidual(halfB,predictors,y,random);
    const fB = crossFitResidual(halfB,predictors,candidate.values,random);
    statisticsA.push(standardStatistic(yA,fA));
    statisticsB.push(standardStatistic(yB,fB));
  }
  const mirrors = statisticsA.map((value,index)=>Math.sign(value*statisticsB[index])*(Math.abs(value)+Math.abs(statisticsB[index])));
  const threshold = mirrorThreshold(mirrors,q);
  const selected = library.candidates.flatMap((candidate,index)=>threshold !== null && mirrors[index]>=threshold ? [{
    name:candidate.name, formula:candidate.formula, parents:candidate.parentNames,
    statistic_a:statisticsA[index], statistic_b:statisticsB[index], mirror:mirrors[index],
  }] : []);
  return {
    route:'D', method:'Data-splitting mirror filter', nominal_fdr_q:q,
    split:{generation:0.30, testing:0.55, inner_redundancy:0.15, test_half_rows:[halfA.length,halfB.length]},
    candidates_tested:library.candidates.length, mirror_threshold:threshold,
    selected_features:selected,
    guarantee_note:'The manuscript proves asymptotic control under nuisance-rate, moment, growth, and parent-overlap conditions. This browser prototype uses simple ridge nuisance regressions and does not verify those conditions; treat selections as exploratory.',
  };
}
