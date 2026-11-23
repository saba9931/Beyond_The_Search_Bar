const d=require("docx"),fs=require("fs");
const {Document,Packer,Paragraph,TextRun,Table,TableRow,TableCell,WidthType,AlignmentType,BorderStyle,ShadingType,ImageRun,Footer,PageNumber}=d;
const R=JSON.parse(fs.readFileSync("../results_d3.json"));
const F="Times New Roman";
const t=(s,o={})=>new TextRun({text:s,font:F,size:o.size||22,bold:o.b,italics:o.i});
const P=(runs,o={})=>new Paragraph({alignment:o.al||AlignmentType.JUSTIFIED,spacing:{before:o.before||0,after:o.after??80,line:o.line||252},children:Array.isArray(runs)?runs:[t(runs)],keepNext:o.kn});
const H=s=>new Paragraph({spacing:{before:120,after:60},keepNext:true,border:{bottom:{style:BorderStyle.SINGLE,size:6,color:"000000",space:1}},children:[t(s,{b:true,size:24})]});
const r=R.rates,H1=R.H1,H2=R.H2,H3=R.H3,H5=R.H5,H6=R.H6;
const pc=(k,n)=>Math.round(100*k/n);
const ins=[
 ["Nykaa is named about three times as often as Sephora. ",`Nykaa ${r.nykaa.pct}% against Sephora ${r.sephora.pct}% (n = ${R.n_model}); gap ${H1.gap} points, bootstrap interval ${H1.gap_ci[0]} to ${H1.gap_ci[1]}; Nykaa leads on all 5 apps and in every stricter subset (Figure 1). `,"Modelling: the target is Sephora named (yes/no), about 16% positive, so D4 reports precision and recall against a baseline, not accuracy."],
 ["Question type explains most of the gap. ",`Sephora is named in ${pc(...H2.retailer)}% of where-to-buy answers (${H2.retailer[0]}/${H2.retailer[1]}) but only ${pc(...H2.product)}% of product answers (${H2.product[0]}/${H2.product[1]}). `,"Modelling: question type is the main input; build the product-question model first, because retailer questions are only 35 answers."],
 ["The AI app and the product category both matter. ",`By app the rate runs from ${Math.min(...Object.values(H3.rates))}% to ${Math.max(...Object.values(H3.rates))}% (p = ${H3.p.toFixed(3)}); by category from ${R.H4.rates.acne_skincare}% (acne skincare) to ${R.H4.rates.foundation}% (foundation). `,"Modelling: keep app, category and collection method as inputs, and test with and without batched chats."],
 ["Links go mainly to a competitor, and repeat runs disagree. ",`Only ${H5.n_with_links} of ${R.n_model} answers copy a link; Nykaa is linked in ${pc(H5.links.nykaa,H5.n_with_links)}% of them, Sephora in ${pc(H5.links.sephora,H5.n_with_links)}%. Cited websites overlap only ${H6.mean} between repeat runs. `,"Modelling: keep all runs of a question (and its English and Hinglish twin) in one fold, grouped by base_id; link features are too thin to use."],
];
const ch=[];
ch.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:20},children:[t("Beyond the Search Bar: D3 Insight Summary",{b:true,size:30})]}));
ch.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:80},border:{bottom:{style:BorderStyle.DOUBLE,size:6,color:"000000",space:2}},children:[t("Team O | Saba Gul (BA05051), Saurav Kumar (BA05053), Agnik Majumder (BA05006) | XIME Bangalore | Data version data-v1.0",{size:19})]}));
ch.push(P([t("Decision. ",{b:true}),t(`Sephora India's marketing and digital team must choose which content and product-feed fixes to make first so that AI shopping assistants name Sephora for beauty and skincare questions. This summary uses ${R.n_model} answers to unbranded questions from 5 AI apps (the analysis set from D2), 6 hypotheses fixed on 30 October 2026 before this analysis, and 2 exploratory checks added later. Charts, tests and code are in ANCP_TO_D3_eda.ipynb.`)],{before:80}));
ch.push(H("Four insights that matter most, and how they shape modelling"));
ins.forEach((x,i)=>ch.push(P([t(`${i+1}. `+x[0],{b:true}),t(x[1]),t(x[2],{i:true})])));
ch.push(H("Hypothesis results (Holm-corrected for the six pre-stated tests)"));
const cw=[700,4300,2000,1500,1138];
const bd={style:BorderStyle.SINGLE,size:4,color:"000000"};const bs={top:bd,bottom:bd,left:bd,right:bd};
const cell=(s,w,o={})=>new TableCell({width:{size:w,type:WidthType.DXA},borders:bs,margins:{top:30,bottom:30,left:70,right:70},shading:o.h?{fill:"F2F2F2",type:ShadingType.CLEAR}:undefined,children:[new Paragraph({alignment:AlignmentType.LEFT,spacing:{after:0},children:[t(s,{size:o.sz||18,b:o.h})]})]});
const names={H1:"Nykaa named more than Sephora",H2:"Sephora higher on retailer questions",H3:"Rate differs by AI app",H4:"Rate differs by category; fragrance > haircare",H5:"Links go to Nykaa more than Sephora",H6:"Cited sites differ across repeat runs",E1:"(Exploratory) English vs Hinglish",E2:"(Exploratory) fresh/API vs batched"};
const rows=[new TableRow({tableHeader:true,children:["#","Hypothesis","Effect","p (Holm)","Verdict"].map((s,i)=>cell(s,cw[i],{h:1}))})];
R.tests.forEach(x=>rows.push(new TableRow({cantSplit:true,children:[cell(x.id,cw[0]),cell(names[x.id],cw[1]),cell(x.effect,cw[2]),cell(x.id[0]=="H"?(x.p_holm_text=="n/a"?"CI only":x.p_holm_text):x.p_text+" (raw)",cw[3]),cell(x.verdict,cw[4])]})));
ch.push(new Paragraph({spacing:{after:40},children:[t("Table 1. Results of the six pre-stated hypotheses (H1 to H6) and two exploratory checks (E1, E2).",{i:true,size:20})],keepNext:true}));
ch.push(new Table({width:{size:9638,type:WidthType.DXA},columnWidths:cw,rows}));
ch.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{before:100,after:20},keepNext:true,children:[new ImageRun({type:"png",data:fs.readFileSync("../figs/fig09_robustness.png"),transformation:{width:360,height:177},altText:{title:"Fig 1",description:"Retailer mention rates by subset",name:"f1"}})]}));
ch.push(new Paragraph({alignment:AlignmentType.CENTER,spacing:{after:0},children:[t("Figure 1. Share of answers naming each retailer, in the analysis set and four stricter subsets (same chart as notebook Figure 9).",{i:true,size:20})]}));
ch.push(new Paragraph({children:[],pageBreakBefore:true,spacing:{after:0}}));
// page 2
ch.push(H("Insight log"));
const log=fs.readFileSync("../insight_log_d3_v1.csv","utf8");
const parse=s=>{const out=[];let row=[],f="",q=false;for(let i=0;i<s.length;i++){const c=s[i];if(q){if(c=='"'){if(s[i+1]=='"'){f+='"';i++}else q=false}else f+=c}else if(c=='"')q=true;else if(c==","){row.push(f);f=""}else if(c=="\n"){row.push(f);out.push(row);row=[];f=""}else if(c!="\r")f+=c}return out};
const L=parse(log).filter(r=>r.length>=5);
const lw=[400,2100,3300,2538,1300];
const lr=[new TableRow({tableHeader:true,children:["#","Insight","Evidence (number or figure)","So what for the decision","Confidence"].map((s,i)=>cell(s,lw[i],{h:1,sz:17}))})];
L.slice(1).forEach(x=>lr.push(new TableRow({cantSplit:true,children:x.slice(0,5).map((s,i)=>cell(s,lw[i],{sz:17}))})));
ch.push(new Paragraph({spacing:{after:40},children:[t("Table 2. Insight log. Confidence: High = large effect that holds in every subset; Medium = clear direction but small cells or mixed collection; Low = exploratory.",{i:true,size:20})],keepNext:true}));
ch.push(new Table({width:{size:9638,type:WidthType.DXA},columnWidths:lw,rows:lr}));
ch.push(H("Representativeness and bias checks on the cleaned data"));
ch.push(P(`The checks were repeated on data-v1.0 (notebook section 3, Figure 1). Hinglish is ${R.rep.hinglish_pct}% of the analysis set against a 40% plan. Perplexity has ${R.rep.rows_by_engine.Perplexity} rows and covers ${R.rep.perplexity_questions} of 40 questions. ${R.rep.batched_pct}% of all rows come from batched chats, and one collector supplied ${R.rep.top_collector_pct}% of rows, so app, collector and method overlap. Nykaa stays ahead of Sephora in the strict set (n = ${R.robust[1].rows}), the fresh-chat or API subset (n = ${R.robust[2].rows}), English only and Hinglish only. Sephora's rate is lower in fresh chats or API runs (${R.E2.a[0]}/${R.E2.a[1]}, ${(100*R.E2.a[0]/R.E2.a[1]).toFixed(1)}%) than in batched chats (${(100*R.E2.b[0]/R.E2.b[1]).toFixed(1)}%), but the difference is not clear (p = ${R.E2.p.toFixed(2)}).`));
ch.push(H("Limits"));
ch.push(P("This is a hand-collected panel of 40 questions on 5 apps. It does not describe all Indian shoppers, and it has no sales or traffic data. The rule counts the word “Sephora”, not whether the recommendation is positive. Answers to the same question are not independent, so p-values are indicative. The hypotheses were stated before this analysis but were not formally pre-registered, and the team had seen the D2 audit summary first."));
ch.push(H("AI-tool disclosure"));
ch.push(P("Claude (Anthropic) was used to draft the notebook code and this summary. The team ran the notebook from top to bottom, and the numbers in this document are written by the notebook into results_d3.json. [Team to confirm what each member checked before submission.]"));
const doc=new Document({styles:{default:{document:{run:{font:F,size:22}}}},sections:[{properties:{page:{size:{width:11906,height:16838},margin:{top:1134,bottom:1134,left:1134,right:1134}}},footers:{default:new Footer({children:[new Paragraph({alignment:AlignmentType.CENTER,children:[new TextRun({children:["Page ",PageNumber.CURRENT," of 2"],font:F,size:18})]})]})},children:ch}]});
Packer.toBuffer(doc).then(b=>fs.writeFileSync("ANCP_TO_D3_summary.docx",b));
