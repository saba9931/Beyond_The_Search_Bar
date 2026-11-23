import json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
D="data/processed/data-v1.0/"
df=pd.read_csv(D+"responses_clean_v1.0.csv",dtype=str,keep_default_na=False)
for c in ["answer_words","n_urls"]: df[c]=df[c].astype(int)
for c in ["sephora_named","nykaa_named","tira_named","purplle_named"]: df[c]=df[c]=="TRUE"
R=json.load(open(D+"results.json"))
NAVY="#2b3a67"; IND="#5568d3"; LAV="#9d85dc"; ORA="#ff6a00"; GRY="#9aa8cc"; PEACH="#f4b79f"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":"#8a93b0","axes.labelcolor":NAVY,"xtick.color":NAVY,"ytick.color":NAVY})
EN={"chatgpt":"ChatGPT","claude":"Claude","gemini":"Gemini","google_ai_mode":"Google AI Mode","perplexity":"Perplexity"}
order=list(EN)
# F1 pipeline
fig,ax=plt.subplots(figsize=(7.2,2.3));ax.axis("off");ax.set_xlim(0,100);ax.set_ylim(0,30)
steps=[("Raw workbook","FINAL_Data_v14\n775 rows,\n22 columns",GRY),("C1-C2 Tidy","trim spaces,\nset types,\nre-check brands",IND),("C3-C5 Label","dates, model,\nplan, login,\nfresh-chat flag",IND),("C6-C10 Flag","duplicates,\noutliers, panel,\nmatch score",LAV),("C11 Use rule","use_in_model,\nuse_strict",ORA),("Clean v1.0","775 rows,\n48 columns,\nSHA-256 kept",NAVY)]
w=14.0;g=2.4
for i,(t,s,c) in enumerate(steps):
    x=i*(w+g)+0.6
    ax.add_patch(FancyBboxPatch((x,4),w,22,boxstyle="round,pad=0.2,rounding_size=1.2",fc="white",ec=c,lw=1.6))
    ax.add_patch(FancyBboxPatch((x,21.5),w,4.5,boxstyle="round,pad=0.2,rounding_size=1.0",fc=c,ec=c))
    ax.text(x+w/2,23.8,t,ha="center",va="center",color="white",fontsize=6.6,fontweight="bold")
    ax.text(x+w/2,12.5,s,ha="center",va="center",color=NAVY,fontsize=5.6)
    if i<5: ax.add_patch(FancyArrowPatch((x+w+0.4,15),(x+w+g-0.2,15),arrowstyle="-|>",mutation_scale=9,color=NAVY,lw=1.2))
ax.text(50,0.8,"No row is deleted at any step. Every treatment is a flag or a new column. Rows in = rows out = 775.",ha="center",fontsize=7.4,color=NAVY,style="italic")
plt.savefig("figs/f1_pipeline.png",dpi=220,bbox_inches="tight");plt.close()
# F2 collection mix
fig,axs=plt.subplots(1,3,figsize=(7.2,2.5))
ct=df.groupby(["engine","collector"]).size().unstack(fill_value=0).reindex(order)
cols={"Saba":IND,"Agnik":LAV,"Saurav":PEACH};bot=np.zeros(5)
for c in ["Saba","Agnik","Saurav"]:
    axs[0].barh([EN[e] for e in order],ct[c].values,left=bot,color=cols[c],label=c,height=.62);bot+=ct[c].values
axs[0].invert_yaxis();axs[0].set_title("Rows by app and collector",fontsize=8.5,color=NAVY,loc="left");axs[0].legend(fontsize=6.5,frameon=False,loc="upper right",bbox_to_anchor=(1.0,0.0),ncol=3,handlelength=1)
for i,v in enumerate(bot): axs[0].text(v+4,i,int(v),va="center",fontsize=7,color=NAVY)
axs[0].set_xlim(0,320);axs[0].legend(fontsize=6.5,frameon=False,loc="upper center",bbox_to_anchor=(.5,-.12),ncol=3,handlelength=1)
lang=df[df.is_panel_question=="TRUE"].language.value_counts()
axs[1].bar(["Planned","Collected"],[60,40],color=GRY,width=.5,label="English");axs[1].bar(["Planned","Collected"],[0,0],color=GRY)
pl=[60,round(100*lang["en"]/lang.sum(),1)];ph=[40,round(100*lang["hinglish"]/lang.sum(),1)]
axs[1].cla();axs[1].bar([0,1],pl,color=IND,width=.55,label="English");axs[1].bar([0,1],ph,bottom=pl,color=ORA,width=.55,label="Hinglish")
axs[1].set_xticks([0,1]);axs[1].set_xticklabels(["Planned","Collected\n(panel rows)"]);axs[1].set_ylim(0,100)
for i in (0,1):
    axs[1].text(i,pl[i]/2,f"{pl[i]:.0f}%",ha="center",color="white",fontsize=8,fontweight="bold");axs[1].text(i,pl[i]+ph[i]/2,f"{ph[i]:.0f}%",ha="center",color="white",fontsize=8,fontweight="bold")
axs[1].set_title("Language mix",fontsize=8.5,color=NAVY,loc="left");axs[1].legend(fontsize=6.5,frameon=False,loc="upper center",bbox_to_anchor=(.5,-.22),ncol=2)
cm=df.collection_method.value_counts().reindex(["batched_chat","single_chat","api"])
axs[2].bar(["Batched\nchat","Single\nchat","API"],cm.values,color=[ORA,IND,LAV],width=.55)
for i,v in enumerate(cm.values): axs[2].text(i,v+8,f"{v}\n({100*v/775:.0f}%)",ha="center",fontsize=7,color=NAVY)
axs[2].set_ylim(0,820);axs[2].set_title("How answers were collected",fontsize=8.5,color=NAVY,loc="left")
plt.tight_layout();plt.savefig("figs/f2_mix.png",dpi=220,bbox_inches="tight");plt.close()
# F3 missingness
M=R["missing"]
items=[("Run date not recorded",M["run_date_none"]),("Model version not recorded",M["model_version_not_recorded"]),("Plan tier unknown",M["plan_unknown"]),("Login status unknown",M["logged_in_unknown"]),("Citation URLs empty",M["citations_empty"]),("Answer text empty",M["answer_empty"])]
fig,ax=plt.subplots(figsize=(7.2,2.3))
lab=[a for a,_ in items][::-1];val=[b for _,b in items][::-1]
ax.barh(lab,val,color=[GRY if v==0 else (ORA if v>400 else IND) for v in val],height=.6)
for i,v in enumerate(val): ax.text(v+8,i,f"{v}  ({100*v/775:.1f}%)",va="center",fontsize=7.5,color=NAVY)
ax.set_xlim(0,720);ax.set_xlabel("Rows out of 775");plt.tight_layout();plt.savefig("figs/f3_missing.png",dpi=220,bbox_inches="tight");plt.close()
# F4 length boxplot
fig,axs=plt.subplots(1,2,figsize=(7.2,2.7),gridspec_kw={"width_ratios":[1.6,1]})
rng=np.random.default_rng(1)
for i,e in enumerate(order):
    g=df[df.engine==e];y=np.log10(g.answer_words.clip(lower=1));hi=(g.words_outlier=="high").values
    q1,q3=np.percentile(y,[25,75]);axs[0].add_patch(plt.Rectangle((i+1-.28,q1),.56,q3-q1,fc="#dfe5fb",ec=IND,lw=1,zorder=1))
    axs[0].plot([i+1-.28,i+1+.28],[np.median(y)]*2,color=NAVY,lw=1.6,zorder=2)
    jx=i+1+rng.uniform(-.2,.2,len(g));axs[0].scatter(jx[~hi],y[~hi],s=3,c=GRY,alpha=.6,zorder=3,lw=0);axs[0].scatter(jx[hi],y[hi],s=9,c=ORA,zorder=4,lw=0)
axs[0].set_xlim(.4,5.6);axs[0].set_xticks(range(1,6))
axs[0].set_xticklabels([EN[e].replace(" ","\n") for e in order],fontsize=7);ticks=[10,30,100,300,1000];axs[0].set_yticks(np.log10(ticks));axs[0].set_yticklabels(ticks)
axs[0].set_ylabel("Answer length (words, log scale)");axs[0].set_title("Answer length by app (box = middle 50%)",fontsize=8.5,color=NAVY,loc="left")
cit=[(df[df.engine==e].n_urls==0).mean()*100 for e in order]
axs[1].barh([EN[e] for e in order],cit,color=IND,height=.55);axs[1].invert_yaxis()
for i,v in enumerate(cit): axs[1].text(v+1.5,i,f"{v:.0f}%",va="center",fontsize=7.5,color=NAVY)
axs[1].set_xlim(0,115);axs[1].set_title("Rows with no citation URL",fontsize=8.5,color=NAVY,loc="left");axs[1].tick_params(axis="y",labelsize=7)
plt.tight_layout();plt.savefig("figs/f4_outliers.png",dpi=220,bbox_inches="tight");plt.close()
# F5 representativeness: brand mention rate by engine (model set) with Wilson CI
m=df[df.use_in_model=="yes"]
def wil(k,n,z=1.96):
    p=k/n;d=1+z*z/n;c=p+z*z/(2*n);a=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n));return (c-a)/d,(c+a)/d
fig,axs=plt.subplots(1,2,figsize=(7.2,2.7),gridspec_kw={"width_ratios":[1.5,1]})
x=np.arange(5);wd=.2
for j,(b,cl) in enumerate([("sephora_named",ORA),("nykaa_named",IND),("tira_named",LAV),("purplle_named",GRY)]):
    ps=[];lo=[];hi=[]
    for e in order:
        g=m[m.engine==e];k=int(g[b].sum());n=len(g);p=k/n;l,h=wil(k,n);ps.append(100*p);lo.append(100*(p-l));hi.append(100*(h-p))
    axs[0].bar(x+(j-1.5)*wd,ps,wd,color=cl,label=b.split("_")[0].title(),yerr=[lo,hi],error_kw=dict(lw=.7,capsize=1.5,ecolor=NAVY))
axs[0].set_xticks(x);axs[0].set_xticklabels([EN[e].replace(" ","\n")+f"\nn={int(m.engine.eq(e).sum())}" for e in order],fontsize=7);axs[0].set_ylabel("% of answers naming the brand");axs[0].legend(fontsize=6.5,frameon=False,ncol=4,loc="upper center",bbox_to_anchor=(.5,1.17))
n_by=m.engine.value_counts().reindex(order)
axs[0].set_ylim(0,100)
cat=m.category.value_counts();cat=cat[cat.index.isin(["foundation","sunscreen","acne_skincare","haircare","fragrance","lipstick","retailer"])].sort_values()
axs[1].barh(cat.index.str.replace("_"," "),cat.values,color=IND,height=.6)
for i,v in enumerate(cat.values): axs[1].text(v+2,i,v,va="center",fontsize=7.5,color=NAVY)
axs[1].set_title("Model-set rows by category",fontsize=8.5,color=NAVY,loc="left");axs[1].tick_params(axis="y",labelsize=7.5);axs[1].set_xlim(0,150)
plt.tight_layout();plt.savefig("figs/f5_repr.png",dpi=220,bbox_inches="tight");plt.close()
# F6 leakage timeline
fig,ax=plt.subplots(figsize=(7.2,2.0));ax.axis("off");ax.set_xlim(0,100);ax.set_ylim(0,24)
blocks=[(0.5,"BEFORE the answer\n(safe predictors)","language, question_type,\ncategory, engine, run day",IND),(35,"INSIDE the answer\n(descriptors: not predictors)","answer_words, n_urls,\nn_retailers_named, first_pos",LAV),(69.5,"THE OUTCOME\n(target and its siblings)","sephora_named (target)\nnykaa / tira / purplle_named",ORA)]
for x,t,s,c in blocks:
    ax.add_patch(FancyBboxPatch((x,3),30,17,boxstyle="round,pad=0.2,rounding_size=1.2",fc="white",ec=c,lw=1.6));ax.add_patch(FancyBboxPatch((x,13.2),30,6.8,boxstyle="round,pad=0.2,rounding_size=1.0",fc=c,ec=c))
    ax.text(x+15,16.6,t,ha="center",va="center",color="white",fontsize=7,fontweight="bold");ax.text(x+15,8,s,ha="center",va="center",color=NAVY,fontsize=7)
for x in (31.5,66.5): ax.add_patch(FancyArrowPatch((x,11.5),(x+2.6,11.5),arrowstyle="-|>",mutation_scale=9,color=NAVY,lw=1.2))
ax.text(50,0.6,"Time runs left to right. Only the left block may be used to predict the right block.",ha="center",fontsize=7.4,color=NAVY,style="italic")
plt.savefig("figs/f6_leakage.png",dpi=220,bbox_inches="tight");plt.close()
print("ok")
