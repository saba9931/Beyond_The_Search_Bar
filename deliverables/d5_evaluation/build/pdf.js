const d=require("docx"),fs=require("fs");
const {Document,Packer,Paragraph,TextRun,Table,TableRow,TableCell,WidthType,AlignmentType,BorderStyle,ShadingType,ImageRun,Footer,PageNumber,SectionType,VerticalAlign}=d;
const R=JSON.parse(fs.readFileSync("../results_d5.json"));
const F="Times New Roman";
const t=(s,o={})=>new TextRun({text:s,font:F,size:o.size||22,bold:o.b,italics:o.i});
const P=(runs,o={})=>new Paragraph({alignment:o.al||AlignmentType.JUSTIFIED,spacing:{before:o.before||0,after:o.after??100,line:o.line||260},keepNext:o.kn,indent:o.indent,children:Array.isArray(runs)?runs:[t(runs)]});
const H1=s=>new Paragraph({spacing:{before:200,after:80},keepNext:true,children:[t(s,{b:true,size:26})]});
const H2=s=>new Paragraph({spacing:{before:120,after:60},keepNext:true,children:[t(s,{b:true,size:22})]});
const B=(runs)=>new Paragraph({numbering:{reference:"bul",level:0},alignment:AlignmentType.JUSTIFIED,spacing:{after:50,line:260},children:Array.isArray(runs)?runs:[t(runs)]});
const N=(runs)=>new Paragraph({numbering:{reference:"num",level:0},alignment:AlignmentType.JUSTIFIED,spacing:{after:50,line:260},children:Array.isArray(runs)?runs:[t(runs)]});
const cap=s=>new Paragraph({spacing:{before:60,after:60},keepNext:true,alignment:AlignmentType.LEFT,children:[t(s,{i:true,size:20})]});
const capAfter=s=>new Paragraph({spacing:{before:40,after:100},alignment:AlignmentType.CENTER,children:[t(s,{i:true,size:20})]});
const bd={style:BorderStyle.SINGLE,size:4,color:"000000"};const bs={top:bd,bottom:bd,left:bd,right:bd};
const cell=(s,w,o={})=>new TableCell({width:{size:w,type:WidthType.DXA},borders:bs,verticalAlign:VerticalAlign.CENTER,margins:{top:30,bottom:30,left:70,right:70},shading:o.h?{fill:"F2F2F2",type:ShadingType.CLEAR}:undefined,children:[new Paragraph({alignment:o.al||AlignmentType.LEFT,keepNext:!o.last,spacing:{after:0},children:[t(String(s),{size:o.sz||19,b:o.h||o.b})]})]});
const table=(head,rows,cw,o={})=>new Table({width:{size:cw.reduce((a,b)=>a+b,0),type:WidthType.DXA},columnWidths:cw,rows:[new TableRow({tableHeader:true,children:head.map((h,i)=>cell(h,cw[i],{h:1,sz:o.sz}))}),...rows.map((r,ri)=>new TableRow({cantSplit:true,children:r.map((c,i)=>cell(c,cw[i],{sz:o.sz,last:ri==rows.length-1,al:(o.right&&o.right.includes(i))?AlignmentType.RIGHT:AlignmentType.LEFT}))}))]});
const img=(file,w,h)=>new Paragraph({alignment:AlignmentType.CENTER,spacing:{before:80,after:0},keepNext:true,children:[new ImageRun({type:"png",data:fs.readFileSync(file),transformation:{width:w,height:h},altText:{title:file,description:file,name:file}})]});
const f3=x=>Number(x).toFixed(3);

const f2=x=>Number(x).toFixed(2), pc=x=>Math.round(100*x)+"%";
const T4=R.table4,CI=R.ci,D=R.draws.models,PV=R.pvals,LR="Logistic regression",GB="Gradient boosting";
const ck=R.checklist, num=(i,re)=>(ck[i].Evidence.match(re)||[])[1];
const body=[];

// ---------- memo header
body.push(new Table({width:{size:9638,type:WidthType.DXA},columnWidths:[1300,8338],rows:[["To","Decision-maker, marketing and digital team (Sephora India pilot)"],["From","Team O: Saba Gul, Saurav Kumar, Agnik Majumder"],["Subject","Can we trust the model that predicts whether an AI answer names Sephora India?"],["Date","21 November 2026"]].map((r,i,a)=>new TableRow({children:[cell(r[0],1300,{h:1,sz:20,last:i==a.length-1}),cell(r[1],8338,{sz:20,last:i==a.length-1})]}))}));
body.push(P("",{after:20}));

// ---------- 1 bottom line
body.push(H1("1. Bottom line"));
body.push(P(`In D4 we built models that guess, before an AI app answers, whether the answer will name Sephora India. This memo tests whether you can trust them. The short answer: only a little. Use the model to decide where to look first. Do not use it to decide that a question is fine and skip it.`));
body.push(B([t("Logistic regression is the model to use. ",{b:true}),t(`On the locked test it puts ${pc(T4[LR].precision20)} real "Sephora named" answers in its top 20% (guessing gives ${pc(T4.Prior.precision20)}) and finds ${pc(T4[LR].recall20)} of all of them. It beats luck (p = ${f2(PV[LR])}).`)]));
body.push(B([t("Gradient boosting, our D4 choice, did not clearly beat luck ",{b:true}),t(`on the same test (p = ${f2(PV[GB])}). At its cut-off it found none of the 22 yes answers. We now recommend logistic regression. We made this call after seeing the test results, so it must be confirmed on new questions.`)]));
body.push(B([t("The test is small, so we are not sure. ",{b:true}),t(`6 questions, ${R.n_test_pos} yes answers. Logistic regression scored ${f2(T4[LR].pr_auc)} but the 95% range is ${f2(CI[LR].pr_auc[0])} to ${f2(CI[LR].pr_auc[1])}.`)]));
body.push(B([t("The money case is weak. ",{b:true}),t(`The model saves cost only if a wasted fix costs about 3 times a missed gap (Section 5). Otherwise "check every question" is as cheap or cheaper.`)]));
body.push(B([t("Why it fails: ",{b:true}),t("the model cannot see what the question asks. Questions in the same category have very different Sephora rates (Section 6).")]));
body.push(P([t("What we need from you: ",{b:true}),t("the real cost of a missed gap and of a wasted fix, and more different questions to test on.")],{before:40}));

// ---------- 2 validation design
body.push(H1("2. How we tested: the validation design"));
body.push(P(`All ${R.n_data} answers come from ${R.n_questions} questions. We split by question, not by answer. Six questions (one per category) are the locked test set. The other ${R.n_train_q} are for training and for comparing models. No question is in both parts. So the model never sees a test question while it learns, and a repeat or a Hinglish twin of a question cannot leak across. The test set was scored once in D4. D5 adds checks only. It does not retrain or retune anything.`));
body.push(img("../figs/fig01_split_diagram.png",540,234));
body.push(capAfter("Figure 1. How the data was split. A question is one unit: its English and Hinglish versions and all repeat runs stay together."));

// ---------- 3 leakage checklist
body.push(H1("3. Leakage checklist"));
body.push(P(`Leakage means information from the test set, or from the answer itself, reaches the model while it learns. Each check is marked Pass, Fail or N/A, with the evidence.`,{kn:true}));
const nd=num(8,/(\d+) of \d+ rows have no run date/);
const ev=[
 `0 questions shared. English, Hinglish and repeat runs of a question stay together.`,
 `Inputs are the app, language, question type and category. Nothing comes from the answer.`,
 `The encoder sits inside a pipeline and learns from training rows only.`,
 `D4 log: all ${R.checklist[3].Evidence.match(/all (\d+)/)[1]} tuning runs used validation folds only. The test was scored in 13 final runs, after the choices.`,
 `${R.draws.kept} repeated tests. None puts a question on both sides.`,
 `Cut-offs were set on the validation folds only.`,
 `${num(6,/^(\d+) answer texts/)} answer texts shared across the split. Text is not an input anyway.`,
 `With shuffled labels the test score averages ${f2(R.null[LR].mean)} and ${f2(R.null[GB].mean)}, the chance level here (${f2(R.chance.mean)}; 95th percentile ${f2(R.chance.p95)}).`,
 `Not time-aware: ${nd} of 775 rows have no run date. No date is an input. Change over time is untested (D6).`,
 `D4 rule: best validation score wins. That is gradient boosting.`,
 `It was kept after its test score was seen (${f2(T4[LR].pr_auc)}). That score was not pre-declared. The chosen model by rule is unchanged.`];
const chk=["No question in both training and test","No answer-based input","Learning uses training rows only","Test did not choose any model or setting","Re-drawn tests keep questions apart","Cut-off and cost choices made without the test","Identical answer text on both sides","Shuffled labels give chance-level scores","Future information: split respects time","Model picked by the declared rule","Logistic regression kept without seeing test"];
body.push(cap("Table 1. Leakage checklist."));
body.push(table(["#","Check","Result","Evidence"],ck.map((c,i)=>[c["#"],chk[i],c.Result.replace("Fail (minor)","Fail (minor)"),ev[i]]),[400,2500,1000,5738],{sz:17}));
body.push(P("",{after:30}));

// ---------- 4 metrics
body.push(H1("4. Metrics against the baselines"));
body.push(P(`The main score is PR-AUC. It runs from 0 to 1 and shows how well the model puts the real "Sephora named" answers near the top of its ranking. Guessing scores about ${f2(T4.Prior.pr_auc)}. On this small test set, chance alone averages ${f2(R.chance.mean)} and reaches ${f2(R.chance.p95)} one time in twenty. "Top 20%" is the 20% of answers the model ranks as most likely to name Sephora. The range in brackets is a 95% range from redrawing the 6 test questions ${R.boot_total.toLocaleString("en")} times. The p-value is the share of label-shuffled runs that reach the real score (small means real).`));
body.push(cap("Table 2. Locked test set (221 answers, 22 yes) and repeated tests (all 729 ways to pick the test questions)."));
const mrow=m=>[m,`${f2(T4[m].pr_auc)} (${f2(CI[m].pr_auc[0])} to ${f2(CI[m].pr_auc[1])})`,f2(T4[m].precision20),f2(T4[m].recall20),R.lift20[m].toFixed(1),(m==LR||m==GB)?f2(PV[m]):"n/a",`${f2(D[m].median)} (${f2(D[m].p05)} to ${f2(D[m].p95)})`,m=="Prior"?"n/a":pc(D[m].beats_prior)];
body.push(table(["Model","Test PR-AUC (95% range)","Precision top 20%","Recall top 20%","Lift","p-value","Repeated tests: median (5th to 95th)","Beats Prior"],["Prior","Rate by app",LR,GB].map(mrow),[1700,1750,900,900,600,800,2200,788],{sz:17,right:[2,3,4,5,7]}));
body.push(P("",{after:20}));
body.push(img("../figs/fig02_metrics.png",600,172));
body.push(capAfter("Figure 2. Panel A: test PR-AUC with 95% range. Panel B: PR-AUC over all repeated tests. The dashed line is guessing."));
body.push(P(`Logistic regression beats the Prior in ${pc(D[LR].beats_prior)} of the ${R.draws.kept} repeated tests and the app-only rule in ${pc(D[LR].beats_rate)}. Gradient boosting does so in ${pc(D[GB].beats_prior)} and ${pc(D[GB].beats_rate)}, and beats logistic regression in only ${pc(R.draws.gb_beats_lr)}. Randomness inside gradient boosting is not the problem (spread over 5 seeds: ${f3(R.gb_seed_sd)}). The choice of test questions is. The repeated tests reuse D4 settings that were tuned on 12 questions, so they are a little too hopeful.`));

// ---------- 5 cost of errors
body.push(H1("5. Cost of errors"));
body.push(cap("Table 3. What each mistake means for the business."));
body.push(table(["Mistake","The model says","Reality","What it costs"],[
 ["False positive","Sephora will be named","It is not","The team thinks the question is fine and skips a real gap (a missed gap)."],
 ["False negative","Sephora will not be named","It is named","The team spends time fixing something that already works (a wasted fix)."]],[1500,2000,1300,4838],{sz:18}));
body.push(P("",{after:30}));
const cf=R.confusion[0];
body.push(P(`We do not know the real rupee cost of either mistake, so we do not invent one. Table 4 tries four cost cases, in units. The cut-off is set on the validation folds only. "Check every question" is what happens today. At its validation cut-off, logistic regression flags ${cf["Flagged as named"]} answers as fine: ${cf.TP} are right (false negatives avoided) and ${cf.FP} are real gaps (false positives). Gradient boosting flags none.`));
body.push(cap("Table 4. Cost per 100 answers on the locked test set (lower is better)."));
const cs=R.cost;
body.push(table(["Case","Missed gap","Wasted fix","Check every question","Check nothing","Logistic regression","Gradient boosting"],cs.map((r,i)=>[r.Case[0],[1,1,3,10][i],[3,1,1,1][i],r["Say nobody is named"].toFixed(1),r["Say everybody is named"].toFixed(1),r[LR].toFixed(1),r[GB].toFixed(1)]),[700,1200,1200,1900,1500,1700,1438],{sz:18,right:[1,2,3,4,5,6]}));
body.push(P("",{after:20}));
body.push(P(`Only in Case A does the model pay: logistic regression costs ${cs[0][LR]} against ${cs[0]["Say nobody is named"]} for checking every question, ${Math.round(100*(1-cs[0][LR]/cs[0]["Say nobody is named"]))}% less. In Cases B to D it does no better than checking everything, because a skipped real gap costs too much. So the model is a tool for ordering the work, not for dropping questions.`));

// ---------- 6 error analysis + robustness
body.push(H1("6. Error analysis and robustness"));
body.push(P([t("Where the model fails. ",{b:true}),t(`To study errors we predict each of the 18 questions from a model trained on the other 17. The model sees only four inputs, so every question in a category looks alike to it, yet real rates differ a lot: foundation from 3% to 45%, fragrance from 0% to 43%, lipstick from 0% to 37%. It most under-predicts ${R.worst_under[0].base_id} (actual ${pc(R.worst_under[0].actual)}, predicted ${pc(R.worst_under[0].predicted_gb)}) and most over-predicts ${R.worst_over[0].base_id} (actual ${pc(R.worst_over[0].actual)}, predicted ${pc(R.worst_over[0].predicted_gb)}). On the locked test, 17 of the 22 yes answers come from one question (B09), and gradient boosting did not flag it. Over all 18 questions, logistic regression scores ${f2(R.loq[LR].pr_auc)} and gradient boosting ${f2(R.loq[GB].pr_auc)} (guessing ${f2(R.prevalence)}). By AI app, the model's average is within 3 points of the real rate for every app. The weak spots are categories and question types (up to 8 points off).`)]));
body.push(img("../figs/fig03_errors.png",560,200));
body.push(capAfter("Figure 3. Panel A: actual and predicted Sephora rate for each question (orange = locked test). Panel B: by AI app and language."));
body.push(P([t("Robustness. ",{b:true}),t("We change the data a little and re-score the same test (Table 5).")],{kn:true}));
const rb=R.robust, nmv=v=>v.replace("Drop question","Drop").replace(" (200 repeats)","");
body.push(cap("Table 5. Test PR-AUC when the data is changed (guessing is the Prior column)."));
body.push(table(["Change","Test yes","Prior","Logistic regression","Gradient boosting"],rb.map(r=>[nmv(r.Variant),r["Test yes"],f2(r.Prior),f2(r[LR]),f2(r[GB])]),[3900,900,1000,1938,1900],{sz:17,right:[1,2,3,4]}));
body.push(P("",{after:20}));
body.push(P(`Logistic regression stays between ${f2(Math.min(...rb.slice(0,7).map(r=>r[LR])))} and ${f2(Math.max(...rb.slice(0,7).map(r=>r[LR])))} under every change. Gradient boosting swings from ${f2(Math.min(...rb.slice(0,7).map(r=>r[GB])))} to ${f2(Math.max(...rb.slice(0,7).map(r=>r[GB])))} and drops on the strict set and on English only. The Hinglish-only and English-only tests have only 11 yes answers each, so read them with care. Shuffled labels fall to the chance level, as they should.`));

// ---------- 7 limitations
body.push(H1("7. Limitations"));
[`Only ${R.n_questions} different questions. Scores move a lot with the choice of test questions.`,
 `The locked test has 6 questions and 22 yes answers, so every 95% range is wide.`,
 `The model sees four inputs. It cannot see what the question asks, and that matters most.`,
 `Costs are assumed, not measured. Table 4 shows cases, not rupee figures.`,
 `The target is a text rule (the word Sephora appears). It does not judge how well Sephora is recommended.`,
 `We did not test change over time (D6). The choice of logistic regression was made after the test scores were seen.`].forEach(x=>body.push(B(x)));
body.push(P([t("Next step. ",{b:true}),t("Confirm logistic regression on new questions that were not used in D4 or D5, add questions per category, and replace the cost cases with the team's real costs.")],{before:50}));

// ---------- appendix
const app=[];
app.push(H1("Appendix A. Where each guide requirement is answered"));
app.push(cap("Table A1. Guide requirements for D5."));
app.push(table(["The guide asks for","Memo section","Notebook stage"],[
 ["Validation design: a simple diagram","2","3"],["Leakage checklist, with evidence","3","9"],["Metrics against baseline, with ranges or spread","4","4 and 5"],["Cost of errors","5","6"],["Error analysis and robustness","6","7 and 8"],["Limitations, stated plainly","7","10"],["Notebook in the repository with tag d5-v1","Cover page","all"]],[5400,2200,2038]));
app.push(H1("Appendix B. How to rerun, and the repository tag"));
app.push(P("Install the libraries in requirements.txt (Python 3.13, pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1, matplotlib 3.11.2). Keep the D2 data in ../d2_data_audit/data/processed/data-v1.0/ and the D4 files in ../d4_modelling/. Open ANCP_TO_D5_evaluation.ipynb and choose Restart and Run All (a few minutes). Every random choice uses a fixed seed, so the numbers repeat. The notebook checks the data checksum and checks that it gets back the D4 test scores."));
app.push(P("A repository tag is a named bookmark in GitHub. The tag d5-v1 marks the exact notebook we submit, so anyone can open that version later."));
app.push(H1("Appendix C. References"));
["Efron, B., & Tibshirani, R. J. (1993). An introduction to the bootstrap. Chapman & Hall.",
 "Elkan, C. (2001). The foundations of cost-sensitive learning. Proceedings of the 17th International Joint Conference on Artificial Intelligence, 973–978.",
 "Field, C. A., & Welsh, A. H. (2007). Bootstrapping clustered data. Journal of the Royal Statistical Society: Series B, 69(3), 369–390.",
 "Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. Patterns, 4(9).",
 "Kaufman, S., Rosset, S., Perlich, C., & Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. ACM Transactions on Knowledge Discovery from Data, 6(4).",
 "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., et al. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
 "Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. PLOS ONE, 10(3), e0118432."].forEach(r=>app.push(new Paragraph({alignment:AlignmentType.LEFT,spacing:{after:40,line:240},indent:{left:567,hanging:567},children:[t(r,{size:20})]})));
app.push(H1("Appendix D. AI-tool disclosure"));
app.push(P("Tool: Claude (Anthropic). Used for: drafting the notebook code and this memo. What was checked: the notebook was run from top to bottom, every number in this memo is written by the notebook into results_d5.json, and the notebook reproduces the D4 test scores before it does anything else. [Team to add what each member checked before submission.]"));

// ---------- cover
const cover=[]; const sp=n=>new Paragraph({spacing:{before:n},children:[]});
cover.push(sp(1000));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:60},children:[t("XAVIER INSTITUTE OF MANAGEMENT AND ENTREPRENEURSHIP, BANGALORE",{b:true,size:24})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:60},children:[t("Postgraduate Diploma in Management",{size:22})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:300},border:{bottom:{style:BorderStyle.DOUBLE,size:6,color:"000000",space:6}},children:[t("Analytics Capstone Project (ANCP)",{size:22})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{before:400,after:100},children:[t("Beyond the Search Bar",{b:true,size:40})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:100},children:[t("Predicting Whether AI Shopping Answers Name Sephora India",{size:28})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:500},border:{bottom:{style:BorderStyle.SINGLE,size:6,color:"000000",space:8}},children:[t("D5: Evaluation Memo (validation design, leakage checklist, metrics, cost of errors, error analysis)",{i:true,size:24})]}));
const rows2=[["Team","Team O"],["Deliverable","D5, version v1"],["Members","Saba Gul (BA05051); Saurav Kumar (BA05053); Agnik Majumder (BA05006)"],["Lead owner for this deliverable","[To be confirmed by the team]"],["Faculty guide","Nikhil D Jonathan"],["Data version","data-v1.0 (SHA-256 recorded in the D2 checksum file)"],["Repository tag","d5-v1"],["Date","21 November 2026"],["Linked outcomes","CO3, CO4"]];
cover.push(new Table({width:{size:9000,type:WidthType.DXA},columnWidths:[3000,6000],alignment:AlignmentType.CENTER,rows:rows2.map(r=>new TableRow({children:[cell(r[0],3000,{h:1,sz:21}),cell(r[1],6000,{sz:21})]}))}));
const pg={size:{width:11906,height:16838},margin:{top:1134,bottom:1134,left:1134,right:1134}};
const mk=(children,ft,start)=>({properties:{type:SectionType.NEXT_PAGE,page:{...pg,pageNumbers:start?{start:1}:undefined}},children,footers:{default:new Footer({children:[new Paragraph({alignment:AlignmentType.CENTER,children:ft?[new TextRun({text:ft,font:F,size:18}),new TextRun({children:[PageNumber.CURRENT],font:F,size:18})]:[]})]})}});
const doc=new Document({numbering:{config:[{reference:"bul",levels:[{level:0,format:d.LevelFormat.BULLET,text:"•",alignment:AlignmentType.LEFT,style:{paragraph:{indent:{left:567,hanging:283}}}}]},{reference:"num",levels:[{level:0,format:d.LevelFormat.DECIMAL,text:"%1.",alignment:AlignmentType.LEFT,style:{paragraph:{indent:{left:567,hanging:340}}}}]}]},styles:{default:{document:{run:{font:F,size:22}}}},
 sections:[mk(cover,"",false),mk(body,"Page ",true),mk(app,"Appendix page ",true)]});
Packer.toBuffer(doc).then(b=>fs.writeFileSync("ANCP_TO_D5_v1.docx",b));
