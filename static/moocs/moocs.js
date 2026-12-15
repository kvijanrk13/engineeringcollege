const LEGACY_QUESTIONS=[
{s:'Paper I',t:'Teaching Aptitude',q:'Which approach best meets the needs of a heterogeneous classroom?',o:['Use one fixed activity for every learner','Use varied learning experiences and collaborative methods','Assess only at the end of the term','Avoid student participation'],a:1,e:'Differentiated experiences and participatory methods address varied learner needs.'},
{s:'Paper I',t:'Research Aptitude',q:'The extent to which study findings can be generalized to a wider population is called:',o:['Internal validity','Construct validity','External validity','Content validity'],a:2,e:'External validity concerns generalization beyond the studied sample.'},
{s:'Paper I',t:'Research Aptitude',q:'A detailed and systematic study of a community or organization is most closely associated with:',o:['Survey method','Experimental method','Simulation only','Pure deduction'],a:0,e:'A survey systematically collects and analyses information about a defined population.'},
{s:'Paper I',t:'Communication',q:'Feedback in communication primarily helps the sender to:',o:['Increase noise','Verify whether the message was understood','Remove the receiver','Avoid encoding'],a:1,e:'Feedback closes the communication loop and confirms interpretation.'},
{s:'Paper I',t:'ICT',q:'An extranet is best described as:',o:['A faster CPU network','A private network that securely connects cooperating organizations','A second public Internet','An offline database'],a:1,e:'An extranet extends controlled intranet access to trusted external parties.'},
{s:'Paper I',t:'Logical Reasoning',q:'If all researchers are readers and some readers are teachers, which conclusion is guaranteed?',o:['All teachers are researchers','Some researchers are teachers','All researchers are readers','No reader is a teacher'],a:2,e:'The first premise directly guarantees that every researcher is a reader.'},
{s:'Paper I',t:'Data Interpretation',q:'A class has 40 students and 30% are absent. How many are present?',o:['12','28','30','32'],a:1,e:'Present students = 70% of 40 = 28.'},
{s:'Paper I',t:'Higher Education',q:'UGC in India is primarily concerned with:',o:['Road transport','Coordination and standards in higher education','Weather forecasting','Bank regulation'],a:1,e:'UGC coordinates, determines and maintains standards of higher education.'},
{s:'Paper I',t:'Environment',q:'Sustainable development means development that:',o:['Uses every resource immediately','Meets present needs without compromising future generations','Prevents all industrial activity','Ignores social needs'],a:1,e:'This is the widely accepted Brundtland definition.'},
{s:'Paper I',t:'Quantitative Aptitude',q:'The average of 12, 16, 20 and 24 is:',o:['16','17','18','19'],a:2,e:'(12 + 16 + 20 + 24) / 4 = 18.'},
{s:'Paper II',t:'Computer Graphics',q:'In Cohen–Sutherland line clipping, trivial rejection occurs when:',o:['Both endpoints share an outside region bit','Both endpoints are inside','The slope is zero','The line is vertical'],a:0,e:'A nonzero bitwise AND of endpoint outcodes proves the line lies outside a common boundary.'},
{s:'Paper II',t:'Computer Graphics',q:'Bresenham’s circle algorithm avoids:',o:['Integer addition','Symmetry','Floating-point multiplication and division','Pixel plotting'],a:2,e:'The algorithm uses incremental integer calculations for efficiency.'},
{s:'Paper II',t:'Digital Logic',q:'Which set of operations is logically complete?',o:['AND, OR and NOT','XOR only','AND and XOR only','Buffer and NOT only'],a:0,e:'Any Boolean function can be expressed with AND, OR and NOT.'},
{s:'Paper II',t:'Digital Logic',q:'The decimal value of binary 111011.10 is:',o:['59.5','48.625','59.625','58.5'],a:0,e:'111011₂ = 59 and .10₂ = 0.5, giving 59.5.'},
{s:'Paper II',t:'DBMS',q:'Two-phase locking guarantees:',o:['Freedom from deadlock','Conflict serializability','No transaction rollback','View serializability only'],a:1,e:'2PL guarantees conflict-serializable schedules, though deadlocks can still occur.'},
{s:'Paper II',t:'DBMS',q:'A non-null foreign key must:',o:['Be unique in its table','Reference an existing candidate/primary key value','Always equal zero','Contain text only'],a:1,e:'Referential integrity requires a matching referenced key.'},
{s:'Paper II',t:'DBMS',q:'Which SQL command changes existing rows?',o:['ALTER','UPDATE','CREATE','GRANT'],a:1,e:'UPDATE modifies column values in rows selected by its WHERE clause.'},
{s:'Paper II',t:'Data Structures',q:'Which structure is used to evaluate a postfix expression?',o:['Queue','Stack','Binary search tree','Graph'],a:1,e:'Operands are pushed to a stack and operators pop their operands.'},
{s:'Paper II',t:'Algorithms',q:'Binary search on a sorted array has worst-case time complexity:',o:['O(1)','O(log n)','O(n)','O(n²)'],a:1,e:'Each comparison halves the remaining search interval.'},
{s:'Paper II',t:'Operating Systems',q:'A page fault occurs when:',o:['The requested page is not in main memory','The CPU clock stops','A file is renamed','The cache is full'],a:0,e:'The OS must load the absent virtual-memory page from secondary storage.'},
{s:'Paper II',t:'Operating Systems',q:'Which scheduling algorithm may cause starvation of long jobs?',o:['FCFS','Round Robin','Shortest Job First','FIFO page replacement'],a:2,e:'A continuous arrival of shorter jobs can indefinitely delay a long job in SJF.'},
{s:'Paper II',t:'Computer Networks',q:'After the fourth collision in binary exponential backoff, immediate retransmission has probability:',o:['1/2','1/4','1/8','1/16'],a:3,e:'The station selects one of 2⁴ = 16 slots; slot zero means immediate retransmission.'},
{s:'Paper II',t:'Computer Networks',q:'HTTPS normally protects application data using:',o:['Only hashing','TLS with symmetric session encryption','Plaintext compression','DNS alone'],a:1,e:'TLS establishes keys asymmetrically and protects bulk data with efficient symmetric encryption.'},
{s:'Paper II',t:'Theory of Computation',q:'A deterministic finite automaton recognizes exactly the class of:',o:['Regular languages','Context-free languages','Context-sensitive languages','Recursively enumerable languages'],a:0,e:'DFAs and regular expressions characterize regular languages.'},
{s:'Paper II',t:'Compiler Design',q:'Lexical analysis converts a character stream into:',o:['Machine code','Tokens','Parse trees only','Database tuples'],a:1,e:'The lexer groups characters into tokens consumed by the parser.'},
{s:'Paper II',t:'Software Engineering',q:'Which testing technique derives cases from input/output behavior without source-code knowledge?',o:['White-box testing','Black-box testing','Mutation of source only','Statement coverage'],a:1,e:'Black-box testing focuses on specified behavior and observable results.'},
{s:'Paper II',t:'Data Mining',q:'The Apriori property states that:',o:['Every superset of an infrequent itemset is frequent','Every non-empty subset of a frequent itemset is frequent','Support is always 100%','Candidates never need pruning'],a:1,e:'Apriori uses downward closure to prune candidates with an infrequent subset.'},
{s:'Paper II',t:'Artificial Intelligence',q:'In A* search, the evaluation function is:',o:['f(n)=g(n)+h(n)','f(n)=g(n)-h(n)','f(n)=h(n) only','f(n)=0'],a:0,e:'A* combines the known path cost g with estimated remaining cost h.'},
{s:'Paper II',t:'Computer Architecture',q:'Cache memory improves performance mainly by exploiting:',o:['Encryption','Locality of reference','Process starvation','Packet switching'],a:1,e:'Temporal and spatial locality make recently/nearby accessed data likely to be reused.'},
{s:'Paper II',t:'Programming',q:'Which traversal of a binary search tree produces keys in sorted order?',o:['Preorder','Inorder','Postorder','Level order'],a:1,e:'Inorder visits left subtree, root, then right subtree, yielding sorted BST keys.'}
];
const $=id=>document.getElementById(id);const MAX_EXAM_SET=400;const EXAM_CONFIG=Object.fromEntries(Array.from({length:MAX_EXAM_SET},(_,i)=>[i+1,{minutes:60,marks:200}]));
const removedQuestionLeads=[
  ['Apply the governing definition','carefully before selecting.'].join(' '),
  ['Analyze the conditions,','rule out near-correct alternatives,','and then answer.'].join(' ')
];
const cleanQuestionLead=value=>{let text=String(value||'').trimStart();removedQuestionLeads.forEach(lead=>{while(text.startsWith(lead))text=text.slice(lead.length).trimStart()});return text};
Object.values(QUESTION_SETS).forEach(questions=>questions.forEach(question=>{question.q=cleanQuestionLead(question.q)}));
let current=0,seconds=3600,timer=null,selectedSet=1,examInProgress=false,allowNavigation=false,state=QUESTIONS.map(()=>({answer:null,visited:false,review:false})),attemptLayout=null,lastAttemptLayouts={};
const profileEmail=JSON.parse($('moocs-profile-email')?.textContent||'""').trim().toLocaleLowerCase();
const progressKey=`moocs-test-progress:${profileEmail}`;
const readProgress=()=>{try{return profileEmail?JSON.parse(localStorage.getItem(progressKey)||'{}'):{}}catch(error){return {}}};
const writeProgress=progress=>{if(!profileEmail)return;try{localStorage.setItem(progressKey,JSON.stringify(progress))}catch(error){/* The exam remains usable when browser storage is unavailable. */}};
const sameIndexes=(left,right)=>Array.isArray(left)&&Array.isArray(right)&&left.length===right.length&&left.every((value,index)=>value===right[index]);
const shuffledIndexes=(length,avoid=[])=>{let indexes=Array.from({length},(_,index)=>index);for(let index=indexes.length-1;index>0;index--){const swapIndex=Math.floor(Math.random()*(index+1));[indexes[index],indexes[swapIndex]]=[indexes[swapIndex],indexes[index]]}if(length<2||!avoid.some(order=>sameIndexes(indexes,order)))return indexes;for(let shift=1;shift<length;shift++){const candidate=indexes.map((_,index)=>indexes[(index+shift)%length]);if(!avoid.some(order=>sameIndexes(candidate,order)))return candidate}for(let left=0;left<length;left++)for(let right=left+1;right<length;right++){const candidate=[...indexes];[candidate[left],candidate[right]]=[candidate[right],candidate[left]];if(!avoid.some(order=>sameIndexes(candidate,order)))return candidate}return indexes};
const OPTION_PERMUTATIONS=['ABCD','ABDC','ACBD','ACDB','ADBC','ADCB','BACD','BADC','BCAD','BCDA','BDAC','BDCA','CABD','CADB','CBAD','CBDA','CDAB','CDBA','DABC','DACB','DBAC','DBCA','DCAB','DCBA'].map(order=>[...order].map(letter=>letter.charCodeAt(0)-65));
const shuffledOptionIndexes=(length,avoid=[])=>{if(length!==4)return shuffledIndexes(length,avoid);const available=OPTION_PERMUTATIONS.filter(order=>!avoid.some(previous=>sameIndexes(order,previous)));return available[Math.floor(Math.random()*available.length)]||OPTION_PERMUTATIONS[Math.floor(Math.random()*OPTION_PERMUTATIONS.length)]};
const makeAttemptLayout=(questions,shuffle=true,previous=null)=>{const questionOrder=shuffle?shuffledIndexes(questions.length,[previous?.questionOrder]):questions.map((_,index)=>index),optionOrders=Array(questions.length);questionOrder.forEach((questionIndex,displayIndex)=>{const count=Array.isArray(questions[questionIndex].o)?questions[questionIndex].o.length:0,avoid=[];if(previous?.optionOrders?.[questionIndex])avoid.push(previous.optionOrders[questionIndex]);if(displayIndex>0)avoid.push(optionOrders[questionOrder[displayIndex-1]]);optionOrders[questionIndex]=shuffle?shuffledOptionIndexes(count,avoid):Array.from({length:count},(_,index)=>index)});return {questionOrder,optionOrders}};
const validAttemptLayout=(layout,questions)=>Array.isArray(layout?.questionOrder)&&layout.questionOrder.length===questions.length&&new Set(layout.questionOrder).size===questions.length&&layout.questionOrder.every(index=>Number.isInteger(index)&&index>=0&&index<questions.length)&&Array.isArray(layout.optionOrders)&&layout.optionOrders.length===questions.length&&layout.optionOrders.every((order,index)=>{const count=Array.isArray(questions[index].o)?questions[index].o.length:0;return Array.isArray(order)&&order.length===count&&new Set(order).size===count&&order.every(option=>Number.isInteger(option)&&option>=0&&option<count)});
const arrangeAttemptQuestions=(questions,layout)=>layout.questionOrder.map(questionIndex=>{const source=questions[questionIndex],item={...source};if(Array.isArray(source.o)){const order=layout.optionOrders[questionIndex],oldToNew=[];item.o=order.map((oldIndex,newIndex)=>{oldToNew[oldIndex]=newIndex;return source.o[oldIndex]});if(Number.isInteger(source.a))item.a=oldToNew[source.a];if(Array.isArray(source.answers))item.answers=source.answers.map(index=>oldToNew[index]).sort((a,b)=>a-b);if(Array.isArray(source.optionReasons))item.optionReasons=order.map(oldIndex=>source.optionReasons[oldIndex]);}if(Array.isArray(source.list1))item.list1=[...source.list1];if(Array.isArray(source.list2))item.list2=[...source.list2];return item});
const saveAttempt=()=>{lastAttemptLayouts[selectedSet]=attemptLayout;const progress=readProgress();progress.lastLayouts={...(progress.lastLayouts||{}),[selectedSet]:attemptLayout};progress.active={set:selectedSet,current,seconds,state,layout:attemptLayout};writeProgress(progress)};
const markSetCompleted=()=>{const progress=readProgress();progress.completed=[...new Set([...(progress.completed||[]),selectedSet])].sort((a,b)=>a-b);delete progress.active;writeProgress(progress)};
const normalizeAnswer=value=>String(value??'').trim().toLocaleLowerCase().replace(/\s+/g,' ');
const isCorrect=(q,answer)=>q.mode==='fill'?normalizeAnswer(answer)===normalizeAnswer(q.o[q.a]):q.mode==='multi'?answer===q.answers.join(','):answer===q.a;
const MATCH_ROWS=['A','B','C','D'],MATCH_ROWS_II=['I','II','III','IV'];
const matchingTableHtml=q=>{const left=Array.isArray(q.list1)?q.list1:[],right=Array.isArray(q.list2)?q.list2:[];if(!left.length||!right.length)return '';const listI=left.map((text,index)=>`<tr><th>${MATCH_ROWS[index]}</th><td>${escapeHtml(text)}</td></tr>`).join('');const listII=right.map((text,index)=>`<tr><th>${MATCH_ROWS_II[index]}</th><td>${escapeHtml(text)}</td></tr>`).join('');return `<div class="matching-tables"><table class="matching-list matching-list-one"><caption>List-I</caption><tbody>${listI}</tbody></table><table class="matching-list matching-list-two"><caption>List-II</caption><tbody>${listII}</tbody></table></div><p class="matching-hint">Select the option that gives the correct correspondence between List-I and List-II.</p>`};
const escapeHtml=value=>String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const correctAnswerText=q=>q.mode==='multi'?q.answers.map(i=>q.o[i]).join('; '):q.o[q.a];
const selectedAnswerText=(q,answer)=>{if(answer===null||answer===undefined||answer==='')return 'Not attempted';if(q.mode==='fill')return String(answer);if(q.mode==='multi')return String(answer).split(',').map(i=>q.o[Number(i)]).filter(Boolean).join('; ');return q.o[Number(answer)]||'Not attempted'};
const authoredExplanation=q=>String(q.e||'').replace(/\s*Solution derivation:.*$/s,'').replace(/\s+Correct answer:.*$/is,'').trim();
function answerExplanation(q,answer){
  const correct=correctAnswerText(q),selected=selectedAnswerText(q,answer),reason=authoredExplanation(q);
  if(answer===null||answer===undefined||answer==='')return `How the answer is obtained: ${reason}`;
  if(q.mode==='multi'){
    const chosen=String(answer).split(',').filter(Boolean).map(Number),required=q.answers||[];
    if(isCorrect(q,answer))return `Why the selection is correct: every required statement was selected and no unsupported statement was included. How the answer is obtained: ${reason}`;
    const extra=chosen.filter(index=>!required.includes(index)).map(index=>q.o[index]),missed=required.filter(index=>!chosen.includes(index)).map(index=>q.o[index]);
    const comparison=[extra.length?`The selection incorrectly includes ${extra.map(value=>`“${value}”`).join(', ')}.`:'',missed.length?`It omits the required option(s) ${missed.map(value=>`“${value}”`).join(', ')}.`:''].filter(Boolean).join(' ');
    return `Why the selected combination is wrong: ${comparison} How the correct combination is obtained: ${reason}`;
  }
  if(isCorrect(q,answer))return `Why your answer is correct: ${(q.optionReasons&&q.optionReasons[q.a])||`“${selected}” satisfies the rule tested by the question.`} How the answer is obtained: ${reason}`;
  const selectedIndex=q.mode==='fill'?-1:Number(answer),wrongReason=selectedIndex>=0&&q.optionReasons?q.optionReasons[selectedIndex]:`“${selected}” does not match the exact term or value obtained from the question.`;
  return `Why your answer is wrong: ${wrongReason} How the correct answer is obtained: ${reason}`;
}
function feedback(q,st){if(st.answer===null||q.mode==='multi'&&!st.multiChecked)return '';const ok=isCorrect(q,st.answer),correct=correctAnswerText(q);return `<div class="instant-feedback ${ok?'feedback-correct':'feedback-wrong'}"><strong>${ok?'Correct answer':'Incorrect answer'}</strong><span>${ok?'Your selected option matches the answer key.':`Correct answer: ${escapeHtml(correct)}`}</span><p>${escapeHtml(answerExplanation(q,st.answer))}</p></div>`}
function render(){
  const q=QUESTIONS[current],st=state[current];
  q.q=cleanQuestionLead(q.q);
  st.visited=true;
  $('section-label').textContent=q.s;
  $('question-number').textContent=current+1;
  $('question-total').textContent=QUESTIONS.length;
  $('topic').textContent=q.t;
  const passage=$('question-passage');
  passage.hidden=!q.passage;
  passage.textContent=q.passage||'';
  $('question-text').innerHTML=(q.img?`<img class="question-diagram" src="${q.img}" alt="${q.alt||'Question diagram'}">`:'')+`<span>${q.q}</span>`;

  if(q.mode==='fill'){
    $('options').innerHTML=`<div class="fill-answer-panel"><label for="fill-answer">Fill in the blank</label><div><input id="fill-answer" type="text" value="${st.answer===null?'':escapeHtml(st.answer)}" placeholder="Type the complete answer" autocomplete="off"><button id="check-fill" class="primary" type="button">Check answer</button></div></div>${feedback(q,st)}`;
    const check=()=>{
      const value=$('fill-answer').value.trim();
      if(!value)return;
      st.answer=value;
      st.review=false;
      saveAttempt();
      render();
    };
    $('check-fill').onclick=check;
    $('fill-answer').onkeydown=event=>{
      if(event.key==='Enter'){
        event.preventDefault();
        check();
      }
    };
  }else{
    const matchingTable=q.isMatching?matchingTableHtml(q):'';
    const options=q.o.map((option,index)=>`<button type="button" data-answer="${index}" class="option selection-button ${st.answer===index?'selected ':''}${st.answer!==null&&index===q.a?'correct-option':''}${st.answer===index&&index!==q.a?'wrong-option':''}"><span><b>${String.fromCharCode(65+index)}.</b> ${option}</span></button>`).join('');
    $('options').innerHTML=matchingTable+options+feedback(q,st);
    document.querySelectorAll('[data-answer]').forEach(button=>button.onclick=()=>{
      st.answer=+button.dataset.answer;
      st.review=false;
      saveAttempt();
      render();
    });
  }
  renderPalette();
}
function renderPalette(){$('palette-grid').innerHTML=state.map((s,i)=>`<button data-i="${i}" class="${i===current?'current ':''}${s.review?'reviewed':s.answer!==null?'answered':s.visited?'not-answered':'unseen'}">${i+1}</button>`).join('');document.querySelectorAll('#palette-grid button').forEach(b=>b.onclick=()=>{current=+b.dataset.i;render()});const answered=state.filter(x=>x.answer!==null).length,review=state.filter(x=>x.review).length;$('answered-count').textContent=answered;$('review-count').textContent=review;$('unanswered-count').textContent=QUESTIONS.length-answered}
function move(n){current=Math.max(0,Math.min(QUESTIONS.length-1,current+n));saveAttempt();render()}
function tick(){seconds--;if(seconds%10===0)saveAttempt();const m=Math.floor(seconds/60),s=seconds%60;$('timer').textContent=String(m).padStart(2,'0')+':'+String(s).padStart(2,'0');if(seconds<=300)$('timer').style.color='#ff7b89';if(seconds<=0)submit(true)}
const pdfText=value=>String(value??'').normalize('NFKD').replace(/[–—]/g,'-').replace(/[“”]/g,'"').replace(/[‘’]/g,"'").replace(/[^\x20-\x7E]/g,' ').replace(/\s+/g,' ').trim();
const pdfAnswer=(question,answer)=>{
  if(answer===null||answer===undefined||answer==='')return 'Not attempted';
  if(question.mode==='fill')return String(answer);
  if(question.mode==='multi')return String(answer).split(',').map(index=>question.o[Number(index)]).filter(Boolean).join('; ');
  return question.o[Number(answer)]||'Not attempted';
};
const pdfMatching=question=>{
  if(!question.isMatching)return [];
  const left=Array.isArray(question.list1)?question.list1:[],right=Array.isArray(question.list2)?question.list2:[];
  if(!left.length||!right.length)return [];
  const roman=['I','II','III','IV'];
  const lines=[...wrapPdfLine('List-I'),...left.map((text,index)=>`  ${String.fromCharCode(65+index)}. ${pdfText(text)}`),...wrapPdfLine('List-II'),...right.map((text,index)=>`  ${roman[index]}. ${pdfText(text)}`)];
  return lines;
};
const wrapPdfLine=(value,width=88)=>{const words=pdfText(value).split(' '),lines=[];let line='';words.forEach(word=>{if(!word)return;const candidate=line?`${line} ${word}`:word;if(candidate.length>width&&line){lines.push(line);line=word}else line=candidate});if(line)lines.push(line);return lines.length?lines:['']};
function createExplanationPdf(){
  const lines=[`MOOCS Set ${selectedSet} - Performance Report`,`Candidate: ${profileEmail||'Verified candidate'}`,`Score: ${$('score').textContent} marks | Correct: ${$('correct').textContent} | Incorrect: ${$('incorrect').textContent} | Unattempted: ${$('unattempted').textContent} | Accuracy: ${$('accuracy').textContent}`,''];
  QUESTIONS.forEach((question,index)=>{
    const correct=correctAnswerText(question);
    lines.push(...wrapPdfLine(`${index+1}. ${question.q}`),...pdfMatching(question),...wrapPdfLine(`Your answer: ${pdfAnswer(question,state[index].answer)}`),...wrapPdfLine(`Correct answer: ${correct}`),...wrapPdfLine(`Explanation: ${answerExplanation(question,state[index].answer)}`),'');
  });
  const perPage=58,pages=[];for(let i=0;i<lines.length;i+=perPage)pages.push(lines.slice(i,i+perPage));
  const fontObject=3+pages.length*2,objects=[];
  objects[1]='<< /Type /Catalog /Pages 2 0 R >>';
  objects[2]=`<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_,i)=>`${3+i*2} 0 R`).join(' ')}] >>`;
  pages.forEach((page,index)=>{
    const pageObject=3+index*2,contentObject=pageObject+1;
    const commands=page.map(line=>`(${line.replace(/\\/g,'\\\\').replace(/\(/g,'\\(').replace(/\)/g,'\\)')}) Tj T*`).join('\n');
    const stream=`BT /F1 9 Tf 40 806 Td 12 TL\n${commands}\nET`;
    objects[pageObject]=`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 ${fontObject} 0 R >> >> /Contents ${contentObject} 0 R >>`;
    objects[contentObject]=`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`;
  });
  objects[fontObject]='<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>';
  let pdf='%PDF-1.4\n',offsets=[0];
  for(let number=1;number<objects.length;number++){offsets[number]=pdf.length;pdf+=`${number} 0 obj\n${objects[number]}\nendobj\n`}
  const xref=pdf.length;pdf+=`xref\n0 ${objects.length}\n0000000000 65535 f \n`;for(let number=1;number<objects.length;number++)pdf+=`${String(offsets[number]).padStart(10,'0')} 00000 n \n`;pdf+=`trailer\n<< /Size ${objects.length} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
  return new Blob([pdf],{type:'application/pdf'});
}
function downloadExplanations(){const url=URL.createObjectURL(createExplanationPdf()),link=document.createElement('a');link.href=url;link.download=`MOOCS_Set_${selectedSet}_explanations.pdf`;document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
const GATE_SUBJECTS=[
  {name:'General Aptitude',colour:'#4f46e5'},
  {name:'Engineering Mathematics',colour:'#0ea5e9'},
  {name:'Digital Logic & COA',colour:'#f97316'},
  {name:'Programming',colour:'#8b5cf6'},
  {name:'DBMS',colour:'#14b8a6'},
  {name:'Operating Systems',colour:'#ef4444'},
  {name:'Software Engineering',colour:'#ec4899'},
  {name:'Data Structures & Algorithms',colour:'#22c55e'},
  {name:'TOC & Compiler Design',colour:'#eab308'},
  {name:'Computer Networks',colour:'#06b6d4'},
  {name:'AI & Machine Learning',colour:'#a855f7'}
];
function gateSubjectFor(question){
  const unit=Number(question.unit),text=`${question.t||''} ${question.unitName||''} ${question.s||''} ${question.q||''}`;
  if(unit===1||/Discrete Mathematics|Graph Theory|Combinatorics|Probability|Set Theory|Linear Algebra/i.test(text))return 1;
  if(unit===2||/Digital Logic|Computer Architecture|Cache|Number Systems|Pipeline/i.test(text))return 2;
  if(unit===3||/Programming|Java|C Programming|Web Technologies/i.test(text))return 3;
  if(unit===4||/DBMS|Database|Data Mining/i.test(text))return 4;
  if(unit===5||/Operating Systems|System Software/i.test(text))return 5;
  if(unit===6||/Software Engineering/i.test(text))return 6;
  if(unit===7||/Data Structures|Algorithms/i.test(text))return 7;
  if(unit===8||/Theory of Computation|Automata|Compiler/i.test(text))return 8;
  if(unit===9||/Networks|Cryptography|TCP|IP/i.test(text))return 9;
  if(unit===10||/Artificial Intelligence|Machine Learning/i.test(text))return 10;
  return 0;
}
function piePath(start,end){
  const point=angle=>[50+50*Math.cos((angle-90)*Math.PI/180),50+50*Math.sin((angle-90)*Math.PI/180)];
  const [x1,y1]=point(start),[x2,y2]=point(end),large=end-start>180?1:0;
  return `M 50 50 L ${x1.toFixed(3)} ${y1.toFixed(3)} A 50 50 0 ${large} 1 ${x2.toFixed(3)} ${y2.toFixed(3)} Z`;
}
function renderGateAnalysis(subjects,totalCorrect){
  const earned=subjects.reduce((sum,item)=>sum+item.correct,0),host=$('topic-analysis');
  let angle=0;
  const slices=earned?subjects.filter(item=>item.correct).map(item=>{
    const next=angle+item.correct*360/earned,shape=next-angle>=359.999?'<circle class="gate-pie-slice" cx="50" cy="50" r="50" fill="'+item.colour+'"></circle>':`<path class="gate-pie-slice" d="${piePath(angle,next)}" fill="${item.colour}"><title>${escapeHtml(item.name)}: ${item.correct}/${item.total} correct</title></path>`;
    angle=next;return shape;
  }).join(''):'<circle cx="50" cy="50" r="50" fill="#dbe7f0"></circle>';
  const legend=subjects.filter(item=>item.total).map(item=>`<div class="gate-subject-item"><i class="gate-subject-colour" style="background:${item.colour}"></i><span class="gate-subject-name">${escapeHtml(item.name)}</span><span class="gate-subject-score">${item.correct}/${item.total} · ${Math.round(item.correct*100/item.total)}%</span></div>`).join('');
  host.innerHTML=`<section class="gate-analysis" aria-labelledby="gate-analysis-heading"><h2 id="gate-analysis-heading">GATE subject score analysis</h2><p class="gate-analysis-intro">Set ${selectedSet}: each colour is a GATE CS subject. Pie slices show the distribution of your correct answers; the legend shows your score in every subject included in this set.</p><div class="gate-analysis-layout"><div class="gate-pie-wrap"><svg class="gate-pie" viewBox="0 0 100 100" role="img" aria-label="GATE subject score distribution for Set ${selectedSet}">${slices}</svg><div class="gate-pie-center"><strong>${totalCorrect * 2}</strong><span>of ${QUESTIONS.length * 2} marks</span></div></div><div class="gate-subject-legend">${legend}</div></div></section>`;
}
async function submit(auto=false){
  if(!auto&&!confirm('Submit the examination? You cannot change responses after submission.'))return;
  clearInterval(timer);examInProgress=false;markSetCompleted();
  let correct=0,incorrect=0;const subjects=GATE_SUBJECTS.map(subject=>({...subject,correct:0,total:0}));
  QUESTIONS.forEach((q,i)=>{const ok=isCorrect(q,state[i].answer),subject=subjects[gateSubjectFor(q)];subject.total++;if(ok){correct++;subject.correct++}else if(state[i].answer!==null)incorrect++});
  const attempted=correct+incorrect;
  const score=correct*2;
  const accuracy=attempted?Math.round(correct*100/attempted):0;
  $('score').textContent=score;$('correct').textContent=correct;$('incorrect').textContent=incorrect;$('unattempted').textContent=QUESTIONS.length-attempted;$('accuracy').textContent=accuracy+'%';
  renderGateAnalysis(subjects,correct);
  $('solutions').innerHTML=QUESTIONS.map((q,i)=>{const answer=state[i].answer,ok=isCorrect(q,answer);return `<article class="solution ${ok?'':'wrong'}"><h3>${i+1}. ${escapeHtml(q.q)}</h3><p><b>Your answer:</b> ${escapeHtml(selectedAnswerText(q,answer))}</p><p><b>Correct answer:</b> ${escapeHtml(correctAnswerText(q))}</p><p>${escapeHtml(answerExplanation(q,answer))}</p></article>`}).join('');

  let resultSaved=false;
  if(profileEmail){
    const subjectScores={};
    subjects.forEach(s=>{if(s.total>0) subjectScores[s.name]={correct:s.correct,total:s.total,percentage:Math.round(s.correct*100/s.total)}});
    try{
      const response=await fetch('/MOOCS/save-result/',{
        method:'POST',
        headers:{'Content-Type':'application/json','X-CSRFToken':getCsrfToken()},
        body:JSON.stringify({
          email:profileEmail,
          set_number:selectedSet,
          score:score,
          correct:correct,
          incorrect:incorrect,
          unattempted:QUESTIONS.length-attempted,
          accuracy:accuracy,
          total_questions:QUESTIONS.length,
          max_marks:QUESTIONS.length*2,
          subject_scores:subjectScores
        })
      });
      const payload=await response.json();
      if(!response.ok||!payload.success)throw new Error(payload.error||'The server did not save this result.');
      resultSaved=true;
    }catch(error){
      console.warn('Failed to save exam result:',error);
    }
  }
  $('result-save-error').hidden=selectedSet!==2||resultSaved;
  if(selectedSet===2&&resultSaved){
    MOOCS_SET_TWO_COMPLETED=true;
    [...$('exam-set').options].forEach(option=>{option.disabled=Number(option.value)>=3&&!MOOCS_SET_TWO_COMPLETED});
  }
  $('exam').hidden=true;$('result').hidden=false;window.scrollTo(0,0);
}
$('exam-set').onchange=e=>{const choice=Number(e.target.value);if(choice>=3&&!MOOCS_SET_TWO_COMPLETED){e.target.value='2';alert('Complete Set 2 before opening Sets 3-400.');return}selectedSet=choice;const config=EXAM_CONFIG[selectedSet];$('selected-set-title').textContent=`Set ${selectedSet}`;$('pattern-questions').textContent=QUESTION_SETS[selectedSet].length;$('pattern-minutes').textContent=config.minutes;$('pattern-marks').textContent=config.marks};$('declaration').onchange=e=>$('start-exam').disabled=!e.target.checked;$('start-exam').onclick=()=>{
  if(selectedSet>=3&&!MOOCS_SET_TWO_COMPLETED){alert('Complete Set 2 before opening Sets 3-400.');return}
  const baseQuestions=QUESTION_SETS[selectedSet],progress=readProgress(),active=progress.active,resuming=active&&active.set===selectedSet&&Array.isArray(active.state)&&active.state.length===baseQuestions.length;
  const previousLayout=progress.lastLayouts?.[selectedSet]||lastAttemptLayouts[selectedSet]||active?.layout;
  attemptLayout=resuming&&validAttemptLayout(active.layout,baseQuestions)?active.layout:makeAttemptLayout(baseQuestions,!resuming,previousLayout);
  QUESTIONS.splice(0,QUESTIONS.length,...arrangeAttemptQuestions(baseQuestions,attemptLayout));
  if(resuming){current=Math.max(0,Math.min(QUESTIONS.length-1,active.current||0));seconds=Math.max(1,active.seconds||EXAM_CONFIG[selectedSet].minutes*60);state=active.state}
  else{current=0;seconds=EXAM_CONFIG[selectedSet].minutes*60;state=QUESTIONS.map(()=>({answer:null,visited:false,review:false}))}
  examInProgress=true;saveAttempt();$('welcome').hidden=true;$('exam').hidden=false;render();timer=setInterval(tick,1000)
};
$('save-next').onclick=()=>move(1);$('previous').onclick=()=>move(-1);$('clear-response').onclick=()=>{state[current].answer=null;state[current].review=false;saveAttempt();render()};$('mark-review').onclick=()=>{state[current].review=true;move(1)};$('submit-exam').onclick=()=>submit(false);$('retry').onclick=()=>location.reload();
$('reset-exam').onclick=()=>{
  if(!confirm('Reset all saved MOOCS progress and start again from Set 1?'))return;
  clearInterval(timer);
  if(profileEmail){try{localStorage.removeItem(progressKey)}catch(error){/* Continue with the in-memory reset. */}}
  selectedSet=1;
  current=0;
  seconds=EXAM_CONFIG[1].minutes*60;
  state=QUESTION_SETS[1].map(()=>({answer:null,visited:false,review:false}));
  examInProgress=false;
  $('exam-set').value='1';
  $('exam-set').dispatchEvent(new Event('change'));
  $('declaration').checked=false;
  $('start-exam').disabled=true;
  $('exam').hidden=true;
  $('result').hidden=true;
  $('welcome').hidden=false;
  window.scrollTo(0,0);
};
$('download-explanations').onclick=downloadExplanations;

// Browsers show their own Leave/Stay wording for tab close and refresh. Save first so
// choosing Leave always preserves this profile's attempt. Site links use an explicit prompt.
window.addEventListener('beforeunload',event=>{if(!examInProgress||allowNavigation)return;saveAttempt();event.preventDefault();event.returnValue=''});
document.addEventListener('click',event=>{const link=event.target.closest('a[href]');if(!link||link.hasAttribute('data-bypass-exam-guard')||!examInProgress||allowNavigation)return;event.preventDefault();if(confirm(`Save your Set ${selectedSet} progress before leaving this page?`)){saveAttempt();allowNavigation=true;location.href=link.href}});

// Enhance the standard renderer with functional checkbox-based multi-selection.
const renderSingleAnswerQuestion=render;
render=function(){
  renderSingleAnswerQuestion();
  const q=QUESTIONS[current],st=state[current];
  if(q.mode!=='multi')return;
  const chosen=st.answer===null?[]:String(st.answer).split(',').filter(Boolean).map(Number);
  $('options').innerHTML=q.o.map((option,index)=>`<label class="option multi-option ${chosen.includes(index)?'selected ':''}${st.answer!==null&&st.multiChecked&&q.answers.includes(index)?'correct-option':''}${st.answer!==null&&st.multiChecked&&chosen.includes(index)&&!q.answers.includes(index)?'wrong-option':''}"><input type="checkbox" data-multi-answer="${index}" ${chosen.includes(index)?'checked':''}><span><b>${String.fromCharCode(65+index)}.</b> ${option}</span></label>`).join('')+`<button id="check-multiple" class="primary check-multiple" type="button">Check selected answers</button>${feedback(q,st)}`;
  document.querySelectorAll('[data-multi-answer]').forEach(box=>box.onchange=()=>{
    const values=[...document.querySelectorAll('[data-multi-answer]:checked')].map(item=>Number(item.dataset.multiAnswer)).sort((a,b)=>a-b);
    st.answer=values.length?values.join(','):null;
    if(st.answer!==null)q.o[st.answer]=values.map(i=>q.o[i]).join('; ');
    st.multiChecked=false;
    saveAttempt();
    renderPalette();
  });
  $('check-multiple').onclick=()=>{if(st.answer===null)return;st.multiChecked=true;render()};
};

// Guide candidates through all one hundred 100-question papers in order.
const nextSetPanel=$('next-set-panel'),continueNextSet=$('continue-next-set');
const savedProgress=readProgress();
const returnSet=Number(new URLSearchParams(window.location.search).get('next_set')||'0');
const suggestedSet=Number.isInteger(returnSet)&&returnSet>=1&&returnSet<=MAX_EXAM_SET?returnSet:savedProgress.active?.set||Math.min(MAX_EXAM_SET,Math.max(1,Math.max(0,...(savedProgress.completed||[]))+1));
const initialSet=!MOOCS_SET_TWO_COMPLETED&&suggestedSet>=3?2:suggestedSet;
selectedSet=initialSet;$('exam-set').value=String(initialSet);$('exam-set').dispatchEvent(new Event('change'));
const updateNextSetPrompt=()=>{
  if($('result').hidden)return;
  if(selectedSet===2&&!MOOCS_SET_TWO_COMPLETED){nextSetPanel.hidden=true;return}
  const hasNext=selectedSet>=1&&selectedSet<MAX_EXAM_SET;
  nextSetPanel.hidden=!hasNext;
  if(!hasNext)return;
  const nextSet=selectedSet+1;
  $('next-set-message').textContent=`You completed Set ${selectedSet}. Continue to Set ${nextSet} for ${QUESTION_SETS[nextSet].length} MCQs with no questions repeated from the earlier sets.`;
  continueNextSet.textContent=`Continue to Set ${nextSet}`;
  continueNextSet.dataset.nextSet=nextSet;
};
new MutationObserver(updateNextSetPrompt).observe($('result'),{attributes:true,attributeFilter:['hidden']});
continueNextSet.onclick=async()=>{
  const nextSet=Number(continueNextSet.dataset.nextSet);
  if(nextSet>=3&&!MOOCS_SET_TWO_COMPLETED){
    alert('Complete Set 2 before opening Sets 3–400.');
    return;
  }
  selectedSet=nextSet;
  $('exam-set').value=String(nextSet);
  $('exam-set').dispatchEvent(new Event('change'));
  $('result').hidden=true;
  $('welcome').hidden=false;
  $('declaration').checked=false;
  $('start-exam').disabled=true;
  nextSetPanel.hidden=true;
  window.scrollTo(0,0);
};
