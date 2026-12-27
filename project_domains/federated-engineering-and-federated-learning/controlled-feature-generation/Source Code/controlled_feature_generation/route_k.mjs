import {evaluateCandidate} from './features.mjs';
import {mad, median, ridgePredict, seededRandom, shuffle, standardStatistic} from './math.mjs';

function nonParentIndices(width, parents) {
  const selected = new Set(parents);
  return Array.from({length:width},(_,index)=>index).filter(index=>!selected.has(index));
}

function eBh(scores, q) {
  const order = scores.map((score,index)=>({score,index})).sort((a,b)=>b.score-a.score);
  let kStar = 0;
  for (let k=1;k<=order.length;k+=1) if (order[k-1].score >= order.length/(q*k)) kStar=k;
  return {indices:new Set(order.slice(0,kStar).map(item=>item.index)), kStar};
}

export function runRouteK(dataset, library, q, resamples, seed) {
  const random = seededRandom(seed);
  const order = shuffle(Array.from({length:dataset.rowCount},(_,index)=>index),random);
  const generationCount = Math.floor(dataset.rowCount*.30);
  const fitCount = Math.floor(dataset.rowCount*.25);
  const holdCount = Math.floor(dataset.rowCount*.30);
  const fit = order.slice(generationCount,generationCount+fitCount);
  const hold = order.slice(generationCount+fitCount,generationCount+fitCount+holdCount);
  const yMean = fit.reduce((sum,index)=>sum+dataset.y[index],0)/fit.length;
  const centeredY = dataset.y.map(value=>value-yMean);
  const eValues=[];
  for(const candidate of library.candidates){
    const nonParents=nonParentIndices(dataset.featureNames.length,candidate.parents);
    const nuisanceX=library.z.map(row=>nonParents.map(index=>row[index]));
    const yPrediction=ridgePredict(fit.map(index=>nuisanceX[index]),fit.map(index=>centeredY[index]),hold.map(index=>nuisanceX[index]));
    const yResidual=hold.map((index,position)=>centeredY[index]-yPrediction[position]);
    const parentPredictions=[];
    const parentResiduals=fit.map(()=>[]);
    const fitPredictors=fit.map(index=>nuisanceX[index]);
    const holdPredictors=hold.map(index=>nuisanceX[index]);
    for(let p=0;p<candidate.parents.length;p+=1){
      const parentIndex=candidate.parents[p];
      const parentValues=fit.map(index=>library.z[index][parentIndex]);
      const predicted=ridgePredict(fitPredictors,parentValues,holdPredictors);
      parentPredictions.push(predicted);
      const fitted=ridgePredict(fitPredictors,parentValues,fitPredictors);
      fit.forEach((_,position)=>parentResiduals[position].push(parentValues[position]-fitted[position]));
    }
    const residualScale=parentResiduals.map(row=>row.map(value=>Number.isFinite(value)?value:0));
    const featureColumns=[];
    featureColumns.push(hold.map(index=>candidate.values[index]));
    for(let b=0;b<resamples;b+=1){
      const column=hold.map((_,rowIndex)=>{
        const residualIndex=Math.floor(random()*fit.length);
        const zRow=[...library.z[hold[rowIndex]]];
        candidate.parents.forEach((parentIndex,parentPosition)=>{
          zRow[parentIndex]=parentPredictions[parentPosition][rowIndex]+residualScale[residualIndex][parentPosition];
        });
        return evaluateCandidate(candidate,zRow);
      });
      featureColumns.push(column);
    }
    const centers=hold.map((_,rowIndex)=>featureColumns.reduce((sum,column)=>sum+column[rowIndex],0)/featureColumns.length);
    const statistics=featureColumns.map(column=>standardStatistic(yResidual,column.map((value,index)=>value-centers[index])));
    const scale=Math.max(mad(statistics),1e-6);
    const lambda=Math.sqrt(2*Math.log(Math.max(2,resamples)));
    const logScores=statistics.map(value=>lambda*Math.abs(value)/scale);
    const maxLog=Math.max(...logScores);
    const weights=logScores.map(value=>Math.exp(Math.min(0,value-maxLog)));
    const observedWeight=weights[0];
    const eValue=Math.min(library.candidates.length/q,(resamples+1)*observedWeight/weights.reduce((sum,value)=>sum+value,0));
    eValues.push({eValue,statistic:statistics[0],scale});
  }
  const filtered=eBh(eValues.map(item=>item.eValue),q);
  const selected=library.candidates.flatMap((candidate,index)=>filtered.indices.has(index)?[{
    name:candidate.name,formula:candidate.formula,parents:candidate.parentNames,
    statistic:eValues[index].statistic,e_value:eValues[index].eValue,
  }]:[]);
  return {
    route:'K',method:'Model-X conditional randomization with e-BH',nominal_fdr_q:q,
    split:{generation:0.30,fit:0.25,holdout:0.30,inner_redundancy:0.15,fit_rows:fit.length,holdout_rows:hold.length},
    candidates_tested:library.candidates.length,conditional_resamples:resamples,
    e_bh_rank:filtered.kStar,selected_features:selected,
    guarantee_note:'The manuscript gives finite-sample FDR control under an exact conditional sampler and stated exchangeability conditions. This prototype estimates a linear conditional mean and resamples fitted residuals, so its sampler is approximate and the theorem guarantee does not apply to this run.',
  };
}
