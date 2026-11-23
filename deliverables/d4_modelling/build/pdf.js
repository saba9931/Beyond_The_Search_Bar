const d=require("docx"),fs=require("fs");
const {Document,Packer,Paragraph,TextRun,Table,TableRow,TableCell,WidthType,AlignmentType,BorderStyle,ShadingType,ImageRun,Footer,PageNumber,SectionType,VerticalAlign}=d;
const R=JSON.parse(fs.readFileSync("../results_d4.json"));
const log=(()=>{const s=fs.readFileSync("../experiment_log_d4_v1.csv","utf8");const out=[];let row=[],f="",q=false;for(let i=0;i<s.length;i++){const c=s[i];if(q){if(c=='"'){if(s[i+1]=='"'){f+='"';i++}else q=false}else f+=c}else if(c=='"')q=true;else if(c==","){row.push(f);f=""}else if(c=="\n"){row.push(f);out.push(row);row=[];f=""}else if(c!="\r")f+=c}const h=out[0];return out.slice(1).map(r=>Object.fromEntries(h.map((k,i)=>[k,r[i]])))})();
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
const T=R.test, V=R.val_best, L=R.leader, W=R.val_winner; const nm=k=>k=="Logistic reg."?"logistic regression":k.toLowerCase();
const spl=R.split;
const FN=R.funnel;
const body=[];

// ---------- 1 decision and problem type
body.push(H1("1. The decision and the problem type"));
body.push(P(`Sephora India wants AI shopping apps to name it when shoppers ask for beauty and skincare advice. In D3 we found that the apps name Nykaa in 42.5% of answers and Sephora India in 15.6%.`));
body.push(P(`The Sephora team has limited time. They must choose where to start: which AI app, which product category and which kind of question. D4 builds models that help with this choice.`));
body.push(P([t("The question we answer. ",{b:true}),t("Before an AI app answers, can we predict whether the answer will name Sephora India? We use only what is known before the answer: the AI app, the language, the question type and the product category.")]));
body.push(P([t("The problem type. ",{b:true}),t(`This is a yes/no prediction problem (binary classification). One row is one AI answer. It is yes if the answer names Sephora India, and no if it does not. Yes answers are rare: ${R.n_pos} of ${R.n_data}, about 1 in 9. A model that always said no would be right ${(100*(1-R.prevalence)).toFixed(1)}% of the time, so plain accuracy would mislead.`)]));
body.push(P([t("The main score is PR-AUC. ",{b:true}),t(`It is a number from 0 to 1. The model gives each answer a chance of naming Sephora. We sort the answers from most to least likely. PR-AUC shows how many of the real yes answers sit near the top. Guessing scores about 0.10 here, which is the share of yes answers. Higher is better (Saito & Rehmsmeier, 2015). As second checks we also report ROC-AUC, log loss and the Brier score.`)]));

// ---------- 2 data
body.push(H1("2. The data: why 671 rows and not 700 or more"));
body.push(P(`We collected ${FN.all} answers. Table 1 shows how they become the ${FN.modelled} that we model. Nothing is deleted from the data file. We only choose which rows to model.`));
body.push(cap("Table 1. From the collected answers to the rows we model."));
body.push(table(["Step","Rows","Why"],[
 ["All collected answers",FN.all,"The D2 clean data file (data-v1.0)."],
 ["Remove questions not on the final list","-"+FN.off_panel,"They are not part of the planned question list."],
 ["Remove questions that already name a store","-"+FN.names_brand,"The answer would only repeat that name, so it is not a fair test."],
 ["= D3 analysis set",FN.analysis_set,"This is the \"more than 700\"."],
 ["Remove where-can-I-buy questions","-"+FN.retailer_rows,`All come from one question (${FN.retailer_question}). Sephora is named in ${FN.retailer_named} of ${FN.retailer_rows}, so they would inflate the score.`],
 ["= Rows we model",FN.modelled,"Product questions only (need, budget, shortlist)."]],[3300,900,5438],{right:[1]}));
body.push(P("",{after:40}));
body.push(P(`The ${FN.modelled} rows come from only ${R.n_groups} different questions. Four of these questions hold ${R.top4_positive_share}% of the yes answers. This is the main limit of the study.`));

// ---------- 3 models
body.push(H1("3. Why these models"));
body.push(P(`Our table is small: ${R.n_data} rows and a few category inputs. Simple models and tree models suit this. We do not use deep learning. It needs far more data, and its answers are hard to explain. Table 2 lists the five models. The first three are baselines, as the guide asks. The last two are the candidates.`));
body.push(cap("Table 2. The five models, their role and what they do."));
body.push(table(["Model","Role","In plain words"],[
 ["Prior","Baseline 1 (naive)","Always guess the overall Sephora rate. Any useful model must beat this."],
 ["Rate by app","Baseline 2 (rule)","Guess each AI app's own Sephora rate. Shows what the app alone tells us."],
 ["Logistic regression","Baseline 3 (linear)","Adds up a score from each input. Simple and easy to explain."],
 ["Random forest","Candidate 1","Many small decision trees, each one votes (Breiman, 2001). Finds patterns such as \"this app and this category\" without being told."],
 ["Gradient boosting","Candidate 2","Small trees built one after another. Each new tree fixes the mistakes of the last (Friedman, 2001). Often the strongest on small tables."]],
 [2000,2000,5638]));
body.push(P("",{after:40}));

// ---------- 4 split
body.push(H1("4. How we split the data"));
body.push(P(`The split below was saved to a file (validation_design_d4.json) and fixed before any model was trained. We did not change it afterwards. Its job is to stop test information, or repeat runs of the same question, from reaching training (Kaufman et al., 2012; Kapoor & Narayanan, 2023). The test set is the final exam: it is scored once. Validation is the practice exam: we use it to compare and tune models.`));
body.push(N([t("We split by question, not by answer. ",{b:true}),t("The English and Hinglish versions of a question, and every repeat, stay together. If one question were in both training and test, the model could memorise it.")]));
body.push(N([t("Locked test set. ",{b:true}),t(`One question from each of the 6 categories, drawn at random with seed 42. One rule was fixed in advance: the test set must hold at least 10 yes answers. The first draw met it (${R.tries} try). Test questions: ${R.test_questions.join(", ")}.`)]));
body.push(N([t("Training and validation. ",{b:true}),t("The other 12 questions. We compare and tune models with 4-fold cross-validation by question (seed 42). Each fold holds out 3 questions for validation and trains on 9.")]));
body.push(N([t("Choosing the final model. ",{b:true}),t("For each model type, we keep the setting with the highest validation PR-AUC. The test set never helps us choose.")]));
body.push(N([t("Not time-aware. ",{b:true}),t("The run date is missing for about a quarter of the rows, and answers were collected in overlapping waves. There is no reliable time order. Change over time is not tested here. D5 and D6 cover it.")]));
body.push(img("../figs/fig01_validation_design.png",500,229));
body.push(capAfter("Figure 1. The split. Each box is one question, with its number of yes answers. T = locked test set. 1 to 4 = validation fold."));
body.push(cap("Table 3. Size of each part of the split."));
body.push(table(["Part","Questions","Rows","Yes answers","Yes rate"],spl.map(s=>[s.part,s.questions,s.rows,s.positives,s["positive rate %"]+"%"]),[2800,1500,1400,2300,1638],{right:[1,2,3,4]}));
body.push(P("",{after:40}));

// ---------- 5 inputs + baselines
body.push(H1("5. Inputs and baselines"));
body.push(P(`An input is allowed only if it is known before the answer exists. Input set FS1 is the AI app, language, question type and category. Input set FS2 adds how the answer was collected (method, plan group, login status, collector). We do not use anything that comes from the answer, such as the Nykaa flag, link counts, answer length or where Sephora first appears. They would leak the outcome. The older team plan listed answer position as an input. We removed it for this reason.`));
const vb=R.val_table;
body.push(cap("Table 4. The baselines on the validation folds. PR-AUC is the main score. Guessing scores about "+f3(R.prevalence_val)+"."));
body.push(table(["Baseline","Inputs","PR-AUC","PR-AUC per fold (mean, SD)","ROC-AUC","Log loss"],vb.map(r=>[{prior:"Prior",rate_by_app:"Rate by app",logistic:"Logistic regression"}[r.model],r.model=="logistic"?r.feature_set:(r.model=="rate_by_app"?"AI app":"none"),f3(r.pr_auc),`${f3(r.pr_auc_fold_mean)}, ${f3(r.pr_auc_fold_sd)}`,f3(r.roc_auc),f3(r.log_loss)]),[2200,1200,1100,2438,1300,1400],{right:[2,3,4,5]}));
body.push(P("",{after:30}));
body.push(P(`The prior scores near guessing. The rate-by-app rule scores ${f3(V["Rate by app"])}, so the app alone explains little. Logistic regression scores ${f3(V["Logistic reg."])}, so the inputs together carry some signal. The new models must beat these numbers.`));

// ---------- 6 candidates
body.push(H1("6. Candidate models and tuning"));
const g=R.grids;
body.push(P(`The two candidates are random forest and gradient boosting. Tuning means trying different settings and keeping the best. Our approach was fixed before we ran anything: a small grid for each model (Table 5), every combination run on both input sets, each scored on the same 4 validation folds. We keep the combination with the highest validation PR-AUC. The grids are small on purpose. With 12 training questions, a big search would mostly fit noise. We made ${R.n_tuning_runs} tuning runs and logged each one.`));
body.push(cap("Table 5. Tuning grids. Each combination runs on FS1 and FS2. Other settings are library defaults. Random seed 42."));
body.push(table(["Model","Settings tried","Values"],[
 ["Random forest","n_estimators; max_depth; min_samples_leaf",`${g.random_forest.n_estimators.join(", ")}; ${g.random_forest.max_depth.join(", ")}; ${g.random_forest.min_samples_leaf.join(", ")}`],
 ["Gradient boosting","n_estimators; learning_rate; max_depth",`${g.gradient_boosting.n_estimators.join(", ")}; ${g.gradient_boosting.learning_rate.join(", ")}; ${g.gradient_boosting.max_depth.join(", ")}`]],[2200,3600,3838]));
body.push(P("",{after:30}));
const fin=R.finalists;
body.push(P(`Chosen on validation: random forest on ${fin["Random forest"].feature_set} (max_depth ${fin["Random forest"].params.max_depth===null?"none":fin["Random forest"].params.max_depth}, min_samples_leaf ${fin["Random forest"].params.min_samples_leaf}, ${fin["Random forest"].params.n_estimators} trees), validation PR-AUC ${f3(V["Random forest"])}. Gradient boosting on ${fin["Gradient boosting"].feature_set} (${fin["Gradient boosting"].params.n_estimators} trees, learning rate ${fin["Gradient boosting"].params.learning_rate}, depth ${fin["Gradient boosting"].params.max_depth}), validation PR-AUC ${f3(V["Gradient boosting"])}. The extra set-up inputs in FS2 did not win for any model. So the final models use only the app, language, question type and category.`));
body.push(img("../figs/fig02_validation.png",420,194));
body.push(capAfter("Figure 2. Validation PR-AUC. Each dot is one tuning run. Each bar is the best run of that model. The dashed line is guessing."));

// ---------- 7 test
body.push(H1("7. Results on the locked test set"));
body.push(P(`Each final model was refitted on all 12 training questions and scored once on the ${R.n_test} test answers (${R.n_test_pos} yes; guessing scores ${f3(R.prevalence_test)}). The two tree models have some randomness, so we refitted them with 5 seeds (42 to 46) and show the spread.`));
body.push(cap("Table 6. Test scores of the five final models (mean of 5 seeds for the tree models)."));
const order=["Prior","Rate by app","Logistic reg.","Random forest","Gradient boosting"];
body.push(table(["Model","Validation PR-AUC","Test PR-AUC","Seed SD","Test ROC-AUC","Test log loss","Test Brier"],order.map(k=>[k=="Logistic reg."?"Logistic regression":k,f3(V[k]),f3(T[k].pr_auc),T[k].sd>0?f3(T[k].sd):"none",f3(T[k].roc_auc),f3(T[k].log_loss),f3(T[k].brier)]),[2300,1400,1250,1000,1250,1250,1188],{right:[1,2,3,4,5,6]}));
body.push(P("",{after:30}));
body.push(img("../figs/fig03_test.png",420,188));
body.push(capAfter("Figure 3. Test PR-AUC of the five final models. The thin line is the spread over 5 seeds. The dashed line is guessing."));
body.push(P([t("What the results say. ",{b:true}),t(`The three real models all score well above guessing on the test set. So the app, language, question type and category do carry some signal about questions the model has not seen. By our rule, the chosen model is ${nm(W)}: it was best on validation (${f3(V[W])}). On the test set, ${nm(L)} scored highest (${f3(T[L].pr_auc)}), and the two candidates did not clearly beat the linear baseline. The test set has only 6 questions and ${R.n_test_pos} yes answers, so this gap is within the noise. The rule does not let the test score change the choice. We carry both models into D5. D5 will add error ranges by resampling whole questions, look at the errors, and weigh the cost of mistakes.`)]));

// ---------- 8 log, rerun, leakage, limits
body.push(H1("8. Experiment log, how to rerun, leakage check and limits"));
body.push(P([t("Experiment log. ",{b:true}),t(`experiment_log_d4_v1.csv has one row for every run: ${R.n_runs} in total (4 baseline, ${R.n_tuning_runs} tuning, 13 final test). Each row has the run id, date and time, data version (data-v1.0), stage, model, input set and input list, settings, random seed, split, which data it was scored on, sizes and the scores. Appendix A shows some rows.`)]));
body.push(P([t("How to rerun. ",{b:true}),t("requirements.txt fixes the library versions (Python 3.13, pandas 3.0.5, numpy 2.5.3, scikit-learn 1.9.1, matplotlib 3.11.2). Install them, keep the D2 data in ../d2_data_audit/data/processed/data-v1.0/ (the notebook checks its checksum), open ANCP_TO_D4_modelling.ipynb and choose Restart and Run All. It takes about a minute. Every random choice uses a fixed seed, so the scores repeat. Only the dates in the log change.")]));
body.push(P([t("Repository tag. ",{b:true}),t("A tag is a named bookmark in GitHub. The tag d4-v1 marks the exact notebook, code and log that we submit, so anyone can open that version later.")]));
body.push(P([t("Leakage check. ",{b:true}),t("The guide asks: did any information from the test set, or from the future, reach training? Table 7 lists the checks. The notebook runs them and stops if one fails.")]));
body.push(cap("Table 7. Leakage checks run in the notebook."));
body.push(table(["Check","Result"],R.leakage_checks.map(c=>[c.check,c.passed?"Pass":"Fail"]),[8000,1638]));
body.push(P("",{after:30}));
body.push(P([t("Limits. ",{b:true}),t(`We have only ${R.n_groups} different questions, so scores move a lot with the choice of questions. These results are a checkpoint, not a final accuracy claim. The target is a text rule (the word Sephora is in the answer). It does not judge how good the recommendation is. The split is not time-aware, so change over time is untested. The next step is to add more different questions.`)]));

// ---------- appendix
const app=[];
app.push(H1("Appendix A. Experiment log excerpt"));
app.push(P(`The full log (${R.n_runs} runs) is in experiment_log_d4_v1.csv. This excerpt shows the baselines, the best tuning run of each candidate, and the final test run of each model at seed 42.`));
const pick=[];
log.filter(r=>r.stage=="baseline").forEach(r=>pick.push(r));
["random_forest","gradient_boosting"].forEach(m=>{const rows=log.filter(r=>r.stage=="tuning"&&r.model==m).sort((a,b)=>b.pr_auc-a.pr_auc);pick.push(rows[0])});
log.filter(r=>r.stage=="final_test"&&r.random_seed=="42").forEach(r=>pick.push(r));
const short=p=>p=="{}"?"none":p.replace(/[{}"]/g,"").replace(/_/g," ");
app.push(cap("Table A1. Selected rows of the experiment log (all use data-v1.0; eval = validation_oof or test)."));
app.push(table(["Run","Date","Stage","Model","FS","Parameters","Seed","Eval","PR-AUC","ROC-AUC","Log loss"],pick.map(r=>[r.run_id,r.date.slice(0,10),r.stage.replace("_"," "),r.model.replace("_"," "),r.feature_set,short(r.params),r.random_seed,r.eval_on=="test"?"test":"val",r.pr_auc,r.roc_auc,r.log_loss]),[560,1000,800,1220,480,2178,480,520,780,820,800],{sz:15,right:[6,8,9,10]}));
app.push(H1("Appendix B. Where each guide requirement is answered"));
app.push(cap("Table B1. Guide requirements for D4 and where this report and the notebook answer them."));
app.push(table(["The guide asks for","PDF section","Notebook stage"],[
 ["Problem type and model choice, with reasons","1 and 3","0"],
 ["Baselines first, with scores","5","5"],
 ["At least two candidate models, with the tuning approach","6","6"],
 ["Train, validation and test split, fixed before tuning","4","3"],
 ["Experiment log with date, data version, features, parameters, seed, metric","8 and Appendix A","1 and 10"],
 ["Reproducibility: environment file and run instructions","8","10"],
 ["Check for test or future information in training","8","9"],
 ["Files in the repository with tag d4-v1","Cover page and 8","10"]],[5400,2200,2038]));
app.push(H1("Appendix C. References"));
const refs=[
 "Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5–32.",
 "Friedman, J. H. (2001). Greedy function approximation: A gradient boosting machine. The Annals of Statistics, 29(5), 1189–1232.",
 "Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. Patterns, 4(9).",
 "Kaufman, S., Rosset, S., Perlich, C., & Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. ACM Transactions on Knowledge Discovery from Data, 6(4).",
 "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., et al. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
 "Roberts, D. R., Bahn, V., Ciuti, S., Boyce, M. S., Elith, J., Guillera-Arroita, G., et al. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. Ecography, 40(8), 913–929.",
 "Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. PLOS ONE, 10(3), e0118432."];
refs.forEach(r=>app.push(new Paragraph({alignment:AlignmentType.LEFT,spacing:{after:40,line:240},indent:{left:567,hanging:567},children:[t(r,{size:20})]})));
app.push(H1("Appendix D. AI-tool disclosure"));
app.push(P("Tool: Claude (Anthropic). Used for: drafting the notebook code and this report. What was checked: the notebook was run from top to bottom, every number in this report is written by the notebook into results_d4.json and experiment_log_d4_v1.csv, and a second full run gave the same scores. [Team to add what each member checked before submission.]"));

// ---------- cover
const cover=[];
const sp=(n)=>new Paragraph({spacing:{before:n},children:[]});
cover.push(sp(1000));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:60},children:[t("XAVIER INSTITUTE OF MANAGEMENT AND ENTREPRENEURSHIP, BANGALORE",{b:true,size:24})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:60},children:[t("Postgraduate Diploma in Management",{size:22})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:300},border:{bottom:{style:BorderStyle.DOUBLE,size:6,color:"000000",space:6}},children:[t("Analytics Capstone Project (ANCP)",{size:22})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{before:400,after:100},children:[t("Beyond the Search Bar",{b:true,size:40})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:100},children:[t("Predicting Whether AI Shopping Answers Name Sephora India",{size:28})]}));
cover.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:500},border:{bottom:{style:BorderStyle.SINGLE,size:6,color:"000000",space:8}},children:[t("D4: Modelling Checkpoint (baselines, candidate models, validation design and experiment log)",{i:true,size:24})]}));
const rows2=[["Team","Team O"],["Deliverable","D4, version v1"],["Members","Saba Gul (BA05051); Saurav Kumar (BA05053); Agnik Majumder (BA05006)"],["Lead owner for this deliverable","Saba Gul (BA05051)"],["Faculty guide","Nikhil D Jonathan"],["Data version","data-v1.0 (SHA-256 recorded in the D2 checksum file)"],["Repository tag","d4-v1"],["Date","21 November 2026"],["Linked outcome","CO3"]];
cover.push(new Table({width:{size:9000,type:WidthType.DXA},columnWidths:[3000,6000],alignment:AlignmentType.CENTER,rows:rows2.map(r=>new TableRow({children:[cell(r[0],3000,{h:1,sz:21}),cell(r[1],6000,{sz:21})]}))}));
const mk=(children,footerText)=>({properties:{page:{size:{width:11906,height:16838},margin:{top:1134,bottom:1134,left:1134,right:1134}}},children,footers:{default:new Footer({children:[new Paragraph({alignment:AlignmentType.CENTER,children:[new TextRun({text:footerText,font:F,size:18}),new TextRun({children:[PageNumber.CURRENT],font:F,size:18})]})]})}});
const doc=new Document({numbering:{config:[{reference:"bul",levels:[{level:0,format:d.LevelFormat.BULLET,text:"•",alignment:AlignmentType.LEFT,style:{paragraph:{indent:{left:567,hanging:283}}}}]},{reference:"num",levels:[{level:0,format:d.LevelFormat.DECIMAL,text:"%1.",alignment:AlignmentType.LEFT,style:{paragraph:{indent:{left:567,hanging:340}}}}]}]},styles:{default:{document:{run:{font:F,size:22}}}},
 sections:[{...mk(cover,""),footers:{default:new Footer({children:[new Paragraph({children:[]})]})}},{...mk(body,"Page "),properties:{type:SectionType.NEXT_PAGE,page:{size:{width:11906,height:16838},margin:{top:1134,bottom:1134,left:1134,right:1134},pageNumbers:{start:1}}}},{...mk(app,"Appendix page "),properties:{type:SectionType.NEXT_PAGE,page:{size:{width:11906,height:16838},margin:{top:1134,bottom:1134,left:1134,right:1134},pageNumbers:{start:1}}}}]});
Packer.toBuffer(doc).then(b=>fs.writeFileSync("ANCP_TO_D4_v1.docx",b));
