import {parseCsvText,selectDataset} from './csv.mjs';
import {generateCandidates} from './features.mjs';
import {runRouteD} from './route_d.mjs';
import {runRouteK} from './route_k.mjs';

const fileInput=document.getElementById('cfg-dataset');
const targetSelect=document.getElementById('cfg-target');
const featureSelect=document.getElementById('cfg-features');
const routeSelect=document.getElementById('cfg-route');
const qSelect=document.getElementById('cfg-q');
const resamplesInput=document.getElementById('cfg-resamples');
const seedInput=document.getElementById('cfg-seed');
const resamplesField=document.getElementById('cfg-resamples-field');
const runButton=document.getElementById('cfg-run');
const status=document.getElementById('cfg-status');
const results=document.getElementById('cfg-results');
const featureBody=document.getElementById('cfg-feature-results');
const reportButton=document.getElementById('cfg-download-report');
const samplePreview=document.getElementById('cfg-file-summary');
let parsed=null;
let latestReport=null;

function option(label,value) { const element=document.createElement('option'); element.textContent=label; element.value=value; return element; }

function selectedFeatures() { return [...featureSelect.selectedOptions].map(item=>item.value); }

function loadHeaders() {
  if(!parsed) return;
  const currentTarget=targetSelect.value;
  targetSelect.replaceChildren(...parsed.headers.map(name=>option(name,name)));
  targetSelect.value=parsed.headers.includes(currentTarget)?currentTarget:parsed.headers.at(-1);
  const oldSelected=new Set(selectedFeatures());
  const available=parsed.headers.filter(name=>name!==targetSelect.value);
  featureSelect.replaceChildren(...available.map(name=>option(name,name)));
  let chosen=available.filter(name=>oldSelected.has(name));
  if(chosen.length<2) chosen=available.slice(0,Math.min(6,available.length));
  chosen.slice(0,6).forEach(name=>{const item=[...featureSelect.options].find(candidate=>candidate.value===name);if(item)item.selected=true;});
  samplePreview.textContent=`${parsed.data.length.toLocaleString()} rows · ${parsed.headers.length} numeric columns detected. Choose one target and 2 to 6 input columns.`;
}

fileInput.addEventListener('change',async()=>{
  results.hidden=true;
  latestReport=null;
  const file=fileInput.files?.[0];
  if(!file){parsed=null;samplePreview.textContent='No dataset loaded.';return;}
  if(file.size>1_048_576){parsed=null;samplePreview.textContent='CSV is limited to 1 MB.';status.textContent='Choose a smaller CSV file.';return;}
  try{
    const csvText=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
    parsed=parseCsvText(csvText);
    loadHeaders();
    status.textContent='Dataset loaded in this browser. It has not been uploaded to the server.';
  }catch(error){parsed=null;samplePreview.textContent='Dataset could not be read.';status.textContent=error.message;}
});

targetSelect.addEventListener('change',loadHeaders);
routeSelect.addEventListener('change',()=>{resamplesField.hidden=routeSelect.value!=='K';});

function addCell(row,value,tag='td') { const cell=document.createElement(tag);cell.textContent=String(value);row.append(cell);return cell; }

function render(report) {
  document.getElementById('cfg-summary-route').textContent=report.method;
  document.getElementById('cfg-summary-pool').textContent=String(report.candidates_tested);
  document.getElementById('cfg-summary-selected').textContent=String(report.selected_features.length);
  document.getElementById('cfg-summary-q').textContent=report.nominal_fdr_q.toFixed(2);
  document.getElementById('cfg-guarantee').textContent=report.guarantee_note;
  document.getElementById('cfg-split').textContent=JSON.stringify(report.split,null,2);
  featureBody.replaceChildren();
  report.selected_features.forEach(item=>{
    const row=document.createElement('tr');
    addCell(row,item.name);addCell(row,item.formula);addCell(row,item.parents.join(', '));
    addCell(row,report.route==='K'?item.e_value.toFixed(3):item.mirror.toFixed(3));
    featureBody.append(row);
  });
  document.getElementById('cfg-empty').hidden=report.selected_features.length!==0;
  results.hidden=false;
  latestReport=report;
}

runButton.addEventListener('click',()=>{
  status.textContent='';
  results.hidden=true;
  if(!parsed){status.textContent='Choose a dataset first.';return;}
  let dataset;
  try{dataset=selectDataset(parsed,targetSelect.value,selectedFeatures());}
  catch(error){status.textContent=error.message;return;}
  const q=Number(qSelect.value);
  const resamples=Number(resamplesInput.value);
  const seed=Number(seedInput.value);
  if(!Number.isFinite(seed)||!Number.isInteger(seed)||seed<0||seed>2147483647){status.textContent='Seed must be an integer from 0 to 2,147,483,647.';return;}
  if(routeSelect.value==='K'&&(!Number.isInteger(resamples)||resamples<20||resamples>200)){status.textContent='Conditional resamples must be an integer from 20 to 200.';return;}
  runButton.disabled=true;
  status.textContent='Building candidate features and running the selected filter locally...';
  requestAnimationFrame(()=>setTimeout(()=>{
    try{
      const random=(()=>{let value=(seed>>>0)||1;return()=>{value=(1664525*value+1013904223)>>>0;return value/4294967296;};})();
      const order=Array.from({length:dataset.rowCount},(_,index)=>index);
      for(let i=order.length-1;i>0;i-=1){const j=Math.floor(random()*(i+1));[order[i],order[j]]=[order[j],order[i]];}
      const generationIndices=order.slice(0,Math.floor(dataset.rowCount*.30));
      const library=generateCandidates(dataset,generationIndices);
      const report=routeSelect.value==='K'
        ?runRouteK(dataset,library,q,resamples,seed)
        :runRouteD(dataset,library,q,seed);
      report.dataset={rows:dataset.rowCount,feature_columns:dataset.featureNames,target:dataset.targetName,processing:'in-browser only; no rows transmitted or stored'};
      report.candidate_library={raw:'x',unary:['x^2','signed_log(x)'],pairwise:['x_i*x_j','(x_i+x_j)/sqrt(2)','x_i/(0.25+abs(x_j))'],standardization:'means and scales fitted on the 30% generation partition'};
      report.experiment_notice='Educational implementation of selected manuscript concepts. It does not prove the manuscript theorems or validate their assumptions for this dataset.';
      render(report);
      status.textContent=`Run complete: ${report.selected_features.length} of ${report.candidates_tested} candidates selected. The dataset stayed in your browser.`;
    }catch(error){status.textContent=`Run failed: ${error.message||'unexpected calculation error'}`;}
    finally{runButton.disabled=false;}
  },20));
});

reportButton.addEventListener('click',()=>{
  if(!latestReport)return;
  const blob=new Blob([JSON.stringify(latestReport,null,2)],{type:'application/json'});
  const url=URL.createObjectURL(blob);
  const link=document.createElement('a');link.href=url;link.download='controlled-feature-generation-report.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
});

resamplesField.hidden=routeSelect.value!=='K';
