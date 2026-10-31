"""Static, editable notebook figures; each plot uses the exported study tables."""
import textwrap
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import StrMethodFormatter
import pandas as pd

BLUE='#27658A'
GOLD='#A66B13'
GRAY='#66717D'


def style():
    plt.rcParams.update({'figure.figsize':(11,5),'figure.dpi':120,'savefig.dpi':180,
      'font.size':11,'axes.titlesize':14,'axes.titleweight':'bold',
      'axes.spines.top':False,'axes.spines.right':False,'axes.grid':False,
      'figure.facecolor':'white','axes.facecolor':'white'})


def bars(frame,label,value,title,xlabel,limit=None,color=BLUE):
    frame=frame.head(limit) if limit else frame
    frame=frame.iloc[::-1]
    fig,ax=plt.subplots(figsize=(12,max(3,0.58*len(frame)+1.6)),layout='constrained')
    labels=['\n'.join(textwrap.wrap(str(x),44)) for x in frame[label]]
    marks=ax.barh(labels,frame[value],color=color)
    ax.bar_label(marks,labels=[f'{x:,.0f}' for x in frame[value]],padding=5,fontsize=10)
    ax.set(xlabel=xlabel,title=title,xlim=(0,max(frame[value].max()*1.18,1)))
    ax.xaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    ax.grid(axis='x',alpha=.18)
    ax.set_axisbelow(True)
    return fig


def daily(frames):
    data=frames['daily_activity']
    fig,axes=plt.subplots(2,1,figsize=(12,7),layout='constrained')
    for ax,source,group,color,title in [
        (axes[0],'August network audit','Outside',BLUE,'Outside-agency network-audit rows'),
        (axes[1],'Organization audit','Novi',GOLD,'Searches recorded by Novi users')]:
        part=data[(data.source==source)&(data.agency_group==group)].copy()
        part['local_date']=pd.to_datetime(part.local_date)
        ax.plot(part.local_date,part.rows,color=color,marker='o',markersize=3)
        ax.set(title=title,ylabel='Recorded rows',ylim=(0,None))
        ax.axvspan(pd.Timestamp('2026-08-28'),pd.Timestamp('2026-08-31 23:59:59'),color=GRAY,alpha=.13)
        ax.set_xlim(pd.Timestamp('2026-08-01'),pd.Timestamp('2026-08-31 23:59:59'))
        ax.set_xticks(pd.to_datetime(['2026-08-01','2026-08-07','2026-08-14','2026-08-21','2026-08-28','2026-08-31']))
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
        ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
        ax.grid(axis='y',alpha=.2)
    axes[1].set_xlabel('America/Detroit calendar date; shaded dates excluded from primary comparison')
    fig.suptitle('August coverage and daily activity — panels use different vertical scales',fontsize=15,fontweight='bold')
    return fig


def immigration(frames):
    data=frames['immigration_agencies'].iloc[::-1]
    fig,ax=plt.subplots(figsize=(12,7.5),layout='constrained')
    labels=data.org_name
    ax.barh(labels,data.civil_rows,color=GOLD,label='Civil/administrative')
    ax.barh(labels,data.criminal_rows,left=data.civil_rows,color=BLUE,label='Criminal')
    for y,row in enumerate(data.itertuples()):
        ax.text(row.immigration_rows+.4,y,str(row.immigration_rows),va='center')
    ax.set(title='Explicit immigration reasons by outside agency · August 1–27',
      xlabel='Recorded rows with an immigration reason (not confirmed hits)',xlim=(0,max(data.immigration_rows)*1.2))
    ax.legend(loc='lower right')
    ax.grid(axis='x',alpha=.18);ax.set_axisbelow(True)
    return fig


def documentation(frames):
    df=frames['novi_documentation_detail'].copy()
    has_case=df.case_status.ne('Blank')
    has_reason=df.has_reason_suffix.fillna(False).astype(bool)
    groups=pd.Series('Neither',index=df.index)
    groups.loc[has_case & ~has_reason]='Case number only'
    groups.loc[~has_case & has_reason]='Reason text only'
    groups.loc[has_case & has_reason]='Both fields'
    order=['Both fields','Case number only','Reason text only','Neither']
    counts=groups.value_counts().reindex(order,fill_value=0)
    total=int(counts.sum())
    colors=['#27658A','#6B9E78','#D6A84B','#B84A4A']
    fig,ax=plt.subplots(figsize=(8.5,5.2),layout='constrained')
    wedges,_,_=ax.pie(counts.values,startangle=90,counterclock=False,colors=colors,
      autopct=lambda pct:f'{pct:.1f}%\n({int(round(pct*total/100)):,.0f})',pctdistance=.68,
      wedgeprops={'edgecolor':'white','linewidth':1.5},textprops={'fontsize':10})
    ax.legend(wedges,[f'{label}: {count:,}' for label,count in counts.items()],
      title='Recorded documentation',loc='center left',bbox_to_anchor=(1,.5),frameon=False)
    ax.set_title(f'Figure 7. Novi searches by case field and reason text · {total:,} recorded searches')
    ax.set_aspect('equal')
    return fig
